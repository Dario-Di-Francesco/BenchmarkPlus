#!/usr/bin/env python3
"""S05 ACTIVE private native one-shot: original H3/H4, pinned I12 protocol.

--execute-private-once is scoped to N=2/M=1/P=2 and 100 Hz or the
private experimental 20 Hz comparison (20 seconds),
MINIMAL, seed 12345, CONST_VALUE 1000, one S_1 FORCE=2001.
No unrestricted --execute route. --discover-only and --validate-plan remain.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'suite/scenarios/S05_academic'))
import s05
import h4_i12_reuse as h4
from s05_active_bridge import NATIVE_EXECUTION_ENABLED, revalidate_plan, execute_protocol, resolve_discovery, MAX_DISCOVERY_BYTES, MAX_DISCOVERY_ENTRIES
from s05_debug_active_session import ActiveError
from s05_h4_udp import decode_s05_udp, HEADER, ENTRY, MAGIC, MAX_ENTRIES
from s05_h4_selection import MAX_PLAN_BYTES
from s05_tcp_preflight import require_tcp_budget
from s05_h4_live_view import PacedH4Wire, StudentView


PRIVATE_ACTIVE_ONCE_ENABLED = True  # Specific user-requested private academic smoke only.


def require_private_smoke(plan, catalog):
    """Narrow scope, separate from archived trial-only authority and general FORCE."""
    params = catalog['params']
    if (plan['profile'] != 'MINIMAL' or
            any(params.get(k) != value for k, value in
                {'N': 2, 'M': 1, 'P': 2, 'SEED': 12345,
                 'CONST_VALUE': 1000}.items()) or
            not (params.get('FREQ') == 100 or
                     (params.get('FREQ') == 20 and plan['duration_s'] == 20)) or
            type(plan['duration_s']) is not int or
            not 12 <= plan['duration_s'] <= 30):
        raise ActiveError('Private ACTIVE smoke requires exact S05 100 Hz setup or 20 Hz/20 s comparison')
    rows = {(r['source'], r['signal']): r for r in plan['selected']}
    if len(rows) != len(plan['selected']) or not rows or set(rows) - {('DDB_0', 'R_1'), ('DDB_1', 'S_1')}:
        raise ActiveError('Private ACTIVE smoke permits only DDB_0/R_1 and DDB_1/S_1')
    force = [r for r in plan['selected'] if 'force' in h4.i11_features(r['operation'])]
    if len(force) != 1 or (force[0]['source'], force[0]['signal']) != ('DDB_1','S_1'):
        raise ActiveError('Private ACTIVE smoke permits one S_1 FORCE only')
    if plan['force_values'] != {'S_1': '2001'}:
        raise ActiveError('Private ACTIVE smoke permits only S_1=2001')
    if plan['native_execution_authorized'] or plan['force_authorized'] or plan['runtime_mapping_verified']:
        raise ActiveError('Archived plan cannot assert runtime authority')
    if not plan['duration_sufficient']:
        raise ActiveError('Private ACTIVE duration insufficient for chosen operations')
    require_tcp_budget(plan, protocol='private_smoke',
                       control_window_s=min(plan['duration_s'], 25.0))
    row = catalog['signals']['S_1']
    if not (row['leaf'] and row['force_preview_eligible'] and row['expected'] == 1001):
        raise ActiveError('Private S_1 producer/leaf/baseline topology changed')
    return True


class PrefetchedDiscoveryTransport:
    """A single already-answered DISCOVER used after I12 accepted-socket proof."""
    def __init__(self, wire, chunks):
        self.wire = wire
        self.chunks = chunks
        self.pending = False

    def sendall(self, payload):
        if payload == b'DISCOVER\n' and self.chunks is not None and not self.pending:
            self.pending = True
            return
        self.wire.sendall(payload)

    def discover(self):
        if not self.pending or self.chunks is None:
            raise ActiveError('Unpaired initial DISCOVER response')
        self.pending = False
        chunks, self.chunks = self.chunks, None
        return chunks

    def line(self):
        return self.wire.line()


class ObservedProcess:
    """Procfs-pinned process identity used by the original I12 ownership helpers."""
    def __init__(self, pid):
        self.pid = pid
        self.start = h4.i12_proc_identity(pid)['starttime']

    def poll(self):
        try:
            state = h4.i12_proc_identity(self.pid)
        except (FileNotFoundError, ProcessLookupError):
            return 1
        return None if state['starttime'] == self.start and state['state'] not in ('Z', 'X') else 1


class H4Transport:
    """Preserve the original H4 TcpReplies framing, not a second TCP parser."""
    def __init__(self, control, runner):
        capture = type('CaptureSignals', (), {})()
        capture.runner_done, capture.launcher_finished = threading.Event(), threading.Event()
        self.raw = control
        self.runner = runner
        self.replies = h4.TcpReplies(control, capture)
        self.capture = capture

    def line(self):
        if self.runner.poll() is not None:
            raise ActiveError('Runner exited during ACTIVE protocol')
        return self.replies.line()

    def discover(self):
        return self.replies.discover()

    def sendall(self, payload):
        if self.runner.poll() is not None:
            raise ActiveError('Runner exited during ACTIVE command')
        self.raw.sendall(payload)


def receive_typed_phase(udp_sock, plan, catalog, ids, forced, on_first_sample=None, *, on_rejected=None):
    """Bounded UDP read using the R0.2 H4-format typed decoder."""
    keys = set(ids)
    phase = dict(plan)
    phase['selected'] = [item for item in plan['selected']
                         if (item['source'], item['signal']) in keys]
    forced = {key: value for key, value in forced.items() if key in keys}
    seen = set()
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline:
        try:
            data, addr = udp_sock.recvfrom(65536)
        except socket.timeout:
            continue
        try:
            if addr[0] != '127.0.0.1':
                raise ActiveError('Foreign UDP sender')
            decoded = decode_s05_udp(data, ids, catalog, phase, forced)
        except (ActiveError, ValueError, KeyError, TypeError) as exc:
            if on_rejected is not None:
                on_rejected(dict(reason=str(exc), sender=list(addr), packet_hex=data.hex()))
            raise
        if on_first_sample is not None:
            for key, values in decoded['values'].items():
                if key not in seen:
                    on_first_sample(key, values)
        seen.update(decoded['values'])
        if seen == keys:
            return True
    return False


class SimultaneousUDP:
    """One bounded receiver for disjoint, authenticated TRACE/MONITOR sets.

    Only counts receipts in a common window after all enable ACKs. Arrival
    time is local, not proof of acquisition time or UDP timing qualification.
    The first rejected datagram is retained, never silently filtered.
    """
    def __init__(self, sock, plan, catalog, ids, forced, trace, monitor):
        self.sock, self.catalog = sock, catalog
        self.trace, self.monitor = set(trace), set(monitor)
        if not self.trace or not self.monitor or self.trace & self.monitor:
            raise ActiveError('Simultaneous observation requires disjoint nonempty signal sets')
        self.ids = {k: ids[k] for k in self.trace | self.monitor}
        if len(set(self.ids.values())) != len(self.ids):
            raise ActiveError('Simultaneous runtime IDs overlap')
        self.plan = dict(plan, selected=[r for r in plan['selected']
                                        if (r['source'],r['signal']) in self.ids])
        self.forced = {k:v for k,v in forced.items() if k in self.ids}
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.thread = None
        self.start_time = None
        self.window_start = None
        self.window_end = None
        self.error = None
        self.rejected = None
        self.frames = 0
        self.counts = {k:0 for k in self.ids}
        self.first = {}
        self.last = {}

    def start(self):
        self.start_time = time.monotonic()
        self.thread = threading.Thread(target=self._receive, daemon=True)
        self.thread.start()

    def _unexpected_ids(self, packet):
        # Diagnostic only. The authoritative decoder has already rejected the
        # frame. Never turn a malformed/unknown record into a valid receipt.
        if len(packet)<HEADER.size:return []
        magic,_,_,count=HEADER.unpack_from(packet)
        if magic!=MAGIC or not 1<=count<=MAX_ENTRIES:return []
        offset=HEADER.size;unexpected=set();known=set(self.ids.values())
        for _ in range(count):
            if len(packet)-offset<ENTRY.size:break
            sid,_,size=ENTRY.unpack_from(packet,offset)
            if sid not in known:unexpected.add(sid)
            offset+=ENTRY.size+size
            if offset>len(packet):break
        return sorted(unexpected)

    def _receive(self):
        while not self.stop.is_set():
            packet, addr = None, None
            try:
                packet, addr = self.sock.recvfrom(65536)
                now = time.monotonic()
                if addr[0] != '127.0.0.1':
                    raise ActiveError('Foreign UDP sender')
                decoded = decode_s05_udp(packet, self.ids, self.catalog, self.plan, self.forced)
                with self.lock:
                    self.frames += 1
                    if self.window_start is not None and self.window_start <= now <= self.window_end:
                        for k in decoded['values']:
                            self.counts[k] += 1
                            event = dict(receive_offset_s=now-self.start_time,
                                         sequence=decoded['sequence'])
                            self.first.setdefault(k,event)
                            self.last[k] = event
            except socket.timeout:
                continue
            except (ActiveError, OSError, ValueError, KeyError, TypeError) as exc:
                with self.lock:
                    self.error = str(exc)
                    if packet is not None:
                        self.rejected = dict(reason=str(exc), sender=list(addr),
                                             receive_offset_s=time.monotonic()-self.start_time,
                                             packet_hex=packet.hex(),
                                             unexpected_ids=self._unexpected_ids(packet))
                self.stop.set()
                return

    def observe(self, deadline):
        with self.lock:
            self.window_start = time.monotonic()
            self.window_end = self.window_start + 1.5
            if self.window_end > deadline:
                raise ActiveError('EXPERIMENT_DEADLINE_BEFORE_CLOSEOUT')
        self.stop.wait(max(0, self.window_end-time.monotonic()))
        self.close()
        if self.error is not None:
            raise ActiveError(self.error)
        return (all(self.counts[k] >= 1 for k in self.trace),
                all(self.counts[k] >= 1 for k in self.monitor))

    def close(self):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(timeout=0.5)
            if self.thread.is_alive():
                raise ActiveError('Simultaneous UDP receiver did not terminate')

    def evidence(self):
        with self.lock:
            return dict(mode='SIMULTANEOUS_DISJOINT', frames=self.frames,
                        window_start_s=None if self.window_start is None else self.window_start-self.start_time,
                        window_end_s=None if self.window_end is None else self.window_end-self.start_time,
                        receiver_joined=self.thread is None or not self.thread.is_alive(),
                        error=self.error, rejected_datagram=self.rejected,
                        signals=[dict(source=k[0], signal=k[1], id=self.ids[k],
                                      operation='TRACE' if k in self.trace else 'MONITOR',
                                      frames=self.counts[k], first=self.first.get(k), last=self.last.get(k))
                                 for k in sorted(self.ids)])


# The ordinary sequential student route uses the same typed decoder and
# one receiver thread, like SimultaneousUDP. Never reset the native ring/socket.
UDP_QUIET_S = .20
UDP_DRAIN_MAX_S = 2.0
UDP_CAPTURE_MAX_BYTES = 64 * 1024 * 1024


class ContinuousSequentialUDP:
    """One reader across enable, observe, disable and bounded phase drain.

    No protocol origin tag exists. A locally observed quiet interval is a
    practical boundary, NOT proof of acquisition time or loss-free delivery.
    Every retained datagram is labelled by receiver state, not claimed origin.
    """
    def __init__(self, sock, plan, catalog, ids, forced, trace, monitor, evidence):
        self.sock, self.plan, self.catalog = sock, plan, catalog
        self.ids, self.forced = ids, forced
        self.targets = {'TRACE': set(trace), 'MONITOR': set(monitor)}
        self.evidence_dir = Path(evidence)
        self.cv = threading.Condition()
        self.stop = threading.Event()
        self.thread = self.stream = None
        self.phase = None
        self.state = 'IDLE'
        self.error = self.rejected = self.error_phase = self.error_kind = None
        self.last_rx = self.last_empty = 0.0
        self.started = None
        self.phase_started = self.window_start = self.window_end = None
        self.capture_bytes = 0
        self.frames = 0
        self.closed = False
        self.stats = {}
        self.transitions = []

    def _check(self):
        if self.error is not None:
            raise ActiveError(self.error)

    def check(self):
        with self.cv:
            self._check()

    def _fail(self, exc, packet=None, addr=None, *, kind='UDP_REJECTED'):
        if self.error is None:
            self.error = str(exc)
            self.error_phase = self.phase
            self.error_kind = kind
            if packet is not None:
                self.rejected = dict(phase=self.phase or 'BETWEEN_PHASES', state=self.state,
                                     reason=self.error, sender=list(addr), packet_hex=packet.hex())
        self.cv.notify_all()

    def start_phase(self, phase):
        with self.cv:
            self._check()
            if self.closed or self.phase is not None or phase in self.stats or not self.targets[phase]:
                raise ActiveError('Invalid sequential UDP phase transition')
            keys = self.targets[phase]
            self.phase_ids = {k:self.ids[k] for k in keys}
            self.phase_plan = dict(self.plan, selected=[r for r in self.plan['selected']
                                                       if (r['source'],r['signal']) in keys])
            self.phase_forced = {k:v for k,v in self.forced.items() if k in keys}
            self.phase, self.state = phase, 'ENABLING'
            self.phase_started = time.monotonic()
            self.stats[phase] = dict(frames=0, observed_frames=0, residual_frames=0,
                                     seen=set(), quiet_verified=False)
            if self.thread is None:
                self.stream = (self.evidence_dir/'udp_received.jsonl').open('x', encoding='ascii')
                self.started = time.monotonic()
                self.thread = threading.Thread(target=self._receive, daemon=True)
                self.thread.start()

    def _capture(self, packet, addr, now):
        row = json.dumps(dict(phase=self.phase or 'BETWEEN_PHASES', state=self.state,
                              receive_offset_s=now-self.started, sender=list(addr),
                              packet_hex=packet.hex()), separators=(',',':'), ensure_ascii=True)+'\n'
        if self.capture_bytes + len(row) > UDP_CAPTURE_MAX_BYTES:
            raise ActiveError('UDP evidence capacity exceeded; observation incomplete')
        self.stream.write(row)
        self.capture_bytes += len(row)

    def _receive(self):
        while not self.stop.is_set():
            try:
                packet, addr = self.sock.recvfrom(65536)
            except socket.timeout:
                with self.cv:
                    self.last_empty = time.monotonic()
                    self.cv.notify_all()
                continue
            except (OSError, ValueError, TypeError) as exc:
                with self.cv:
                    self._fail(exc, kind='UDP_RECEIVER_INCOMPLETE')
                return
            now = time.monotonic()
            with self.cv:
                self.last_rx = now
                self.frames += 1
                try:
                    self._capture(packet, addr, now)
                except (OSError, ValueError, TypeError, ActiveError) as exc:
                    self._fail(exc, packet, addr, kind='UDP_CAPTURE_INCOMPLETE')
                    return  # evidence failure is explicit; no silent truncation
                if self.error is not None:
                    continue  # preserve arrivals during the existing recovery OFFs
                try:
                    if addr[0] != '127.0.0.1':
                        raise ActiveError('Foreign UDP sender')
                    if self.phase is None or now < self.phase_started:
                        raise ActiveError('UDP arrived after verified local quiet, before next phase')
                    decoded = decode_s05_udp(packet, self.phase_ids, self.catalog,
                                             self.phase_plan, self.phase_forced)
                    row = self.stats[self.phase]
                    row['frames'] += 1
                    if self.state == 'OBSERVING' and self.window_start <= now <= self.window_end:
                        row['observed_frames'] += 1
                        row['seen'].update(decoded['values'])
                    elif self.state in ('DISABLING', 'DRAINING'):
                        row['residual_frames'] += 1
                except (ActiveError, OSError, ValueError, KeyError, TypeError) as exc:
                    self._fail(exc, packet, addr)
                self.cv.notify_all()

    def observe(self, phase, deadline):
        with self.cv:
            self._check()
            if self.phase != phase or self.state != 'ENABLING':
                raise ActiveError('Unexpected sequential UDP observation state')
            end = time.monotonic() + 1.5
            if end > deadline:
                raise ActiveError('EXPERIMENT_DEADLINE_BEFORE_CLOSEOUT')
            self.window_start, self.window_end = end-1.5, end
            self.state = 'OBSERVING'
            while True:
                self._check()
                if self.stats[phase]['seen'] == self.targets[phase]:
                    return True
                remaining = end-time.monotonic()
                if remaining <= 0:
                    return False
                self.cv.wait(remaining)

    def begin_disable(self, phase):
        with self.cv:
            self._check()
            if self.phase != phase or self.state != 'OBSERVING':
                raise ActiveError('Unexpected sequential UDP disable state')
            self.state = 'DISABLING'

    def begin_recovery(self):
        with self.cv:
            if self.phase is not None:
                self.state = 'RECOVERY'

    def finish_phase(self, phase, deadline):
        """Called only after all OFF ACKs. Keep reading the old phase."""
        with self.cv:
            self._check()
            if self.phase != phase or self.state != 'DISABLING':
                raise ActiveError('Unexpected sequential UDP drain state')
            self.state = 'DRAINING'
            start = time.monotonic()
            end = min(deadline, start + UDP_DRAIN_MAX_S)
            while True:
                self._check()
                # Require an actual receive timeout after the last arrival and
                # after the final ACK; a sleeping receiver cannot prove quiet.
                if (self.last_empty <= end and time.monotonic() <= deadline and
                        self.last_empty - max(start, self.last_rx) >= UDP_QUIET_S):
                    self.stats[phase]['quiet_verified'] = True
                    transition = dict(phase=phase, elapsed_s=time.monotonic()-start,
                                      residual_frames=self.stats[phase]['residual_frames'],
                                      status='LOCAL_QUIET_OBSERVED')
                    self.transitions.append(transition)
                    self.phase, self.state = None, 'IDLE'
                    return dict(transition)
                remaining = end-time.monotonic()
                if remaining <= 0:
                    self.transitions.append(dict(phase=phase, elapsed_s=time.monotonic()-start,
                                                 status='LOCAL_QUIET_NOT_DEMONSTRATED'))
                    self._fail(ActiveError('UDP transition quiet not demonstrated within bounded window'),
                               kind='UDP_TRANSITION_UNVERIFIED')
                    self._check()
                self.cv.wait(remaining)

    def close(self):
        if not self.closed:
            self.stop.set()
            if self.thread is not None:
                self.thread.join(timeout=.5)
                if self.thread.is_alive():
                    raise ActiveError('Sequential UDP receiver did not terminate')
            self.closed = True
            if self.stream is not None:
                self.stream.close()
            if self.rejected is not None:
                with (self.evidence_dir/'udp_rejected.json').open('x',encoding='ascii') as stream:
                    json.dump(self.rejected,stream,indent=2,ensure_ascii=True)
        self._check()

    def evidence(self):
        # A failed join must never turn into an unbounded wait for the lock.
        if self.thread is not None and self.thread.is_alive():
            return dict(mode='CONTINUOUS_SEQUENTIAL', receiver_joined=False,
                        error='Receiver did not stop; evidence incomplete',
                        error_kind='UDP_RECEIVER_INCOMPLETE', error_phase=None,
                        loss_free_claimed=False)
        with self.cv:
            return dict(mode='CONTINUOUS_SEQUENTIAL', frames_received=self.frames,
                        capture_bytes=self.capture_bytes, capture_limit_bytes=UDP_CAPTURE_MAX_BYTES,
                        quiet_s=UDP_QUIET_S, drain_max_s=UDP_DRAIN_MAX_S,
                        receiver_joined=self.thread is None or not self.thread.is_alive(),
                        error=self.error, error_phase=self.error_phase, error_kind=self.error_kind, rejected_datagram=self.rejected,
                        transitions=list(self.transitions), loss_free_claimed=False,
                        phases={phase:dict(row, seen=[list(k) for k in sorted(row['seen'])])
                                for phase,row in self.stats.items()})


def read_plan(path):
    f = Path(path)
    if not f.is_absolute() or f.is_symlink() or not f.is_file() or f.stat().st_size > MAX_PLAN_BYTES:
        raise ActiveError('Unsafe or oversized ACTIVE plan path')
    with f.open('r', encoding='ascii') as stream:
        def unique(pairs):
            obj = {}
            for key, value in pairs:
                if key in obj:
                    raise ActiveError('Duplicate ACTIVE plan field')
                obj[key] = value
            return obj
        plan = json.load(stream, object_pairs_hook=unique)
    catalog = revalidate_plan(s05, plan)
    return plan, catalog


def interpret_discovery(chunks, plan):
    """Pure validation and concise alias evidence; never issues debug commands."""
    if not isinstance(chunks, list) or not chunks:
        raise ActiveError('No DISCOVER response')
    rows, total = [], 0
    for chunk in chunks:
        if type(chunk) is not str:
            raise ActiveError('Invalid DISCOVER part')
        total += len(chunk)
        if total > MAX_DISCOVERY_BYTES:
            raise ActiveError('DISCOVER oversized')
        try:
            obj = json.loads(chunk, object_pairs_hook=h4._unique_json_pairs)
        except (ValueError, h4.ProtocolError) as exc:
            raise ActiveError('Invalid DISCOVER JSON') from exc
        if not isinstance(obj, dict) or not isinstance(obj.get('Signals'), list):
            raise ActiveError('DISCOVER Signals missing')
        rows.extend(obj['Signals'])
        if len(rows) > MAX_DISCOVERY_ENTRIES:
            raise ActiveError('DISCOVER too many records')
    names = [r.get('name') for r in rows if isinstance(r, dict)]
    if len(names) != len(rows) or any(type(name) is not str for name in names) or len(set(names)) != len(names):
        raise ActiveError('DISCOVER malformed or duplicated names')
    selected_names = {item['signal'] for item in plan['selected']}
    matching = [{k: r.get(k) for k in ('name','id','type','elements')}
                for r in rows if any(r['name'].endswith('.' + name) for name in selected_names)]
    mapping_status = 'NOT_VERIFIED'
    mismatch = ''
    try:
        selected = resolve_discovery(chunks, plan)
        mapping_status = 'VERIFIED_FOR_SELECTED_NAMES_AND_TYPES_ONLY'
    except ActiveError as exc:
        selected = {}
        mismatch = str(exc)
    return {'discovery_count': len(rows), 'matching_aliases': matching[:50],
            'mapping_status': mapping_status, 'mapping_error': mismatch,
            'selected_bindings': {f'{src}/{sig}': {'canonical_name': name, 'runtime_id': sid}
                                  for (src,sig),(name,sid) in selected.items()},
            'force_status': 'NOT_EXECUTED', 'unforce_status': 'NOT_EXECUTED',
            'trace_status': 'NOT_EXECUTED', 'monitor_status': 'NOT_EXECUTED',
            'timing_status': 'NOT_QUALIFIED'}


def native_discovery(plan, leader_pid, runner_pid):
    """Only one DISCOVER command on session-owned TCP loopback, no other actions."""
    leader, runner = ObservedProcess(leader_pid), ObservedProcess(runner_pid)
    session = h4.i12_record_private_session(leader)
    if runner.pid not in h4.i12_session_members(session):
        raise ActiveError('Runner not owned by private launcher session')
    control = None
    try:
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and runner.poll() is None:
            try:
                control = socket.create_connection((h4.TCP_HOST, h4.TCP_PORT), timeout=0.3)
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.05)
        if control is None:
            raise ActiveError('Private DebugService was not available')
        control.settimeout(0.3)
        wire = H4Transport(control, runner)
        # As in the authenticated H4 I12 coordinator, complete DISCOVER before
        # attesting the accepted server socket. TCP connect() may return before
        # the server has accept()ed and allocated its FD, causing a false
        # TCP_SERVICE_NOT_OWNED_BY_PRIVATE_SESSION. The DISCOVER reply remains
        # UNTRUSTED until the original strict listener+accepted-socket check
        # succeeds. No force-capable operation is enabled by this reorder.
        # H4 TcpReplies must stop waiting even if the server stays silent.
        # The monitor never sends signals to the process; the H3 timeout owns it.
        deadline_response = time.monotonic() + min(8.0, float(plan['duration_s']))
        def monitor_runner():
            while runner.poll() is None and time.monotonic() < deadline_response:
                time.sleep(0.05)
            wire.capture.runner_done.set()
        threading.Thread(target=monitor_runner, daemon=True).start()
        wire.sendall(b'DISCOVER\n')
        chunks = wire.discover()
        proof = h4.i12_attest_force_tcp_owner(control, leader, session)
        result = interpret_discovery(chunks, plan)
        result['session_ownership'] = proof['status']
        return result
    finally:
        if control is not None:
            control.close()


def native_session(plan, catalog, leader_pid, runner_pid, private_once=False):
    """One private user-authorized S05 smoke; preserve all original I12 ownership gates."""
    if not (private_once and PRIVATE_ACTIVE_ONCE_ENABLED):
        raise ActiveError('General-purpose native execution remains prohibited')
    require_private_smoke(plan, catalog)
    leader, runner = ObservedProcess(leader_pid), ObservedProcess(runner_pid)
    session = h4.i12_record_private_session(leader)
    if runner.pid not in h4.i12_session_members(session):
        raise ActiveError('Runner not owned by launcher private process group')
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.settimeout(0.15)
    control = None
    try:
        udp.bind(('127.0.0.1', h4.UDP_PORT))
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and runner.poll() is None:
            try:
                control = socket.create_connection((h4.TCP_HOST, h4.TCP_PORT), timeout=0.3)
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.05)
        if control is None:
            raise ActiveError('Private DebugService unavailable')
        control.settimeout(0.3)
        # One shared paced envelope for DISCOVER, VALUE, FORCE and all cleanup.
        # Reuse H4 transport and framing, never create another TCP parser.
        wire = PacedH4Wire(H4Transport(control, runner), StudentView(lambda _line: None))
        deadline = time.monotonic() + min(float(plan['duration_s']), 25.0)
        def track_runner_end():
            while runner.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            wire.capture.runner_done.set()
        threading.Thread(target=track_runner_end, daemon=True).start()
        # I12 does not check accepted TCP inode until the server has received
        # and answered DISCOVER. Never trust the reply before this proof.
        wire.sendall(b'DISCOVER\n')
        chunks = wire.discover()
        proof = h4.i12_attest_force_tcp_owner(control, leader, session)
        pins = (proof['listener_inode'], proof['accepted_inode'], proof['leader_starttime'])
        resolve_discovery(chunks, plan)  # Exact name/type/size/ID or fail closed.

        def attest():
            fresh = h4.i12_attest_force_tcp_owner(control, leader, session)
            return (fresh['listener_inode'], fresh['accepted_inode'], fresh['leader_starttime']) == pins

        prepared = PrefetchedDiscoveryTransport(wire, chunks)
        result = execute_protocol(
            plan, catalog, prepared,
            lambda ids, forced: receive_typed_phase(udp, plan, catalog, ids, forced),
            attest, lambda: time.sleep(0.05))
        result['session_ownership'] = proof['status']
        result['mapping_status'] = 'VERIFIED_SELECTED_CANONICAL_AND_TYPES'
        return result
    finally:
        if control is not None:
            control.close()
        udp.close()

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate-plan', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--discover-only', action='store_true')
    parser.add_argument('--execute-private-once', action='store_true')
    parser.add_argument('--plan', required=True)
    parser.add_argument('--leader-pid', type=int)
    parser.add_argument('--runner-pid', type=int)
    parser.add_argument('--expected-scenario')
    parser.add_argument('--expected-profile')
    parser.add_argument('--expected-duration', type=int)
    args = parser.parse_args(argv)
    try:
        if sum((args.execute, args.validate_plan, args.discover_only, args.execute_private_once)) != 1:
            raise ActiveError('Select exactly one operation')
        # BLOCK before any socket, process inspection or native runtime activity.
        if args.execute and not NATIVE_EXECUTION_ENABLED:
            raise ActiveError('NATIVE_EXECUTION_NOT_AUTHORIZED')
        plan, catalog = read_plan(args.plan)
        if (args.expected_scenario is not None and plan['scenario'] != args.expected_scenario or
                args.expected_profile is not None and plan['profile'] != args.expected_profile or
                args.expected_duration is not None and plan['duration_s'] != args.expected_duration):
            raise ActiveError('ACTIVE plan does not match launcher arguments')
        if args.validate_plan:
            print('S05_ACTIVE_PLAN_STATIC_VALIDATION=PASS')
            print('PLAN_SHA256=' + plan['plan_sha256'])
            print('NATIVE_EXECUTION=NO')
            return 0
        if not args.leader_pid or not args.runner_pid:
            raise ActiveError('Missing private session identities')
        if args.discover_only:
            result = native_discovery(plan, args.leader_pid, args.runner_pid)
            print('S05_DISCOVERY_RESULT=' + json.dumps(result, sort_keys=True, ensure_ascii=True))
            return 0 if result['mapping_status'].startswith('VERIFIED') else 4
        if not args.execute_private_once:
            raise ActiveError('UNRESTRICTED_EXECUTION_NOT_AUTHORIZED')
        require_private_smoke(plan, catalog)
        result = native_session(plan, catalog, args.leader_pid, args.runner_pid, private_once=True)
        observed = result['active_status'] == 'INJECTED_PROTOCOL_PASS'
        if observed:
            result['active_status'] = 'NATIVE_PROTOCOL_OBSERVED_NOT_SCIENTIFIC_PASS'
        print('S05_PRIVATE_ACTIVE_RESULT=' + json.dumps(result, sort_keys=True, ensure_ascii=True))
        return 0 if observed else 4
    except (ActiveError, h4.ProtocolError, ValueError, OSError, RuntimeError, TypeError) as exc:
        print('S05_ACTIVE_RUNTIME_BLOCKED=' + str(exc), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
