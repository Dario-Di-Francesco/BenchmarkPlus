"""One bounded DISCOVER request, retaining the existing H4 reply framing.

This module never opens a connection, starts MARTe, or issues mutating debug
commands. The caller supplies an already connected, attributed TCP socket and
persists the returned evidence. No incomplete catalogue is runtime authority.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import socket
import threading
import time

import h4_i12_reuse as h4


MAX_CAPTURE_BYTES = h4.MAX_RESPONSE  # Existing 2 MiB response guard.
MAX_CATALOGUE_ENTRIES = 4096
COMMAND = b"DISCOVER\n"


@dataclass
class DiscoveryOutcome:
    result: dict
    chunks: list
    raw: bytes


class _DiagnosticFailure(h4.ProtocolError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


class _CaptureSocket:
    """Instrument reads; only the fixed DISCOVER payload can be sent once."""
    def __init__(self, sock, process_alive, timeout_s, clock, event_sink):
        self.sock, self.process_alive = sock, process_alive
        self.timeout_s, self.clock, self.event_sink = timeout_s, clock, event_sink
        self.started = clock()
        self.deadline = None
        self.raw = bytearray()
        self.received = 0
        self.first_byte = self.last_byte = None
        self.attempted = self.sent = 0
        self.capture_truncated = False
        self.send_started = self.send_finished = None
        self.completed_parts = 0
        self.last_progress_s = 0.0

    def offset(self):
        return self.clock() - self.started

    def emit(self, kind, **fields):
        if self.event_sink is not None:
            try:
                self.event_sink(dict(event=kind, elapsed_s=self.offset(), **fields))
            except Exception as exc:
                raise _DiagnosticFailure("EVENT_RECORD_ERROR", type(exc).__name__ + ": " + str(exc)) from exc

    def heartbeat(self):
        elapsed = self.offset()
        if elapsed - self.last_progress_s >= 5.0:
            self.last_progress_s = elapsed
            self.emit("DISCOVER_WAIT", received_bytes=self.received,
                      terminated_parts=self.completed_parts)

    def check_deadline(self):
        if self.deadline is not None and self.clock() >= self.deadline:
            raise _DiagnosticFailure("DISCOVER_DEADLINE", "Dedicated DISCOVER waiting time expired")

    def check_process(self):
        if self.process_alive is not None:
            try:
                alive = self.process_alive()
            except (OSError, ValueError, RuntimeError) as exc:
                raise _DiagnosticFailure("PROCESS_STATE_UNVERIFIED", str(exc)) from exc
            if alive is not True:
                raise _DiagnosticFailure("PROCESS_ENDED", "Observed MARTe process ended before reply completion")

    def sendall(self, payload):
        if payload != COMMAND or self.attempted:
            raise _DiagnosticFailure("COMMAND_SCOPE_ERROR", "Only one DISCOVER request is permitted")
        self.check_process()
        self.send_started = self.clock()
        self.started = self.send_started
        self.deadline = self.send_started + self.timeout_s
        self.attempted = 1
        self.emit("DISCOVER_SEND_ATTEMPT", command="DISCOVER", bytes=len(payload))
        self.sock.settimeout(min(0.25, self.timeout_s))
        self.sock.sendall(payload)
        self.sent = 1
        self.send_finished = self.clock()
        self.emit("DISCOVER_SENT")

    def recv(self, size):
        self.check_deadline()
        self.heartbeat()
        self.check_process()
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            self.check_deadline()
        self.sock.settimeout(min(0.25, remaining))
        # Read one byte beyond the guard only to identify overflow precisely;
        # captured evidence itself never exceeds the established 2 MiB bound.
        capacity = MAX_CAPTURE_BYTES - len(self.raw)
        data = self.sock.recv(min(size, capacity + 1))
        now = self.clock()
        if not data:
            raise _DiagnosticFailure("TCP_CLOSED", "TCP closed before final DISCOVER terminator")
        self.received += len(data)
        first = self.first_byte is None
        if first:
            self.first_byte = now
        self.last_byte = now
        self.raw.extend(data[:capacity])
        self.capture_truncated = self.received > MAX_CAPTURE_BYTES
        if first:
            self.emit("FIRST_REPLY_BYTES", bytes=len(data))
        self.emit("REPLY_BYTES", bytes=len(data), total_bytes=self.received)
        if self.capture_truncated:
            raise _DiagnosticFailure("RESPONSE_TOO_LARGE", "DISCOVER exceeded the retained 2 MiB response guard")
        # Bytes returned at/after the deadline remain evidence, not a timely
        # successful response. Guards also run while buffered lines are parsed.
        self.check_deadline()
        return data


class _ObservedReplies(h4.TcpReplies):
    """Keep H4 line parsing and DISCOVER framing; add bounded observations."""
    def __init__(self, capture_socket):
        signals = type("Signals", (), {})()
        signals.runner_done = threading.Event()
        signals.launcher_finished = threading.Event()
        super().__init__(capture_socket, signals)
        self.capture_socket = capture_socket
        self.partial = []
        self.terminated_chunks = []
        self.markers = []
        self.final_marker_seen = False
        self.final_marker_offset = None
        self.line_count = 0

    def line(self):
        self.capture_socket.check_deadline()
        line = super().line()
        self.capture_socket.check_deadline()
        self.line_count += 1
        if line in ("OK DISCOVER_PART", "OK DISCOVER"):
            marker = dict(kind=line, elapsed_s=self.capture_socket.offset())
            self.markers.append(marker)
            if self.partial:
                self.terminated_chunks.append("\n".join(self.partial))
            self.capture_socket.completed_parts = len(self.terminated_chunks)
            self.partial = []
            if line == "OK DISCOVER":
                self.final_marker_seen = True
                self.final_marker_offset = marker["elapsed_s"]
            self.capture_socket.emit("DISCOVER_TERMINATOR", terminator=line,
                                     terminated_parts=len(self.terminated_chunks))
        else:
            self.partial.append(line)
        return line


def _validate_catalogue(chunks):
    """Validate complete JSON parts; canonical model mapping remains caller-owned."""
    rows = []
    def reject_constant(value):
        raise ValueError("Non-standard JSON constant: " + value)
    for chunk in chunks:
        part = json.loads(chunk, object_pairs_hook=h4._unique_json_pairs,
                          parse_constant=reject_constant)
        if not isinstance(part, dict) or not isinstance(part.get("Signals"), list):
            raise ValueError("DISCOVER part has no Signals list")
        rows.extend(part["Signals"])
        if len(rows) > MAX_CATALOGUE_ENTRIES:
            raise _DiagnosticFailure("CATALOGUE_TOO_LARGE", "DISCOVER exceeded 4096 catalogue entries")
    names = []
    for row in rows:
        if (not isinstance(row, dict) or type(row.get("name")) is not str or
                type(row.get("id")) is not int or not 0 <= row["id"] <= 0xffffffff):
            raise ValueError("DISCOVER contains an invalid name or signal ID")
        names.append(row["name"])
    if len(names) != len(set(names)):
        raise ValueError("DISCOVER contains duplicate names")
    return len(rows), len({row["id"] for row in rows})


def run_discovery(sock, *, process_alive=None, timeout_s=60.0,
                  event_sink=None, clock=time.monotonic):
    """Return result, complete framed chunks and bounded raw bytes on all outcomes.

    ``sock`` is an already connected socket owned/attributed by the caller.
    ``process_alive`` returns True while the pinned process is alive. An event
    sink accepts one dictionary per event. The socket timeout is changed; the
    caller must close the socket. No reconnect, repeat request or later command
    is issued. ``chunks`` on failure may contain only terminated partial-catalog
    sections and must never be used to authorize operations.
    """
    if (type(timeout_s) not in (int, float) or not math.isfinite(timeout_s)
            or not 0 < timeout_s <= 60):
        raise ValueError("DISCOVER timeout must be finite, positive and at most 60 seconds")
    captured = _CaptureSocket(sock, process_alive, float(timeout_s), clock, event_sink)
    replies = _ObservedReplies(captured)
    status, reason = "DIAGNOSTIC_ERROR", "Request did not complete"
    rows = unique_ids = None
    transport_complete = False
    started_utc = datetime.now(timezone.utc).isoformat()
    try:
        captured.sendall(COMMAND)
        chunks = replies.discover()  # Original unchanged H4 framing.
        transport_complete = True
        if replies.pending.strip(b" \t\r\n"):
            raise ValueError("Unexpected bytes after final DISCOVER terminator")
        rows, unique_ids = _validate_catalogue(chunks)
        status, reason = "DISCOVER_COMPLETE", "Complete framed catalogue received and JSON validated"
    except _DiagnosticFailure as exc:
        status, reason = exc.status, str(exc)
    except socket.timeout as exc:
        # Read timeouts are consumed by original H4 TcpReplies; this can occur
        # on the single send attempt, which is deliberately never retried.
        status, reason = "SEND_TIMEOUT", str(exc) or "DISCOVER send attempt timed out"
    except h4.ProtocolError as exc:
        reason = str(exc)
        status = "DISCOVER_REJECTED" if reason.startswith("DISCOVER rejected:") else "MALFORMED_RESPONSE"
    except (ValueError, TypeError, UnicodeError) as exc:
        status, reason = "MALFORMED_RESPONSE", str(exc)
    except OSError as exc:
        status, reason = "SOCKET_ERROR", str(exc)
    except KeyboardInterrupt:
        status, reason = "INTERRUPTED", "Operator interrupted DISCOVER observation"
    except Exception as exc:
        status, reason = "DIAGNOSTIC_ERROR", type(exc).__name__ + ": " + str(exc)
    elapsed = captured.offset()
    raw = bytes(captured.raw)
    result = {
        "schema": "S05_DIAG65_DISCOVER_1", "status": status, "reason": reason,
        "complete": status == "DISCOVER_COMPLETE", "transport_complete": transport_complete,
        "started_utc": started_utc, "timeout_s": float(timeout_s), "elapsed_s": elapsed,
        "commands_attempted": captured.attempted, "commands_sent": captured.sent,
        "command": "DISCOVER", "mutating_commands_sent": 0,
        "received_bytes": captured.received, "retained_bytes": len(raw),
        "capture_truncated": captured.capture_truncated, "max_response_bytes": MAX_CAPTURE_BYTES,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "first_byte_s": None if captured.first_byte is None else captured.first_byte-captured.started,
        "last_byte_s": None if captured.last_byte is None else captured.last_byte-captured.started,
        "send_completed_s": None if captured.send_finished is None else captured.send_finished-captured.started,
        "final_marker_seen": replies.final_marker_seen,
        "response_complete_s": replies.final_marker_offset,
        "terminated_parts": len(replies.terminated_chunks), "terminators": replies.markers,
        "line_count": replies.line_count, "buffered_unconsumed_bytes": len(replies.pending),
        "catalogue_entries": rows, "unique_signal_ids": unique_ids,
        "model_mapping_verified": False,
    }
    return DiscoveryOutcome(result, list(replies.terminated_chunks), raw)
