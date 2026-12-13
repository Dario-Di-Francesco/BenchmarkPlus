#!/usr/bin/env python3
"""Exploratory native controller for ONE user-supplied S05 33-signal plan.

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
from s05_exact33_prepare import ID, PARAMS, EXPECTED_SHA, FORCE_VALUES, exact_plan
from s05_h4_live_view import PacedH4Wire, StudentView
from s05_tcp_preflight import require_tcp_budget, EXPERIMENT_CONTROL_WINDOW_S

# Applies ONLY to the original sealed 33 TRACE / 30 MONITOR / 30 FORCE trial.
# All other S05 private/student paths retain the default 30 ms pacing.
EXACT33_TCP_GAP_S = 0.010


def check_exact(plan, catalog):
    if (plan.get('scenario') != ID or plan.get('profile') != 'MINIMAL' or
            plan.get('plan_sha256') != EXPECTED_SHA or
            catalog.get('params') != PARAMS or plan.get('force_values') != FORCE_VALUES or
            plan.get('monitor_period_ms') != 500 or
            len(plan['selected']) != 33 or len(FORCE_VALUES) != 30 or
            plan.get('native_execution_authorized') is not False or
            plan.get('force_authorized') is not False or
            plan.get('runtime_mapping_verified') is not False):
        raise ActiveError('Not the sole human-selected exact 33/30 FORCE experimental case')
    expectation, _ = exact_plan()
    if expectation != plan:
        raise ActiveError('Exact experimental plan differs from transcript')
    require_tcp_budget(plan, protocol='exploratory',
                       control_window_s=EXPERIMENT_CONTROL_WINDOW_S,
                       gap_s=EXACT33_TCP_GAP_S)
    return True


def map_exact_forcing_and_passive(chunks, plan, *, matrix_mode=False):
    """Authenticate all 30 FORCE targets; do not force a missing read-only timer.

    The original 33-signal plan is sealed by check_exact before this step.
    Only the 30 FORCE canonical/ID/type/alias bindings are mandatory to permit
    a mutation.  Counter, Time and CycleTime remain strictly checked *if*
    discovered, otherwise excluded from VALUE/TRACE and reported as failures.
    This never guesses a fallback canonical or changes the target of any FORCE.
    """
    force_values = plan['force_values'] if matrix_mode else FORCE_VALUES
    required = [item for item in plan['selected'] if item['signal'] in force_values]
    passive = [item for item in plan['selected'] if item['signal'] not in force_values]
    if not matrix_mode and (len(required) != 30 or len(passive) != 3):
        raise ActiveError('Unexpected exact33 target partition')
    bindings = resolve_discovery(chunks, {'selected': required, 'profile': plan.get('profile')})
    if len(bindings) != len(force_values):
        raise ActiveError('Incomplete authenticated FORCE mapping')
    missing = []
    used_ids = {sid for name, sid in bindings.values()}
    for item in passive:
        try:
            key = (item['source'], item['signal'])
            try:
                one = resolve_discovery(chunks, {'selected': [item], 'profile': plan.get('profile')})
                name, sid = one[key]
            except ActiveError as exc:
                # Never try an alias after a type mismatch, incompatible
                # shared ID, malformed catalog, or any other guard failure.
                if not str(exc).startswith('Exact S05 canonical alias missing: '):
                    raise
                # Native 2026-11-23 DISCOVER proves that TimingDataSource
                # publishes State1.Thread1_CycleTime with a DOT, whereas
                # the FileWriter exposes the underscore spelling. Only
                # this one non-forcible uint32 signal admits that exact
                # alternate name; still authenticate every shared-ID alias.
                if (key != ('Timings', 'State1_Thread1_CycleTime') or
                        item['type'] != 'uint32' or item['elements'] != 1):
                    raise
                real = 'HelloWorldApp.Data.Timings.State1.Thread1_CycleTime'
                alt = dict(item, signal='State1.Thread1_CycleTime',
                           canonical_candidate=real)
                mapped = resolve_discovery(chunks, {'selected': [alt], 'profile': plan.get('profile')})
                name, sid = mapped[('Timings', 'State1.Thread1_CycleTime')]
            if sid in used_ids:
                raise ActiveError('Passive signal overlaps authenticated FORCE ID')
            bindings[key] = (name, sid)
            used_ids.add(sid)
        except (ActiveError, KeyError) as exc:
            missing.append({'signal': item['signal'], 'source': item['source'],
                            'expected_canonical': item['canonical_candidate'],
                            'reason': str(exc)})
    return bindings, missing


def _discovery_provenance(chunks):
    # Each response chunk is retained unchanged on diagnostic failure. The
    # existing resolver enforces at most 2 MiB and 4096 signal entries.
    raw = ''.join(chunks).encode('utf-8')
    if len(raw) > MAX_DISCOVERY_BYTES:
        raise ActiveError('DISCOVER oversized before evidence publication')
    return hashlib.sha256(raw).hexdigest()


def _mapping_blocked(plan, error, chunks, digest):
    return {'status': 'EXPLORATORY_MAPPING_BLOCKED', 'scenario': plan['scenario'],
             'plan_sha256': plan['plan_sha256'], 'selected_count': len(plan['selected']),
             'force_requested': len(plan['force_values']), 'force_ack_count': 0,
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


def experiment_protocol(plan, catalog, wire, ids, attest, observe_udp, gap, deadline, event_sink=None, *, matrix_mode=False, simultaneous=None, phase_reporting=False, continuous=None, cycle_journal=None):
    """Injected transport seam. Always attempt cleanup of all touched targets."""
    force_values = plan['force_values']
    force_count = len(force_values)
    result = {'status': 'EXPLORATORY_NOT_QUALIFIED', 'scenario': plan['scenario'],
              'plan_sha256': plan['plan_sha256'], 'selected_count': len(plan['selected']),
              'force_requested': force_count, 'force_targets': {}, 'events': [],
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
                    if row['signal'] in force_values]
    features = {(row['source'],row['signal']): h4.i11_features(row['operation']) for row in plan['selected']}
    trace_pairs = [key for key in names if 'trace' in features[key]]
    monitor_pairs = [key for key in names if 'monitor' in features[key]]
    original = {}
    if phase_reporting:
        for phase, pairs in (('trace',trace_pairs),('monitor',monitor_pairs)):
            if not pairs:
                result[phase+'_status'] = 'NOT_REQUESTED'
    if simultaneous is not None:
        if not matrix_mode or not trace_pairs or not monitor_pairs or set(trace_pairs)&set(monitor_pairs):
            raise ActiveError('Simultaneous plan is not disjoint or not in matrix scope')
        result['observation_mode']='SIMULTANEOUS_DISJOINT'

    if continuous is not None and (simultaneous is not None or not matrix_mode or not phase_reporting):
        raise ActiveError('Continuous sequential receiver requires generalized sequential scope')

    if cycle_journal is not None and (not matrix_mode or not phase_reporting):
        raise ActiveError('Counter journal requires generalized exploratory scope')

    def bounded():
        if time.monotonic() > deadline:
            raise ActiveError('EXPERIMENT_DEADLINE_BEFORE_CLOSEOUT')

    def authenticated():
        if attest() is not True:
            raise ActiveError('Session/socket ownership lost: no further FORCE allowed')

    def phase_observation(phase, active):
        try:
            if continuous is not None:
                return continuous.observe(phase, deadline) if active else False
            return observe_udp({k: ids[k][1] for k in active},
                               {k: force_values[k[1]] for k in forced_pairs})
        except (ActiveError, OSError, ValueError, KeyError, TypeError) as exc:
            if phase_reporting and active:
                result[phase.lower()+'_status'] = 'UDP_REJECTED'
            if matrix_mode:
                _event(result, 'UDP_OBSERVATION_REJECTED', phase=phase, reason=str(exc))
            raise

    def matrix_attest():
        if matrix_mode:
            authenticated()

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
            if item['signal'] in force_values:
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
            value = force_values[name]
            result['force_targets'][name] = {'source': key[0], 'baseline': original[key],
                                             'requested': value, 'force_ack': False,
                                             'observed_after_force': None,
                                             'unforce_ack': False,
                                             'observed_after_unforce': None}
            if cycle_journal is not None:
                cycle_journal.before(wire, 'FORCE', name)
                bounded()
                authenticated()
            touched.append(key)
            _line_command(wire, f'FORCE {canonical} {value}', 'OK FORCE 1')
            result['force_targets'][name]['force_ack'] = True
            _event(result, 'FORCE_ACK', signal=name)
            if cycle_journal is not None:
                bounded()
                authenticated()
                cycle_journal.after(wire, 'FORCE', name)
        # The selected target values are now requested together in the same MARTe2
        # process. Observation remains descriptive; dependency changes and
        # glitches are never silently accepted as scientific/RT PASS.
        gap()
        for key in forced_pairs:
            bounded()
            signal = key[1]
            actual = _read_value(wire, names[key], 'float64')
            result['force_targets'][signal]['observed_after_force'] = actual
            result['force_targets'][signal]['force_value_matches'] = (actual == int(force_values[signal]))
            _event(result, ('FORCE_EFFECT_VERIFIED' if result['force_targets'][signal]['force_value_matches']
                             else 'FORCE_EFFECT_MISMATCH'), signal=signal, value=actual)
        result['value_status'] = 'EXPLORATORY_VALUES_RECORDED'
        _event(result, 'forced_values_read', count=len(forced_pairs))

        # TRACE and MONITOR follow the authenticated plan.
        if simultaneous is not None:
            simultaneous.start()
        if continuous is not None and trace_pairs:
            continuous.start_phase('TRACE')
        for key in trace_pairs:
            bounded()
            if continuous is not None:
                continuous.check()
            matrix_attest()
            if phase_reporting:
                result['trace_status'] = 'ACTIVATION_INCOMPLETE'
            traced.append(key)
            if matrix_mode:
                _event(result, 'TRACE_ATTEMPT', signal=key[1])
            _line_command(wire, f'TRACE {names[key]} 1 1', 'OK TRACE 1')
            _event(result, 'TRACE_ACK', signal=key[1])
        _event(result, 'trace_enabled', count=len(traced))
        if phase_reporting and traced:
            result['trace_status'] = 'ACKED_AWAITING_UDP'
        if simultaneous is None:
            observed = phase_observation('TRACE', traced)
            if traced or not phase_reporting:
                result['trace_status'] = 'TYPED_UDP_OBSERVED_ONLY' if observed else 'UDP_NOT_FULLY_OBSERVED'
            _event(result, 'TRACE_UDP_PHASE', count=len(traced), observed=observed)
            if continuous is not None and traced:
                continuous.begin_disable('TRACE')
            for key in reversed(traced[:]):
                matrix_attest()
                _line_command(wire, f'TRACE {names[key]} 0 1', 'OK TRACE 1')
                traced.remove(key)
                _event(result, 'TRACE_OFF_ACK', signal=key[1])
            _event(result, 'trace_disabled')
            if continuous is not None and trace_pairs:
                transition = continuous.finish_phase('TRACE', deadline)
                _event(result, 'UDP_TRANSITION_QUIET', **transition)
        if continuous is not None and monitor_pairs:
            continuous.start_phase('MONITOR')
        for key in monitor_pairs:
            bounded()
            if continuous is not None:
                continuous.check()
            matrix_attest()
            if phase_reporting:
                result['monitor_status'] = 'ACTIVATION_INCOMPLETE'
            monitored.append(key)
            if matrix_mode:
                _event(result, 'MONITOR_ATTEMPT', signal=key[1], period_ms=plan['monitor_period_ms'])
            _line_command(wire, f'MONITOR SIGNAL {names[key]} {plan["monitor_period_ms"]}', 'OK MONITOR 1')
            _event(result, 'MONITOR_ACK', signal=key[1], period_ms=plan['monitor_period_ms'])
        _event(result, 'monitor_enabled', count=len(monitored))
        if phase_reporting and monitored:
            result['monitor_status'] = 'ACKED_AWAITING_UDP'
        if simultaneous is None:
            observed = phase_observation('MONITOR', monitored)
            if monitored or not phase_reporting:
                result['monitor_status'] = 'TYPED_UDP_OBSERVED_ONLY' if observed else 'UDP_NOT_FULLY_OBSERVED'
            _event(result, 'MONITOR_UDP_PHASE', count=len(monitored), observed=observed)
        else:
            # Both subscriptions are ACKed and remain enabled throughout one
            # shared receive window. No independent UDP consumers or retry.
            try:
                trace_ok, monitor_ok = simultaneous.observe(deadline)
            except ActiveError as exc:
                if phase_reporting:
                    result['trace_status'] = result['monitor_status'] = 'SHARED_UDP_REJECTED'
                _event(result, 'UDP_OBSERVATION_REJECTED', phase='SIMULTANEOUS', reason=str(exc))
                raise
            for phase,active,ok in (('TRACE',traced,trace_ok),('MONITOR',monitored,monitor_ok)):
                result[phase.lower()+'_status'] = 'TYPED_UDP_OBSERVED_ONLY' if ok else 'UDP_NOT_FULLY_OBSERVED'
                _event(result, phase+'_UDP_PHASE', count=len(active), observed=ok)
        if continuous is not None and monitored:
            continuous.begin_disable('MONITOR')
        for key in reversed(monitored[:]):
            matrix_attest()
            _line_command(wire, f'UNMONITOR SIGNAL {names[key]}', 'OK UNMONITOR 1')
            monitored.remove(key)
            _event(result, 'UNMONITOR_ACK', signal=key[1])
        _event(result, 'monitor_disabled')
        if continuous is not None and monitor_pairs:
            transition = continuous.finish_phase('MONITOR', deadline)
            _event(result, 'UDP_TRANSITION_QUIET', **transition)
        if simultaneous is not None:
            for key in reversed(traced[:]):
                matrix_attest()
                _line_command(wire, f'TRACE {names[key]} 0 1', 'OK TRACE 1')
                traced.remove(key)
                _event(result, 'TRACE_OFF_ACK', signal=key[1])
            _event(result, 'trace_disabled')
    except (ActiveError, h4.ProtocolError, OSError, ValueError, KeyError, TypeError) as exc:
        result['errors'].append('EXPERIMENT_INTERRUPTED: ' + str(exc))
        _event(result, 'EXPERIMENT_INTERRUPTED', reason=str(exc))
    finally:
        # Closeout before any result is emitted; no exception may skip pending
        # UNMONITOR/TRACE OFF/UNFORCE attempts on the SAME pinned process.
        from s05_active_bridge import _line_command, _read_value
        if simultaneous is not None:
            try:
                simultaneous.close()
            except (ActiveError, OSError, RuntimeError) as exc:
                result['errors'].append('UDP_RECEIVER_CLOSEOUT_UNVERIFIED: '+str(exc))
            result['simultaneous_udp']=simultaneous.evidence()
        if continuous is not None and (result['errors'] or monitored or traced):
            continuous.begin_recovery()
        for key in reversed(monitored):
            try:
                matrix_attest()
                _line_command(wire, f'UNMONITOR SIGNAL {names[key]}', 'OK UNMONITOR 1')
                if matrix_mode:
                    _event(result, 'UNMONITOR_ACK', signal=key[1], recovery=True)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('UNMONITOR_UNVERIFIED:' + key[1] + ':' + str(exc))
        for key in reversed(traced):
            try:
                matrix_attest()
                _line_command(wire, f'TRACE {names[key]} 0 1', 'OK TRACE 1')
                if matrix_mode:
                    _event(result, 'TRACE_OFF_ACK', signal=key[1], recovery=True)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('TRACE_OFF_UNVERIFIED:' + key[1] + ':' + str(exc))
        if continuous is not None:
            try:
                continuous.close()
            except Exception as exc:
                # Receiver failure must not prevent UNFORCE and readback.
                result['errors'].append('UDP_RECEIVER_INCOMPLETE: '+str(exc))
        for key in reversed(touched):
            name = key[1]
            bracketed = False
            if cycle_journal is not None:
                # Optional evidence must never prevent the original restoration.
                if (not result['errors'] and sys.exc_info()[0] is None and
                        cycle_journal.usable and time.monotonic() < deadline):
                    try:
                        authenticated()
                        cycle_journal.before(wire, 'UNFORCE', name)
                        bracketed = True
                    except (Exception, KeyboardInterrupt) as exc:
                        cycle_journal.invalidate('UNFORCE before probe unavailable: '+str(exc))
                else:
                    cycle_journal.invalidate('Recovery/deadline: UNFORCE not bracketed: '+name)
            try:
                authenticated()
                _line_command(wire, f'UNFORCE {names[key]}', 'OK UNFORCE 1')
                result['force_targets'][name]['unforce_ack'] = True
                _event(result, 'UNFORCE_ACK', signal=name)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('UNFORCE_UNVERIFIED:' + name + ':' + str(exc))
                if cycle_journal is not None:
                    cycle_journal.invalidate('UNFORCE ACK unavailable: '+name)
            else:
                if bracketed:
                    try:
                        if time.monotonic() >= deadline:
                            raise ActiveError('No remaining budget for optional Counter probe')
                        authenticated()
                        cycle_journal.after(wire, 'UNFORCE', name)
                    except (Exception, KeyboardInterrupt) as exc:
                        cycle_journal.invalidate('UNFORCE after probe unavailable: '+str(exc))
        # After *all* UNFORCEs, sample restoration. A failed/absent observation
        # is a recorded limitation, not an invented successful restoration.
        if touched:
            gap()
        for key in touched:
            name = key[1]
            try:
                matrix_attest()
                actual = _read_value(wire, names[key], 'float64')
                result['force_targets'][name]['observed_after_unforce'] = actual
                result['force_targets'][name]['restored_value_matches'] = (actual == original[key])
                _event(result, ('UNFORCE_RESTORATION_VERIFIED' if actual == original[key]
                                 else 'RESTORATION_MISMATCH'), signal=name, value=actual)
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('RESTORATION_NOT_OBSERVED:' + name + ':' + str(exc))
        if matrix_mode:
            try:
                authenticated()
                _event(result, 'FINAL_TCP_OWNERSHIP_VERIFIED')
            except (ActiveError, h4.ProtocolError, OSError, ValueError) as exc:
                result['errors'].append('FINAL_TCP_OWNERSHIP_UNVERIFIED:' + str(exc))
        if continuous is not None:
            try:
                result['continuous_udp'] = continuous.evidence()
                failed_phase = result['continuous_udp']['error_phase']
                if failed_phase in ('TRACE', 'MONITOR'):
                    result[failed_phase.lower()+'_status'] = result['continuous_udp']['error_kind']
                if not result['continuous_udp']['receiver_joined']:
                    result['errors'].append('UDP_RECEIVER_JOIN_UNVERIFIED')
            except Exception as exc:
                result['errors'].append('UDP_EVIDENCE_INCOMPLETE: '+str(exc))
        result['force_ack_count'] = sum(bool(r['force_ack']) for r in result['force_targets'].values())
        result['force_observed_count'] = sum(bool(r.get('force_value_matches')) for r in result['force_targets'].values())
        result['unforce_ack_count'] = sum(bool(r['unforce_ack']) for r in result['force_targets'].values())
        result['restored_count'] = sum(bool(r.get('restored_value_matches')) for r in result['force_targets'].values())
        result['complete_observation'] = (
            not result['errors'] and result['force_ack_count'] == force_count and
            result['force_observed_count'] == force_count and result['unforce_ack_count'] == force_count and
            result['restored_count'] == force_count and
            (result['trace_status'] == 'TYPED_UDP_OBSERVED_ONLY' or (phase_reporting and not trace_pairs)) and
            (result['monitor_status'] == 'TYPED_UDP_OBSERVED_ONLY' or (phase_reporting and not monitor_pairs)))
        result['status'] = ('EXPLORATORY_OBSERVATIONS_COMPLETE_NOT_VALIDATED'
                            if result['complete_observation'] else
                            'EXPLORATORY_PARTIAL_OR_FAILED')
        _event(result, 'FINAL_COUNTS', force_requested=force_count, force_ack=result['force_ack_count'],
               forced_values=result['force_observed_count'],
               unforce_ack=result['unforce_ack_count'], restored=result['restored_count'],
               trace=result['trace_status'], monitor=result['monitor_status'])
        result['elapsed_s'] = round(time.monotonic()-result['_start'], 3)
        del result['_start']
        result.pop('_event_sink', None)
    return result


def native_experiment(plan, catalog, leader_pid, runner_pid, *, matrix_mode=False):
    simultaneous_mode = False
    if matrix_mode:
        import s05_domain_explorer as domain
        if domain.NATIVE_CAMPAIGN_ENABLED:
            case=domain.require_campaign_launcher(leader_pid)
            domain.check_campaign_plan(plan,catalog,case)
            simultaneous_mode = domain.is_simultaneous_case(case['case_id'])
        else:
            domain.require_pilot_launcher(leader_pid)
            domain.check_pilot_plan(plan,catalog)
            check_exact(plan,catalog)
    else:
        check_exact(plan, catalog)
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
        view = StudentView()
        wire = PacedH4Wire(rt.H4Transport(control, runner), view,
                           interval=EXACT33_TCP_GAP_S, experimental_exact33=True)
        view.show(f'EXACT33 EXPERIMENTAL TCP GAP = {EXACT33_TCP_GAP_S * 1000:.0f} ms')
        if EXACT33_TCP_GAP_S == 0.010:
            view.show('WARNING: 100 cmd/s rate-limit risk')
        view.show('Starting private S05 ACTIVE session (H4-style events, sealed matrix plan)' if matrix_mode else 'Starting private S05 ACTIVE session (H4-style events, 33/30 plan)')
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
            ids, missing_passive = map_exact_forcing_and_passive(chunks, plan, matrix_mode=True) if matrix_mode else map_exact_forcing_and_passive(chunks, plan)
            if matrix_mode and (missing_passive or len(ids)!=len(plan['selected'])):
                raise ActiveError('All matrix targets must be authenticated before any FORCE')
        except (ActiveError, KeyError) as exc:
            # No FORCE is ever sent when a mandatory target is ambiguous.
            view.show('FORCE BLOCKED: ' + str(exc))
            return _mapping_blocked(plan, exc, chunks, digest)
        view.show(f'DISCOVER mapped {len(ids)}/{len(plan["selected"])} selected signals; FORCE targets authenticated {len(plan["force_values"])}/{len(plan["force_values"])}')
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
        extra = {'matrix_mode': True} if matrix_mode else {}
        if simultaneous_mode:
            features = {(r['source'],r['signal']):h4.i11_features(r['operation']) for r in operational_plan['selected']}
            extra['simultaneous'] = rt.SimultaneousUDP(udp, operational_plan, catalog,
                {k:v[1] for k,v in ids.items()},
                {k:plan['force_values'][k[1]] for k in ids if k[1] in plan['force_values']},
                {k for k in features if 'trace' in features[k]},
                {k for k in features if 'monitor' in features[k]})
        result = experiment_protocol(operational_plan, catalog, wire, ids, attest, observe,
                                     lambda: time.sleep(0.05), control_deadline, view.event,
                                     **extra)
        result['selected_count'] = len(plan['selected'])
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
            result['mapping_status'] = f'VERIFIED_FOR_ALL_{len(plan["selected"])}_SELECTED_NAMES_TYPES_AND_IDS'
        view.show('Controller result: ' + result['status'] + ' (official ACTIVE verdict NOT ISSUED)')
        return result
    finally:
        if control is not None:
            control.close()
        udp.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--validate-exact', action='store_true')
    group.add_argument('--execute-exact', action='store_true')
    group.add_argument('--validate-domain', action='store_true')
    group.add_argument('--execute-domain', action='store_true')
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--leader-pid', type=int)
    p.add_argument('--runner-pid', type=int)
    p.add_argument('--expected-scenario')
    p.add_argument('--expected-profile')
    p.add_argument('--expected-duration', type=int)
    args = p.parse_args(argv)
    try:
        matrix_mode = args.validate_domain or args.execute_domain
        if matrix_mode:
            import s05_domain_explorer as domain
            import start
            if domain.NATIVE_CAMPAIGN_ENABLED:
                case=domain.require_campaign_launcher(args.leader_pid)
                start.check_payload()
                domain.check_campaign_plan_path(args.plan,case,validation=args.validate_domain)
            else:
                domain.require_pilot_launcher(args.leader_pid)
                start.check_payload()
                domain.check_pilot_plan_path(args.plan,validation=args.validate_domain)
        plan, catalog = rt.read_plan(args.plan)
        if matrix_mode:
            if domain.NATIVE_CAMPAIGN_ENABLED:
                domain.check_campaign_plan(plan,catalog,case)
                expected_id=case['scenario_id']
            else:
                domain.check_pilot_plan(plan,catalog)
                check_exact(plan,catalog)
                expected_id=ID
            if (args.expected_scenario,args.expected_profile,args.expected_duration)!=(expected_id,'MINIMAL',20):
                raise ActiveError('Matrix requires exact current launcher scenario/profile/duration')
        else:
            check_exact(plan,catalog)
        if (args.expected_scenario is not None and args.expected_scenario != plan['scenario'] or
                args.expected_profile is not None and args.expected_profile != 'MINIMAL' or
                args.expected_duration is not None and args.expected_duration != 20):
            raise ActiveError('Launcher differs from the approved exact experiment')
        if args.validate_exact or args.validate_domain:
            print('DOMAIN_STATIC_VALIDATION=PASS' if matrix_mode else 'EXACT33_STATIC_VALIDATION=PASS')
            print('PLAN_SHA256=' + plan['plan_sha256'])
            print('NATIVE_EXECUTION=NO')
            return 0
        if args.leader_pid is None or args.runner_pid is None:
            raise ActiveError('Missing private launcher and MARTe2 runner IDs')
        result = native_experiment(plan,catalog,args.leader_pid,args.runner_pid,matrix_mode=True) if matrix_mode else native_experiment(plan,catalog,args.leader_pid,args.runner_pid)
        result['configured_tcp_gap_ms'] = int(EXACT33_TCP_GAP_S * 1000)
        print('S05_EXACT33_RESULT=' + json.dumps(result, sort_keys=True, ensure_ascii=True))
        print('EXACT33_EXPLORATORY_STATUS=' + result['status'])
        return 0 if result['complete_observation'] else 4
    except (ActiveError, h4.ProtocolError, ValueError, OSError, TypeError, RuntimeError) as exc:
        print('S05_EXACT33_EXPERIMENT_BLOCKED=' + str(exc), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
