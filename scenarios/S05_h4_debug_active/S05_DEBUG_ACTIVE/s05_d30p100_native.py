#!/usr/bin/env python3
"""Exploratory native controller for ONE user-supplied S05 30-selected-signal plan.

Not a qualified ACTIVE implementation or official validator. All 30 FORCE
commands are attempted in the *same* session and held until typed TRACE and
MONITOR observations, then UNFORCE is attempted for every possibly touched
signal. Failures and incomplete evidence are reported, NEVER renamed PASS.
Nothing in this program changes the default R0.7 private runtime gate.
"""
import argparse
import hashlib
import json
import socket
import sys
import threading
import time
from pathlib import Path

import h4_i12_reuse as h4
import s05_active_runtime as rt
from s05_active_bridge import resolve_discovery, MAX_DISCOVERY_BYTES
from s05_debug_active_session import ActiveError
from s05_d30p100_prepare import ID, PARAMS, EXPECTED_SHA, FORCE_VALUES, d30p100_plan
from s05_h4_live_view import PacedH4Wire, StudentView
from s05_tcp_preflight import require_tcp_budget, EXPERIMENT_CONTROL_WINDOW_S

class D30P100StudentView(StudentView):
    """Preserve H4 live event names but count the D30P100 scope accurately."""
    def event(self, kind, fields):
        if kind == 'FINAL_COUNTS':
            self.show('FINAL EVIDENCE: FORCE {force_ack}/30; effects {forced_values}/30; '
                      'UNFORCE {unforce_ack}/30; restored {restored}/30; '
                      'TRACE={trace}; MONITOR={monitor}'.format(**fields))
        else:
            super().event(kind, fields)



def check_d30p100(plan, catalog):
    if (plan.get('scenario') != ID or plan.get('profile') != 'MINIMAL' or
            plan.get('plan_sha256') != EXPECTED_SHA or
            catalog.get('params') != PARAMS or plan.get('force_values') != FORCE_VALUES or
            plan.get('monitor_period_ms') != 100 or
            len(plan['selected']) != 30 or len(FORCE_VALUES) != 30 or
            plan.get('native_execution_authorized') is not False or
            plan.get('force_authorized') is not False or
            plan.get('runtime_mapping_verified') is not False):
        raise ActiveError('Not the sole human-selected exact D30P100 FORCE experimental case')
    expectation, _ = d30p100_plan()
    if expectation != plan:
        raise ActiveError('Exact experimental plan differs from transcript')
    require_tcp_budget(plan, protocol='exploratory',
                       control_window_s=EXPERIMENT_CONTROL_WINDOW_S)
    return True


def map_exact_forcing_and_passive(chunks, plan):
    """Authenticate all 30 DDB R/S targets; zero passive aliases permitted."""
    if len(plan['selected']) != 30 or set(row['signal'] for row in plan['selected']) != set(FORCE_VALUES):
        raise ActiveError('D30P100 selected/forced targets mismatch')
    bindings = resolve_discovery(chunks, {'selected': plan['selected']})
    if len(bindings) != 30:
        raise ActiveError('Incomplete 30-target authenticated DISCOVER binding')
    return bindings, []


def _discovery_provenance(chunks):
    # Each response chunk is retained unchanged on diagnostic failure. The
    # existing resolver enforces at most 2 MiB and 4096 signal entries.
    raw = ''.join(chunks).encode('utf-8')
    if len(raw) > MAX_DISCOVERY_BYTES:
        raise ActiveError('DISCOVER oversized before evidence publication')
    return hashlib.sha256(raw).hexdigest()


def _mapping_blocked(plan, error, chunks, digest):
    return {'status': 'EXPLORATORY_MAPPING_BLOCKED', 'scenario': ID,
            'plan_sha256': EXPECTED_SHA, 'selected_count': 30,
            'force_requested': 30, 'force_ack_count': 0,
            'force_observed_count': 0, 'unforce_ack_count': 0,
            'restored_count': 0, 'complete_observation': False,
            'force_targets': {}, 'events': [],
            'trace_status': 'NOT_ATTEMPTED', 'monitor_status': 'NOT_ATTEMPTED',
            'timing_status': 'NOT_QUALIFIED',
            'scientific_status': 'SEPARATE_ORIGINAL_S05_VALIDATOR',
            'official_active_verdict': 'NOT_ISSUED_EXPLORATORY',
            'mapping_status': 'REQUIRED_FORCE_TARGET_MAPPING_FAILED',
            'mapping_error': str(error),
            'discovery_sha256': digest, 'raw_discover_chunks': chunks,
            'errors': ['REQUIRED_FORCE_MAPPING_BLOCKED: ' + str(error)]}


def _event(result, kind, **fields):
    result['events'].append({'time_offset_s': round(time.monotonic()-result['_start'], 3),
                              'event': kind, **fields})
    sink = result.get('_event_sink')
    if sink is not None:
        sink(kind, fields)


def experiment_protocol(plan, catalog, wire, ids, attest, observe_udp, gap, deadline, event_sink=None):
    """Injected transport seam. Always attempt cleanup of all touched targets."""
    result = {'status': 'EXPLORATORY_NOT_QUALIFIED', 'scenario': ID,
              'plan_sha256': EXPECTED_SHA, 'selected_count': 30,
              'force_requested': 30, 'force_targets': {}, 'events': [],
              'trace_status': 'NOT_ATTEMPTED', 'monitor_status': 'NOT_ATTEMPTED',
              'errors': [], 'timing_status': 'NOT_QUALIFIED',
              'scientific_status': 'SEPARATE_ORIGINAL_S05_VALIDATOR',
              'official_active_verdict': 'NOT_ISSUED_EXPLORATORY'}
    result['_start'] = time.monotonic()
    if event_sink is not None:
        result['_event_sink'] = event_sink
    touched, traced, monitored = [], [], []
    names = {key: ids[key][0] for key in ids}
    forced_pairs = [(row['source'], row['signal']) for row in plan['selected']
                    if row['signal'] in FORCE_VALUES]
    original = {}

    def bounded():
        if time.monotonic() > deadline:
            raise ActiveError('EXPERIMENT_DEADLINE_BEFORE_CLOSEOUT')

    def authenticated():
        if attest() is not True:
            raise ActiveError('Session/socket ownership lost: no further FORCE allowed')

    try:
        _event(result, 'start_baseline_read')
        # No native mutation until all authenticated operational signals have
        # valid VALUE replies and every FORCE target matches its baseline.
        # Any missing read-only timer remains an explicit PARTIAL outcome.
        from s05_active_bridge import _read_value
        for item in plan['selected']:
            bounded()
            key = item['source'], item['signal']
            original[key] = _read_value(wire, names[key], item['type'])
            _event(result, 'VALUE_OBSERVED', signal=item['signal'], value=original[key])
            if item['signal'] in FORCE_VALUES:
                exp = catalog['signals'][item['signal']]['expected']
                if original[key] != exp:
                    raise ActiveError('BASELINE_MISMATCH_BEFORE_FORCE: ' + item['signal'])
        result['baseline_observed'] = {k[1]: v for k,v in original.items()}
        _event(result, 'all_baselines_authenticated', count=len(original))
        # IMPORTANT: append BEFORE sending; ambiguous ACK still triggers a
        # best-effort UNFORCE in finally, while the socket owner is verified.
        from s05_active_bridge import _line_command, _read_value
        for key in forced_pairs:
            bounded()
            authenticated()
            name = key[1]
            canonical = names[key]
            value = FORCE_VALUES[name]
            result['force_targets'][name] = {'source': key[0], 'baseline': original[key],
                                             'requested': value, 'force_ack': False,
                                             'observed_after_force': None,
                                             'unforce_ack': False,
                                             'observed_after_unforce': None}
            touched.append(key)
            _line_command(wire, f'FORCE {canonical} {value}', 'OK FORCE 1')
            result['force_targets'][name]['force_ack'] = True
            _event(result, 'FORCE_ACK', signal=name)
        # The 30 target values are now requested together in the same MARTe2
        # process. Observation remains descriptive; dependency changes and
        # glitches are never silently accepted as scientific/RT PASS.
        gap()
        for key in forced_pairs:
            bounded()
            signal = key[1]
            actual = _read_value(wire, names[key], 'float64')
            result['force_targets'][signal]['observed_after_force'] = actual
            result['force_targets'][signal]['force_value_matches'] = (actual == int(FORCE_VALUES[signal]))
            _event(result, ('FORCE_EFFECT_VERIFIED' if result['force_targets'][signal]['force_value_matches']
                             else 'FORCE_EFFECT_MISMATCH'), signal=signal, value=actual)
        result['value_status'] = 'EXPLORATORY_VALUES_RECORDED'
        _event(result, 'forced_values_read', count=len(forced_pairs))

        # TRACE and MONITOR requests cover exactly 30 selected targets, period 100 ms.
        for key in names:
            bounded()
            traced.append(key)
            _line_command(wire, f'TRACE {names[key]} 1 1', 'OK TRACE 1')
            _event(result, 'TRACE_ACK', signal=key[1])
        _event(result, 'trace_enabled', count=len(traced))
        observed = observe_udp({k: ids[k][1] for k in traced},
                               {k: FORCE_VALUES[k[1]] for k in forced_pairs})
        result['trace_status'] = 'TYPED_UDP_OBSERVED_ONLY' if observed else 'UDP_NOT_FULLY_OBSERVED'
        _event(result, 'TRACE_UDP_PHASE', count=len(traced), observed=observed)
        for key in reversed(traced[:]):
            _line_command(wire, f'TRACE {names[key]} 0 1', 'OK TRACE 1')
            traced.remove(key)
            _event(result, 'TRACE_OFF_ACK', signal=key[1])
        _event(result, 'trace_disabled')
        for key in forced_pairs:
            bounded()
            monitored.append(key)
            _line_command(wire, f'MONITOR SIGNAL {names[key]} 100', 'OK MONITOR 1')
            _event(result, 'MONITOR_ACK', signal=key[1], period_ms=100)
        _event(result, 'monitor_enabled', count=len(monitored))
        observed = observe_udp({k: ids[k][1] for k in monitored},
                               {k: FORCE_VALUES[k[1]] for k in forced_pairs})
        result['monitor_status'] = 'TYPED_UDP_OBSERVED_ONLY' if observed else 'UDP_NOT_FULLY_OBSERVED'
        _event(result, 'MONITOR_UDP_PHASE', count=len(monitored), observed=observed)
        for key in reversed(monitored[:]):
            _line_command(wire, f'UNMONITOR SIGNAL {names[key]}', 'OK UNMONITOR 1')
            monitored.remove(key)
            _event(result, 'UNMONITOR_ACK', signal=key[1])
        _event(result, 'monitor_disabled')
    except (ActiveError, h4.ProtocolError, OSError, ValueError, KeyError, TypeError) as exc:
        result['errors'].append('EXPERIMENT_INTERRUPTED: ' + str(exc))
        _event(result, 'EXPERIMENT_INTERRUPTED', reason=str(exc))
    finally:
        # Closeout before any result is emitted; no exception may skip pending
        # UNMONITOR/TRACE OFF/UNFORCE attempts on the SAME pinned process.
        from s05_active_bridge import _line_command, _read_value
        for key in reversed(monitored):
            try:
                _line_command(wire, f'UNMONITOR SIGNAL {names[key]}', 'OK UNMONITOR 1')
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('UNMONITOR_UNVERIFIED:' + key[1] + ':' + str(exc))
        for key in reversed(traced):
            try:
                _line_command(wire, f'TRACE {names[key]} 0 1', 'OK TRACE 1')
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('TRACE_OFF_UNVERIFIED:' + key[1] + ':' + str(exc))
        for key in reversed(touched):
            name = key[1]
            try:
                authenticated()
                _line_command(wire, f'UNFORCE {names[key]}', 'OK UNFORCE 1')
                result['force_targets'][name]['unforce_ack'] = True
                _event(result, 'UNFORCE_ACK', signal=name)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('UNFORCE_UNVERIFIED:' + name + ':' + str(exc))
        # After *all* UNFORCEs, sample restoration. A failed/absent observation
        # is a recorded limitation, not an invented successful restoration.
        if touched:
            gap()
        for key in touched:
            name = key[1]
            try:
                actual = _read_value(wire, names[key], 'float64')
                result['force_targets'][name]['observed_after_unforce'] = actual
                result['force_targets'][name]['restored_value_matches'] = (actual == original[key])
                _event(result, ('UNFORCE_RESTORATION_VERIFIED' if actual == original[key]
                                 else 'RESTORATION_MISMATCH'), signal=name, value=actual)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('RESTORATION_NOT_OBSERVED:' + name + ':' + str(exc))
        result['force_ack_count'] = sum(bool(r['force_ack']) for r in result['force_targets'].values())
        result['force_observed_count'] = sum(bool(r.get('force_value_matches')) for r in result['force_targets'].values())
        result['unforce_ack_count'] = sum(bool(r['unforce_ack']) for r in result['force_targets'].values())
        result['restored_count'] = sum(bool(r.get('restored_value_matches')) for r in result['force_targets'].values())
        result['complete_observation'] = (
            not result['errors'] and result['force_ack_count'] == 30 and
            result['force_observed_count'] == 30 and result['unforce_ack_count'] == 30 and
            result['restored_count'] == 30 and
            result['trace_status'] == 'TYPED_UDP_OBSERVED_ONLY' and
            result['monitor_status'] == 'TYPED_UDP_OBSERVED_ONLY')
        result['status'] = ('EXPLORATORY_OBSERVATIONS_COMPLETE_NOT_VALIDATED'
                            if result['complete_observation'] else
                            'EXPLORATORY_PARTIAL_OR_FAILED')
        _event(result, 'FINAL_COUNTS', force_ack=result['force_ack_count'],
               forced_values=result['force_observed_count'],
               unforce_ack=result['unforce_ack_count'], restored=result['restored_count'],
               trace=result['trace_status'], monitor=result['monitor_status'])
        result['elapsed_s'] = round(time.monotonic()-result['_start'], 3)
        del result['_start']
        result.pop('_event_sink', None)
    return result


def native_experiment(plan, catalog, leader_pid, runner_pid):
    check_d30p100(plan, catalog)
    leader, runner = rt.ObservedProcess(leader_pid), rt.ObservedProcess(runner_pid)
    session = h4.i12_record_private_session(leader)
    if runner.pid not in h4.i12_session_members(session):
        raise ActiveError('Runner not owned by the private launcher process group')
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.settimeout(0.15)
    control = None
    try:
        udp.bind(('127.0.0.1', h4.UDP_PORT))
        deadline = time.monotonic()+4
        while time.monotonic() < deadline and runner.poll() is None:
            try:
                control = socket.create_connection((h4.TCP_HOST, h4.TCP_PORT), timeout=0.3)
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.05)
        if control is None:
            raise ActiveError('Private DebugService not available')
        control.settimeout(0.3)
        view = D30P100StudentView()
        wire = PacedH4Wire(rt.H4Transport(control, runner), view)
        view.show('Starting private S05 ACTIVE session (H4-style events, D30P100 30/30/30 plan)')
        # Enforce a shorter controller deadline to reserve cleanup time before
        # the immutable 20s H3 timeout. This is not a real-time guarantee.
        control_deadline = time.monotonic()+15
        def track_end():
            while runner.poll() is None and time.monotonic() < control_deadline+4:
                time.sleep(0.05)
            wire.capture.runner_done.set()
        threading.Thread(target=track_end, daemon=True).start()
        wire.sendall(b'DISCOVER\n')
        chunks = wire.discover()
        proof = h4.i12_attest_force_tcp_owner(control, leader, session)
        pins = (proof['listener_inode'], proof['accepted_inode'], proof['leader_starttime'])
        digest = _discovery_provenance(chunks)
        view.show('DISCOVER SHA256=' + digest)
        try:
            ids, missing_passive = map_exact_forcing_and_passive(chunks, plan)
        except (ActiveError, KeyError) as exc:
            # No FORCE is ever sent when a mandatory target is ambiguous.
            view.show('FORCE BLOCKED: ' + str(exc))
            return _mapping_blocked(plan, exc, chunks, digest)
        view.show('DISCOVER mapped ' + str(len(ids)) + '/30 selected signals; FORCE targets authenticated 30/30')
        def attest():
            fresh = h4.i12_attest_force_tcp_owner(control, leader, session)
            return (fresh['listener_inode'], fresh['accepted_inode'], fresh['leader_starttime']) == pins
        def observe(ids_only, forced):
            return rt.receive_typed_phase(udp, plan, catalog, ids_only, forced,
                                          on_first_sample=lambda k, v:
                                          view.show(f'LIVE UDP PREVIEW: {k[1]}={v[0]}'))
        # Execute only commands whose identities are proven, while keeping the
        # ORIGINAL locked plan and all its FORCE values authoritative.
        operational_plan = dict(plan)
        operational_plan['selected'] = [item for item in plan['selected']
                                        if (item['source'], item['signal']) in ids]
        result = experiment_protocol(operational_plan, catalog, wire, ids, attest, observe,
                                     lambda: time.sleep(0.05), control_deadline, view.event)
        result['session_ownership'] = proof['status']
        result['discovery_sha256'] = digest
        result['mapped_signal_count'] = len(ids)
        result['missing_passive_signals'] = missing_passive
        if missing_passive:
            result['mapping_status'] = 'FORCE_TARGETS_VERIFIED_PASSIVE_INCOMPLETE'
            result['raw_discover_chunks'] = chunks
            result['errors'].append('PASSIVE_DISCOVERY_INCOMPLETE: ' +
                                    ','.join(row['signal'] for row in missing_passive))
            result['complete_observation'] = False
            result['status'] = 'EXPLORATORY_PARTIAL_OR_FAILED'
        else:
            result['mapping_status'] = 'VERIFIED_FOR_ALL_30_SELECTED_NAMES_TYPES_AND_IDS'
        view.show('Controller result: ' + result['status'] + ' (official ACTIVE verdict NOT ISSUED)')
        return result
    finally:
        if control is not None:
            control.close()
        udp.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--validate-d30p100', action='store_true')
    group.add_argument('--execute-d30p100', action='store_true')
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--leader-pid', type=int)
    p.add_argument('--runner-pid', type=int)
    p.add_argument('--expected-scenario')
    p.add_argument('--expected-profile')
    p.add_argument('--expected-duration', type=int)
    args = p.parse_args(argv)
    try:
        plan, catalog = rt.read_plan(args.plan)
        check_d30p100(plan, catalog)
        if (args.expected_scenario is not None and args.expected_scenario != ID or
                args.expected_profile is not None and args.expected_profile != 'MINIMAL' or
                args.expected_duration is not None and args.expected_duration != 20):
            raise ActiveError('Launcher differs from the approved exact experiment')
        if args.validate_d30p100:
            print('D30P100_STATIC_VALIDATION=PASS')
            print('PLAN_SHA256=' + EXPECTED_SHA)
            print('NATIVE_EXECUTION=NO')
            return 0
        if args.leader_pid is None or args.runner_pid is None:
            raise ActiveError('Missing private launcher and MARTe2 runner IDs')
        result = native_experiment(plan,catalog,args.leader_pid,args.runner_pid)
        print('S05_D30P100_RESULT=' + json.dumps(result, sort_keys=True, ensure_ascii=True))
        print('D30P100_EXPLORATORY_STATUS=' + result['status'])
        return 0 if result['complete_observation'] else 4
    except (ActiveError, h4.ProtocolError, ValueError, OSError, TypeError, RuntimeError) as exc:
        print('S05_D30P100_EXPERIMENT_BLOCKED=' + str(exc), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
