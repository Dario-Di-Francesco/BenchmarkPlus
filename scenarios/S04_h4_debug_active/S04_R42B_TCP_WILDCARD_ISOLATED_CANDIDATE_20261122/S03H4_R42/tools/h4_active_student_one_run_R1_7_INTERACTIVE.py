#!/usr/bin/env python3
"""S03-H4 MARTe Debug ACTIVE: R1.7 interactive academic one-session candidate.

Restores the complete I12 student experience (TRACE, VALUE, MONITOR, FORCE,
UNFORCE) without R1.6's blanket release switches or extra FORCE keyword.
A foreground run still requires the displayed-plan confirmation, pinned
installed R5.2 layout, supported targets, loopback ownership and closeout.
The R5.2 native runtime has not yet been exercised in this working session;
do not mistake offline tests for runtime qualification or installer approval.
"""

import argparse
import hashlib
import os
import signal
import uuid
import json
import sys
from pathlib import Path
import socket
import struct
import subprocess
import threading
import time

TCP_HOST, TCP_PORT = "127.0.0.1", 8080
UDP_HOST, UDP_PORT = "127.0.0.1", 8081
DEFAULT_DURATION = "8"  # Student default only; no application-imposed maximum.
PROFILES = ("MINIMAL", "TEST")
VERSION = "H4-I10.R0"  # Evidence protocol/schema identity: NEVER change for a UX-only revision.
I10_UX_VERSION = "H4-I10.R1"  # Historical I10 UX identity, test and evidence compatibility.
I11_UX_VERSION = "H4-I11.R2.1"  # Historical I11 UX identity retained for regressions.
I12_UX_VERSION = "H4-I12.R1.8.1 DDB1-ONLY STUDENT INTERACTIVE"
# No blanket runtime/FORCE release booleans. Each invocation is admitted only
# after an interactive plan confirmation and an authentic R5.2 layout check.
# The one-run engine retains supported-target and closeout checks.
R52_LAUNCHER_SHA256 = "6eb79065346b1f70bce7e0b4a94355a5e3805836cf83a37d5149af40b9670333"
R52_WRAPPER_SHA256 = "5a3e16885e9ece494bbe87748b5583c3289d7ade29f6ec004fb0b7a6657c7246"
# Reference reported in S04 handoff; actual R5.2 binary NOT available for rehash.
R52_DEBUGSERVICE_REFERENCE_SHA256 = "9e3fbd177ad7bc7c67a2bc1e7a1df6d888f0c083b1572806b66ef358ddd16756"

# R13 is a separate, explicit private-profile pilot. This does not claim R5.2 qualification.
R13_PRIVATE_PINS = {
    "launcher": ("launcher/marte_benchmark_launcher_s03h4.sh",
                 "cc35cabaf37308adefcb02b2c754883e3f6e24540b4d3d1e08e3f9e1e9e99d31"),
    "debugservice": ("runtime/marte-debug/Build/x86-linux/Components/Interfaces/DebugService/libDebugService.so",
                     "627f67ef3cbb0a6ef12f2893fded7501d07142ba6266cb4332623265db2ad1d0"),
    "core": ("runtime/MARTe2/Build/x86-linux/Core/MARTe2.so",
             "f1c39cd2c34211a72f6e164becd8f4baa6e7e1fd037fc2b587fd9a542d66d80b"),
    "filewriter": ("runtime/MARTe2-components/Build/x86-linux/Components/DataSources/FileDataSource/FileDataSource.so",
                   "215d89438bcfcaf1944589589bcba64aa2c4d1c1f9110563138ada9976dd8b23"),
}

SENTINEL = 324508639
MAGIC = 0xDA7A57AD
HEADER = struct.Struct("<IIQI")  # magic, seq, timestamp, count = 20 bytes
ENTRY = struct.Struct("<IQI")    # id, timestamp, size = 16 bytes
MAX_RESPONSE = 2 * 1024 * 1024   # client memory limit, not a scientific criterion
MAX_UDP_BYTES = 8 * 1024 * 1024  # bounded existing evidence memory, independent of duration
RETRY_S = 0.020
IO_TIMEOUT_S = 0.20


class ProtocolError(Exception):
    """Fail closed on ambiguous or incomplete protocol data."""


def normalize_duration(value):
    """Positive ASCII decimal seconds, with no application-imposed upper bound.

    External launcher/timeout, operating-system and resource limits still apply.
    Use a canonical decimal string so launcher and result evidence agree.
    """
    if not isinstance(value, str) or not value or not value.isascii() or not value.isdigit():
        raise ValueError("Duration must be a positive integer number of seconds")
    try:
        parsed = int(value, 10)
    except ValueError as exc:
        raise ValueError("Duration is not representable by the Python runtime") from exc
    if parsed <= 0:
        raise ValueError("Duration must be greater than zero")
    return str(parsed)


class StudentView:
    """Two views of ONE run: concise TRACE events or full launcher + TRACE.

    Always preserve both logs, regardless of terminal view. The launcher
    console is independently preserved as the exact raw output stream.
    """

    def __init__(self, path, verbose_path, view):
        self._stream = path.open("w", encoding="utf-8")
        self._verbose_stream = verbose_path.open("w", encoding="utf-8")
        self._view = view
        self._lock = threading.Lock()

    def show(self, message):
        line = "[H4-I10.R0][DEBUG] " + message
        with self._lock:
            print(line, flush=True)  # TRACE events in BOTH terminal views
            self._stream.write(line + "\n")
            self._stream.flush()
            self._verbose_stream.write(line + "\n")
            self._verbose_stream.flush()

    def launcher_line(self, raw_line):
        """Mirror launcher/MARTe2 text; never replace or parse its raw log."""
        line = "[H4-I10.R0][MARTe2] " + raw_line.rstrip("\r\n")
        with self._lock:
            self._verbose_stream.write(line + "\n")
            self._verbose_stream.flush()
            if self._view == "verbose":
                print(line, flush=True)

    def close(self):
        self._stream.close()
        self._verbose_stream.close()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_directory(path, must_exist=True):
    """Reject symlinked components; G2 must separately prove private ownership."""
    path = Path(path)
    if not path.is_absolute():
        raise ValueError("Directory path must be absolute: " + str(path))
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError("Symlinked directory is not permitted: " + str(part))
    if must_exist and not path.is_dir():
        raise ValueError("Directory does not exist: " + str(path))
    return path.resolve(strict=must_exist)



def installed_suite_path():
    """Use the adjacent installed prefix, or the explicit --suite-root argument."""
    script = Path(__file__).absolute()
    # When packaged by a future installer in PREFIX/tools/, auto-locate its prefix.
    if script.parent.name == "tools" and (script.parent.parent / "benchmark.py").is_file():
        return script.parent.parent
    home = Path.home()
    data = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local/share"))
    return data / "marte-academic-fast-track-a"


def installed_runs_root(suite):
    """Read the installer's one-line results registration as data, never execute it."""
    registration = suite / "common" / "runs_root.path"
    if registration.is_symlink() or not registration.is_file():
        raise ValueError("Missing or unsafe installer results registration")
    record_stat = registration.stat()
    if (record_stat.st_uid != os.getuid() or record_stat.st_mode & 0o077
            or record_stat.st_nlink != 1):
        raise ValueError("Installer results registration must be private and user-owned")
    content = registration.read_bytes()
    if not (content.endswith(b"\n") and content.count(b"\n") == 1
            and b"\x00" not in content):
        raise ValueError("Invalid installer results registration format")
    try:
        value = content[:-1].decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Installer results registration must be ASCII") from exc
    registered = safe_directory(value)
    results_stat = registered.stat()
    if results_stat.st_uid != os.getuid() or results_stat.st_mode & 0o022:
        raise ValueError("Installer results directory is not private and user-owned")
    if not registered.is_absolute() or str(registered) != value:
        raise ValueError("Installer results registration is not a canonical absolute path")
    if registered == suite or suite in registered.parents or registered in suite.parents:
        raise ValueError("Installer results and suite directories overlap")
    conflicting = os.environ.get("MARTE_ACADEMIC_RUNS_ROOT")
    if conflicting and Path(conflicting).resolve(strict=True) != registered:
        raise ValueError("Environment results path conflicts with installer registration")
    return registered


def bundled_runtime_env(suite, runs_root):
    """Resolve bundled runtime without using developer-specific paths."""
    target = "x86-linux"
    core = suite / "runtime" / "MARTe2"
    components = suite / "runtime" / "MARTe2-components"
    debug = (suite / "runtime" / "marte-debug" / "Build" / target /
             "Components" / "Interfaces" / "DebugService" / "libDebugService.so")
    logger = (suite / "runtime" / "marte-debug" / "Build" / target /
              "Components" / "Interfaces" / "TCPLogger" / "libTcpLogger.so")
    app = core / "Build" / target / "App" / "MARTeApp.ex"
    for candidate in (core, components):
        if safe_directory(candidate) != candidate:
            raise ValueError("Unsafe bundled runtime directory")
    for candidate in (app, debug, logger):
        if not candidate.is_file() or candidate.is_symlink():
            raise ValueError("Required bundled runtime component missing: " + candidate.name)
    env = os.environ.copy()
    # Preserve the installed student starter loader constraints.
    for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "MARTE_APP",
                 "BENCHMARK_SUITE_ROOT", "MARTE_BENCHMARK_SUITE_ROOT",
                 "S03H3_TEST_ONLY_OVERRIDE", "S03H4_LAUNCHER_LIB_ONLY"):
        env.pop(name, None)
    env.update({
        "MARTE2_ROOT": str(core),
        "MARTE2_COMPONENTS_ROOT": str(components),
        "MARTE_TARGET": target,
        "H4_DEBUGSERVICE_SO": str(debug),
        "H4_TCPLOGGER_SO": str(logger),
        "MARTE_ACADEMIC_RUNS_ROOT": str(runs_root),
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    return env


def new_evidence_dir(suite, runs_root):
    """One fresh isolated directory per run; never reuse or erase old evidence."""
    parent = safe_directory(runs_root.parent)
    if parent == suite or suite in parent.parents:
        raise ValueError("Unsafe evidence parent overlaps the installed suite")
    evidence_root = parent / (runs_root.name + "-h4-active-evidence")
    if evidence_root.exists() or evidence_root.is_symlink():
        evidence_root = safe_directory(evidence_root)
        mode = evidence_root.stat()
        if mode.st_uid != os.getuid() or mode.st_mode & 0o077:
            raise ValueError("Evidence root must be owned by the current user and private")
    else:
        evidence_root.mkdir(mode=0o700)
    for _ in range(5):
        leaf = evidence_root / ("h4_i10_" + uuid.uuid4().hex)
        try:
            leaf.mkdir(mode=0o700)
            return leaf
        except FileExistsError:
            continue
    raise ValueError("Could not create a unique evidence directory")

def get_kv(path):
    """Read existing launcher/validator output, without executing either."""
    result = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            if key.isidentifier():
                result[key] = value
    return result


# Closed I6 catalog, with independent selections on each source in I7.
SIGNAL_CATALOG = {
    "SentinelScalarA": {"elements": 1, "expected": (324508639,), "semantic": "CONSTANT_VALUES_VERIFIED"},
    "SentinelScalarB": {"elements": 1, "expected": (610839776,), "semantic": "CONSTANT_VALUES_VERIFIED"},
    "SentinelVector": {"elements": 3, "expected": (16909060, 286397204, 555885348), "semantic": "CONSTANT_VALUES_VERIFIED"},
    "Counter": {"elements": 1, "expected": None, "semantic": "DYNAMIC_TRANSPORT_ONLY"},
    "Time": {"elements": 1, "expected": None, "semantic": "DYNAMIC_TRANSPORT_ONLY"},
}
TARGET_SETS = {
    "DDB1": ("ddb1",),
    "FILEWRITER": ("filewriter",),
    "BOTH": ("ddb1", "filewriter"),
}
SOURCE_NAMES = {"ddb1": "DDB1", "filewriter": "FileWriter"}


def pair_key(source, signal):
    if source not in SOURCE_NAMES or signal not in SIGNAL_CATALOG:
        raise ValueError("Unsupported TRACE source/signal pair")
    return source + "." + signal


def target_suffix(source, signal):
    if source not in SOURCE_NAMES or signal not in SIGNAL_CATALOG:
        raise ValueError("Unsupported TRACE source/signal pair")
    return ".Data." + SOURCE_NAMES[source] + "." + signal


def parse_signal_names(value):
    """CLI selection: one or more comma-separated exact signal names; no duplicates."""
    if type(value) is not str or not value or len(value) > 256:
        raise ValueError("Invalid signal selection")
    fields = [part.strip() for part in value.split(",")]
    if any(part not in SIGNAL_CATALOG for part in fields) or len(fields) != len(set(fields)):
        raise ValueError("Unrecognized, empty or duplicate signal selection")
    return tuple(name for name in SIGNAL_CATALOG if name in fields)


def make_trace_plan(target, profile, view, duration=DEFAULT_DURATION, selections=None):
    """Canonical finite plan: 1..10 distinct source/signal pairs, no arbitrary source."""
    if (type(target) is not str or type(profile) is not str or type(view) is not str or
            target not in TARGET_SETS or profile not in PROFILES or view not in ("concise", "verbose")):
        raise ValueError("Unsupported TRACE target/profile/view")
    sources = TARGET_SETS[target]
    if selections is None:
        selections = {key: ("SentinelScalarA",) for key in sources}
    if not isinstance(selections, dict) or set(selections) != set(sources):
        raise ValueError("Selections must cover exactly the chosen sources")
    pairs = []
    for source in sources:
        names = selections[source]
        if not isinstance(names, (list, tuple)) or not (1 <= len(names) <= len(SIGNAL_CATALOG)):
            raise ValueError("Each selected source requires 1..5 signals")
        if any(type(name) is not str or name not in SIGNAL_CATALOG for name in names):
            raise ValueError("Signal outside approved I7 catalog")
        if len(set(names)) != len(names):
            raise ValueError("Duplicate selected signal")
        for name in SIGNAL_CATALOG:
            if name in names:
                pairs.append({"source": SOURCE_NAMES[source], "signal": name})
    return {
        "schema_version": 2, "scenario": "S03H4", "target": target,
        "profile": profile, "view": view, "duration_s": int(normalize_duration(duration)),
        "targets": pairs,
    }


def check_trace_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {
            "schema_version", "scenario", "target", "profile", "view", "duration_s", "targets"}:
        raise ValueError("Invalid I7 TRACE plan structure")
    if type(plan["schema_version"]) is not int or plan["schema_version"] != 2:
        raise ValueError("Unsupported I7 TRACE plan schema")
    if (plan["scenario"] != "S03H4" or type(plan["duration_s"]) is not int or
            plan["duration_s"] <= 0 or not isinstance(plan["targets"], list)):
        raise ValueError("Invalid I7 TRACE scenario/duration/target list")
    if type(plan["target"]) is not str or plan["target"] not in TARGET_SETS:
        raise ValueError("Invalid TRACE source set")
    sources = TARGET_SETS[plan["target"]]
    selections = {source: [] for source in sources}
    inverse = {label: source for source, label in SOURCE_NAMES.items()}
    for item in plan["targets"]:
        if (not isinstance(item, dict) or set(item) != {"source", "signal"} or
                type(item["source"]) is not str or type(item["signal"]) is not str):
            raise ValueError("Malformed I7 source/signal pair")
        source = inverse.get(item["source"])
        if source not in selections or item["signal"] not in SIGNAL_CATALOG:
            raise ValueError("Unselected I7 source or unknown signal")
        selections[source].append(item["signal"])
    expected = make_trace_plan(plan["target"], plan["profile"], plan["view"],
                               str(plan["duration_s"]), selections)
    if plan != expected:
        raise ValueError("Duplicate, missing or noncanonical I7 source/signal pairs")
    return tuple(pair_key(source, signal) for source in sources
                 for signal in SIGNAL_CATALOG if signal in selections[source])


def trace_plan_id(plan):
    check_trace_plan(plan)
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def trace_semantics(plan):
    pairs = check_trace_plan(plan)
    kind = [SIGNAL_CATALOG[p.split(".", 1)[1]]["semantic"] for p in pairs]
    if all(k == "CONSTANT_VALUES_VERIFIED" for k in kind):
        return "CONSTANT_VALUES_VERIFIED"
    if all(k == "DYNAMIC_TRANSPORT_ONLY" for k in kind):
        return "DYNAMIC_TRANSPORT_ONLY"
    return "MIXED_CONSTANT_AND_DYNAMIC_TRANSPORT_ONLY"


def select_targets(chunks, plan):
    """Resolve exactly the selected pairs and validate common app prefix and unique IDs."""
    required = check_trace_plan(plan)
    records = []
    for chunk in chunks:
        obj = json.loads(chunk)
        if not isinstance(obj, dict) or not isinstance(obj.get("Signals"), list):
            raise ProtocolError("Malformed DISCOVER JSON")
        records.extend(obj["Signals"])
    if any(not isinstance(item, dict) for item in records):
        raise ProtocolError("Malformed DISCOVER signal metadata")
    found = {}
    # Resolve all records in the closed catalog, to detect counterpart-ID conflicts.
    for source in SOURCE_NAMES:
        for signal in SIGNAL_CATALOG:
            key = pair_key(source, signal)
            suffix = target_suffix(source, signal)
            matches = [item for item in records if isinstance(item.get("name"), str)
                       and item["name"].endswith(suffix) and item["name"][:-len(suffix)]]
            if len(matches) > 1:
                raise ProtocolError("Ambiguous canonical DISCOVER name for " + key)
            if not matches:
                continue
            item = matches[0]
            sid = item.get("id")
            if type(sid) is not int or not 0 <= sid <= 0xFFFFFFFF:
                raise ProtocolError("Missing/invalid DISCOVER ID for " + key)
            if key in required:
                if str(item.get("type", "")).lower() != "uint32":
                    raise ProtocolError("Wrong selected signal type for " + key)
                if type(item.get("elements")) is not int or item["elements"] != SIGNAL_CATALOG[signal]["elements"]:
                    raise ProtocolError("Wrong selected signal element count for " + key)
            found[key] = (item["name"], sid)
    if any(key not in found for key in required):
        return None
    selected = {key: found[key] for key in required}
    ids = [sid for name, sid in selected.values()]
    prefixes = [name[:-len(target_suffix(*key.split(".", 1)))] for key, (name, sid) in selected.items()]
    if len(ids) != len(set(ids)) or len(set(prefixes)) != 1:
        raise ProtocolError("Selected signal IDs collide or application prefixes differ")
    for key in required:
        # Preserve I6's safety rule for the same signal on unselected counterpart.
        source, signal = key.split(".", 1)
        other = pair_key("filewriter" if source == "ddb1" else "ddb1", signal)
        if other in found and found[other][1] == selected[key][1]:
            raise ProtocolError("DDB1/FileWriter signal ID collision")
    return selected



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


def parse_udp(packet, expected_ids, plan):
    """Strict framing for mixed I7 uint32 scalar/vector/dynamic payloads."""
    required = check_trace_plan(plan)
    if (not isinstance(expected_ids, dict) or set(expected_ids) != set(required) or
            len(set(expected_ids.values())) != len(expected_ids) or
            any(type(i) is not int or not 0 <= i <= 0xFFFFFFFF for i in expected_ids.values())):
        raise ProtocolError("Invalid I7 expected IDs")
    if len(packet) < HEADER.size:
        raise ProtocolError("Truncated UDP header")
    magic, seq, timestamp, count = HEADER.unpack_from(packet)
    if magic != MAGIC or count == 0:
        raise ProtocolError("Invalid UDP magic or empty datagram")
    by_id = {sid: key for key, sid in expected_ids.items()}
    observed = {key: 0 for key in required}
    offset = HEADER.size
    for _ in range(count):
        if len(packet) - offset < ENTRY.size:
            raise ProtocolError("Truncated UDP entry")
        sid, sample_time, size = ENTRY.unpack_from(packet, offset)
        offset += ENTRY.size
        if sid not in by_id:
            raise ProtocolError("UDP contains unselected signal ID")
        key = by_id[sid]
        signal = key.split(".", 1)[1]
        catalog = SIGNAL_CATALOG[signal]
        if size != 4 * catalog["elements"] or len(packet) - offset < size:
            raise ProtocolError("Invalid I7 UDP size/truncated data for " + key)
        values = struct.unpack_from("<" + "I" * catalog["elements"], packet, offset)
        offset += size
        if catalog["expected"] is not None and tuple(values) != catalog["expected"]:
            raise ProtocolError("Constant TRACE value mismatch for " + key)
        observed[key] += 1
    if offset != len(packet):
        raise ProtocolError("Unexpected trailing UDP bytes")
    return observed




# Additive I8 live UX. NOT a scientific PASS gate or a substitute for build_result().
def decode_live_values(packet, expected_ids, plan):
    """Decode only known/valid selected IDs, types, lengths and constant values.

    Reuses the I7 strict parser before extracting display-only last values.
    Dynamic Counter/Time are unsigned samples, not semantically certified.
    """
    parse_udp(packet, expected_ids, plan)  # Preserve all I7 framing/semantic gates.
    keys = {ident: key for key, ident in expected_ids.items()}
    _, _, _, count = HEADER.unpack_from(packet)
    offset = HEADER.size
    decoded = {}
    for _ in range(count):
        sid, _ts, size = ENTRY.unpack_from(packet, offset)
        offset += ENTRY.size
        key = keys[sid]
        signal = key.split(".", 1)[1]
        values = struct.unpack_from("<" + "I" * SIGNAL_CATALOG[signal]["elements"], packet, offset)
        offset += size
        decoded[key] = tuple(values)  # Last occurrence wins; no sample invention.
    return decoded


def i12_decode_forced_udp(packet, expected_ids, plan, forced_values):
    """Strict *separate* forced experiment decoder; original I7 is unchanged.

    The wire header, selected unique IDs, entry lengths and exact non-dynamic
    values are mandatory. Only explicitly FORCE-selected scalar sentinel values
    may differ from the frozen original signal catalog.
    """
    required = check_trace_plan(plan)
    if (not isinstance(expected_ids, dict) or set(expected_ids) != set(required) or
            len(set(expected_ids.values())) != len(expected_ids)
            or any(type(sid) is not int or sid < 0 or sid > 0xffffffff for sid in expected_ids.values())
            or not isinstance(forced_values, dict) or not set(forced_values).issubset(required)):
        raise ProtocolError("Invalid forced UDP selected identities")
    for key, forced in forced_values.items():
        signal = key.split(".", 1)[1]
        if signal not in I12_FORCE_SUPPORTED or type(forced) is not int or not 0 <= forced <= I12_FORCE_MAX:
            raise ProtocolError("Invalid forced UDP scalar override")
    if len(packet) < HEADER.size:
        raise ProtocolError("Truncated forced UDP header")
    magic, _seq, _stamp, count = HEADER.unpack_from(packet)
    if magic != MAGIC or count == 0:
        raise ProtocolError("Invalid forced UDP header or empty packet")
    by_id = {sid: key for key, sid in expected_ids.items()}
    offset, decoded, counts = HEADER.size, {}, {key: 0 for key in required}
    for _ in range(count):
        if len(packet) - offset < ENTRY.size:
            raise ProtocolError("Truncated forced UDP entry")
        sid, _sample_time, size = ENTRY.unpack_from(packet, offset)
        offset += ENTRY.size
        if sid not in by_id:
            raise ProtocolError("Unexpected forced UDP signal ID")
        key = by_id[sid]
        signal = key.split(".", 1)[1]
        catalog = SIGNAL_CATALOG[signal]
        if size != 4 * catalog["elements"] or len(packet) - offset < size:
            raise ProtocolError("Bad forced UDP payload length")
        values = struct.unpack_from("<" + "I" * catalog["elements"], packet, offset)
        offset += size
        expected = ((forced_values[key],) if key in forced_values else catalog["expected"])
        if expected is not None and values != tuple(expected):
            raise ProtocolError("Forced/normal UDP observed value mismatch for " + key)
        decoded[key] = tuple(values)
        counts[key] += 1
    if offset != len(packet):
        raise ProtocolError("Trailing forced UDP bytes")
    return decoded, counts


def i12_observe_udp_phase(capture, selected, plan, start, stop, forced_values,
                          phase, minimum=2, late_grace=None):
    """Demonstration-only UDP evidence with exact forced values, never H4 PASS."""
    required = check_trace_plan(plan)
    reasons = []
    counts = {key: 0 for key in required}
    last = {}
    if not selected or set(selected) != set(required) or start is None or stop is None or stop <= start:
        reasons.append("PHASE_IDENTITY_OR_WINDOW_INCOMPLETE")
    if capture.udp_error or capture.udp_overflow or capture.read_error or capture.run_dir_conflict:
        reasons.append("UDP_OR_RUN_CAPTURE_ERROR")
    if not capture.runner_done.is_set():
        reasons.append("RUNNER_TERMINATION_NOT_CONFIRMED")
    if selected and set(selected) == set(required) and start is not None and stop is not None:
        ids = {key: selected[key][1] for key in required}
        for at, packet, sender in capture.packets:
            if at < start:
                continue
            if at >= stop:
                if (late_grace is not None and at >= stop + late_grace and
                        sender[0] == UDP_HOST):
                    reasons.append("UDP_CONTINUED_AFTER_UNMONITOR_GRACE")
                # A queued packet during the allowed post-UNMONITOR grace is
                # ignored, never validated as still forced after restoration.
                continue
            if sender[0] != UDP_HOST:
                reasons.append("FOREIGN_UDP_SENDER")
                continue
            try:
                decoded, present = i12_decode_forced_udp(packet, ids, plan, forced_values)
            except (ProtocolError, struct.error) as exc:
                reasons.append("INVALID_FORCED_PHASE_UDP: " + str(exc))
                continue
            for key, count in present.items():
                counts[key] += count
            last.update(decoded)
    for key in required:
        if counts[key] < minimum:
            reasons.append("TOO_FEW_VALID_" + phase + "_UDP_SAMPLES_" + key)
    # Each forced pair must have at least two exact-expected UDP observations.
    return {
        "status": ("FORCE_" + phase + "_OBSERVED_ONLY") if not reasons else "NO_PASS",
        "counts": counts, "last_values": {key: list(val) for key, val in last.items()},
        "forced_expected_values": {key: value for key, value in forced_values.items()},
        "forced_pairs_observed": sorted(forced_values),
        "reason": reasons or None, "real_time_validated": False,
        "udp_origin_tagged": False,
    }


def i12_wait_for_forced_trace(capture, selected, plan, last_ack, process, forced_values):
    """Wait for at least two strict exact samples/pair (max bounded TRACE window)."""
    ids = {key: sid for key, (_name, sid) in selected.items()}
    counts = {key: 0 for key in check_trace_plan(plan)}
    cursor = 0
    deadline = time.monotonic() + I10_SNAPSHOT_WAIT_S
    while (time.monotonic() < deadline and process.poll() is None and
           not capture.runner_done.is_set()):
        with capture.capture_lock:
            new = list(capture.packets[cursor:])
            cursor = len(capture.packets)
        for when, packet, sender in new:
            if when < last_ack or sender[0] != UDP_HOST:
                continue
            try:
                _decoded, present = i12_decode_forced_udp(packet, ids, plan, forced_values)
            except (ProtocolError, struct.error):
                continue
            for key, count in present.items():
                counts[key] += count
        if all(count >= 2 for count in counts.values()):
            return True
        time.sleep(RETRY_S)
    return False


def i12_request_user_values(replies, control, required, selected, events,
                            student_view, force_values):
    """VALUE remains an explicit user command, not just internal FORCE proof."""
    checks, failures = {}, []
    for key in required:
        name = key.split(".", 1)[1]
        canonical = selected[key][0]
        try:
            if key in force_values:
                observed = i12_read_value_raw(replies, control, canonical, name)
                if observed != (force_values[key],):
                    raise ProtocolError("USER_VALUE_DURING_FORCE_MISMATCH " + key)
                status = "FORCE_VALUE_OBSERVED_ONLY"
            else:
                observed = request_value(replies, control, key, canonical)
                status = "PASS"
            checks[key] = {"values": list(observed), "status": status}
            student_view.show("VALUE " + key + "=" + str(list(observed)) +
                              (" (forced observation only)" if key in force_values else " (baseline)"))
            events["value_" + key] = time.monotonic()
        except (OSError, ProtocolError, ValueError) as exc:
            failures.append("USER_VALUE_FAILED " + key + ": " + str(exc))
            break
    return checks, failures


def format_live_value(key, values):
    """Human-readable scalar/vector values with clear dynamic-data disclaimer."""
    signal = key.split(".", 1)[1]
    value = (str(values[0]) if len(values) == 1 else
             "[" + ", ".join(str(v) for v in values) + "]")
    if SIGNAL_CATALOG[signal]["expected"] is None:
        value += " (transport only; dynamic value unqualified)"
    return key + "=" + value


class LiveTracePreview:
    """Optional nonblocking student UX: <=1 console snapshot per second.

    Preview is armed only after the final sequential TRACE ACK; failed, foreign,
    incomplete or unexpected UDP data NEVER becomes a displayed value.
    Original buffered packets remain available to unchanged build_result().
    """

    def __init__(self, student_view, interval_s=1.0):
        self.view = student_view
        self.interval_s = interval_s
        self._guard = threading.Lock()
        self._ids = None
        self._plan = None
        self._ack_time = None
        self._last_at = None
        self._latest = {}
        self._forced_values = {}

    def arm(self, selected, plan, last_ack_at, forced_values=None):
        keys = check_trace_plan(plan)
        if (set(selected) != set(keys) or type(last_ack_at) not in (int, float) or
                not all(isinstance(selected[key], tuple) and len(selected[key]) == 2
                        for key in keys)):
            raise ValueError("I8 preview cannot arm without complete TRACE ACKs/identity")
        ids = {key: selected[key][1] for key in keys}
        if len(ids) != len(set(ids.values())):
            raise ValueError("I8 preview cannot arm on conflicting signal IDs")
        with self._guard:
            self._ids = ids
            self._plan = plan
            self._ack_time = last_ack_at
            self._last_at = None
            self._latest = {}
            self._forced_values = dict(forced_values or {})

    def disarm(self):
        """Stop TRACE-only preview before a separate MONITOR phase."""
        with self._guard:
            self._ids = None
            self._plan = None
            self._ack_time = None
            self._latest = {}
            self._forced_values = {}

    def observe(self, packet, sender, received_at):
        with self._guard:
            if (self._ids is None or received_at < self._ack_time or
                    not sender or sender[0] != UDP_HOST):
                return
            try:
                new = (i12_decode_forced_udp(packet, self._ids, self._plan,
                                              self._forced_values)[0]
                       if self._forced_values else decode_live_values(packet, self._ids, self._plan))
            except (ProtocolError, ValueError, struct.error, KeyError):
                return  # Final unchanged I7 validator handles invalid packets.
            self._latest.update(new)
            if self._last_at is not None and received_at - self._last_at < self.interval_s:
                return
            self._last_at = received_at
            order = check_trace_plan(self._plan)
            rendered = "; ".join(format_live_value(key, self._latest[key])
                                 for key in order if key in self._latest)
        if rendered:
            self.view.show("LIVE UDP PREVIEW (post-ACK; provisional, not final PASS): " + rendered)



class Capture:
    def __init__(self, student_view):
        self.student_view = student_view
        self.first_udp_announced = False
        self.runner_done = threading.Event()
        self.launcher_finished = threading.Event()
        self.run_dir = None
        self.run_dir_conflict = False
        self.runner_summary_seen = False
        self.runner_done_at = None
        self.packets = []
        self.packet_bytes = 0
        self.udp_overflow = False
        self.udp_error = None
        self.read_error = None
        self.capture_lock = threading.Lock()
        self.live_preview = LiveTracePreview(student_view)

    def launcher_reader(self, process, log_path):
        try:
            with log_path.open("w", encoding="utf-8") as log:
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    self.student_view.launcher_line(line)
                    line = line.strip()
                    if line == "COMMON RUNNER SUMMARY":
                        self.runner_summary_seen = True  # occurs after MARTeApp returned
                    elif line.startswith("RUN_DIR=") and self.runner_summary_seen:
                        path = line.partition("=")[2]
                        with self.capture_lock:
                            if self.run_dir is not None and self.run_dir != path:
                                self.run_dir_conflict = True
                            self.run_dir = path
                        if not self.runner_done.is_set():
                            self.runner_done_at = time.monotonic()
                            self.runner_done.set()
        except (OSError, UnicodeError) as exc:
            self.read_error = str(exc)
        finally:
            self.launcher_finished.set()

    def udp_reader(self, sock):
        try:
            while not self.runner_done.is_set() and not self.launcher_finished.is_set():
                try:
                    data, sender = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                self.remember_udp(data, sender)
            sock.setblocking(False)
            while True:  # drain already-queued UDP after MARTeApp has ended
                try:
                    data, sender = sock.recvfrom(65535)
                except BlockingIOError:
                    break
                self.remember_udp(data, sender)
        except OSError as exc:
            self.udp_error = str(exc)

    def remember_udp(self, data, sender):
        with self.capture_lock:
            if self.packet_bytes + len(data) > MAX_UDP_BYTES:
                self.udp_overflow = True
                return
            self.packet_bytes += len(data)
            self.packets.append((time.monotonic(), data, sender))
            first = not self.first_udp_announced
            self.first_udp_announced = True
        if first:
            self.student_view.show("UDP <- first datagram received (not validated yet)")
        if not self.udp_overflow:
            self.live_preview.observe(data, sender, time.monotonic())


def build_result(capture, selected, t0, events, launcher_rc, runs_root, plan):
    """I7 per-pair validation, reusing original H4 scientific evidence gates."""
    required_targets = check_trace_plan(plan)
    profile = plan["profile"]
    duration = str(plan["duration_s"])
    nominal_samples = int(duration) * 10
    signals = ({key: {"name": value[0], "id": value[1]}
                for key, value in selected.items()} if selected else {})
    result = {
        "schema_version": 2, "trace_plan": plan, "trace_plan_id": trace_plan_id(plan),
        "trace_semantic_verification": "NOT_VERIFIED",
        "status": "NO_PASS", "reason": None, "profile": profile, "display": plan["view"],
        "configured_marteapp_timeout_s": int(duration), "expected_nominal_binary_samples": nominal_samples,
        "min_existing_binary_samples": 50, "trace_off": "NOT_SENT",
        "measurement_eligibility": "NO", "timing_is_valid_rt_measurement": False,
        "launcher_exit_code": launcher_rc, "timestamps_from_launcher_t0_s": {},
        "udp_datagrams": len(capture.packets), "udp_entries": 0,
        "udp_entries_by_signal": {key: 0 for key in required_targets},
        "udp_entries_after_last_ack": {key: 0 for key in required_targets},
        "trace_ack_count": sum("trace_ack_" + key in events for key in required_targets),
        "trace_ack_expected": len(required_targets),
        "run_dir": capture.run_dir, "signals": signals, "binary_sample_count": None,
    }
    for key, at in events.items():
        result["timestamps_from_launcher_t0_s"][key] = round(at - t0, 6)
    if capture.runner_done_at is not None:
        result["timestamps_from_launcher_t0_s"]["runner_completed"] = round(capture.runner_done_at - t0, 6)

    failures = []
    if capture.read_error or capture.udp_error or capture.udp_overflow:
        failures.append("CAPTURE_ERROR_OR_OVERFLOW")
    if capture.run_dir_conflict or not capture.runner_done.is_set():
        failures.append("RUNNER_TERMINATION_UNCONFIRMED")
    if not selected or set(selected) != set(required_targets):
        failures.append("REQUESTED_CANONICAL_SIGNALS_NOT_DISCOVERED")
    elif len(set(sid for name, sid in selected.values())) != len(selected):
        failures.append("SELECTED_ID_COLLISION")
    unexpected = {key for key in events if key.startswith("trace_ack_")} - {
        "trace_ack_" + key for key in required_targets}
    if unexpected:
        failures.append("UNSELECTED_TRACE_ACK_PRESENT")
    if not capture.packets:
        failures.append("NO_UDP_DATAGRAMS")
    if selected and set(selected) == set(required_targets) and len(set(v[1] for v in selected.values())) == len(selected):
        ids = {key: value[1] for key, value in selected.items()}
        first_valid = None
        last_ack_at = (max(events["trace_ack_" + key] for key in required_targets)
                       if all("trace_ack_" + key in events for key in required_targets)
                       else None)
        for received, packet, sender in capture.packets:
            try:
                if sender[0] != UDP_HOST:
                    raise ProtocolError("UDP sender is not localhost")
                counts = parse_udp(packet, ids, plan)
                for key, n in counts.items():
                    result["udp_entries_by_signal"][key] += n
                    if last_ack_at is not None and received >= last_ack_at:
                        result["udp_entries_after_last_ack"][key] += n
                if first_valid is None:
                    first_valid = received
            except ProtocolError as exc:
                failures.append("INVALID_UDP: " + str(exc))
        result["udp_entries"] = sum(result["udp_entries_by_signal"].values())
        if first_valid is not None:
            result["timestamps_from_launcher_t0_s"]["first_valid_udp"] = round(first_valid - t0, 6)
        else:
            failures.append("NO_VALID_UDP_SAMPLE")
        for key in required_targets:
            if result["udp_entries_by_signal"][key] < 1:
                failures.append("NO_" + key + "_UDP_ENTRIES")
            if result["udp_entries_after_last_ack"][key] < 1:
                failures.append("NO_" + key + "_UDP_AFTER_LAST_TRACE_ACK")

    # Original H4 functional, integrity, semantic and baseline gates reused from I6.
    if capture.run_dir:
        try:
            run_dir = safe_directory(capture.run_dir)
            if run_dir.parent != runs_root:
                raise ValueError("Runner result is outside approved RUNS_ROOT")
            summary = get_kv(run_dir / "launcher_summary.txt")
            validation = get_kv(run_dir / "validation.txt")
            binary_count = validation.get("COMPLETE_SAMPLE_COUNT")
            if binary_count and binary_count.isdecimal():
                result["binary_sample_count"] = int(binary_count)
                result["binary_delta_from_expected_nominal"] = int(binary_count) - nominal_samples
                if duration == DEFAULT_DURATION:
                    result["binary_delta_from_80"] = int(binary_count) - 80  # Legacy default compatibility.
            else:
                failures.append("INVALID_BINARY_SAMPLE_COUNT")
            required = ("MODE_STATUS", "PROFILE_CONFIG_STATUS", "PROFILE_RUNTIME_STATUS",
                        "OBSERVABILITY_STATUS", "DEBUG_IDLE_STATUS", "FUNCTIONAL_STATUS",
                        "SEMANTIC_STATUS")
            if any(summary.get(key) != "PASS" for key in required):
                failures.append("LAUNCHER_FUNCTIONAL_OR_SEMANTIC_STATUS_NOT_PASS")
            if validation.get("VALIDATION_RESULT") not in (
                    "PASS_CLEAN_SHUTDOWN", "PASS_KNOWN_SHUTDOWN_ANOMALY"):
                failures.append("ORIGINAL_H4_VALIDATOR_NOT_PASS")
            if summary.get("DEPENDENCY_INTEGRITY_STATUS") != "PASS":
                failures.append("ORIGINAL_DEPENDENCIES_NOT_PASS")
            if summary.get("MODE") != profile or summary.get("DURATION") != duration:
                failures.append("WRONG_PROFILE_OR_DURATION")
            if summary.get("FINAL_RC") not in ("14", "15"):
                failures.append("LAUNCHER_FINAL_RC_NOT_FUNCTIONAL_PASS")
            if str(launcher_rc) != summary.get("FINAL_RC"):
                failures.append("LAUNCHER_EXIT_CODE_CONFLICT")
            if summary.get("PROTECTED_BASELINE_INVARIANCE") != "PASS":
                failures.append("ORIGINALS_INVARIANCE_NOT_PASS")
            if (summary.get("MEASUREMENT_ELIGIBILITY") != "NO" or
                    validation.get("MEASUREMENT_ELIGIBILITY") != "NO"):
                failures.append("MEASUREMENT_ELIGIBILITY_CONFLICT")
            if result["binary_sample_count"] is not None and result["binary_sample_count"] < 50:
                failures.append("BINARY_SAMPLE_COUNT_BELOW_50")
        except (OSError, ValueError) as exc:
            failures.append("MISSING_OR_UNSAFE_RUN_EVIDENCE: " + str(exc))
    else:
        failures.append("NO_RUN_DIRECTORY")

    required_events = ("tcp_connect",) + tuple(key + "_discovered" for key in required_targets) + tuple(
        "trace_ack_" + key for key in required_targets)
    if (not failures and result["udp_entries"] >= len(required_targets)
            and all(key in events for key in required_events)):
        result["status"] = "FUNCTIONAL_PASS_ONLY"
        result["trace_semantic_verification"] = trace_semantics(plan)
    else:
        if not failures:
            failures.append("MANDATORY_EVIDENCE_MISSING")
        result["reason"] = failures
    return result


def run(args):
    # Legacy TRACE has weaker process-closeout handling than the I12 owner.
    # Never expose legacy TRACE as a student runtime, even after a future release.
    raise ValueError("LEGACY_TRACE_RUNTIME_NEVER_AUTHORIZED_IN_STUDENT_ENTRYPOINT")
    # The plan is validated *before* any filesystem writes or launching.
    plan = args.trace_plan
    required_targets = check_trace_plan(plan)
    if (args.profile != plan["profile"] or args.view != plan["view"] or
            args.trace_target != plan["target"] or
            getattr(args, "selections", None) != {
                source: tuple(item["signal"] for item in plan["targets"]
                              if item["source"] == SOURCE_NAMES[source])
                for source in TARGET_SETS[plan["target"]]}):
        raise ValueError("CLI selection contradicts I7 TRACE plan")
    supplied_duration = getattr(args, "duration", None)
    if supplied_duration is not None and int(normalize_duration(supplied_duration)) != plan["duration_s"]:
        raise ValueError("CLI duration contradicts I7 TRACE plan")
    profile = plan["profile"]
    suite = safe_directory(args.suite_root)
    runs_root = installed_runs_root(suite)
    child_env = bundled_runtime_env(suite, runs_root)
    launcher = suite / "launcher" / "marte_benchmark_launcher_s03h4.sh"
    if not launcher.is_file() or launcher.is_symlink():
        raise ValueError("Private H4 launcher not found (do not substitute a new one)")
    if sha256(launcher) != i12_launcher_expected_hash(args):
        raise ValueError("H4 launcher hash differs from the accepted source")
    evidence = new_evidence_dir(suite, runs_root)
    args._last_evidence_dir = evidence
    print("Evidence directory: " + str(evidence), flush=True)
    result_path = evidence / "h4_i10_legacy_trace_result.json"
    student_view = StudentView(evidence / "student_trace.log",
                               evidence / "verbose_view.log", args.view)
    capture = Capture(student_view)
    events = {}
    selected = None
    failure = None
    process = None
    sock = None
    t0 = None
    discover_attempts = 0
    try:
        student_view.show("Starting " + VERSION + ": targets=" + str(len(required_targets)) +
                          "; source=" + plan["target"] + "; profile=" + profile + "; view=" + args.view)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((UDP_HOST, UDP_PORT))
        sock.settimeout(IO_TIMEOUT_S)
        udp_thread = threading.Thread(target=capture.udp_reader, args=(sock,), daemon=True)
        udp_thread.start()
        t0 = time.monotonic()
        process = subprocess.Popen(
            ["bash", str(launcher), "S03H4", str(plan["duration_s"]), profile],
            cwd=str(suite), env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1)
        log_thread = threading.Thread(target=capture.launcher_reader,
                                      args=(process, evidence / "launcher_console.log"), daemon=True)
        log_thread.start()
        control = None
        while not capture.runner_done.is_set() and process.poll() is None:
            if control is None:
                try:
                    control = socket.create_connection((TCP_HOST, TCP_PORT),
                                                       timeout=IO_TIMEOUT_S)
                    control.settimeout(IO_TIMEOUT_S)
                    events.setdefault("tcp_connect", time.monotonic())
                    replies = TcpReplies(control, capture)
                except ConnectionRefusedError:
                    time.sleep(RETRY_S)
                    continue
                except OSError as exc:
                    failure = "TCP_CONNECT_FAILED: " + str(exc)
                    break
            try:
                control.sendall(b"DISCOVER\n")
                discover_attempts += 1
                if discover_attempts == 1:
                    student_view.show("TCP -> DISCOVER (request sent)")
                candidate = select_targets(replies.discover(), plan)
                if candidate is None:
                    time.sleep(RETRY_S)
                    continue
                selected = candidate
                for key in required_targets:
                    events[key + "_discovered"] = time.monotonic()
                    student_view.show("TCP <- OK DISCOVER; " + key + "; signal=" +
                                      candidate[key][0] + "; ID=" + str(candidate[key][1]) +
                                      "; attempts=" + str(discover_attempts))
                for key in required_targets:
                    name = candidate[key][0]
                    control.sendall(("TRACE " + name + " 1 1\n").encode("utf-8"))
                    student_view.show("TCP -> TRACE " + name + " 1 1")
                    replies.trace_ack()  # sequential ACK, no pipelining
                    events["trace_ack_" + key] = time.monotonic()
                    student_view.show("TCP <- OK TRACE 1 (" + key + " acknowledged)")
                capture.live_preview.arm(selected, plan,
                                         max(events["trace_ack_" + key] for key in required_targets))
                student_view.show("LIVE PREVIEW armed: received UDP values shown at most once per second; "
                                  "provisional until final validation")
                break
            except (OSError, ProtocolError, json.JSONDecodeError) as exc:
                failure = "TCP_DISCOVER_OR_TRACE_FAILED: " + str(exc)
                break
        if control is not None:
            try:
                control.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            control.close()
        # Do not apply MARTeApp's selected duration as a timeout on the entire launcher.
        launcher_rc = process.wait()
        log_thread.join()
        udp_thread.join()
        result = build_result(capture, selected, t0, events, launcher_rc, runs_root, plan)
        if failure:
            result["status"] = "NO_PASS"
            result["reason"] = (result["reason"] or []) + [failure]
        counts = result["udp_entries_by_signal"]
        if result["status"] == "FUNCTIONAL_PASS_ONLY":
            post = result["udp_entries_after_last_ack"]
            student_view.show("UDP VERIFIED: " + "; ".join(
                key + "=" + str(counts[key]) + ", post-ACK=" + str(post[key])
                for key in required_targets) + "; semantic=" + result["trace_semantic_verification"] +
                "; datagrams=" + str(result["udp_datagrams"]) +
                "; entries=" + str(result["udp_entries"]))
        else:
            student_view.show("UDP CHECK: selected-signal functional evidence is NOT PASS")
        student_view.show("VALIDATOR: binary samples=" +
                          str(result["binary_sample_count"]) + " (minimum 50)")
        student_view.show("RESULT: " + result["status"] +
                          ("; reasons=" + str(result["reason"]) if result["reason"] else ""))
        result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return 0 if result["status"] == "FUNCTIONAL_PASS_ONLY" else 1
    finally:
        if sock is not None:
            sock.close()
        student_view.close()

def _guided_header(subtitle):
    """Display only: no filesystem or MARTe2 side effects."""
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print("============================================================")
    print(" " + subtitle)


def _guided_read(prompt):
    """Return a stripped response; None means cancellation / EOF / Ctrl-C."""
    try:
        value = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print("\n Cancelled. MARTe2 was not started.")
        return None
    if value.lower() in ("0", "q"):
        print(" Cancelled. MARTe2 was not started.")
        return None
    return value


def _guided_confirm(prompt):
    """Yes confirms, N repeats just the current phase, 0 cancels safely."""
    while True:
        choice = _guided_read(prompt)
        if choice is None:
            return None
        if choice.lower() == "y":
            return True
        if choice.lower() in ("", "n"):
            return False
        print(" Invalid confirmation. Enter y, N, or 0 to cancel.")


def _guided_select_count():
    _guided_header("Select number of distinct signals:")
    print(" Available signals: " + str(len(SIGNAL_CATALOG)))
    print(" Minimum: 1; maximum: " + str(len(SIGNAL_CATALOG)))
    print("   0 - Cancel, do not start MARTe2")
    while True:
        value = _guided_read(" Number of signals [1]: ")
        if value is None:
            return None
        if value == "":
            return 1
        if len(value) <= 2 and value.isascii() and value.isdecimal() and int(value) in range(1, len(SIGNAL_CATALOG) + 1):
            return int(value)
        print(" Invalid quantity. Enter a whole number from 1 to " + str(len(SIGNAL_CATALOG)) + ", or 0 to cancel.")


def _guided_select_unique_names(count):
    """One screen per signal. Renumber remaining catalog entries each time."""
    if type(count) is not int or count not in range(1, len(SIGNAL_CATALOG) + 1):
        raise ValueError("Invalid guided signal count")
    remaining = list(SIGNAL_CATALOG)
    chosen = []
    while len(chosen) < count:
        _guided_header("Select signal " + str(len(chosen) + 1) + " of " + str(count) + ":")
        for number, name in enumerate(remaining, 1):
            print("   " + str(number) + " - " + name + (" [default]" if number == 1 else ""))
        print("   0 - Cancel, do not start MARTe2")
        while True:
            value = _guided_read(" Signal [1]: ")
            if value is None:
                return None
            number = 1 if value == "" else (int(value) if len(value) <= 2 and value.isascii() and value.isdecimal() else -1)
            if 1 <= number <= len(remaining):
                name = remaining.pop(number - 1)
                chosen.append(name)
                print(" Signal selected: " + name + "\n")
                break
            print(" Invalid choice. Select a displayed number, or 0 to cancel.")
    return tuple(chosen)


def _guided_confirm_names(names):
    _guided_header("Selected signals — confirm before choosing operations:")
    for idx, name in enumerate(names, 1):
        print("   " + str(idx) + " - " + name)
    print("   0 - Cancel, do not start MARTe2")
    return _guided_confirm(" Confirm selected signals? [y/N]: ")


def _guided_select_sources(names):
    """Choose target independently for each *distinct signal name*."""
    if not names or len(names) != len(set(names)) or any(name not in SIGNAL_CATALOG for name in names):
        raise ValueError("Invalid guided signal names")
    assignments = {}
    for idx, name in enumerate(names, 1):
        _guided_header("Signal source — signal " + str(idx) + " of " + str(len(names)) + ": " + name)
        print("   1 - DDB1")
        print("   2 - FileWriter")
        print("   3 - BOTH (DDB1 + FileWriter) [default]")
        print("   0 - Cancel, do not start MARTe2")
        while True:
            value = _guided_read(" Signal target [3]: ")
            if value is None:
                return None
            selected = {"": "BOTH", "1": "DDB1", "2": "FILEWRITER", "3": "BOTH"}.get(value)
            if selected:
                assignments[name] = selected
                print(" " + name + " -> " + selected + "\n")
                break
            print(" Invalid selection. Enter 1, 2, 3, or 0.")
    return assignments


def _guided_build_selections(names, assignments):
    """Translate guided UX into the UNCHANGED canonical I7.R0 plan schema."""
    if not names or len(names) > len(SIGNAL_CATALOG) or len(names) != len(set(names)) or any(name not in SIGNAL_CATALOG for name in names):
        raise ValueError("Invalid guided signal list")
    if not isinstance(assignments, dict) or set(assignments) != set(names) or any(v not in TARGET_SETS for v in assignments.values()):
        raise ValueError("Invalid guided source assignments")
    selected_sources = set()
    mapping = {source: [] for source in SOURCE_NAMES}
    for name in names:
        for source in TARGET_SETS[assignments[name]]:
            selected_sources.add(source)
            mapping[source].append(name)
    source_set = "BOTH" if len(selected_sources) == 2 else ("DDB1" if "ddb1" in selected_sources else "FILEWRITER")
    # Preserve the original I7 scientific canonicalization by catalog order.
    selections = {source: tuple(name for name in SIGNAL_CATALOG if name in mapping[source])
                  for source in TARGET_SETS[source_set]}
    return source_set, selections


def _guided_confirm_sources(names, assignments):
    _guided_header("Signal plan summary — confirm signal/source assignments:")
    print(" Signal                  DDB1   FileWriter")
    print(" -------------------------------------------")
    for name in names:
        sources = TARGET_SETS[assignments[name]]
        print(" {:<23} {:<6} {}".format(name, "YES" if "ddb1" in sources else "-",
                                        "YES" if "filewriter" in sources else "-"))
    trace_count = sum(len(TARGET_SETS[assignments[name]]) for name in names)
    print(" Distinct signals selected: " + str(len(names)))
    print(" Actual TRACE pairs:       " + str(trace_count))
    print("   0 - Cancel, do not start MARTe2")
    return _guided_confirm(" Confirm signal plan? [y/N]: ")


def choose_guided_trace_configuration_interactively():
    """Guided UX only; no launcher, no sockets, no evidence writes.

    None means cancellation. N on names restarts name/quantity selection;
    N on target assignment repeats only the source selection phase.
    """
    if not sys.stdin.isatty():
        raise ValueError("Guided signal selection requires an interactive terminal")
    while True:
        count = _guided_select_count()
        if count is None:
            return None
        names = _guided_select_unique_names(count)
        if names is None:
            return None
        confirmed = _guided_confirm_names(names)
        if confirmed is None:
            return None
        if confirmed:
            break
        print(" Signal selection not confirmed; restart signal selection.\n")
    while True:
        assignments = _guided_select_sources(names)
        if assignments is None:
            return None
        confirmed = _guided_confirm_sources(names, assignments)
        if confirmed is None:
            return None
        if confirmed:
            target, selections = _guided_build_selections(names, assignments)
            # Make sure the guided UI produces exactly a canonical scientific I7 plan.
            check_trace_plan(make_trace_plan(target, "MINIMAL", "concise", DEFAULT_DURATION, selections))
            return target, selections
        print(" TRACE source selection not confirmed; redo source assignments.\n")


def choose_trace_target_interactively():
    """Choose exactly one of the three supported I7 source sets."""
    if not sys.stdin.isatty():
        raise ValueError("Non-interactive stdin: specify --trace-target DDB1, FILEWRITER, or BOTH")
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print("============================================================")
    print(" Select TRACE target:")
    print("   1 - DDB1")
    print("   2 - FileWriter")
    print("   3 - BOTH (DDB1 + FileWriter) [default]")
    print("   0 - Cancel, do not start MARTe2")
    while True:
        try:
            choice = input(" Signal target [3]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        selected = {"": "BOTH", "1": "DDB1", "2": "FILEWRITER", "3": "BOTH"}.get(choice)
        if selected is not None:
            print(" TRACE target selected: " + selected + "\n")
            return selected
        if choice in ("0", "q"):
            print(" Cancelled. MARTe2 was not started.")
            return None
        print(" Invalid selection. Enter 1, 2, 3, or 0.")


def choose_signals_interactively(source):
    """Multiple distinct signals by number, per source, with A as default."""
    if source not in SOURCE_NAMES:
        raise ValueError("Invalid I7 source")
    if not sys.stdin.isatty():
        raise ValueError("Interactive signal selection requires a terminal")
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print("============================================================")
    print(" Select TRACE signals for " + SOURCE_NAMES[source] + " (comma-separated):")
    for index, signal in enumerate(SIGNAL_CATALOG, 1):
        print("   " + str(index) + " - " + signal + (" [default]" if index == 1 else ""))
    print("   0 - Cancel, do not start MARTe2")
    while True:
        try:
            choice = input(" Signals [1]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        if choice in ("0", "q"):
            print(" Cancelled. MARTe2 was not started.")
            return None
        tokens = [part.strip() for part in (choice or "1").split(",")]
        if tokens and all(token in ("1", "2", "3", "4", "5") for token in tokens) and len(tokens) == len(set(tokens)):
            names = tuple(name for idx, name in enumerate(SIGNAL_CATALOG, 1) if str(idx) in tokens)
            print(" Signals selected: " + ", ".join(names) + "\n")
            return names
        print(" Invalid selection. Use unique comma-separated numbers 1..5, or 0 to cancel.")


def choose_profile_interactively():
    """Choose the H4 execution profile; cancellation never invokes the launcher."""
    if not sys.stdin.isatty():
        raise ValueError("Non-interactive stdin: specify --profile MINIMAL or TEST")
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print("============================================================")
    print(" Select execution profile:")
    print("   1 - MINIMAL [default]")
    print("   2 - TEST")
    print("   0 - Cancel, do not start MARTe2")
    while True:
        try:
            choice = input(" Profile [1]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        selected = {"": "MINIMAL", "1": "MINIMAL", "2": "TEST"}.get(choice)
        if selected:
            print(" Profile selected: " + selected + "\n")
            return selected
        if choice in ("0", "q"):
            print(" Cancelled. MARTe2 was not started.")
            return None
        print(" Invalid selection. Enter 1, 2, or 0.")

def choose_view_interactively():
    """Select only the display; cancellation never starts the runtime."""
    if not sys.stdin.isatty():
        raise ValueError("Non-interactive stdin: specify --view concise or --view verbose")
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print(" Signal plan: DDB1 standard; FileWriter observation only in advanced mode")
    print("============================================================")
    print(" Select display mode:")
    print("   1 - CONCISE: MARTe Debug events; raw launcher log is still retained")
    print("   2 - VERBOSE [default]: MARTe2 launcher + debug events, including errors")
    print("   0 - Cancel, do not start MARTe2")
    while True:
        try:
            choice = input(" Choice [2]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        if choice == "1":
            print(" Display selected: CONCISE (full launcher log is preserved)\n")
            return "concise"
        if choice in ("", "2"):
            print(" Display selected: VERBOSE\n")
            return "verbose"
        if choice in ("0", "q"):
            print(" Cancelled. MARTe2 was not started.")
            return None
        print(" Invalid selection. Enter 1, 2, or 0.")



def choose_duration_interactively(default_duration=DEFAULT_DURATION):
    """Read duration before MARTe2; caller selects a safe guided default."""
    if not sys.stdin.isatty():
        raise ValueError("Non-interactive stdin: specify --duration in seconds")
    print("\n============================================================")
    print(" MARTe Debug ACTIVE — S03-H4 / " + I12_UX_VERSION)
    print("============================================================")
    print(" Select simulation duration (seconds):")
    print("   Enter a positive whole number; no menu maximum")
    print("   Press Enter for " + default_duration + " seconds [default]")
    print("   0 - Cancel, do not start MARTe2")
    while True:
        try:
            value = input(" Duration [" + default_duration + "]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        if value.lower() in ("0", "q"):
            print(" Cancelled. MARTe2 was not started.")
            return None
        try:
            selected = normalize_duration(value or default_duration)
        except ValueError:
            print(" Invalid duration. Enter a positive whole number of seconds, or 0 to cancel.")
            continue
        print(" Duration selected: " + selected + " seconds\n")
        return selected


# UX R1.3. These helpers read existing per-run evidence; no extra runtime.
# Original H4 scientific validation and the I3 transport remain unchanged.
# Target and signal catalog checks extend I5.1; main() still exits after one run.
UX_VERSION = "UX.I8.R0"
MAX_RESULT_JSON_BYTES = 256 * 1024


def validate_student_result_shape(obj):
    """Reject contradictory I7 per-pair provenance; not a scientific validator."""
    if not isinstance(obj, dict) or obj.get("status") not in ("FUNCTIONAL_PASS_ONLY", "NO_PASS"):
        raise ValueError("Invalid I7 result status")
    plan = obj.get("trace_plan")
    required = check_trace_plan(plan)
    expected_semantics = trace_semantics(plan) if obj["status"] == "FUNCTIONAL_PASS_ONLY" else "NOT_VERIFIED"
    if (type(obj.get("schema_version")) is not int or obj["schema_version"] != 2 or
            obj.get("trace_plan_id") != trace_plan_id(plan) or
            obj.get("trace_semantic_verification") != expected_semantics):
        raise ValueError("I7 TRACE plan provenance mismatch")
    if (obj.get("profile") != plan["profile"] or obj.get("display") != plan["view"] or
            obj.get("measurement_eligibility") != "NO" or
            obj.get("timing_is_valid_rt_measurement") is not False or
            type(obj.get("configured_marteapp_timeout_s")) is not int or
            obj.get("configured_marteapp_timeout_s") != plan["duration_s"] or
            obj.get("trace_off") != "NOT_SENT"):
        raise ValueError("Contradictory I7 profile, duration or RT eligibility")
    if (type(obj.get("expected_nominal_binary_samples")) is not int or
            obj["expected_nominal_binary_samples"] != plan["duration_s"] * 10):
        raise ValueError("Contradictory I7 nominal binary sample count")
    def count(value, name):
        if type(value) is not int or value < 0:
            raise ValueError("Invalid I7 count: " + name)
        return value
    signals = obj.get("signals")
    post = obj.get("udp_entries_after_last_ack")
    entries = obj.get("udp_entries_by_signal")
    if not all(isinstance(m, dict) for m in (signals, post, entries)):
        raise ValueError("Malformed I7 signal/UDP maps")
    if set(signals) not in (set(), set(required)) or set(post) != set(required) or set(entries) != set(required):
        raise ValueError("Unexpected/incomplete I7 signal identities")
    ids, prefixes = [], []
    for key, value in signals.items():
        if not isinstance(value, dict) or set(value) != {"name", "id"}:
            raise ValueError("Malformed I7 signal metadata")
        source, signal = key.split(".", 1)
        suffix = target_suffix(source, signal)
        name, sid = value["name"], value["id"]
        if not isinstance(name, str) or not name.endswith(suffix) or not name[:-len(suffix)]:
            raise ValueError("Invalid I7 selected canonical name")
        if type(sid) is not int or not 0 <= sid <= 0xFFFFFFFF:
            raise ValueError("Invalid I7 signal ID")
        ids.append(sid)
        prefixes.append(name[:-len(suffix)])
    if len(ids) != len(set(ids)) or len(set(prefixes)) > 1:
        raise ValueError("I7 signal identity collision/mixed app")
    for key in required:
        if count(post[key], "post-ACK " + key) > count(entries[key], "UDP " + key):
            raise ValueError("I7 post-ACK count exceeds total")
    ack_count = count(obj.get("trace_ack_count"), "ACK count")
    ack_expected = count(obj.get("trace_ack_expected"), "expected ACK count")
    if ack_expected != len(required) or ack_count > ack_expected:
        raise ValueError("I7 ACK count conflict")
    total = count(obj.get("udp_entries"), "UDP count")
    datagrams = count(obj.get("udp_datagrams"), "UDP datagrams")
    if sum(entries.values()) != total:
        raise ValueError("I7 UDP entries count mismatch")
    samples = obj.get("binary_sample_count")
    if samples is not None:
        count(samples, "binary samples")
    if obj["status"] == "FUNCTIONAL_PASS_ONLY":
        if (datagrams < 1 or type(obj.get("launcher_exit_code")) is not int or
                obj["launcher_exit_code"] not in (14, 15) or
                len(ids) != len(required) or ack_count != len(required) or
                any(post[key] < 1 for key in required) or
                samples is None or samples < 50 or total < len(required) or
                obj.get("reason") is not None):
            raise ValueError("Contradictory I7 functional PASS evidence")
    return obj


def load_last_result(evidence_dir):
    """Read only the JSON created by this invocation, never select older runs."""
    evidence = safe_directory(evidence_dir)
    if not evidence.name.startswith("h4_i8_"):
        raise ValueError("Unexpected I7 evidence directory")
    result_file = evidence / "h4_i10_legacy_trace_result.json"
    if result_file.is_symlink() or not result_file.is_file():
        raise ValueError("Missing or unsafe I7 result JSON")
    size = result_file.stat().st_size
    if size > MAX_RESULT_JSON_BYTES or size <= 0:
        raise ValueError("I7 result JSON is empty or exceeds the UX memory limit")
    obj = json.loads(result_file.read_text(encoding="utf-8"))
    return validate_student_result_shape(obj)


def verified_launcher_details(result, suite):
    """Read original validation statuses only from the registered private run root.

    Missing or unsafe evidence returns NOT_VERIFIED, never a fabricated PASS.
    """
    unknown = {"validation_result": "NOT_VERIFIED",
               "timing_status": "NOT_VERIFIED",
               "baseline_status": "NOT_VERIFIED"}
    run_value = result.get("run_dir")
    if not isinstance(run_value, str):
        return unknown
    try:
        run_dir = safe_directory(run_value)
        runs_root = installed_runs_root(safe_directory(suite))
        if run_dir.parent != runs_root:
            return unknown
        for filename in ("validation.txt", "launcher_summary.txt"):
            candidate = run_dir / filename
            if candidate.is_symlink() or not candidate.is_file():
                return unknown
        validation = get_kv(run_dir / "validation.txt")
        launcher = get_kv(run_dir / "launcher_summary.txt")
        return {
            "validation_result": validation.get("VALIDATION_RESULT", "NOT_VERIFIED"),
            "timing_status": launcher.get("TIMING_STATUS", "NOT_VERIFIED"),
            "baseline_status": launcher.get("PROTECTED_BASELINE_INVARIANCE", "NOT_VERIFIED"),
        }
    except (OSError, ValueError, UnicodeError):
        return unknown


def show_student_summary(result, evidence_dir, selected_view, details):
    """One readable I7 summary for every requested pair only."""
    signals = result.get("signals") or {}
    post = result.get("udp_entries_after_last_ack") or {}
    plan = result["trace_plan"]
    required = check_trace_plan(plan)
    status = result["status"]
    print("\n" + "=" * 62)
    print(" MARTe Debug ACTIVE — I8 Live Signal TRACE | Student result (" + UX_VERSION + ")")
    print("=" * 62)
    print(" TRACE source set:     " + plan["target"])
    print(" TRACE selected pairs: " + str(len(required)))
    print(" TRACE semantics:      " + result["trace_semantic_verification"])
    print(" Profile:              " + result["profile"])
    print(" Display:              " + selected_view.upper())
    print(" Duration:             " + str(plan["duration_s"]) + " seconds")
    print(" Functional result:    " + ("PASS — FUNCTIONAL ONLY" if status == "FUNCTIONAL_PASS_ONLY" else "NO PASS"))
    for key in required:
        print(" " + key + ": ID=" + str((signals.get(key) or {}).get("id", "NOT_FOUND")) +
              ", post-ACK=" + str(post.get(key, "NOT_VERIFIED")))
    print(" TRACE acknowledgments: " + str(result["trace_ack_count"]) + "/" + str(len(required)))
    print(" UDP total entries:    " + str(result["udp_entries"]))
    print(" Binary samples:       " + str(result["binary_sample_count"]) + " / min 50")
    validation = details.get("validation_result", "NOT_VERIFIED")
    if validation == "PASS_KNOWN_SHUTDOWN_ANOMALY":
        warning = "PRESENT — known unresolved shutdown anomaly"
    elif validation == "PASS_CLEAN_SHUTDOWN":
        warning = "NOT REPORTED by original validator"
    else:
        warning = "NOT VERIFIED — consult raw MARTe2 log"
    print(" Shutdown warning:     " + warning)
    print(" Real-time timing:     " + str(details.get("timing_status", "NOT_VERIFIED")))
    print(" Performance eligible: NO (not a valid real-time measurement)")
    print(" Protected baseline:   " + str(details.get("baseline_status", "NOT_VERIFIED")))
    if status != "FUNCTIONAL_PASS_ONLY":
        print(" Failure reasons:      " + str(result.get("reason") or "UNSPECIFIED — inspect evidence"))
    print(" Evidence directory:   " + str(evidence_dir))
    print(" Note: original errors remain in launcher_console.log")
    print("=" * 62)


def confirm_execution_interactively(plan):
    """Fail-closed y/N confirmation after student selections."""
    required = check_trace_plan(plan)
    if not sys.stdin.isatty():
        raise ValueError("Non-interactive stdin: confirmation requires a terminal")
    print("\nScenario: S03-H4 (MARTe Debug ACTIVE — I7 Multi-signal TRACE)")
    print("TRACE source set: " + plan["target"])
    print("Selected signals: " + ", ".join(key.replace("filewriter.", "FileWriter.").replace("ddb1.", "DDB1.") for key in required))
    print("TRACE semantic scope: " + trace_semantics(plan))
    print("Profile: " + plan["profile"])
    print("Display: " + plan["view"].upper())
    print("Duration: " + str(plan["duration_s"]) + " s")
    print("Note: short runs may fail 50 binary samples; long/multi-signal runs can exhaust UDP memory.")
    print("Functional PASS is not a real-time performance measurement.\n")
    try:
        answer = input("Start execution? [y/N]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nExecution cancelled. MARTe2 was not started.")
        return False
    if answer in ("y", "Y"):
        return True
    print("Execution cancelled. MARTe2 was not started.")
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-root", type=Path, default=installed_suite_path(),
                        help="Approved suite root; defaults to registered XDG prefix")
    parser.add_argument("--trace-target", choices=tuple(TARGET_SETS), default=None,
                        help="DDB1, FILEWRITER or BOTH; interactive if absent")
    parser.add_argument("--ddb1-signals", default=None,
                        help="Comma-separated exact catalog signal names for DDB1")
    parser.add_argument("--filewriter-signals", default=None,
                        help="Comma-separated exact catalog signal names for FileWriter")
    parser.add_argument("--profile", choices=PROFILES, default=None)
    parser.add_argument("--view", choices=("concise", "verbose"), default=None)
    parser.add_argument("--duration", default=None, type=normalize_duration,
                        help="Positive decimal seconds, default 8 for fully scripted invocation")
    parser.add_argument("--i8-human-authorized", action="store_true",
                        help="Local gate only. Runtime requires separate Human authorization")
    args = parser.parse_args()
    if not args.i8_human_authorized:
        parser.error("A separate Human Authority authorization is required for I8 runtime")
    try:
        interactive_menu = (args.trace_target is None or args.profile is None or args.view is None)
        guided_mode = args.trace_target is None and args.ddb1_signals is None and args.filewriter_signals is None
        if guided_mode:
            selected = choose_guided_trace_configuration_interactively()
            if selected is None:
                return 3
            args.trace_target, args.selections = selected
            interactive_menu = True
        else:
            # Preserve the exact I7.R0 CLI plan contract for scripted regression runners.
            if args.trace_target is None:
                raise ValueError("CLI source signal flags require --trace-target")
            sources = TARGET_SETS[args.trace_target]
            provided = {"ddb1": args.ddb1_signals, "filewriter": args.filewriter_signals}
            if any(value is not None and key not in sources for key, value in provided.items()):
                raise ValueError("Signals provided for unselected source")
            args.selections = {}
            for source in sources:
                value = provided[source]
                if value is None:
                    interactive_menu = True
                    names = choose_signals_interactively(source)
                    if names is None:
                        return 3
                else:
                    names = parse_signal_names(value)
                args.selections[source] = names
        if args.profile is None:
            args.profile = choose_profile_interactively()
            if args.profile is None:
                return 3
        if args.view is None:
            args.view = choose_view_interactively()
            if args.view is None:
                return 3
        if args.duration is None:
            if interactive_menu:
                args.duration = choose_duration_interactively(
                DEFAULT_DURATION)
                if args.duration is None:
                    return 3
            else:
                args.duration = DEFAULT_DURATION
        args.trace_plan = make_trace_plan(args.trace_target, args.profile, args.view,
                                          args.duration, args.selections)
        check_trace_plan(args.trace_plan)
        if interactive_menu and not confirm_execution_interactively(args.trace_plan):
            return 3
        runtime_rc = run(args)  # exactly one run
        evidence = getattr(args, "_last_evidence_dir", None)
        if evidence is not None:
            try:
                result = load_last_result(evidence)
                if result["trace_plan"] != args.trace_plan:
                    raise ValueError("I7 result/request plan mismatch")
                if result["configured_marteapp_timeout_s"] != int(args.duration):
                    raise ValueError("I7 recorded duration contradicts selection")
                expected_rc = 0 if result["status"] == "FUNCTIONAL_PASS_ONLY" else 1
                if runtime_rc != expected_rc:
                    raise ValueError("I8 runtime exit status contradicts result")
                details = verified_launcher_details(result, args.suite_root)
                if result["status"] == "FUNCTIONAL_PASS_ONLY" and (
                        details["validation_result"] not in (
                            "PASS_CLEAN_SHUTDOWN", "PASS_KNOWN_SHUTDOWN_ANOMALY") or
                        details["baseline_status"] != "PASS"):
                    raise ValueError("Unverified original H4 scientific evidence")
                show_student_summary(result, evidence, args.view, details)
            except (OSError, ValueError, UnicodeError, json.JSONDecodeError) as exc:
                print("NO_PASS / UX_EVIDENCE_ERROR: " + str(exc), file=sys.stderr)
                return 2
        return runtime_rc
    except (OSError, ValueError) as exc:
        parser.exit(2, "NO_PASS / PRECHECK_OR_IO_ERROR: " + str(exc) + "\n")



# I10 additive section. All I8 TRACE scientific gates, packet parsers, plan
# canonicalization, discovery identities and H4 launcher are preserved above.
# No modification to MARTe Debug C++, bundled runtime or installed suite.
# Existing CLI operation `combined` remains the historical TRACE+VALUE alias.
# The display menu is ordered by cardinality, not by implementation sequence.
from itertools import combinations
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
I11_MENU = tuple((idx, I11_OPERATION_MAP[c], c)
                 for idx, c in enumerate(
                     (combo for count in range(1, len(I11_FEATURES) + 1)
                      for combo in combinations(I11_FEATURES, count)), 1))
I10_OPERATIONS = ("trace", "value", "combined", "monitor",
                  "trace_monitor", "monitor_value", "trace_monitor_value")
I11_WITH_MONITOR = {"trace_monitor", "monitor_value", "trace_monitor_value"}
I11_COMBINED_MIN_DURATION_S = 8  # Requested student default; runtime still fails closed if phases overrun
I12_FORCE_SUPPORTED = frozenset(("SentinelScalarA", "SentinelScalarB"))
# Integration candidate R0: FORCE is qualified only on the DDB1 DataSource.
# FileWriter remains a supported source for TRACE, VALUE and MONITOR.
FORCE_DDB1_ONLY_POLICY_VERSION = "DDB1_ONLY_20261122_R1"
FORCE_FILEWRITER_REJECTION = "FORCE_FILEWRITER_UNSUPPORTED_DDB1_ONLY"


def i12_enforce_ddb1_only_force_keys(force_keys):
    """Fail closed for every intended FORCE pair, before runtime or socket I/O."""
    if any(type(key) is not str or not key.startswith("ddb1.") for key in force_keys):
        raise ValueError(FORCE_FILEWRITER_REJECTION)

I12_FORCE_MAX = 0xFFFFFFFF
I12_FORCE_OBSERVE_TIMEOUT_S = 1.25
I12_FORCE_OBSERVATION_GAP_S = 0.12


def i12_parse_force_value(text):
    if (type(text) is not str or not text or not text.isascii() or
            not text.isdecimal() or len(text) > 10 or text != str(int(text, 10))):
        raise ValueError("FORCE value must be canonical unsigned decimal uint32")
    value = int(text, 10)
    if value > I12_FORCE_MAX:
        raise ValueError("FORCE value exceeds uint32")
    return value


def i12_force_minimum_duration(features, pair_count):
    base = (15 if {"monitor", "trace"} <= features else
            12 if "monitor" in features else 10 if "trace" in features else 8)
    return base + max(0, pair_count - 1) * 2


def i12_validate_force_plan(plan, per_signal_operations, force_values):
    required = check_trace_plan(plan)
    forced = {name for name, op in per_signal_operations.items()
              if "force" in i11_features(op)}
    if not isinstance(force_values, dict) or set(force_values) != forced:
        raise ValueError("Missing/extra FORCE values for selected operations")
    keys = [key for key in required if key.split(".", 1)[1] in forced]
    i12_enforce_ddb1_only_force_keys(keys)
    for name in forced:
        if name not in I12_FORCE_SUPPORTED:
            raise ValueError("FORCE not yet qualified on " + name +
                             "; R0 supports SentinelScalarA/B only")
        value = i12_parse_force_value(force_values[name])
        if value == SIGNAL_CATALOG[name]["expected"][0]:
            raise ValueError("FORCE value must differ from baseline for observable verification")
    # Conservative budget for scalar observations and explicit cleanup. The
    # original 8s default remains for modes not requiring additional phases.
    features = frozenset(x for op in per_signal_operations.values() for x in i11_features(op))
    minimum = i12_force_minimum_duration(features, len(keys))
    if forced and plan["duration_s"] < minimum:
        raise ValueError("Insufficient duration for FORCE verification and UNFORCE: " +
                         str(minimum) + "s minimum for selected pairs")
    return keys


def i12_read_value_raw(replies, control, canonical, signal):
    """Strict VALUE framing/type without the old constant-value expectation."""
    if not canonical or any(c.isspace() for c in canonical):
        raise ProtocolError("Unsafe canonical FORCE signal name")
    control.sendall(("VALUE " + canonical + "\n").encode("utf-8"))
    return i12_parse_value_reply_raw(replies.line(), replies.line(), canonical, signal)


def i12_observe_value(replies, control, canonical, signal, expected, process):
    """Two separated observations; never infer success from FORCE ACK alone."""
    end = time.monotonic() + I12_FORCE_OBSERVE_TIMEOUT_S
    observations = []
    matched = 0
    while time.monotonic() < end and process.poll() is None:
        values = i12_read_value_raw(replies, control, canonical, signal)
        observations.append(list(values))
        matched = matched + 1 if values == (expected,) else 0
        if matched >= 2:
            return True, observations
        time.sleep(I12_FORCE_OBSERVATION_GAP_S)
    return False, observations


def i12_force_log(evidence, force_state):
    """Durably retain positive and negative FORCE attempts in its private RUN_DIR."""
    if evidence is not None:
        (evidence / "h4_i12_force_result.json").write_text(
            json.dumps(force_state, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def i11_mixed_scopes(plan, per_signal_operations):
    """Validate a total mapping from each distinct signal to one existing menu mode.

    Preserve the unchanged, strict scientific I7 trace_plan (all selected pairs);
    derive canonical per-feature subset plans for the corresponding unchanged
    TRACE / MONITOR validators. One command choice applies to both sources when BOTH.
    """
    required = check_trace_plan(plan)
    names = {key.split(".", 1)[1] for key in required}
    if (not isinstance(per_signal_operations, dict) or
            set(per_signal_operations) != names or not names or
            any(type(name) is not str or type(op) is not str or op not in I11_OPERATION_MAP.values()
                for name, op in per_signal_operations.items())):
        raise ValueError("Invalid or incomplete per-signal operation assignment")
    for name, operation in per_signal_operations.items():
        if "force" in i11_features(operation) and name not in I12_FORCE_SUPPORTED:
            raise ValueError("FORCE not qualified for " + name)
    by_feature = {feature: tuple(key for key in required
                                 if feature in i11_features(per_signal_operations[key.split(".", 1)[1]]))
                  for feature in I11_FEATURES}
    i12_enforce_ddb1_only_force_keys(by_feature["force"])
    union = frozenset(feature for feature, subset in by_feature.items() if subset)
    subset_plans = {}
    for feature in union:
        chosen = set(by_feature[feature])
        selected_sources = {key.split(".", 1)[0] for key in chosen}
        target = ("BOTH" if len(selected_sources) == 2 else
                  "DDB1" if "ddb1" in selected_sources else "FILEWRITER")
        subsets = {source: tuple(name for name in SIGNAL_CATALOG
                                 if pair_key(source, name) in chosen)
                   for source in TARGET_SETS[target]}
        # I7's plan schema requires >= 1 signal in EACH listed source.
        subplan = make_trace_plan(target, plan["profile"], plan["view"],
                                  str(plan["duration_s"]), subsets)
        if set(check_trace_plan(subplan)) != chosen:
            raise ValueError("Per-signal operation plan lost a source/signal pair")
        subset_plans[feature] = subplan
    return union, by_feature, subset_plans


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

def i11_check_mode_constraints(operation, duration_s, period_ms):
    """Reject incompatible MONITOR parameters before even plan-only or suite writes."""
    features = i11_features(operation)
    i11_check_feature_constraints(features, duration_s, period_ms)

I10_EVIDENCE_NAME = "h4_i10_result.json"
I10_SNAPSHOT_WAIT_S = 2.0  # bounded wait for a post-ACK UDP sample before VALUE
MONITOR_PERIOD_CHOICES = (100, 250, 500, 1000)  # educational bounded options
MONITOR_MIN_DURATION_S = 5  # permit start and stop within one launcher run
MONITOR_LATE_GRACE_S = 1.0  # queued UDP may arrive immediately after UNMONITOR



def _unique_json_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ProtocolError("Duplicate VALUE JSON field: " + key)
        obj[key] = value
    return obj


def parse_value_reply(payload, terminator, expected_name, signal):
    """Strictly interpret the ACTUAL DebugServiceBase.cpp wire protocol.

    The documented API.md example is stale: the actual implementation sends
    capitalized Name, Value (comma-separated decimal string), Elements and
    Truncated, followed by OK VALUE even when the JSON contains Error.
    """
    if terminator != "OK VALUE":
        raise ProtocolError("VALUE missing exact OK VALUE terminator")
    if not isinstance(payload, str) or len(payload) > MAX_RESPONSE:
        raise ProtocolError("VALUE response exceeds size limit")
    try:
        obj = json.loads(payload, object_pairs_hook=_unique_json_pairs)
    except (ValueError, TypeError) as exc:
        raise ProtocolError("Invalid VALUE JSON: " + str(exc)) from exc
    if not isinstance(obj, dict):
        raise ProtocolError("VALUE JSON must be an object")
    if "Error" in obj or "error" in obj:
        raise ProtocolError("VALUE service error: " + str(obj.get("Error", obj.get("error")))[:180])
    if set(obj) != {"Name", "Value", "Elements", "Truncated"}:
        raise ProtocolError("VALUE response schema differs from pinned C++ protocol")
    if type(obj["Name"]) is not str or obj["Name"] != expected_name:
        raise ProtocolError("VALUE name contradicts DISCOVER canonical identity")
    if type(obj["Elements"]) is not int or obj["Elements"] != SIGNAL_CATALOG[signal]["elements"]:
        raise ProtocolError("VALUE element count mismatch")
    if obj["Truncated"] is not False:
        raise ProtocolError("VALUE was truncated or Truncated has the wrong type")
    if not isinstance(obj["Value"], str):
        raise ProtocolError("VALUE data is not a string")
    parts = obj["Value"].split(",")
    if len(parts) != obj["Elements"]:
        raise ProtocolError("VALUE number of numerical fields mismatch")
    values = []
    for field in parts:
        field = field.strip()
        if not field or not field.isascii() or not field.isdecimal():
            raise ProtocolError("VALUE contains non-unsigned-decimal data")
        number = int(field, 10)
        if number > 0xFFFFFFFF:
            raise ProtocolError("VALUE is outside uint32 range")
        values.append(number)
    values = tuple(values)
    expected = SIGNAL_CATALOG[signal]["expected"]
    if expected is not None and values != expected:
        raise ProtocolError("Constant VALUE mismatch for " + signal)
    return values


def i12_parse_value_reply_raw(payload, terminator, expected_name, signal):
    """Strictly interpret the ACTUAL DebugServiceBase.cpp wire protocol.

    The documented API.md example is stale: the actual implementation sends
    capitalized Name, Value (comma-separated decimal string), Elements and
    Truncated, followed by OK VALUE even when the JSON contains Error.
    """
    if terminator != "OK VALUE":
        raise ProtocolError("VALUE missing exact OK VALUE terminator")
    if not isinstance(payload, str) or len(payload) > MAX_RESPONSE:
        raise ProtocolError("VALUE response exceeds size limit")
    try:
        obj = json.loads(payload, object_pairs_hook=_unique_json_pairs)
    except (ValueError, TypeError) as exc:
        raise ProtocolError("Invalid VALUE JSON: " + str(exc)) from exc
    if not isinstance(obj, dict):
        raise ProtocolError("VALUE JSON must be an object")
    if "Error" in obj or "error" in obj:
        raise ProtocolError("VALUE service error: " + str(obj.get("Error", obj.get("error")))[:180])
    if set(obj) != {"Name", "Value", "Elements", "Truncated"}:
        raise ProtocolError("VALUE response schema differs from pinned C++ protocol")
    if type(obj["Name"]) is not str or obj["Name"] != expected_name:
        raise ProtocolError("VALUE name contradicts DISCOVER canonical identity")
    if type(obj["Elements"]) is not int or obj["Elements"] != SIGNAL_CATALOG[signal]["elements"]:
        raise ProtocolError("VALUE element count mismatch")
    if obj["Truncated"] is not False:
        raise ProtocolError("VALUE was truncated or Truncated has the wrong type")
    if not isinstance(obj["Value"], str):
        raise ProtocolError("VALUE data is not a string")
    parts = obj["Value"].split(",")
    if len(parts) != obj["Elements"]:
        raise ProtocolError("VALUE number of numerical fields mismatch")
    values = []
    for field in parts:
        field = field.strip()
        if not field or not field.isascii() or not field.isdecimal():
            raise ProtocolError("VALUE contains non-unsigned-decimal data")
        number = int(field, 10)
        if number > 0xFFFFFFFF:
            raise ProtocolError("VALUE is outside uint32 range")
        values.append(number)
    values = tuple(values)
    expected = SIGNAL_CATALOG[signal]["expected"]
    # Forced values are deliberately different from pinned constants.
    # The caller verifies the requested/expected value independently.
    return values


def request_value(replies, control, key, canonical_name):
    """Single in-order TCP VALUE request on existing connection; no pipelining."""
    signal = key.split(".", 1)[1]
    if not canonical_name or any(c.isspace() for c in canonical_name):
        raise ProtocolError("Unsafe VALUE signal name")
    control.sendall(("VALUE " + canonical_name + "\n").encode("utf-8"))
    payload = replies.line()
    terminator = replies.line()
    return parse_value_reply(payload, terminator, canonical_name, signal)


def wait_for_combined_udp(capture, selected, plan, last_ack_at, process):
    """Observe at least one *valid* UDP entry per selected pair post last ACK.

    Existing I8 final parser still validates *all* packets after launcher exit;
    this interim observation only prevents a VALUE snapshot before TRACE runs.
    """
    required = check_trace_plan(plan)
    ids = {key: sid for key, (_name, sid) in selected.items()}
    seen = set()
    deadline = time.monotonic() + I10_SNAPSHOT_WAIT_S
    cursor = 0
    while time.monotonic() < deadline and not capture.runner_done.is_set() and process.poll() is None:
        with capture.capture_lock:
            batch = list(capture.packets[cursor:])
            cursor = len(capture.packets)
        for received, data, sender in batch:
            if received < last_ack_at or sender[0] != UDP_HOST:
                continue
            try:
                observed = parse_udp(data, ids, plan)
                seen.update(k for k, count in observed.items() if count > 0)
            except (ProtocolError, ValueError):
                continue  # unchanged I8 final validator will report invalid UDP
        if seen == set(required):
            return True
        time.sleep(RETRY_S)
    return False


I11_TRACE_PREVIEW_TARGET_S = 2.25  # Allows more than one 1-second TRACE preview when feasible.
I11_MONITOR_RESERVE_S = 5.0  # Preserve time for MONITOR, UNMONITOR and exit.


def i11_extend_trace_preview(capture, process, run_started_at, duration_s):
    """Allow extra valid live TRACE previews without changing any PASS criterion.

    Only used after the existing valid post-ACK UDP check for TRACE+MONITOR.
    Keep the already armed strict UDP decoder active; never create samples.
    The extension is bounded by remaining run time and a MONITOR reserve.
    """
    now = time.monotonic()
    available = max(0.0, float(duration_s) - (now - run_started_at) -
                    I11_MONITOR_RESERVE_S)
    budget = min(I11_TRACE_PREVIEW_TARGET_S, available)
    end = now + budget
    while (time.monotonic() < end and process.poll() is None and
           not capture.runner_done.is_set()):
        time.sleep(min(0.05, max(0.0, end - time.monotonic())))
    # A UI-only wait: caller retains original scientific evidence checks.


def i11_stop_trace(control, replies, selected, trace_keys, student_view):
    """Use the existing TRACE state=0 command and require the real unique ACK."""
    for key in trace_keys:
        control.sendall(("TRACE " + selected[key][0] + " 0 1\n").encode("utf-8"))
        replies.trace_ack()
        student_view.show("TRACE OFF ACK " + key)


def i11_finish_trace_without_monitor_or_force(capture, process, control, replies,
                                               selected, trace_keys, student_view,
                                               run_started_at, duration_s):
    """Keep the observation open, reserving time before nominal launcher expiry.

    Launcher t0 precedes the native timer, so the deadline is conservative.
    The reserve is scheduling headroom, not a timing guarantee or new PASS
    criterion. A missing ACK, premature exit or invalid UDP still fails closed.
    """
    reserve_s = max(1.5, 0.5 + len(trace_keys) * IO_TIMEOUT_S)
    deadline = run_started_at + duration_s - reserve_s
    try:
        while not capture.runner_done.is_set() and process.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(0.05, remaining))
        if capture.runner_done.is_set() or process.poll() is not None:
            raise ProtocolError("TRACE_OFF_RUNTIME_ENDED_BEFORE_ACK")
        i11_stop_trace(control, replies, selected, trace_keys, student_view)
    finally:
        capture.live_preview.disarm()


def check_value_original_h4_evidence(capture, launcher_rc, runs_root, plan):
    """Separate VALUE-only gate for the *existing* original H4 validator.

    No TRACE/ACK/UDP criteria apply to VALUE-only. Never replace the original
    baseline, functional or scientific evidence with invented VALUE criteria.
    """
    failures = []
    info = {"run_dir": capture.run_dir, "binary_sample_count": None,
            "measurement_eligibility": "NO", "timing_is_valid_rt_measurement": False}
    if capture.read_error or capture.run_dir_conflict or not capture.runner_done.is_set():
        failures.append("LAUNCHER_CAPTURE_OR_TERMINATION_UNCONFIRMED")
    if not capture.run_dir:
        return info, failures + ["NO_RUN_DIRECTORY"]
    try:
        run_dir = safe_directory(capture.run_dir)
        if run_dir.parent != runs_root:
            raise ValueError("Runner result outside registered private RUNS_ROOT")
        for name in ("launcher_summary.txt", "validation.txt"):
            f = run_dir / name
            if f.is_symlink() or not f.is_file():
                raise ValueError("Missing or linked original evidence " + name)
        summary = get_kv(run_dir / "launcher_summary.txt")
        validation = get_kv(run_dir / "validation.txt")
        cnt = validation.get("COMPLETE_SAMPLE_COUNT", "")
        if not cnt.isdecimal():
            failures.append("INVALID_BINARY_SAMPLE_COUNT")
        else:
            info["binary_sample_count"] = int(cnt)
            if int(cnt) < 50:
                failures.append("BINARY_SAMPLE_COUNT_BELOW_50")
        required = ("MODE_STATUS", "PROFILE_CONFIG_STATUS", "PROFILE_RUNTIME_STATUS",
                    "OBSERVABILITY_STATUS", "DEBUG_IDLE_STATUS", "FUNCTIONAL_STATUS",
                    "SEMANTIC_STATUS")
        if any(summary.get(k) != "PASS" for k in required):
            failures.append("LAUNCHER_FUNCTIONAL_OR_SEMANTIC_STATUS_NOT_PASS")
        if validation.get("VALIDATION_RESULT") not in ("PASS_CLEAN_SHUTDOWN", "PASS_KNOWN_SHUTDOWN_ANOMALY"):
            failures.append("ORIGINAL_H4_VALIDATOR_NOT_PASS")
        if summary.get("DEPENDENCY_INTEGRITY_STATUS") != "PASS":
            failures.append("ORIGINAL_DEPENDENCIES_NOT_PASS")
        if summary.get("MODE") != plan["profile"] or summary.get("DURATION") != str(plan["duration_s"]):
            failures.append("WRONG_PROFILE_OR_DURATION")
        if summary.get("FINAL_RC") not in ("14", "15") or summary["FINAL_RC"] != str(launcher_rc):
            failures.append("LAUNCHER_FINAL_RC_NOT_FUNCTIONAL_PASS")
        if summary.get("PROTECTED_BASELINE_INVARIANCE") != "PASS":
            failures.append("ORIGINALS_INVARIANCE_NOT_PASS")
        if summary.get("MEASUREMENT_ELIGIBILITY") != "NO" or validation.get("MEASUREMENT_ELIGIBILITY") != "NO":
            failures.append("MEASUREMENT_ELIGIBILITY_CONFLICT")
        info["validation_result"] = validation.get("VALIDATION_RESULT", "NOT_VERIFIED")
        info["timing_status"] = summary.get("TIMING_STATUS", "NOT_VERIFIED")
        info["baseline_status"] = summary.get("PROTECTED_BASELINE_INVARIANCE", "NOT_VERIFIED")
    except (OSError, ValueError, KeyError) as exc:
        failures.append("MISSING_OR_UNSAFE_RUN_EVIDENCE: " + str(exc))
    return info, failures


def i10_result_status(trace_result, value_checks, required, value_failures,
                      h4_failures, combined_udp_ready, operation):
    """Independent status per subsystem; never conflate a TRACE and VALUE PASS."""
    trace_status = (trace_result["status"] if trace_result is not None else "NOT_REQUESTED")
    value_requested = operation in ("value", "combined")
    value_ok = (value_requested and not value_failures and set(value_checks) == set(required)
                and all(entry.get("status") == "PASS" for entry in value_checks.values()))
    value_status = "PASS" if value_ok else ("NO_PASS" if value_requested else "NOT_REQUESTED")
    failures = list(h4_failures) + list(value_failures)
    if trace_result is not None and trace_status != "FUNCTIONAL_PASS_ONLY":
        failures.extend("TRACE: " + f for f in (trace_result.get("reason") or ["NO_PASS"]))
    if operation == "combined" and not combined_udp_ready:
        failures.append("CROSSCHECK_NO_VALID_POST_ACK_UDP_BEFORE_VALUE")
    if value_requested and not value_ok and not value_failures:
        failures.append("INCOMPLETE_VALUE_CHECKS")
    if operation == "combined":
        crosscheck_status = ("PASS_CONSTANTS_AND_DYNAMIC_FORMAT_ONLY" if
                             trace_status == "FUNCTIONAL_PASS_ONLY" and value_ok and combined_udp_ready
                             else "NO_PASS")
    else:
        crosscheck_status = "NOT_REQUESTED"
    success = (not failures and
               (operation == "value" or trace_status == "FUNCTIONAL_PASS_ONLY") and
               (operation == "trace" or value_ok))
    return {
        "overall_status": "FUNCTIONAL_PASS_ONLY" if success else "NO_PASS",
        "trace_status": trace_status, "value_status": value_status,
        "crosscheck_status": crosscheck_status, "reason": failures or None,
    }



def validate_monitor_samples(capture, selected, plan, started_at, stopped_at,
                             acknowledgements, removals, preliminary_failures,
                             trace_preceded=False):
    """Validate monitor telemetry without claiming exact sampling or same-cycle semantics.

    Reuse the strict TRACE packet framing and catalog to check the UDP transport.
    Monitor IDs are reused aliases in the current DebugService: UDP does not
    explicitly tag whether its sample came from MONITOR or TRACE. Only MONITOR
    is commanded during this operation, never TRACE.
    """
    required = check_trace_plan(plan)
    failures = list(preliminary_failures)
    counts = {key: 0 for key in required}
    last = {}
    late = 0
    if len(acknowledgements) != len(required):
        failures.append("MONITOR_ACK_INCOMPLETE")
    if len(removals) != len(required):
        failures.append("UNMONITOR_ACK_INCOMPLETE")
    if capture.udp_error or capture.udp_overflow:
        failures.append("MONITOR_UDP_CAPTURE_ERROR_OR_OVERFLOW")
    if not capture.runner_done.is_set() or capture.run_dir_conflict or capture.read_error:
        failures.append("MONITOR_LAUNCHER_CAPTURE_INCOMPLETE")
    if not selected or set(selected) != set(required):
        failures.append("MONITOR_DISCOVERY_INCOMPLETE")
    else:
        expected_ids = {key: selected[key][1] for key in required}
        for seen_at, packet, sender in capture.packets:
            if sender[0] != UDP_HOST:
                failures.append("MONITOR_FOREIGN_UDP_SENDER")
                continue
            try:
                decoded = decode_live_values(packet, expected_ids, plan)
                parsed = parse_udp(packet, expected_ids, plan)
            except (ProtocolError, struct.error) as exc:
                failures.append("MONITOR_BAD_UDP_PACKET: " + str(exc))
                continue
            if started_at is not None and seen_at >= started_at and (
                    stopped_at is None or seen_at < stopped_at):
                for key, count in parsed.items():
                    counts[key] += count
                last.update(decoded)
            elif stopped_at is not None and seen_at >= stopped_at + MONITOR_LATE_GRACE_S:
                late += sum(parsed.values())
    if any(count < 2 for count in counts.values()):
        failures.append("MONITOR_TOO_FEW_SAMPLES_PER_SELECTED_SIGNAL")
    if late:
        failures.append("MONITOR_CONTINUED_AFTER_UNMONITOR_GRACE")
    return {
        "status": "FUNCTIONAL_PASS_ONLY" if not failures else "NO_PASS",
        "period_ms": None,  # caller sets the user-selected period
        "monitor_ack_count": len(acknowledgements),
        "unmonitor_ack_count": len(removals),
        "samples_by_signal": counts,
        "last_observed_values": {key: list(value) for key, value in last.items()},
        "late_samples_after_grace": late,
        "period_accuracy_validated": False,
        "source_disambiguation": (
            "TRACE_OFF_ACK_BEFORE_MONITOR;UDP_SOURCE_UNTAGGED;ORIGIN_NOT_PROVABLE"
            if trace_preceded else "NO_TRACE_COMMAND_ISSUED;_UDP_ID_NOT_TYPE_TAGGED"),
        "reason": failures or None,
    }


def i11_combined_monitor_status(features, trace_result, value_checks, required,
                                value_failures, h4_failures, combined_udp_ready,
                                monitor_result):
    """All selected features must pass. Preserve existing TRACE/VALUE scientific gates."""
    if "monitor" not in features or ("trace" not in features and "value" not in features):
        raise ValueError("Not an I11 combined operation")
    underlying = ("combined" if {"trace", "value"} <= features else
                  "trace" if "trace" in features else "value")
    status = i10_result_status(trace_result, value_checks, required, value_failures,
                               h4_failures, combined_udp_ready, underlying)
    reasons = list(status["reason"] or []) + list(monitor_result.get("reason") or [])
    # Never trust a monitor status field in isolation; require ACK/sample status and no reasons.
    if monitor_result.get("status") != "FUNCTIONAL_PASS_ONLY":
        reasons.append("MONITOR_RESULT_NOT_PASS")
    status["reason"] = reasons or None
    status["overall_status"] = "NO_PASS" if reasons else "FUNCTIONAL_PASS_ONLY"
    return status


def i11_mixed_status(features, trace_result, value_checks, value_required,
                     value_failures, h4_failures, monitor_result):
    """Fail closed on any selected per-signal operation, using independent gates.

    Do not claim a TRACE/VALUE same-cycle comparison across unequal signal sets.
    """
    reasons = list(h4_failures) + list(value_failures)
    trace_status = "NOT_REQUESTED"
    value_status = "NOT_REQUESTED"
    if "trace" in features:
        trace_status = trace_result.get("status", "NO_PASS") if trace_result is not None else "NO_PASS"
        if trace_status != "FUNCTIONAL_PASS_ONLY":
            reasons.extend("TRACE: " + message for message in
                           ((trace_result or {}).get("reason") or ["TRACE_NOT_PASS"]))
    if "value" in features:
        value_ok = (not value_failures and set(value_checks) == set(value_required) and
                    all(entry.get("status") == "PASS" for entry in value_checks.values()))
        value_status = "PASS" if value_ok else "NO_PASS"
        if not value_ok and not value_failures:
            reasons.append("VALUE_INCOMPLETE_OR_NOT_PASS")
    if "monitor" in features:
        if monitor_result is None or monitor_result.get("status") != "FUNCTIONAL_PASS_ONLY":
            reasons.extend((monitor_result or {}).get("reason") or ["MONITOR_NOT_PASS"])
        elif monitor_result.get("reason"):
            reasons.extend(monitor_result["reason"])
    return {
        "overall_status": "NO_PASS" if reasons else "FUNCTIONAL_PASS_ONLY",
        "trace_status": trace_status, "value_status": value_status,
        "crosscheck_status": ("NOT_SAME_CYCLE_VERIFIED" if {"trace", "value"} <= features
                              else "NOT_REQUESTED"),
        "reason": reasons or None,
    }


class I11ScopedCapture:
    """Read-only view: limit UDP packets to one protocol phase, preserve runner evidence."""
    def __init__(self, parent, start=None, end=None):
        self.parent = parent
        self.packets = [item for item in parent.packets if
                        (start is None or item[0] >= start) and
                        (end is None or item[0] < end)]

    def __getattr__(self, key):
        return getattr(self.parent, key)


def i11_request_values(replies, control, required, selected, events, view):
    """Reuse the existing strict per-signal VALUE semantics in combined MONITOR modes."""
    value_checks = {}
    value_failures = []
    for key in required:
        name = selected[key][0]
        view.show("TCP -> VALUE " + key)
        try:
            values = request_value(replies, control, key, name)
            expected = SIGNAL_CATALOG[key.split(".", 1)[1]]["expected"]
            value_checks[key] = {
                "status": "PASS", "name": name, "values": list(values),
                "elements": len(values),
                "verification": ("CONSTANT_EXACT" if expected is not None
                                 else "DYNAMIC_FORMAT_ONLY"),
            }
            fmt = str(values[0]) if len(values) == 1 else "[" + ", ".join(map(str, values)) + "]"
            view.show("VALUE " + key + "=" + fmt +
                      (" (dynamic format only)" if expected is None else " (constant exact)"))
            events["value_" + key] = time.monotonic()
        except (ProtocolError, OSError, UnicodeError, json.JSONDecodeError) as exc:
            value_failures.append("VALUE_" + key + ": " + str(exc))
            view.show("VALUE NO_PASS " + key + ": " + str(exc))
            break
    return value_checks, value_failures


def stop_owned_launcher_if_running(process, wait_s=2.0):
    """Exceptional closeout of this I10-owned subprocess group only.

    run_i10 starts the launcher with start_new_session=True; its PID is the
    process-group ID. Never search, signal or kill unrelated MARTe2 processes.
    A normally completed launcher is never sent a signal by this helper.
    """
    if process is None or process.poll() is not None:
        return False
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=wait_s)
    except subprocess.TimeoutExpired:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=wait_s)
    return True



# I12.R1.1: Linux-only, fail-closed authentication of a private FORCE service.
# /proc is inspected as an OS fact; no external probes, tools, sudo or writes.
def i12_proc_identity(pid):
    path = Path("/proc") / str(pid) / "stat"
    raw = path.read_text(encoding="ascii")
    end = raw.rfind(")")
    if end < 0:
        raise ProtocolError("INVALID_PROCESS_STAT")
    fields = raw[end + 2:].split()  # field 3 is fields[0]
    if len(fields) < 20:
        raise ProtocolError("TRUNCATED_PROCESS_STAT")
    record = {"pid": int(pid), "pgrp": int(fields[2]), "sid": int(fields[3]),
              "starttime": int(fields[19]), "uid": path.stat().st_uid,
              "state": fields[0]}
    # Diagnostic-only metadata from the SAME stat read. Never use as authority.
    # A missing/malformed optional value must not change the original decision.
    begin = raw.find("(")
    record["comm"] = raw[begin + 1:end] if 0 <= begin < end else None
    try:
        record["ppid"] = int(fields[1])
    except ValueError:
        record["ppid"] = None
    return record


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


def _i12_verified_zombie_uids(entry, expected_uid):
    """Return four exact credentials for a stable Z identity, or None.

    Linux may change /proc/PID/stat ownership to root when mm disappears.
    Only closeout may use this narrow exception to the proc-owner check.
    Anchor all extra reads in ONE proc PID directory; a vanished/reused PID,
    inconsistent snapshot, inaccessible/malformed status or foreign credential
    is NOT proof. Never use a terminal record as a live signal target.
    """
    if entry["state"] != "Z" or entry["uid"] != 0 or expected_uid <= 0:
        return None
    pid = entry["pid"]
    expected = (pid, entry["pgrp"], entry["sid"], entry["starttime"], "Z")
    try:
        directory = os.open(Path("/proc") / str(pid),
                            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            def read(name):
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=directory)
                with os.fdopen(fd, "rb") as stream:
                    owner = os.fstat(stream.fileno()).st_uid
                    data = stream.read(1024 * 1024 + 1)
                    if len(data) > 1024 * 1024:
                        raise ValueError("PROC_IDENTITY_TOO_LARGE")
                    return data, owner

            def stat_identity():
                raw, owner = read("stat")
                begin, end = raw.find(b"("), raw.rfind(b")")
                if begin <= 0 or end <= begin or owner not in (0, expected_uid):
                    raise ValueError("INVALID_TERMINAL_STAT")
                fields = raw[end + 2:].split()
                if len(fields) < 20:
                    raise ValueError("TRUNCATED_TERMINAL_STAT")
                return (int(raw[:begin].strip()), int(fields[2]), int(fields[3]),
                        int(fields[19]), fields[0].decode("ascii"))

            if stat_identity() != expected:
                return None
            status, _ = read("status")
            selected = {}
            for row in status.splitlines():
                key, sep, values = row.partition(b":")
                if sep and key in (b"Uid", b"Pid", b"Tgid"):
                    if key in selected:
                        return None
                    selected[key] = values.split()
            if set(selected) != {b"Uid", b"Pid", b"Tgid"}:
                return None
            if selected[b"Pid"] != [str(pid).encode("ascii")] or \
                    selected[b"Tgid"] != [str(pid).encode("ascii")]:
                return None
            uids = selected[b"Uid"]
            if len(uids) != 4 or any(not item.isdigit() for item in uids):
                return None
            credentials = [int(item) for item in uids]
            if credentials != [expected_uid] * 4 or stat_identity() != expected:
                return None
            return credentials
        finally:
            os.close(directory)
    except (OSError, ValueError, UnicodeError):
        return None


def i12_session_members(session, *, terminal_audit=None):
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
        uid_matches = entry["uid"] == session["uid"]
        # Never change live/attestation checks. Only the closeout caller supplies
        # terminal_audit. Require BOTH group and session and the pinned leader
        # identity before considering the narrowly verified Zombie exception.
        if (not uid_matches and terminal_audit is not None and
                entry["state"] == "Z" and entry["uid"] == 0 and
                entry["pgrp"] == pid and entry["sid"] == pid and
                (entry["pid"] != pid or entry["starttime"] == session["leader_starttime"])):
            credentials = _i12_verified_zombie_uids(entry, session["uid"])
            if credentials is not None:
                uid_matches = True
                item = dict(entry, process_uids=credentials, expected_uid=session["uid"])
                if item not in terminal_audit:
                    terminal_audit.append(item)
        if entry["pgrp"] != pid or entry["sid"] != pid or not uid_matches:
            error = ProtocolError("UNEXPECTED_MEMBER_IN_PRIVATE_SESSION")
            expected = {"pgrp": pid, "sid": pid, "uid": session["uid"]}
            error.session_mismatch = {
                "actual": dict(entry),
                "expected": expected,
                "leader_pid": pid,
                "leader_starttime": session["leader_starttime"],
                "mismatch_fields": [key for key in ("pgrp", "sid", "uid")
                                    if entry[key] != expected[key]],
                "snapshot_complete": False,
            }
            raise error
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
    """Prove a permitted single TCP listener and this local established TCP peer.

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
    # R4.2-B: allow a SINGLE IPv4 8080 listener bound to loopback or all interfaces.
    # The established client/server connection MUST still be 127.0.0.1, and
    # both listener and accepted socket MUST belong to the launched session.
    allowed_bind = {"0100007F": "127.0.0.1:8080", "00000000": "0.0.0.0:8080"}
    if len(listener_rows) != 1 or listener_rows[0]["family"] != "v4" or \
            listener_rows[0]["local_ip"] not in allowed_bind:
        raise ProtocolError("TCP_LISTENER_SCOPE_NOT_ALLOWED_FOR_LOCAL_PEER")
    matches = [r for r in rows if r["family"] == "v4" and r["state"] == "01" and
               r["local_ip"] == "0100007F" and r["local_port"] == TCP_PORT and
               r["peer_ip"] == "0100007F" and r["peer_port"] == client_port]
    if len(matches) != 1:
        raise ProtocolError("TCP_ACCEPTED_SOCKET_NOT_UNIQUE")
    owner_inodes = i12_group_socket_inodes(members)
    listener, accepted = listener_rows[0], matches[0]
    listener_scope = allowed_bind[listener["local_ip"]]
    ownership_status = ("OWNED_LOOPBACK_TCP_ESTABLISHED"
                        if listener_scope == "127.0.0.1:8080" else
                        "OWNED_WILDCARD_TCP_LOCAL_PEER_ESTABLISHED")
    if (listener["uid"] != session["uid"] or accepted["uid"] != session["uid"] or
            listener["inode"] not in owner_inodes or accepted["inode"] not in owner_inodes):
        raise ProtocolError("TCP_SERVICE_NOT_OWNED_BY_PRIVATE_SESSION")
    return {"listener_inode": listener["inode"], "accepted_inode": accepted["inode"],
            "client_port": client_port, "session_pid": process.pid,
            "leader_starttime": session["leader_starttime"],
            "owned_pids": members, "listener_scope": listener_scope,
            "status": ownership_status}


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
    terminal_audit = []
    audit_stage = "INITIAL_MEMBERS"
    try:
        initial = i12_session_members(session, terminal_audit=terminal_audit)
        if initial:
            # Session PGID is exactly the unique setsid launcher PID. No global process-name termination.
            os.killpg(session["pid"], signal.SIGTERM)
            deadline = time.monotonic() + wait_s
            audit_stage = "AFTER_SIGTERM_WAIT"
            while time.monotonic() < deadline and i12_session_members(session, terminal_audit=terminal_audit):
                time.sleep(0.05)
            audit_stage = "AFTER_SIGTERM_CHECK"
            if i12_session_members(session, terminal_audit=terminal_audit):
                # The same verified session still exists. Never target others.
                os.killpg(session["pid"], signal.SIGKILL)
                deadline = time.monotonic() + wait_s
                audit_stage = "AFTER_SIGKILL_WAIT"
                while time.monotonic() < deadline and i12_session_members(session, terminal_audit=terminal_audit):
                    time.sleep(0.05)
        audit_stage = "FINAL_MEMBERS"
        remaining = i12_session_members(session, terminal_audit=terminal_audit)
        ports_clear = i12_tcp_and_udp_ports_clear()
    except (OSError, ProtocolError, ValueError) as exc:
        report = {"status": "CLOSEOUT_UNVERIFIED", "remaining_pids": [],
                  "reason": str(exc)}
        diagnostic = getattr(exc, "session_mismatch", None)
        if diagnostic is not None:
            report["audit_diagnostic"] = dict(diagnostic, audit_stage=audit_stage)
        if terminal_audit:
            report["verified_zombie_uid_mismatches"] = terminal_audit
        return report
    status = ("CLEAN" if not initial and not remaining and ports_clear else
              "RESIDUAL_SESSION_TERMINATED" if initial and not remaining and ports_clear else
              "RESIDUAL_SESSION_OR_PORT")
    report = {"status": status, "remaining_pids": remaining,
            "residual_pids_before_closeout": initial, "ports_clear": ports_clear,
            "signals_scoped_to_pgid": session["pid"] if initial else None}
    if terminal_audit:
        report["verified_zombie_uid_mismatches"] = terminal_audit
    return report


def i12_finalize_nonforce_closeout(evidence, result, student_view, process, session):
    """Audit one non-FORCE owner, persist closeout, fail closed on uncertainty.

    Called after the coordinator has closed its TCP/UDP sockets and joined
    its reader threads. An unauthenticated session is NEVER marked CLEAN.
    """
    closeout = i12_shutdown_and_audit_owned_session(process, session)
    if result is not None:
        result["private_session_closeout"] = closeout
        if closeout["status"] != "CLEAN":
            result["overall_status"] = "NO_PASS"
            result["reason"] = list(dict.fromkeys(
                (result.get("reason") or []) + ["PRIVATE_SESSION_CLOSEOUT_" + closeout["status"]]))
        (evidence / I10_EVIDENCE_NAME).write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    student_view.show("I12 PRIVATE CLOSEOUT: " + closeout["status"] + "; FORCE: NOT_REQUESTED")
    return closeout


def run_i10(args):
    """One owned runtime; sequential DISCOVER -> TRACE ACK -> VALUE.

    For combined mode, TRACE stays armed while VALUE replies are obtained on the
    same TCP connection. No request claims single-cycle synchronization.
    """
    i12_student_assert_real_runtime_admission(args)
    plan = args.trace_plan
    required = check_trace_plan(plan)
    if args.operation not in I10_OPERATIONS and args.operation != "per_signal":
        raise ValueError("Unsupported I10 operation")
    if args.profile != plan["profile"] or args.view != plan["view"] or args.trace_target != plan["target"]:
        raise ValueError("I10 plan/CLI contradiction")
    if args.selections != {source: tuple(item["signal"] for item in plan["targets"]
                           if item["source"] == SOURCE_NAMES[source])
                          for source in TARGET_SETS[plan["target"]]}:
        raise ValueError("I10 selected signals contradict plan")
    if int(normalize_duration(args.duration)) != plan["duration_s"]:
        raise ValueError("I10 duration contradicts plan")
    is_mixed = args.operation == "per_signal"
    if is_mixed:
        features, requested, subset_plans = i11_mixed_scopes(
            plan, getattr(args, "per_signal_operations", None))
        i11_check_feature_constraints(features, plan["duration_s"],
                                      getattr(args, "monitor_period_ms", 500))
    else:
        features = i11_features(args.operation)
        i11_check_mode_constraints(args.operation, plan["duration_s"],
                                   getattr(args, "monitor_period_ms", 500))
        requested = {feature: required if feature in features else () for feature in I11_FEATURES}
        subset_plans = {feature: plan for feature in features}
    force_keys = (i12_validate_force_plan(plan, args.per_signal_operations,
                                         getattr(args, "force_values", {}))
                  if "force" in features else [])
    # FORCE is an ordinary student-selected feature again. Per-run approval
    # covers the explicit target/value printed by i10_confirm. The existing
    # FORCE target/type/capability/UNFORCE-restoration checks remain mandatory.
    suite = safe_directory(args.suite_root)
    runs_root = installed_runs_root(suite)
    env = bundled_runtime_env(suite, runs_root)
    launcher = suite / "launcher" / "marte_benchmark_launcher_s03h4.sh"
    if launcher.is_symlink() or not launcher.is_file() or sha256(launcher) != i12_launcher_expected_hash(args):
        raise ValueError("H4 launcher missing or differs from approved source")
    # Reject a preexisting TCP service. No active participant may be reused.
    preflight = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    preflight.settimeout(0.15)
    try:
        if preflight.connect_ex((TCP_HOST, TCP_PORT)) == 0:
            raise ValueError("Existing service on TCP 8080; do not share a running MARTe2")
    finally:
        preflight.close()
    evidence = new_evidence_dir(suite, runs_root)
    args._last_evidence_dir = evidence
    print("Evidence directory: " + str(evidence), flush=True)
    student_view = StudentView(evidence / "student_trace.log", evidence / "verbose_view.log", args.view)
    capture = Capture(student_view)
    process = None
    udp_sock = None
    control = None
    udp_thread = None
    log_thread = None
    selected = None
    events = {}
    value_checks = {}
    value_failures = []
    discovery_failure = None
    combined_udp_ready = False
    monitor_started_at = None
    monitor_stopped_at = None
    monitor_acks = set()
    unmonitor_acks = set()
    monitor_failures = []
    force_state = {
        "status": "NOT_REQUESTED" if "force" not in features else "INCOMPLETE",
        "values_requested": ({name: args.force_values[name]
                              for name in args.force_values} if "force" in features else {}),
        "attempted": [], "force_acks": [], "observed_during_force": {},
        "unforce_acks": [], "observed_after_unforce": {},
        "failures": [], "restoration_verified": False,
        "trace_observation": None, "monitor_observation": None,
        "value_observation": None,
    }
    pending_unforce = set()
    force_service_clean = True
    force_private_session = None
    native_owned_session = None
    force_tcp_proof = None
    result = None
    trace_stopped_at = None
    trace_started_at = None
    force_trace_result = None
    force_monitor_result = None
    force_expected = {}
    discover_attempts = 0
    t0 = None
    try:
        if "trace" in features or "monitor" in features:
            udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp_sock.bind((UDP_HOST, UDP_PORT))
            udp_sock.settimeout(IO_TIMEOUT_S)
            udp_thread = threading.Thread(target=capture.udp_reader, args=(udp_sock,), daemon=True)
            udp_thread.start()
        student_view.show("Starting " + VERSION + ": operation=" + args.operation.upper() +
                          "; selected source/signal pairs=" + str(len(required)) +
                          "; profile=" + plan["profile"] + "; view=" + plan["view"])
        t0 = time.monotonic()
        process = subprocess.Popen(
            ["bash", str(launcher), "S03H4", str(plan["duration_s"]), plan["profile"]],
            cwd=str(suite), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
            start_new_session=True)  # Only this I10-owned process group may be stopped on failure.
        native_owned_session = i12_record_private_session(process)
        if "force" in features:
            force_private_session = native_owned_session
        log_thread = threading.Thread(target=capture.launcher_reader,
                                      args=(process, evidence / "launcher_console.log"), daemon=True)
        log_thread.start()
        while not capture.runner_done.is_set() and process.poll() is None:
            if control is None:
                try:
                    control = socket.create_connection((TCP_HOST, TCP_PORT), timeout=IO_TIMEOUT_S)
                    control.settimeout(IO_TIMEOUT_S)
                    events.setdefault("tcp_connect", time.monotonic())
                    replies = TcpReplies(control, capture)
                except ConnectionRefusedError:
                    time.sleep(RETRY_S)
                    continue
                except OSError as exc:
                    discovery_failure = "TCP_CONNECT_FAILED: " + str(exc)
                    break
            try:
                control.sendall(b"DISCOVER\n")
                discover_attempts += 1
                if discover_attempts == 1:
                    student_view.show("TCP -> DISCOVER")
                candidate = select_targets(replies.discover(), plan)
                if candidate is None:
                    time.sleep(RETRY_S)
                    continue
                selected = candidate
                for key in required:
                    student_view.show("TCP <- DISCOVER " + key + " id=" + str(selected[key][1]) +
                                      " canonical=" + selected[key][0])
                    events[key + "_discovered"] = time.monotonic()
                if "force" in features:
                    force_tcp_proof = i12_attest_force_tcp_owner(
                        control, process, force_private_session)
                    force_state["tcp_service_ownership"] = force_tcp_proof
                    i12_force_log(evidence, force_state)
                    # FORCE is observed through its own VALUE operations, not through
                    # an ACK alone, and scientific baseline validation stays raw.
                    for key in force_keys:
                        signal_name = key.split(".", 1)[1]
                        canonical = selected[key][0]
                        baseline = SIGNAL_CATALOG[signal_name]["expected"][0]
                        forced_value = i12_parse_force_value(args.force_values[signal_name])
                        if i12_read_value_raw(replies, control, canonical, signal_name) != (baseline,):
                            raise ProtocolError("FORCE_BASELINE_MISMATCH " + key)
                        # Persist an attempt *before* sending. An incomplete ACK is
                        # not proof that the service did not apply a FORCE.
                        refreshed = i12_attest_force_tcp_owner(
                            control, process, force_private_session)
                        if (refreshed["listener_inode"] != force_tcp_proof["listener_inode"] or
                                refreshed["accepted_inode"] != force_tcp_proof["accepted_inode"] or
                                refreshed["leader_starttime"] != force_tcp_proof["leader_starttime"]):
                            raise ProtocolError("TCP_SERVICE_IDENTITY_CHANGED_BEFORE_FORCE")
                        # Final defense: never send FORCE to FileWriter or an alias
                        # whose canonical target is not the DDB1 DataSource.
                        if not key.startswith("ddb1.") or ".Data.DDB1." not in canonical:
                            raise ProtocolError(FORCE_FILEWRITER_REJECTION)
                        force_state["attempted"].append(key)
                        pending_unforce.add(key)
                        i12_force_log(evidence, force_state)
                        control.sendall(("FORCE " + canonical + " " + str(forced_value) + "\n").encode("utf-8"))
                        ack = replies.line()
                        if ack != "OK FORCE 1":
                            raise ProtocolError("FORCE_NOT_UNIQUE " + key + ": " + ack[:150])
                        force_state["force_acks"].append(key)
                        student_view.show("FORCE ACK " + key + " (effect not yet verified)")
                        ok, observed = i12_observe_value(
                            replies, control, canonical, signal_name, forced_value, process)
                        force_state["observed_during_force"][key] = observed
                        i12_force_log(evidence, force_state)
                        if not ok:
                            raise ProtocolError("FORCE_VALUE_NOT_OBSERVED " + key)
                        student_view.show("FORCE EFFECT VERIFIED " + key + "=" + str(forced_value))
                        force_expected[key] = forced_value
                if "trace" in features and ("monitor" in features or "force" in features):
                    # A *distinct* TRACE phase. Same UDP ids are reused by MONITOR,
                    # so never claim concurrent or unambiguously sourced packets.
                    trace_keys = requested["trace"]
                    selected_trace = {key: selected[key] for key in trace_keys}
                    for key in trace_keys:
                        name = selected[key][0]
                        control.sendall(("TRACE " + name + " 1 1\n").encode("utf-8"))
                        replies.trace_ack()
                        events["trace_ack_" + key] = time.monotonic()
                        student_view.show("TRACE ACK " + key)
                    last_ack = max(events["trace_ack_" + key] for key in trace_keys)
                    trace_started_at = last_ack
                    trace_forced = {key: force_expected[key] for key in trace_keys
                                    if key in force_expected}
                    if "force" in features:
                        capture.live_preview.arm(selected_trace, subset_plans["trace"], last_ack,
                                                 forced_values=trace_forced)
                    else:
                        capture.live_preview.arm(selected_trace, subset_plans["trace"], last_ack)
                    combined_udp_ready = (
                        i12_wait_for_forced_trace(capture, selected_trace,
                                                  subset_plans["trace"], last_ack,
                                                  process, trace_forced)
                        if "force" in features else
                        wait_for_combined_udp(capture, selected_trace,
                                              subset_plans["trace"], last_ack, process))
                    student_view.show("TRACE phase post-ACK UDP: " +
                                      ("OBSERVED" if combined_udp_ready else "NOT_OBSERVED"))
                    if combined_udp_ready:
                        # Keep the original strict preview armed briefly longer.
                        # Do not steal the MONITOR/UNMONITOR closeout reserve.
                        i11_extend_trace_preview(capture, process, t0, plan["duration_s"])
                    # The native C++ TRACE command accepts state=0, count must equal 1.
                    # Disable *before* MONITOR to avoid untagged UDP origins
                    # and to preserve original TRACE scientific semantics.
                    try:
                        i11_stop_trace(control, replies, selected, requested["trace"], student_view)
                    finally:
                        trace_stopped_at = time.monotonic()
                        capture.live_preview.disarm()
                    if not combined_udp_ready:
                        monitor_failures.append("TRACE_PHASE_NO_VALID_POST_ACK_UDP")
                    # In-flight UDP is not source-tagged; retain explicit limitations.
                    time.sleep(0.15)
                if "monitor" in features:
                    # A bounded MONITOR window in this SAME launched simulation.
                    # For combined modes account for time already consumed by TRACE.
                    if "trace" in features or "force" in features:
                        remaining = plan["duration_s"] - (time.monotonic() - t0) - 1.5
                        if remaining < 2.5:
                            raise ProtocolError("Insufficient live window for MONITOR; no PASS")
                        monitor_window = min(max(2.5, plan["duration_s"] / 3.0), remaining)
                    else:
                        monitor_window = min(max(2.5, plan["duration_s"] / 2.0),
                                             max(1.0, plan["duration_s"] - 2.0))
                    for key in requested["monitor"]:
                        name = selected[key][0]
                        control.sendall(("MONITOR SIGNAL " + name + " " +
                                         str(args.monitor_period_ms) + "\n").encode("utf-8"))
                        answer = replies.line()
                        if answer != "OK MONITOR 1":
                            raise ProtocolError("MONITOR not uniquely acknowledged for " + key +
                                                ": " + answer[:150])
                        monitor_acks.add(key)
                        student_view.show("MONITOR ACK " + key + " period=" +
                                          str(args.monitor_period_ms) + "ms")
                    monitor_started_at = time.monotonic()
                    active_end = monitor_started_at + monitor_window
                    if "value" in features:
                        if "force" in features:
                            value_checks, value_failures = i12_request_user_values(
                                replies, control, requested["value"], selected, events,
                                student_view, force_expected)
                        else:
                            value_checks, value_failures = i11_request_values(
                                replies, control, requested["value"], selected, events, student_view)
                    shown_at = 0.0
                    cursor = 0
                    expected_ids = {key: selected[key][1] for key in requested["monitor"]}
                    try:
                        while (time.monotonic() < active_end and
                               process.poll() is None and not capture.runner_done.is_set()):
                            with capture.capture_lock:
                                fresh = capture.packets[cursor:]
                                cursor = len(capture.packets)
                            latest = {}
                            for seen_at, payload, sender in fresh:
                                if seen_at < monitor_started_at or sender[0] != UDP_HOST:
                                    continue
                                try:
                                    monitor_forced = {key: force_expected[key]
                                                      for key in requested["monitor"]
                                                      if key in force_expected}
                                    latest.update(
                                        i12_decode_forced_udp(payload, expected_ids,
                                                              subset_plans["monitor"],
                                                              monitor_forced)[0]
                                        if "force" in features else
                                        decode_live_values(payload, expected_ids,
                                                           subset_plans["monitor"]))
                                except (ProtocolError, struct.error) as exc:
                                    monitor_failures.append("MONITOR_PREVIEW_PACKET: " + str(exc))
                            if latest and time.monotonic() - shown_at >= 1.0:
                                student_view.show("MONITOR LIVE (provisional): " + "; ".join(
                                    format_live_value(key, value) for key, value in latest.items()))
                                shown_at = time.monotonic()
                            time.sleep(0.05)
                    finally:
                        # Always attempt to disable every registered monitor
                        # while the service is still reachable.
                        for key in requested["monitor"]:
                            if key not in monitor_acks:
                                continue
                            name = selected[key][0]
                            try:
                                control.sendall(("UNMONITOR SIGNAL " + name + "\n").encode("utf-8"))
                                answer = replies.line()
                                if answer != "OK UNMONITOR 1":
                                    monitor_failures.append("UNMONITOR_NOT_ACKNOWLEDGED " + key +
                                                            ": " + answer[:150])
                                else:
                                    unmonitor_acks.add(key)
                                    student_view.show("UNMONITOR ACK " + key)
                            except (OSError, ProtocolError) as exc:
                                monitor_failures.append("UNMONITOR_FAILED " + key + ": " + str(exc))
                        monitor_stopped_at = time.monotonic()
                elif "trace" in features and "force" not in features:
                    trace_keys = requested["trace"]
                    selected_trace = {key: selected[key] for key in trace_keys}
                    for key in trace_keys:
                        name = selected[key][0]
                        control.sendall(("TRACE " + name + " 1 1\n").encode("utf-8"))
                        replies.trace_ack()
                        events["trace_ack_" + key] = time.monotonic()
                        student_view.show("TRACE ACK " + key)
                    last_ack = max(events["trace_ack_" + key] for key in trace_keys)
                    capture.live_preview.arm(selected_trace, subset_plans["trace"], last_ack)
                    student_view.show("TRACE live UDP preview armed; provisional")
                    if "value" in features:
                        combined_udp_ready = wait_for_combined_udp(
                            capture, selected_trace, subset_plans["trace"], last_ack, process)
                        student_view.show("Combined post-ACK UDP before VALUE: " +
                                          ("OBSERVED" if combined_udp_ready else "NOT_OBSERVED"))
                if "value" in features and "monitor" not in features:
                    if "force" in features:
                        value_checks, value_failures = i12_request_user_values(
                            replies, control, requested["value"], selected, events,
                            student_view, force_expected)
                    else:
                        value_checks, value_failures = i11_request_values(
                            replies, control, requested["value"], selected, events, student_view)
                if "trace" in features and not ({"monitor", "force"} & features):
                    # No later phase will disable TRACE in this branch. Retain the
                    # TRACE/VALUE ordering and stop before the owned runtime exits.
                    i11_finish_trace_without_monitor_or_force(
                        capture, process, control, replies, selected, requested["trace"],
                        student_view, t0, plan["duration_s"])
                    trace_stopped_at = time.monotonic()
                # FORCE is deliberately maintained through all requested
                # TRACE, VALUE and MONITOR observation phases. Release only
                # when each phase is complete, before the owned launcher exits.
                if "force" in features:
                        # Release registered FORCE values after all requested observations.
                        # Exceptional paths retry pending UNFORCE without claiming restore.
                        for key in reversed(force_keys):
                            canonical = selected[key][0]
                            signal_name = key.split(".", 1)[1]
                            control.sendall(("UNFORCE " + canonical + "\n").encode("utf-8"))
                            ack = replies.line()
                            if ack != "OK UNFORCE 1":
                                raise ProtocolError("UNFORCE_NOT_UNIQUE " + key + ": " + ack[:150])
                            force_state["unforce_acks"].append(key)
                            student_view.show("UNFORCE ACK " + key + " (restoration not yet verified)")
                            baseline = SIGNAL_CATALOG[signal_name]["expected"][0]
                            ok, restored = i12_observe_value(
                                replies, control, canonical, signal_name, baseline, process)
                            force_state["observed_after_unforce"][key] = restored
                            i12_force_log(evidence, force_state)
                            if not ok:
                                raise ProtocolError("UNFORCE_RESTORATION_NOT_OBSERVED " + key)
                            pending_unforce.discard(key)
                            student_view.show("UNFORCE RESTORATION VERIFIED " + key)
                        force_state["restoration_verified"] = True
                        force_state["status"] = "FORCE_EFFECT_DEMONSTRATED_ONLY"
                        i12_force_log(evidence, force_state)
                break
            except (OSError, ProtocolError, json.JSONDecodeError, ValueError) as exc:
                if "force" in features:
                    force_state["failures"].append("FORCE_SESSION_ERROR: " + str(exc))
                    force_state["status"] = "NO_PASS"
                    i12_force_log(evidence, force_state)
                # A partial MONITOR registration must be undone before the
                # caller tears down this owned launcher, whenever possible.
                if "monitor" in features and selected is not None and control is not None:
                    for key in requested["monitor"]:
                        if key not in monitor_acks or key in unmonitor_acks:
                            continue
                        try:
                            control.sendall(("UNMONITOR SIGNAL " + selected[key][0] + "\n").encode("utf-8"))
                            if replies.line() == "OK UNMONITOR 1":
                                unmonitor_acks.add(key)
                                student_view.show("UNMONITOR ACK " + key + " (error path)")
                            else:
                                monitor_failures.append("UNMONITOR_NOT_ACKNOWLEDGED " + key)
                        except (OSError, ProtocolError) as cleanup_exc:
                            monitor_failures.append("UNMONITOR_ERROR_PATH " + key + ": " + str(cleanup_exc))
                if "force" in features and pending_unforce and selected is not None and control is not None:
                    for key in sorted(pending_unforce):
                        try:
                            control.sendall(("UNFORCE " + selected[key][0] + "\n").encode("utf-8"))
                            answer = replies.line()
                            if answer == "OK UNFORCE 1":
                                if key not in force_state["unforce_acks"]:
                                    force_state["unforce_acks"].append(key)
                                pending_unforce.discard(key)
                                student_view.show("UNFORCE ACK " + key + " (error path)")
                            else:
                                force_state["failures"].append("UNFORCE_NOT_ACKNOWLEDGED " + key)
                        except (OSError, ProtocolError) as cleanup_exc:
                            force_state["failures"].append("UNFORCE_ERROR_PATH " + key + ": " + str(cleanup_exc))
                    i12_force_log(evidence, force_state)
                discovery_failure = ("TCP_DISCOVER_OR_MONITOR_FAILED: " if "monitor" in features
                                     else "TCP_DISCOVER_OR_TRACE_FAILED: ") + str(exc)
                break
        if selected is None and discovery_failure is None:
            discovery_failure = "SELECTED_SIGNALS_NOT_DISCOVERED_BEFORE_LAUNCHER_EXIT"
        if discovery_failure is not None:
            value_failures.append(discovery_failure)
            if "force" in features:
                force_state["status"] = "NO_PASS"
                force_state["failures"].append(discovery_failure)
                i12_force_log(evidence, force_state)
        if control is not None:
            try:
                control.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            control.close()
            control = None
        # The launcher may return RC=14 or RC=15 on known shutdown anomalies.
        launcher_rc = process.wait()
        log_thread.join()
        if udp_thread is not None:
            udp_thread.join()
        trace_result = None
        if "trace" in features:
            trace_capture = (I11ScopedCapture(capture, end=trace_stopped_at)
                             if "monitor" in features or "force" in features else capture)
            trace_selected = {key: selected[key] for key in requested["trace"]} if selected else None
            if "force" in features:
                force_trace_result = i12_observe_udp_phase(
                    capture, trace_selected, subset_plans["trace"],
                    trace_started_at, trace_stopped_at,
                    {key: force_expected[key] for key in requested["trace"]
                     if key in force_expected}, "TRACE")
                trace_result = force_trace_result
                force_state["trace_observation"] = force_trace_result
                i12_force_log(evidence, force_state)
            else:
                trace_result = build_result(trace_capture, trace_selected, t0, events, launcher_rc,
                                            runs_root, subset_plans["trace"])
                if not ({"monitor", "force"} & features):
                    trace_result["trace_off"] = ("ACKNOWLEDGED" if trace_stopped_at is not None
                                                 else "NOT_VERIFIED")
        h4_info, h4_failures = check_value_original_h4_evidence(capture, launcher_rc, runs_root, plan)
        monitor_result = None
        if "monitor" in features:
            monitor_capture = (I11ScopedCapture(capture, start=monitor_started_at)
                               if "trace" in features else capture)
            monitor_selected = {key: selected[key] for key in requested["monitor"]} if selected else None
            if "force" in features:
                monitor_forced = {key: force_expected[key] for key in requested["monitor"]
                                  if key in force_expected}
                force_monitor_result = i12_observe_udp_phase(
                    capture, monitor_selected, subset_plans["monitor"],
                    monitor_started_at, monitor_stopped_at, monitor_forced,
                    "MONITOR", late_grace=MONITOR_LATE_GRACE_S)
                monitor_result = {
                    "status": force_monitor_result["status"],
                    "monitor_ack_count": len(monitor_acks),
                    "unmonitor_ack_count": len(unmonitor_acks),
                    "samples_by_signal": force_monitor_result["counts"],
                    "last_observed_values": force_monitor_result["last_values"],
                    "period_accuracy_validated": False,
                    "source_disambiguation": "UDP_SOURCE_UNTAGGED;PHASE_SEPARATED",
                    "reason": (force_monitor_result["reason"] or []) + monitor_failures or None,
                }
                if len(monitor_acks) != len(requested["monitor"]) or len(unmonitor_acks) != len(requested["monitor"]):
                    monitor_result["reason"] = (monitor_result["reason"] or []) + ["MONITOR_ACKS_INCOMPLETE"]
                if monitor_result["reason"]:
                    monitor_result["status"] = "NO_PASS"
                force_state["monitor_observation"] = monitor_result
                i12_force_log(evidence, force_state)
            else:
                monitor_result = validate_monitor_samples(
                    monitor_capture, monitor_selected, subset_plans["monitor"],
                    monitor_started_at, monitor_stopped_at,
                    monitor_acks, unmonitor_acks, monitor_failures,
                    trace_preceded=("trace" in features))
            monitor_result["period_ms"] = args.monitor_period_ms
            if args.operation == "monitor":
                failures = list(h4_failures) + list(value_failures) + list(monitor_result["reason"] or [])
                status = {
                    "overall_status": "FUNCTIONAL_PASS_ONLY" if not failures else "NO_PASS",
                    "trace_status": "NOT_REQUESTED", "value_status": "NOT_REQUESTED",
                    "crosscheck_status": "NOT_REQUESTED", "reason": failures or None,
                }
            elif is_mixed:
                status = i11_mixed_status(
                    features, trace_result, value_checks, requested["value"],
                    value_failures, h4_failures, monitor_result)
            else:
                status = i11_combined_monitor_status(
                    features, trace_result, value_checks, required, value_failures,
                    h4_failures, combined_udp_ready, monitor_result)
        elif is_mixed:
            status = i11_mixed_status(
                features, trace_result, value_checks, requested["value"],
                value_failures, h4_failures, None)
        else:
            status = i10_result_status(trace_result, value_checks, required, value_failures,
                                       h4_failures, combined_udp_ready, args.operation)
        if "force" in features:
            # Never convert a native H4 scientific FAIL into H4 PASS; the
            # debug experiment is a distinct, explicitly named result.
            scientific_status = dict(status)
            force_failures = list(force_state["failures"])
            force_ok = (force_state["status"] == "FORCE_EFFECT_DEMONSTRATED_ONLY"
                        and force_state["restoration_verified"]
                        and not pending_unforce and not force_failures)
            # Unexpected transport failures still invalidate the demonstration.
            auxiliary_failures = list(value_failures) + list(monitor_failures)
            if discovery_failure:
                auxiliary_failures.append(discovery_failure)
            if monitor_result is not None and monitor_result["status"] != "FORCE_MONITOR_OBSERVED_ONLY":
                auxiliary_failures.extend(monitor_result.get("reason") or ["FORCE_MONITOR_NOT_OBSERVED"])
            if "trace" in features and (trace_result is None or
                                        trace_result["status"] != "FORCE_TRACE_OBSERVED_ONLY"):
                auxiliary_failures.extend((trace_result or {}).get("reason") or ["FORCE_TRACE_NOT_OBSERVED"])
            if "value" in features and (set(value_checks) != set(requested["value"]) or
                                        any(entry.get("status") not in ("PASS", "FORCE_VALUE_OBSERVED_ONLY")
                                            for entry in value_checks.values())):
                auxiliary_failures.append("FORCE_USER_VALUE_NOT_OBSERVED")
            if "value" in features:
                force_state["value_observation"] = value_checks
                i12_force_log(evidence, force_state)
            status = {
                "overall_status": ("FORCE_EFFECT_DEMONSTRATED_ONLY" if force_ok and
                                   not auxiliary_failures else "NO_PASS"),
                "trace_status": ("FORCE_TRACE_OBSERVED_ONLY" if "trace" in features and
                                  trace_result is not None and
                                  trace_result["status"] == "FORCE_TRACE_OBSERVED_ONLY" else
                                  "NO_PASS" if "trace" in features else "NOT_REQUESTED"),
                "value_status": ("FORCE_VALUE_OBSERVED_ONLY" if "value" in features and
                                  set(value_checks) == set(requested["value"]) and
                                  not value_failures and
                                  all(e.get("status") in ("PASS", "FORCE_VALUE_OBSERVED_ONLY")
                                      for e in value_checks.values()) else
                                  "NO_PASS" if "value" in features else "NOT_REQUESTED"),
                "crosscheck_status": scientific_status["crosscheck_status"],
                "reason": (force_failures + auxiliary_failures) or None,
            }
        result = {
            "i10_schema_version": 1,
            "version": VERSION, "operation": args.operation,
            **({"per_signal_operations": args.per_signal_operations} if is_mixed else {}),
            "trace_plan": plan, "trace_plan_id": trace_plan_id(plan),
            "required_pairs": list(required),
            "discovered_signals": ({k: {"name": v[0], "id": v[1]}
                                    for k, v in selected.items()} if selected else {}),
            "trace_result": trace_result, "value_checks": value_checks,
            **({"force_result": force_state,
                "original_h4_scientific_status": scientific_status}
               if "force" in features else {}),
            **({"monitor_result": monitor_result} if monitor_result is not None else {}),
            "value_failures": value_failures,
            "combined_udp_ready_before_value": (combined_udp_ready
                                               if {"trace", "value"} <= features else None),
            "original_h4_evidence": h4_info,
            "trace_value_same_cycle_synchronized": False,
            "value_dynamic_semantics_validated": False,
            **status,
        }
        if monitor_result is not None:
            student_view.show("MONITOR result=" + monitor_result["status"] +
                              "; MONITOR ACKs=" + str(monitor_result["monitor_ack_count"]) +
                              "; UNMONITOR ACKs=" + str(monitor_result["unmonitor_ack_count"]) +
                              "; samples=" + str(monitor_result["samples_by_signal"]))
        student_view.show("TRACE result=" + status["trace_status"] +
                          "; VALUE result=" + status["value_status"] +
                          "; CROSSCHECK=" + status["crosscheck_status"])
        student_view.show(("CONTROL DIAGNOSTIC (not final): " if "force" in features
                           else "CONTROL DIAGNOSTIC: ") + status["overall_status"] +
                          ("; reasons=" + str(status["reason"]) if status["reason"] else ""))
        (evidence / I10_EVIDENCE_NAME).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return 0 if status["overall_status"] in (
            "FUNCTIONAL_PASS_ONLY", "FORCE_EFFECT_DEMONSTRATED_ONLY") else 1
    finally:
        # A failed UNFORCE ACK never proves restoration. Cleanup is constrained
        # to the pinned private process group and always audited post-exit.
        if "force" in features:
            if pending_unforce:
                for key in sorted(pending_unforce):
                    if selected is None or control is None or process is None or process.poll() is not None:
                        force_state["failures"].append("UNFORCE_UNAVAILABLE " + key)
                        continue
                    try:
                        control.sendall(("UNFORCE " + selected[key][0] + "\n").encode("utf-8"))
                        answer = replies.line()
                        if answer == "OK UNFORCE 1":
                            if key not in force_state["unforce_acks"]:
                                force_state["unforce_acks"].append(key)
                            student_view.show("UNFORCE ACK " + key + " (exceptional closeout, unverified)")
                        else:
                            force_state["failures"].append("UNFORCE_ACK_ERROR " + key + ": " + answer[:150])
                    except (OSError, ProtocolError, ValueError) as cleanup_exc:
                        force_state["failures"].append("UNFORCE_ERROR " + key + ": " + str(cleanup_exc))
            if control is not None:
                try:
                    control.close()
                except OSError as exc:
                    force_state["failures"].append("CONTROL_CLOSE_ERROR " + str(exc))
                control = None
            if udp_sock is not None:
                udp_sock.close()
                udp_sock = None
            # Ensure the passive ports probe sees neither of our own sockets.
            if udp_thread is not None and udp_thread.is_alive():
                udp_thread.join(timeout=2.0)
            if log_thread is not None and log_thread.is_alive():
                log_thread.join(timeout=2.0)
            closeout = i12_shutdown_and_audit_owned_session(process, force_private_session)
            force_state["private_session_closeout"] = closeout
            force_state["restoration_status"] = (
                "VERIFIED" if force_state["restoration_verified"] and not pending_unforce
                else "NOT_REQUIRED_NO_FORCE_ATTEMPT" if not force_state["attempted"]
                else "RESTORATION_UNVERIFIED")
            if force_state["restoration_status"] == "RESTORATION_UNVERIFIED":
                force_state["restoration_verified"] = False
                force_state["status"] = "RESTORATION_UNVERIFIED"
                force_state["failures"].append("RESTORATION_UNVERIFIED")
            elif force_state["restoration_status"] == "NOT_REQUIRED_NO_FORCE_ATTEMPT":
                force_state["status"] = "NO_PASS"
            if closeout["status"] != "CLEAN":
                force_state["failures"].append("PRIVATE_SESSION_CLOSEOUT_" + closeout["status"])
                if force_state["status"] == "FORCE_EFFECT_DEMONSTRATED_ONLY":
                    force_state["status"] = "NO_PASS"
            i12_force_log(evidence, force_state)
            student_view.show("I12 PRIVATE CLOSEOUT: " + closeout["status"] +
                              "; RESTORATION: " + force_state["restoration_status"])
            # The result is initially assembled before final OS closeout. Fix
            # it durably if audit finds a failure; the caller must get RC 1.
            if result is not None:
                result["force_result"] = force_state
                if force_state["status"] != "FORCE_EFFECT_DEMONSTRATED_ONLY" or closeout["status"] != "CLEAN":
                    result["overall_status"] = "NO_PASS"
                    result["reason"] = list(dict.fromkeys(
                        (result.get("reason") or []) + force_state["failures"])) or ["FORCE_CLOSEOUT_UNVERIFIED"]
                (evidence / I10_EVIDENCE_NAME).write_text(
                    json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        # For NON-FORCE, close the owned sockets and threads BEFORE auditing
        # process-group membership and the exclusive loopback ports.
        if control is not None:
            control.close()
        if udp_sock is not None:
            udp_sock.close()
        if log_thread is not None and log_thread.is_alive():
            log_thread.join(timeout=2.0)
        if udp_thread is not None and udp_thread.is_alive():
            udp_thread.join(timeout=2.0)
        if "force" not in features:
            if native_owned_session is None and process is not None:
                # No owner proof: do not report a clean closeout; try the
                # historical narrowly scoped fallback for a still-live leader.
                stop_owned_launcher_if_running(process)
            closeout = i12_finalize_nonforce_closeout(
                evidence, result, student_view, process, native_owned_session)
        student_view.close()
        if result is not None and result["overall_status"] == "NO_PASS":
            return 1


def i11_choose_guided_per_signal(advanced_sources=False):
    """Choose count, distinct signals and operations. DDB1 default with no source prompts.

    All prompts occur before suite checks, launcher, socket or evidence writes.
    """
    if not sys.stdin.isatty():
        raise ValueError("Guided per-signal selection requires an interactive terminal")
    while True:
        count = _guided_select_count()
        if count is None:
            return None
        names = _guided_select_unique_names(count)
        if names is None:
            return None
        confirmed = _guided_confirm_names(names)
        if confirmed is None:
            return None
        if confirmed:
            break
        print(" Signal selection not confirmed; restart signal selection.\n")
    print(" FORCE is available only on DDB1; FileWriter observation requires --advanced-sources.")
    operations = {}
    for name in names:
        operation = i10_choose_operation(signal_name=name)
        if operation is None:
            return None
        operations[name] = operation
    if advanced_sources:
        print(" ADVANCED OBSERVATION: FileWriter is available for TRACE/VALUE/MONITOR only.")
        while True:
            sources = _guided_select_sources(names)
            if sources is None:
                return None
            target, selections = _guided_build_selections(names, sources)
            if any("force" in i11_features(operations[name]) and sources[name] != "DDB1"
                   for name in names):
                print(" FORCE is supported only on DDB1. Choose sources again.\n")
                continue
            break
    else:
        # Deliberately no per-signal source prompt in the standard student flow.
        sources = {name: "DDB1" for name in names}
        target, selections = _guided_build_selections(names, sources)
        print("\n Standard mode: all signals use DDB1 automatically.")
        print(" FileWriter binary recording and validation remain unchanged.")
    while True:
        _guided_header("Review operation and source for each signal:")
        for name in names:
            display = " + ".join(x.upper() for x in I11_FEATURES
                                 if x in i11_features(operations[name]))
            print("   " + name + " : " + display + " @ " + sources[name])
        print("   FORCE target: DDB1 only; no direct FORCE on FileWriter")
        print("   0 - Cancel, do not start MARTe2")
        confirmed = _guided_confirm(" Confirm signal operations and sources? [y/N]: ")
        if confirmed is None:
            return None
        if confirmed:
            plan = make_trace_plan(target, "MINIMAL", "concise", DEFAULT_DURATION, selections)
            i11_mixed_scopes(plan, operations)
            force_values = {}
            for name in names:
                if "force" not in i11_features(operations[name]):
                    continue
                if name not in I12_FORCE_SUPPORTED:
                    raise ValueError("FORCE for " + name +
                                     " unsupported in I12.R0; choose SentinelScalarA/B")
                baseline = SIGNAL_CATALOG[name]["expected"][0]
                while True:
                    try:
                        chosen_value = input(" FORCE value for " + name + " [uint32, != " +
                                             str(baseline) + "]: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        return None
                    if chosen_value == "":
                        print(" Explicit FORCE value required; 0 is a valid value.")
                        continue
                    try:
                        parsed = i12_parse_force_value(chosen_value)
                        if parsed == baseline:
                            raise ValueError("FORCE value must differ from baseline")
                    except ValueError as exc:
                        print(" Invalid FORCE value: " + str(exc))
                        continue
                    force_values[name] = chosen_value
                    break
            return target, selections, operations, force_values
        print(" Plan not confirmed; showing summary again. Use 0 to cancel.\n")


def i10_choose_operation(signal_name=None):
    """Student menu sorted by combination size, then TRACE, VALUE, MONITOR."""
    if not sys.stdin.isatty():
        raise ValueError("Interactive operation selection requires a terminal")
    print("\n" + "=" * 60)
    print(" MARTe Debug ACTIVE - " + I12_UX_VERSION + " - Student Console")
    print("=" * 60)
    if signal_name is not None:
        print(" Select operation for " + signal_name + ":")
    force_unavailable = (signal_name is not None and
                         signal_name not in I12_FORCE_SUPPORTED)
    for number, operation, features in I11_MENU:
        display = " + ".join(op.upper() for op in features)
        suffix = " [default]" if operation == "combined" else ""
        if force_unavailable and "force" in features:
            suffix += " [not available for this signal]"
        print(" " + str(number) + " - " + display + suffix)
    print(" 0 - Exit")
    options = {str(n): op for n, op, _ in I11_MENU}
    unsupported = {str(n) for n, _, features in I11_MENU
                   if force_unavailable and "force" in features}
    while True:
        try:
            choice = input(" Operation [5]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n Cancelled. MARTe2 was not started.")
            return None
        if choice in ("0", "q"):
            return None
        if choice == "":
            return "combined"
        if choice in unsupported:
            print(" FORCE is available only for SentinelScalarA and SentinelScalarB."
                  " Choose an operation without FORCE for this signal.")
            continue
        if choice in options:
            return options[choice]
        print(" Invalid operation. Use a displayed number from 1-15, or 0 to exit.")


def i10_confirm(plan, operation, monitor_period_ms=500, per_signal_operations=None, force_values=None):
    """Explicit yes required after every guided selection, including repeated runs."""
    if not sys.stdin.isatty():
        raise ValueError("Confirmation requires a terminal")
    required = check_trace_plan(plan)
    print("\n" + "=" * 60)
    print(" " + I12_UX_VERSION + " - PRE-RUN REVIEW (no process started)")
    print("=" * 60)
    if operation == "per_signal":
        features, _, _ = i11_mixed_scopes(plan, per_signal_operations)
        print(" Operation:  PER SIGNAL (one MARTe2 run)")
        print(" Signals / selected operations / sources:")
        for key in required:
            source, name = key.split(".", 1)
            display = " + ".join(op.upper() for op in I11_FEATURES
                                 if op in i11_features(per_signal_operations[name]))
            print("   - " + SOURCE_NAMES[source] + " / " + name + " : " + display)
        if "force" in features:
            for name, value in per_signal_operations.items():
                if "force" in i11_features(value):
                    print(" FORCE " + name + " = " + str((force_values or {}).get(name, "NOT_SET")))
            print(" ACTIVE final verdict: H4_ACTIVE_PASS / H4_ACTIVE_FAIL (functional, semantic, integrity and closeout checks).")
    else:
        features = i11_features(operation)
        print(" Operation:  " + " + ".join(op.upper() for op in I11_FEATURES if op in features))
        print(" Signals and source assignments:")
        for key in required:
            source, signal = key.split(".", 1)
            print("   - " + SOURCE_NAMES[source] + " / " + signal)
    print(" Pairs:      " + str(len(required)))
    print(" Profile:    " + plan["profile"])
    print(" Display:    " + plan["view"].upper() +
          " (full launcher output retained in logs in either view)")
    print(" Duration:   " + str(plan["duration_s"]) + " seconds")
    if "monitor" in features:
        print(" MONITOR period: " + str(monitor_period_ms) + " ms")
    print(" Private S03-H4 academic scope only; no REAL/CODAC/Golden target.")
    if operation == "value":
        print(" No TRACE requests, UDP receiver or ACK are required in VALUE-only mode.")
    elif operation == "trace":
        print(" No VALUE requests are issued in TRACE-only mode.")
    elif operation == "monitor":
        print(" MONITOR samples are received over UDP; UNMONITOR is sent before run end.")
        print(" No TRACE or VALUE commands are issued; sample period is not RT-certified.")
    elif operation in I11_WITH_MONITOR or (operation == "per_signal" and "monitor" in features):
        print(" Separate protocol phases in ONE run; no simultaneous TRACE/MONITOR claim.")
        print(" TRACE OFF acknowledged before MONITOR when both selected.")
        print(" UDP has no origin tag; MONITOR packet origin cannot be proven.")
        print(" UNMONITOR ACK is mandatory; period accuracy is not RT-certified.")
        if "value" in features:
            print(" SAME_CYCLE=NOT_VERIFIED: VALUE and UDP are not cycle-synchronized.")
    else:
        print(" SAME_CYCLE=NOT_VERIFIED: TRACE and VALUE are not cycle-synchronized.")
    if any(key.endswith(".Counter") or key.endswith(".Time") for key in required):
        print(" Counter/Time: dynamic format and transport only, NOT semantic comparison.")
    print(" Timing is not qualified as a real-time performance measurement.")
    print(" Known shutdown errors remain visible; owned-session closeout is audited.")
    try:
        ok = input(" Start ONE academic H4 session? [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ok == "y"


def i10_show_result(evidence_dir):
    """Display existing I10 evidence without changing its schema or scientific gates."""
    path = safe_directory(evidence_dir) / I10_EVIDENCE_NAME
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_RESULT_JSON_BYTES:
        raise ValueError("Missing/unsafe I10 result evidence")
    obj = json.loads(path.read_text(encoding="utf-8"))
    if obj.get("i10_schema_version") != 1 or obj.get("version") != VERSION:
        raise ValueError("Wrong I10 result evidence version")
    if obj.get("trace_plan_id") != trace_plan_id(obj["trace_plan"]):
        raise ValueError("Wrong I10 result plan identity")
    if obj["operation"] == "per_signal":
        features, _, _ = i11_mixed_scopes(obj["trace_plan"], obj.get("per_signal_operations"))
    else:
        features = i11_features(obj["operation"])
    info = obj["original_h4_evidence"]
    print("\n" + "=" * 60)
    print(" " + I12_UX_VERSION + " - Verified evidence summary")
    print("=" * 60)
    print(" Operation:            " + (
        "PER SIGNAL" if obj["operation"] == "per_signal" else
        " + ".join(op.upper() for op in I11_FEATURES if op in features)
        if obj["operation"] in I11_WITH_MONITOR else obj["operation"].upper()))
    if obj["operation"] == "per_signal":
        for name in SIGNAL_CATALOG:
            if name in obj["per_signal_operations"]:
                chosen = i11_features(obj["per_signal_operations"][name])
                print("   " + name + " -> " +
                      " + ".join(op.upper() for op in I11_FEATURES if op in chosen))
    print(" Overall functional:   " + obj["overall_status"])
    if "force" in features:
        f = obj.get("force_result") or {}
        print(" FORCE demonstration: " + str(f.get("status", "NOT_VERIFIED")))
        print(" FORCE ACKs / UNFORCE ACKs: " + str(len(f.get("force_acks", []))) +
              " / " + str(len(f.get("unforce_acks", []))))
        print(" FORCE restoration:   " + str(f.get("restoration_verified", False)))
        print(" Original H4 scientific status: " + str(
            (obj.get("original_h4_scientific_status") or {}).get("overall_status", "NOT_VERIFIED")))
        print(" FORCE is NOT an H4 scientific PASS, nor an RT timing qualification.")
    print(" TRACE:                " + obj["trace_status"])
    print(" VALUE:                " + obj["value_status"])
    print(" TRACE/VALUE crosscheck: " + obj["crosscheck_status"])
    for key, entry in obj["value_checks"].items():
        print(" VALUE " + key + " = " + str(entry["values"]) + " - " + str(entry.get("verification") or entry.get("status") or "NOT_VERIFIED"))
    print(" H4 validator:         " + info.get("validation_result", "NOT_VERIFIED"))
    print(" Baseline invariance:  " + info.get("baseline_status", "NOT_VERIFIED"))
    print(" TIMING_STATUS=" + info.get("timing_status", "NOT_VERIFIED"))
    print(" MEASUREMENT_ELIGIBILITY=" + info.get("measurement_eligibility", "NOT_VERIFIED"))
    print(" Real-time performance qualification: NOT_VALIDATED")
    if {"trace", "value"} <= features:
        print(" SAME_CYCLE=NOT_VERIFIED; TRACE and VALUE may sample different cycles")
    if "monitor" in features:
        m = obj.get("monitor_result") or {}
        print(" MONITOR:              " + str(m.get("status", "NOT_VERIFIED")))
        print(" Period (ms):          " + str(m.get("period_ms", "NOT_VERIFIED")))
        print(" MONITOR / UNMONITOR:  " + str(m.get("monitor_ack_count", 0)) +
              " / " + str(m.get("unmonitor_ack_count", 0)))
        print(" Samples per signal:   " + str(m.get("samples_by_signal", {})))
        print(" Sampling period precision: NOT_VALIDATED")
        print(" UDP origin:           " + str(m.get("source_disambiguation", "NOT_VERIFIED")))
        if "trace" in features:
            print(" TRACE/MONITOR: PHASE_SEPARATED; NOT SIMULTANEOUS")
    if any(k.endswith(".Counter") or k.endswith(".Time") for k in obj["required_pairs"]):
        print(" Counter/Time: DYNAMIC_FORMAT/TRANSPORT_ONLY; no exact semantic comparison")
    closeout_info = ((obj.get("force_result") or {}).get("private_session_closeout")
                     if "force" in features else obj.get("private_session_closeout")) or {}
    print(" Private session closeout: " + str(closeout_info.get("status", "NOT_VERIFIED")))
    validation = info.get("validation_result", "NOT_VERIFIED")
    if validation == "PASS_KNOWN_SHUTDOWN_ANOMALY":
        print(" Shutdown: KNOWN ANOMALY DOCUMENTED - consult raw launcher log")
    else:
        print(" Shutdown: see original validator and raw launcher log (not silently cleared)")
    if obj["reason"]:
        print(" NO_PASS reasons: " + str(obj["reason"]))
    if obj.get("value_failures"):
        print(" VALUE failures: " + str(obj["value_failures"]))
    print(" Evidence directory:  " + str(evidence_dir))
    print(" I10 evidence:        " + str(path))
    for name in ("student_trace.log", "verbose_view.log", "launcher_console.log"):
        candidate = path.parent / name
        print(" " + name + ": " + (str(candidate) if candidate.is_file() and not candidate.is_symlink()
                                            else "NOT_AVAILABLE"))
    print(" Original H4 run:     " + str(info.get("run_dir") or "NOT_AVAILABLE"))
    print("=" * 60)
    return obj


def choose_monitor_period_interactively():
    """Only fixed safe student periods; no free-form, zero or extreme polling."""
    print("\n Select MONITOR polling period:")
    print(" 1 - 100 ms")
    print(" 2 - 250 ms")
    print(" 3 - 500 ms [default]")
    print(" 4 - 1000 ms")
    print(" 0 - Cancel before starting MARTe2")
    choices = {"1": 100, "2": 250, "3": 500, "4": 1000, "": 500}
    while True:
        try:
            value = input(" Monitor period [3]: ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if value == "0":
            return None
        if value in choices:
            return choices[value]
        print(" Invalid period; select 1, 2, 3, 4 or 0.")




# R1.7 student integration layer. The authenticated I12.R1.4.1 trial remains
# a separate unchanged artifact; its two-smoke restriction is NOT inherited.
# The single-session native owner below remains subject to confirmation,
# authenticated R5.2 components, supported targets and verified closeout.

def private_r13_suite_path():
    return Path.home() / "marte-active-r13-installed-preview"


def require_portable_install_path(path, error_key):
    """Enforce the documented F02 ASCII path set for both runtime profiles."""
    allowed = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ._-/")
    if any(char not in allowed for char in str(path)):
        raise ValueError(error_key)


def i12_private_r13_runtime_layout(suite):
    """Fail-closed private R13 admission using the exact trial's authenticated identities."""
    if not sys.platform.startswith("linux") or os.geteuid() == 0:
        raise ValueError("R13_PRIVATE_REQUIRES_NONROOT_LINUX")
    suite = safe_directory(suite)
    # Use the selected install prefix, not a developer's fixed home-directory name.
    # The private-pilot protection is preserved by owner, mode and SHA-256 checks.
    require_portable_install_path(suite, "R13_PRIVATE_SUITE_PATH_NOT_PORTABLE")
    mode = suite.stat()
    if mode.st_uid != os.getuid() or mode.st_mode & 0o077:
        raise ValueError("R13_PRIVATE_SUITE_NOT_PRIVATE_USER_OWNED")
    runs = installed_runs_root(suite)
    # The authenticated installer registration defines the results location.
    require_portable_install_path(runs, "R13_PRIVATE_RESULTS_PATH_NOT_PORTABLE")
    bundled_runtime_env(suite, runs)
    results = {}
    for name, (relative, expected_hash) in R13_PRIVATE_PINS.items():
        path = suite / relative
        if (not path.is_file() or path.is_symlink() or
                any(item.is_symlink() for item in path.parents)):
            raise ValueError("R13_PRIVATE_" + name.upper() + "_MISSING_OR_UNSAFE")
        actual = sha256(path)
        if actual != expected_hash:
            raise ValueError("R13_PRIVATE_" + name.upper() + "_SHA256_MISMATCH")
        results[name] = {"relative_path": relative, "sha256": actual,
                         "status": "MATCHES_R13_PRIVATE_TRIAL"}
    if not i12_tcp_and_udp_ports_clear():
        raise ValueError("R13_PRIVATE_TCP_UDP_PORTS_OCCUPIED")
    return {"suite_root": str(suite), "runs_root": str(runs),
            "references": results, "interactive_one_run_available": True,
            "force_interactive_available": True,
            "runtime_qualification": "R13_PRIVATE_PILOT_NOT_FULL_R1_8_QUALIFICATION"}


def i12_runtime_layout_for_args(args):
    profile = getattr(args, "runtime_profile", "r52")
    if profile == "r13-private":
        return i12_private_r13_runtime_layout(args.suite_root)
    if profile == "r52":
        return i12_student_runtime_layout(args.suite_root)
    raise ValueError("UNSUPPORTED_NATIVE_RUNTIME_PROFILE")


def i12_launcher_expected_hash(args):
    profile = getattr(args, "runtime_profile", "r52")
    if profile == "r13-private":
        return R13_PRIVATE_PINS["launcher"][1]
    if profile == "r52":
        return R52_LAUNCHER_SHA256
    raise ValueError("UNSUPPORTED_NATIVE_RUNTIME_PROFILE")


def i12_student_runtime_layout(suite):
    """READ-ONLY verification of expected R5.2 layout and pinned native files.

    The R5.2 wrapper's space-safe loader setup must not be overwritten with R4.
    This is a compatibility preflight, NOT runtime qualification or authorization.
    """
    suite = safe_directory(suite)
    # Match the existing F02 installer/launcher policy for a portable prefix.
    require_portable_install_path(suite, "F02_SUITE_PATH_MUST_BE_ASCII_AND_PORTABLE")
    if not (suite / "benchmark.py").is_file() or (suite / "benchmark.py").is_symlink():
        raise ValueError("R52_INSTALLED_SUITE_BENCHMARK_MISSING_OR_UNSAFE")
    runs_root = installed_runs_root(suite)
    require_portable_install_path(runs_root, "F02_RESULTS_PATH_MUST_BE_ASCII_AND_PORTABLE")
    # All required native files are checked but never loaded in this preflight.
    bundled_runtime_env(suite, runs_root)
    paths = {
        "launcher": (suite / "launcher" / "marte_benchmark_launcher_s03h4.sh", R52_LAUNCHER_SHA256),
        "wrapper": (suite / "launcher" / "h4_marte_app_wrapper.sh", R52_WRAPPER_SHA256),
        "debugservice": (suite / "runtime" / "marte-debug" / "Build" / "x86-linux" /
                         "Components" / "Interfaces" / "DebugService" / "libDebugService.so",
                         R52_DEBUGSERVICE_REFERENCE_SHA256),
    }
    results = {}
    for name, (candidate, expected) in paths.items():
        if candidate.is_symlink() or not candidate.is_file() or any(
                parent.is_symlink() for parent in candidate.parents):
            raise ValueError("R52_" + name.upper() + "_MISSING_OR_UNSAFE")
        actual = sha256(candidate)
        if actual != expected:
            raise ValueError("R52_" + name.upper() + "_SHA256_MISMATCH")
        results[name] = {"relative_path": str(candidate.relative_to(suite)),
                         "sha256": actual, "status": "MATCHES_REFERENCE"}
    # Hash checks do not qualify live native behavior. They permit an
    # explicitly confirmed local session using the existing owner engine,
    # but no general native compatibility or student release is asserted.
    return {"suite_root": str(suite), "runs_root": str(runs_root),
            "references": results, "interactive_one_run_available": True,
            "force_interactive_available": True,
            "runtime_qualification": "NOT_YET_VERIFIED_ON_R52_IN_THIS_SESSION"}


def i12_student_assert_real_runtime_admission(args):
    """Admit one confirmed foreground run against the pinned R5.2 install.

    This deliberately does not contain a blanket release kill switch.
    It does NOT waive suite integrity, student consent, supported FORCE
    targets or end-of-session checks enforced in run_i10.
    """
    if not sys.stdin.isatty() or not getattr(args, "_student_session_authorized", False):
        raise ValueError("STUDENT_ONE_RUN_INTERACTIVE_CONSENT_REQUIRED")
    if getattr(args, "operation", None) == "per_signal":
        features, _, _ = i11_mixed_scopes(args.trace_plan, args.per_signal_operations)
    else:
        features = i11_features(args.operation)
    if "force" in features:
        # Validate the selected FORCE map before any process launch.
        i12_validate_force_plan(args.trace_plan, args.per_signal_operations,
                                getattr(args, "force_values", {}))
    # Live file verification, NOT a simulated/frozen release flag.
    return i12_runtime_layout_for_args(args)


def i12_student_contract():
    """Machine-readable, read-only installer contract, not a runtime approval."""
    return {
        "schema": "S03H4_ACTIVE_STUDENT_ONE_RUN_R17",
        "interface": "single foreground process; returns to caller; no automatic retries",
        "entrypoint_relative": "tools/h4_active_student_one_run_R1_7_INTERACTIVE.py",
        "validator_relative": "validator/validate_h4_active_primary.py",
        "output_basename": "h4_active_result.json",
        "result_schema": "H4_ACTIVE_SINGLE_VERDICT_V2",
        "authoritative_field": "verdict",
        "authoritative_values": ["H4_ACTIVE_PASS", "H4_ACTIVE_FAIL"],
        "rt_qualification_enum": "OUT_OF_SCOPE_NOT_VALIDATED",
        "installer_owner": "Cleanup V2 A2",
        "invocation": ["python3", "-B", "ENTRYPOINT", "--suite-root", "INSTALLED_PREFIX"],
        "interactive_tty_required_for_real_execution": True,
        "plan_only": "--plan-only; no process, sockets or filesystem writes",
        "preflight_only": "--verify-runtime-layout; read-only checks of selected pinned R5.2 or R13-private inputs",
        "standard_source_selection": "DDB1 automatically; no per-signal prompt",
        "advanced_observation": "--advanced-sources; FileWriter TRACE/VALUE/MONITOR only",
        "runtime_profiles": ["r52", "r13-private"],
        "signals": list(SIGNAL_CATALOG),
        "operation_count_per_signal": 15,
        "force_supported_signals": sorted(I12_FORCE_SUPPORTED),
        "force_supported_sources": ["DDB1"],
        "force_unsupported_sources": ["FileWriter"],
        "force_policy_version": FORCE_DDB1_ONLY_POLICY_VERSION,
        "force_type": "uint32 scalar sentinels only; one explicit plan confirmation per run",
        "monitor_period_ms": [100, 250, 500, 1000],
        "profiles": list(PROFILES), "views": ["concise", "verbose"],
        "results_registration_relative": "common/runs_root.path",
        "interactive_native_runtime_enabled": True,
        "interactive_force_enabled": True,
        "native_r52_qualification": "NOT_YET_VERIFIED_BY_REAL_R52_TEST",
        "native_r13_qualification": "R4_USER_NATIVE_TRIAL_PASS_R4_2_NOT_NATIVE_TESTED",
        "general_student_release_approved": False,
        "original_h4_science_is_independent": True,
        "real_time_qualified": False,
    }




def i12_show_integrated_active_validation(evidence_dir, suite, controller_rc=0):
    """Publish one ACTIVE verdict; never promote the historical H4 result."""
    import importlib.util
    import sys as _sys
    module_path = Path(__file__).resolve().parent.parent / 'validator' / 'validate_h4_active_primary.py'
    if module_path.is_symlink() or not module_path.is_file():
        raise ValueError('ACTIVE_PRIMARY_VALIDATOR_MISSING_OR_LINKED')
    spec = importlib.util.spec_from_file_location('h4_active_primary_r4', str(module_path))
    if spec is None or spec.loader is None:
        raise ValueError('ACTIVE_PRIMARY_NOT_IMPORTABLE')
    valdir = str(module_path.parent)
    if valdir not in _sys.path:
        _sys.path.insert(0, valdir)
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    out,rc = validator.evaluate(evidence_dir, installed_runs_root(suite))
    if controller_rc != 0:
        out = {'verdict': 'H4_ACTIVE_FAIL', 'schema': 'H4_ACTIVE_SINGLE_VERDICT_V2',
               'reason': 'CONTROLLER_NONZERO_EXIT:' + str(controller_rc),
               'rt_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED'}
        rc = 1
    dst = safe_directory(evidence_dir) / 'h4_active_result.json'
    with dst.open('x', encoding='utf-8') as handle:
        json.dump(out,handle,indent=2,sort_keys=True,ensure_ascii=False)
        handle.write('\n')
    print('\n' + '='*60)
    print(' S03-H4 MARTe Debug ACTIVE — Final result')
    print('='*60)
    print(' VERDICT: ' + out['verdict'])
    if rc:
        print(' REASON:  ' + out.get('reason','NOT_VERIFIED'))
    print(' RT:      OUT_OF_SCOPE_NOT_VALIDATED')
    print(' REPORT:  ' + str(dst))
    print('='*60)
    return rc


def i10_one_session(args):
    """Single student session; I11 additions do not introduce internal retries."""
    interactive = False
    args._student_session_authorized = False
    args.per_signal_operations = None
    args.force_values = {}
    if (args.operation is None and args.trace_target is None and
            args.ddb1_signals is None and args.filewriter_signals is None):
        selected = i11_choose_guided_per_signal(advanced_sources=getattr(args, "advanced_sources", False))
        if selected is None:
            return 3
        args.trace_target, args.selections, args.per_signal_operations, args.force_values = selected
        args.operation = "per_signal"
        interactive = True
    else:
        if args.operation is None:
            args.operation = i10_choose_operation()
            if args.operation is None:
                return 3
            interactive = True
        if args.trace_target is None and args.ddb1_signals is None and args.filewriter_signals is None:
            selected = choose_guided_trace_configuration_interactively()
            if selected is None:
                return 3
            args.trace_target, args.selections = selected
            interactive = True
        else:
            if args.trace_target is None:
                raise ValueError("--trace-target required with --ddb1-signals/--filewriter-signals")
            sources = TARGET_SETS[args.trace_target]
            provided = {"ddb1": args.ddb1_signals, "filewriter": args.filewriter_signals}
            if any(v is not None and source not in sources for source, v in provided.items()):
                raise ValueError("Signal list for an unselected source")
            args.selections = {}
            for source in sources:
                if provided[source] is None:
                    names = choose_signals_interactively(source)
                    if names is None:
                        return 3
                    interactive = True
                else:
                    names = parse_signal_names(provided[source])
                args.selections[source] = names
    if args.operation == "per_signal" and args.per_signal_operations is None:
        raise ValueError("per_signal requires guided signal configuration; no CLI map yet")
    if args.profile is None:
        args.profile = choose_profile_interactively()
        if args.profile is None:
            return 3
        interactive = True
    if args.view is None:
        args.view = choose_view_interactively()
        if args.view is None:
            return 3
        interactive = True
    guided_min_duration = int(DEFAULT_DURATION)
    if args.operation == "per_signal":
        guided_features = frozenset(feature for op in args.per_signal_operations.values()
                                    for feature in i11_features(op))
        if "force" in guided_features:
            forced_count = sum(1 for op in args.per_signal_operations.values()
                               if "force" in i11_features(op))
            guided_min_duration = i12_force_minimum_duration(guided_features, forced_count)
    if args.duration is None:
        if interactive and args.operation != "value":
            while True:
                args.duration = choose_duration_interactively(str(guided_min_duration))
                if args.duration is None:
                    return 3
                if int(args.duration) >= guided_min_duration:
                    break
                print(" FORCE needs at least " + str(guided_min_duration) +
                      " seconds for observation and UNFORCE. Choose a longer duration.\n")
        else:
            args.duration = str(guided_min_duration)
    args.trace_plan = make_trace_plan(args.trace_target, args.profile, args.view,
                                      args.duration, args.selections)
    check_trace_plan(args.trace_plan)
    if args.operation == "per_signal":
        union, _, _ = i11_mixed_scopes(args.trace_plan, args.per_signal_operations)
        if interactive and "monitor" in union and args.monitor_period_ms == 500:
            period = choose_monitor_period_interactively()
            if period is None:
                return 3
            args.monitor_period_ms = period
        i11_check_feature_constraints(union, args.trace_plan["duration_s"], args.monitor_period_ms)
        if "force" in union:
            i12_validate_force_plan(args.trace_plan, args.per_signal_operations, args.force_values)
    else:
        i11_check_mode_constraints(args.operation, args.trace_plan["duration_s"],
                                   getattr(args, "monitor_period_ms", 500))
    if args.plan_only:
        print("I10_PLAN_ONLY=YES; no socket, launch, filesystem writes")
        preview = {"operation": args.operation, "plan": args.trace_plan}
        if args.operation == "per_signal":
            preview["per_signal_operations"] = args.per_signal_operations
            preview["monitor_period_ms"] = args.monitor_period_ms if "monitor" in union else None
            if "force" in union:
                preview["force_values"] = args.force_values
                preview["force_policy"] = "DDB1_ONLY;SCALAR_SENTINEL_ONLY;TRACE_MONITOR_VALUE_FORCED_OBSERVATION;UNFORCE_AND_RESTORE"
            preview["phase_policy"] = "TRACE_OFF_BEFORE_MONITOR_IF_BOTH;UDP_ORIGIN_UNTAGGED"
        if args.operation in I11_WITH_MONITOR:
            preview["monitor_period_ms"] = args.monitor_period_ms
            preview["phase_policy"] = (("TRACE_OFF_BEFORE_MONITOR" if "trace" in i11_features(args.operation)
                                       else "MONITOR_VALUE_SAME_RUN") + ";UDP_ORIGIN_UNTAGGED")
        print(json.dumps(preview, indent=2))
        return 0
    # Never allow a previous invocation to carry its consent into a new run.
    # Display the complete plan and require explicit user approval BEFORE
    # any native admission or filesystem/socket side effect.
    if not sys.stdin.isatty():
        raise ValueError("STUDENT_ONE_RUN_INTERACTIVE_TTY_REQUIRED")
    if not i10_confirm(
            args.trace_plan, args.operation, getattr(args, "monitor_period_ms", 500),
            args.per_signal_operations, args.force_values):
        print("Cancelled. MARTe2 was not started.")
        return 3
    # The complete plan (including FORCE signal and numeric value) was
    # displayed and confirmed with 'y'. No second trial-only keyword is used.
    args._student_session_authorized = True
    # Runtime admission validates native R5.2 layout after consent.
    try:
        i12_student_assert_real_runtime_admission(args)
        rc = run_i10(args)
    finally:
        args._student_session_authorized = False
    if getattr(args, "_last_evidence_dir", None) is not None:
        active_rc = i12_show_integrated_active_validation(args._last_evidence_dir, args.suite_root, rc)
        if active_rc != 0:
            return 1  # fail closed; never promote a missing proof to PASS
        if rc != 0:
            return 1  # controller failure cannot be promoted by validator
        return 0
    return 1  # missing evidence is never PASS



def i10_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-root", type=Path, default=None)
    parser.add_argument("--runtime-profile", choices=("r52", "r13-private"), default="r52",
                        help="Native runtime: pinned R5.2 or explicit private R13 pilot")
    parser.add_argument("--advanced-sources", action="store_true",
                        help="Enable advanced per-signal source selection (FileWriter observation only)")
    parser.add_argument("--operation", choices=I10_OPERATIONS, default=None,
                         help="trace, value, combined (TRACE+VALUE), monitor, trace_monitor, monitor_value, trace_monitor_value")
    parser.add_argument("--trace-target", choices=tuple(TARGET_SETS), default=None)
    parser.add_argument("--ddb1-signals", default=None)
    parser.add_argument("--filewriter-signals", default=None)
    parser.add_argument("--profile", choices=PROFILES, default=None)
    parser.add_argument("--view", choices=("concise", "verbose"), default=None)
    parser.add_argument("--duration", type=normalize_duration, default=None)
    parser.add_argument("--monitor-period-ms", type=int, default=500,
                        help="MONITOR polling interval: 100, 250, 500 or 1000 ms")
    parser.add_argument("--plan-only", action="store_true",
                        help="Validate and display a complete CLI plan without sockets, files or MARTe2")
    special = parser.add_mutually_exclusive_group()
    special.add_argument("--integration-contract", action="store_true",
                         help="Print the stable installer-facing interface as JSON; no writes or execution")
    special.add_argument("--verify-runtime-layout", action="store_true",
                         help="Read-only R5.2 layout and SHA-256 preflight, never run MARTe2")
    args = parser.parse_args()
    if args.suite_root is None:
        args.suite_root = private_r13_suite_path() if args.runtime_profile == "r13-private" else installed_suite_path()
    if args.advanced_sources and (args.operation is not None or args.trace_target is not None
                                  or args.ddb1_signals is not None or args.filewriter_signals is not None):
        parser.exit(2, "ADVANCED_SOURCES_REQUIRES_GUIDED_PER_SIGNAL_SELECTION\n")
    if args.integration_contract:
        print(json.dumps(i12_student_contract(), indent=2, sort_keys=True))
        return 0
    if args.verify_runtime_layout:
        try:
            print(json.dumps(i12_runtime_layout_for_args(args), indent=2,
                             sort_keys=True))
            return 0
        except (ValueError, OSError, ProtocolError) as exc:
            parser.exit(2, "ACTIVE_RUNTIME_READ_ONLY_PREFLIGHT_BLOCKED: " + str(exc) + "\n")
    # I10 owns exactly one session. The caller (e.g. Benchmark+) owns navigation.
    # A result/NO_PASS is printed by i10_one_session; then this process exits.
    try:
        return i10_one_session(args)
    except (ValueError, OSError, ProtocolError, json.JSONDecodeError) as exc:
        parser.exit(2, "I10 NO_PASS / PRECHECK_OR_IO_ERROR: " + str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(i10_main())
