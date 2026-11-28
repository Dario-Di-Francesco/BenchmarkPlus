# Exact, body-preserving reuse of selected S03-H4 I12.R1.4.1 functions.
# Offline-only S05 candidate. No new networking or runtime invocation is authorized.
# Original source SHA-256: fee22e9ef51667d3e02c88c7df4c52fe5877ff5e35c1fb1bd40c037d68a25f43
# Function bodies are copied verbatim (see SOURCE_PROVENANCE.json).
import json
import os
import signal
import socket
import subprocess
import sys
import time
from itertools import combinations
from pathlib import Path

TCP_HOST, TCP_PORT = "127.0.0.1", 8080
UDP_HOST, UDP_PORT = "127.0.0.1", 8081
MAX_RESPONSE = 2 * 1024 * 1024
I11_COMBINED_MIN_DURATION_S = 8
MONITOR_PERIOD_CHOICES = (100, 250, 500, 1000)
MONITOR_MIN_DURATION_S = 5
I11_FEATURES = ("trace", "value", "monitor", "force")
I11_OPERATION_MAP = {
    ("trace",): "trace", ("value",): "value", ("monitor",): "monitor",
    ("force",): "force",
    ("trace", "value"): "combined",
    ("trace", "monitor"): "trace_monitor",
    ("trace", "force"): "trace_force",
    ("value", "monitor"): "monitor_value",
    ("value", "force"): "value_force",
    ("monitor", "force"): "monitor_force",
    ("trace", "value", "monitor"): "trace_monitor_value",
    ("trace", "value", "force"): "trace_value_force",
    ("trace", "monitor", "force"): "trace_monitor_force",
    ("value", "monitor", "force"): "value_monitor_force",
    ("trace", "value", "monitor", "force"): "trace_value_monitor_force",
}
I11_MENU = tuple((idx, I11_OPERATION_MAP[c], c) for idx, c in enumerate(
    (combo for count in range(1, len(I11_FEATURES) + 1)
     for combo in combinations(I11_FEATURES, count)), 1))
class ProtocolError(Exception):
    """Fail closed on ambiguous or incomplete protocol data."""

class TcpReplies:
    """Complete line-framed replies, preserving unread bytes between commands."""

    def __init__(self, sock, capture):
        self.sock = sock
        self.runner_done = capture.runner_done
        self.launcher_finished = capture.launcher_finished
        self.pending = bytearray()

    def line(self):
        while True:
            pos = self.pending.find(b"\n")
            if pos >= 0:
                raw = bytes(self.pending[:pos]).rstrip(b"\r")
                del self.pending[:pos + 1]
                try:
                    return raw.decode("utf-8")
                except UnicodeError as exc:
                    raise ProtocolError("Non-UTF8 TCP reply") from exc
            if len(self.pending) > MAX_RESPONSE:
                raise ProtocolError("TCP reply exceeds evidence memory limit")
            if self.runner_done.is_set() or self.launcher_finished.is_set():
                raise ProtocolError("Process ended with an incomplete TCP response")
            try:
                chunk = self.sock.recv(4096)
            except socket.timeout:
                continue  # bounded read; do NOT pipeline another DISCOVER
            if not chunk:
                raise ProtocolError("TCP closed before reply terminator")
            self.pending.extend(chunk)

    def discover(self):
        chunks, part = [], []
        total = 0
        while True:
            line = self.line()
            if line in ("OK DISCOVER_PART", "OK DISCOVER"):
                if not part:
                    raise ProtocolError("DISCOVER part missing JSON")
                chunks.append("\n".join(part))
                if line == "OK DISCOVER":
                    return chunks
                part = []
            else:
                if line.startswith("ERR") or line.startswith("ERROR"):
                    raise ProtocolError("DISCOVER rejected: " + line)
                part.append(line)
                total += len(line)
                if total > MAX_RESPONSE:
                    raise ProtocolError("DISCOVER exceeds evidence memory limit")

    def trace_ack(self):
        answer = self.line()
        if answer != "OK TRACE 1":
            raise ProtocolError("TRACE not uniquely acknowledged: " + answer[:150])


def i11_check_feature_constraints(features, duration_s, period_ms):
    if "monitor" not in features:
        return
    if period_ms not in MONITOR_PERIOD_CHOICES:
        raise ValueError("Unsupported MONITOR period; choose 100, 250, 500 or 1000 ms")
    if len(features) > 1 and duration_s < I11_COMBINED_MIN_DURATION_S:
        raise ValueError("Combined MONITOR requires at least 8 seconds")
    if duration_s < MONITOR_MIN_DURATION_S:
        raise ValueError("MONITOR requires at least 5 seconds")


def i11_features(operation):
    for features, mode in I11_OPERATION_MAP.items():
        if mode == operation:
            return frozenset(features)
    raise ValueError("Unsupported I11 operation")


def _unique_json_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ProtocolError("Duplicate VALUE JSON field: " + key)
        obj[key] = value
    return obj


def i12_proc_identity(pid):
    path = Path("/proc") / str(pid) / "stat"
    raw = path.read_text(encoding="ascii")
    end = raw.rfind(")")
    if end < 0:
        raise ProtocolError("INVALID_PROCESS_STAT")
    fields = raw[end + 2:].split()  # field 3 is fields[0]
    if len(fields) < 20:
        raise ProtocolError("TRUNCATED_PROCESS_STAT")
    return {"pid": int(pid), "pgrp": int(fields[2]), "sid": int(fields[3]),
            "starttime": int(fields[19]), "uid": path.stat().st_uid,
            "state": fields[0]}


def i12_record_private_session(process):
    """Pin the unique setsid launcher identity while its leader is alive."""
    if not sys.platform.startswith("linux") or not Path("/proc/net/tcp").is_file():
        raise ProtocolError("LINUX_PROC_REQUIRED_FOR_FORCE")
    record = i12_proc_identity(process.pid)
    if (record["uid"] != os.getuid() or record["pgrp"] != process.pid or
            record["sid"] != process.pid or record["state"] == "Z"):
        raise ProtocolError("LAUNCHER_SESSION_NOT_PRIVATE")
    return {"pid": process.pid, "uid": record["uid"],
            "leader_starttime": record["starttime"]}


def i12_session_members(session):
    """Only exact session+process-group members; no process-name search or kill."""
    pid = session["pid"]
    found = []
    for item in Path("/proc").iterdir():
        if not item.name.isdecimal():
            continue
        try:
            entry = i12_proc_identity(int(item.name))
        except FileNotFoundError:
            continue  # Process exited during the snapshot.
        if entry["pgrp"] != pid and entry["sid"] != pid:
            continue
        if entry["pgrp"] != pid or entry["sid"] != pid or entry["uid"] != session["uid"]:
            raise ProtocolError("UNEXPECTED_MEMBER_IN_PRIVATE_SESSION")
        if entry["pid"] == pid and entry["starttime"] != session["leader_starttime"]:
            raise ProtocolError("LAUNCHER_PID_REUSED")
        if entry["state"] not in ("Z", "X"):
            found.append(entry["pid"])
    # A reused leader with this PID but a different session must also fail.
    try:
        leader = i12_proc_identity(pid)
        if leader["starttime"] != session["leader_starttime"]:
            raise ProtocolError("LAUNCHER_PID_REUSED")
    except FileNotFoundError:
        pass
    return sorted(found)


def i12_linux_tcp_rows():
    rows = []
    for family, path in (("v4", Path("/proc/net/tcp")),
                         ("v6", Path("/proc/net/tcp6"))):
        if not path.is_file():
            if family == "v4" or socket.has_ipv6:
                raise ProtocolError("TCP_PROC_VISIBILITY_INCOMPLETE")
            continue
        for line in path.read_text(encoding="ascii").splitlines()[1:]:
            columns = line.split()
            if len(columns) < 10:
                raise ProtocolError("INVALID_TCP_PROC_LINE")
            local_ip, local_port = columns[1].split(":")
            peer_ip, peer_port = columns[2].split(":")
            rows.append({"family": family, "local_ip": local_ip.upper(),
                         "local_port": int(local_port, 16),
                         "peer_ip": peer_ip.upper(), "peer_port": int(peer_port, 16),
                         "state": columns[3], "uid": int(columns[7]),
                         "inode": columns[9]})
    return rows


def i12_group_socket_inodes(members):
    """Read socket FD symlinks of *only* members of our verified session."""
    owned = set()
    for pid in members:
        fd_dir = Path("/proc") / str(pid) / "fd"
        try:
            fds = list(fd_dir.iterdir())
        except FileNotFoundError:
            raise ProtocolError("OWNED_PROCESS_EXITED_DURING_ATTESTATION")
        for fd in fds:
            try:
                target = os.readlink(fd)
            except FileNotFoundError:
                continue
            if target.startswith("socket:[") and target.endswith("]"):
                owned.add(target[8:-1])
    return owned


def i12_attest_force_tcp_owner(control, process, session):
    """Prove both the loopback-only listener and this established TCP peer.

    A connected TCP socket cannot switch to a different listener on the same
    port. Re-attest immediately before *every* FORCE and pin socket inodes.
    """
    if process.poll() is not None:
        raise ProtocolError("LAUNCHER_EXITED_BEFORE_FORCE")
    members = i12_session_members(session)
    if process.pid not in members:
        raise ProtocolError("LAUNCHER_LEADER_NOT_LIVE")
    try:
        client_ip, client_port = control.getsockname()[:2]
        peer_ip, peer_port = control.getpeername()[:2]
    except (OSError, AttributeError, TypeError) as exc:
        raise ProtocolError("TCP_ENDPOINT_IDENTITY_NOT_OBSERVABLE") from exc
    if client_ip != TCP_HOST or peer_ip != TCP_HOST or peer_port != TCP_PORT:
        raise ProtocolError("TCP_CONNECTION_NOT_LOOPBACK_8080")
    rows = i12_linux_tcp_rows()
    listener_rows = [r for r in rows if r["local_port"] == TCP_PORT and r["state"] == "0A"]
    if len(listener_rows) != 1 or listener_rows[0]["family"] != "v4" or \
            listener_rows[0]["local_ip"] != "0100007F":
        raise ProtocolError("TCP_LISTENER_NOT_EXCLUSIVELY_LOOPBACK")
    matches = [r for r in rows if r["family"] == "v4" and r["state"] == "01" and
               r["local_ip"] == "0100007F" and r["local_port"] == TCP_PORT and
               r["peer_ip"] == "0100007F" and r["peer_port"] == client_port]
    if len(matches) != 1:
        raise ProtocolError("TCP_ACCEPTED_SOCKET_NOT_UNIQUE")
    owner_inodes = i12_group_socket_inodes(members)
    listener, accepted = listener_rows[0], matches[0]
    if (listener["uid"] != session["uid"] or accepted["uid"] != session["uid"] or
            listener["inode"] not in owner_inodes or accepted["inode"] not in owner_inodes):
        raise ProtocolError("TCP_SERVICE_NOT_OWNED_BY_PRIVATE_SESSION")
    return {"listener_inode": listener["inode"], "accepted_inode": accepted["inode"],
            "client_port": client_port, "session_pid": process.pid,
            "leader_starttime": session["leader_starttime"],
            "owned_pids": members, "listener_scope": "127.0.0.1:8080",
            "status": "OWNED_LOOPBACK_TCP_ESTABLISHED"}


def i12_tcp_and_udp_ports_clear():
    """Passive /proc port check, after closing our own sockets."""
    for item in i12_linux_tcp_rows():
        # A server may close its listener while retaining a live accepted TCP
        # connection; that is still a port/service residue, not clean shutdown.
        if item["local_port"] == TCP_PORT and item["state"] in ("0A", "01"):
            return False
    for name in ("/proc/net/udp", "/proc/net/udp6"):
        path = Path(name)
        if not path.is_file():
            if name.endswith("udp6") and socket.has_ipv6:
                raise ProtocolError("UDP6_PROC_VISIBILITY_INCOMPLETE")
            if name.endswith("udp"):
                raise ProtocolError("UDP_PROC_VISIBILITY_INCOMPLETE")
            continue
        for line in path.read_text(encoding="ascii").splitlines()[1:]:
            parts = line.split()
            if len(parts) > 1 and int(parts[1].split(":")[1], 16) == UDP_PORT:
                return False
    return True


def i12_shutdown_and_audit_owned_session(process, session, wait_s=2.0):
    """Closeout based on owned PGID/SID even after the launcher leader exits.

    Never signal a group whose identity cannot be demonstrated. A session
    residue discovered at closeout is a failed safety result, even if removed.
    """
    if process is None or session is None:
        return {"status": "OWNER_UNVERIFIED", "remaining_pids": [],
                "reason": "MISSING_OWNED_SESSION_PROOF"}
    try:
        initial = i12_session_members(session)
        if initial:
            # Session PGID is exactly the unique setsid launcher PID. No global process-name termination.
            os.killpg(session["pid"], signal.SIGTERM)
            deadline = time.monotonic() + wait_s
            while time.monotonic() < deadline and i12_session_members(session):
                time.sleep(0.05)
            if i12_session_members(session):
                # The same verified session still exists. Never target others.
                os.killpg(session["pid"], signal.SIGKILL)
                deadline = time.monotonic() + wait_s
                while time.monotonic() < deadline and i12_session_members(session):
                    time.sleep(0.05)
        remaining = i12_session_members(session)
        ports_clear = i12_tcp_and_udp_ports_clear()
    except (OSError, ProtocolError, ValueError) as exc:
        return {"status": "CLOSEOUT_UNVERIFIED", "remaining_pids": [],
                "reason": str(exc)}
    status = ("CLEAN" if not initial and not remaining and ports_clear else
              "RESIDUAL_SESSION_TERMINATED" if initial and not remaining and ports_clear else
              "RESIDUAL_SESSION_OR_PORT")
    return {"status": status, "remaining_pids": remaining,
            "residual_pids_before_closeout": initial, "ports_clear": ports_clear,
            "signals_scoped_to_pgid": session["pid"] if initial else None}


