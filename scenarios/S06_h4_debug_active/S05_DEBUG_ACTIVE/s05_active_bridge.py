#!/usr/bin/env python3
"""S05 ACTIVE thin protocol bridge: existing H4 TCP/ownership, S05 typed targets.

This module is code for a *future* Human-approved native session. R0.3 never
opens a socket or starts a process. Its logic is tested with injected fakes.
A FORCE ACK alone is never an observed effect; UNFORCE ACK alone is never a
restoration. Original S05 scientific validation is independent and unchanged.
"""
import json
import math
import re

import h4_i12_reuse as h4
from s05_debug_active_session import ActiveError, exact_float64_decimal, parse_value_reply
from s05_h4_selection import scenario_catalog, make_s05_plan

NATIVE_EXECUTION_ENABLED = False  # No actual runtime GO was issued.
MAX_DISCOVERY_ENTRIES = 4096
MAX_DISCOVERY_BYTES = 2 * 1024 * 1024
CANONICAL_RE = re.compile(r'HelloWorldApp\.(?:Data|Functions)\.[A-Za-z0-9_.]+\Z', re.ASCII)


def revalidate_plan(s05, plan):
    """Do not trust a saved plan: reconstruct it from the original archived S05 model."""
    if type(plan) is not dict or not isinstance(plan.get('selected'), list):
        raise ActiveError('Invalid ACTIVE plan')
    catalog = scenario_catalog(s05, plan.get('scenario'), plan.get('profile'))
    choices = {}
    for item in plan['selected']:
        if not isinstance(item, dict):
            raise ActiveError('Invalid ACTIVE selection row')
        name, point = item.get('signal'), item.get('source')
        if type(name) is not str or type(point) is not str:
            raise ActiveError('Invalid ACTIVE signal/point')
        choices.setdefault(name, []).append(point)
    choices = {k: tuple(v) for k, v in choices.items()}
    reconstructed = make_s05_plan(catalog, choices, plan.get('operations'),
                                  plan.get('force_values'), plan.get('monitor_period_ms'))
    if reconstructed != plan or not plan['duration_sufficient']:
        raise ActiveError('Unverified/tampered plan or insufficient archived scenario duration')
    return catalog


def _safe_same_memory_alias(item, canonical, other, profile=None):
    """Allow known S05 broker aliases for ONE runtime memory-ID only.

    MARTe Debug's RegisterSignal() assigns one ID per memory address and adds
    aliases for GAM input/output and writer brokers.  The authenticated
    DataSource canonical name remains mandatory.  Do not accept aliases of
    another signal or another DataSource merely because their ID is shared.
    This is NOT a fallback name search and never changes the FORCE target.
    """
    alias = other['name']
    if alias == canonical:
        return True
    if not CANONICAL_RE.fullmatch(alias) or not alias.endswith('.' + item['signal']):
        return False
    prefix = alias[:-(len(item['signal']) + 1)]
    point = item['source']
    # TEST adds GAMDisplay's read broker at the original DataSource, and
    # its distinct output broker at Display. Admit only the exact observed
    # scalar alias shape, never a different signal, source or FORCE target.
    if (profile == 'TEST' and item['elements'] == 1 and
            type(other.get('dimensions')) is int and other['dimensions'] == 0):
        name, dtype = item['signal'], item['type']
        scientific = dtype == 'float64' and re.fullmatch(r'[RS]_[1-9][0-9]*', name, re.ASCII)
        timer = dtype == 'uint32' and name in ('Counter', 'Time')
        cycle = dtype == 'uint32' and name == 'State1.Thread1_CycleTime'
        if prefix == 'HelloWorldApp.Functions.GAMDisplay.In':
            return bool((scientific and re.fullmatch(r'DDB_[0-9]+', point, re.ASCII)) or
                        (timer and point == 'DDB_0') or (cycle and point == 'Timings'))
        if prefix == 'HelloWorldApp.Functions.GAMDisplay.Out':
            return bool(point == 'Display' and (scientific or timer or
                        (dtype == 'uint32' and name == 'State1_Thread1_CycleTime')))
    if point.startswith('DDB_'):
        if prefix == 'HelloWorldApp.Functions.IOGAM_Writer.In':
            return True
        if re.fullmatch(r'HelloWorldApp\.Functions\.G_[0-9]+\.(?:In|Out)', prefix, re.ASCII):
            return True
        if (point == 'DDB_0' and item['signal'].startswith('R_') and
                prefix == 'HelloWorldApp.Functions.ConstantGAM.Out'):
            return True
        # S05's GAMTimer writes Counter and Time to DDB_0.  The producer
        # output is another name for the SAME memory-ID, just as the
        # ConstantGAM.Out root aliases are.  Accept these two exact uint32
        # producer aliases only at their authenticated producing DDB_0;
        # keep type, element count, canonical name and all-ID guards above.
        if (point == 'DDB_0' and item['signal'] in ('Counter', 'Time') and
                item['type'] == 'uint32' and
                prefix == 'HelloWorldApp.Functions.GAMTimer.Out'):
            return True
        return False
    if point == 'FileWriter':
        return prefix == 'HelloWorldApp.Functions.IOGAM_Writer.Out'
    if point == 'Timings':
        return prefix == 'HelloWorldApp.Functions.IOGAM_Writer.In'
    # All other aliases remain unsupported.
    return False


def resolve_discovery(chunks, plan):
    """Exact S05 source/point/type binding; no H4 sentinel suffix guessing."""
    if type(chunks) is not list or not chunks:
        raise ActiveError('No DISCOVER response')
    rows, total = [], 0
    for chunk in chunks:
        if type(chunk) is not str:
            raise ActiveError('Invalid DISCOVER part')
        total += len(chunk)
        if total > MAX_DISCOVERY_BYTES:
            raise ActiveError('DISCOVER oversized')
        try:
            record = json.loads(chunk, object_pairs_hook=h4._unique_json_pairs)
        except (ValueError, h4.ProtocolError) as exc:
            raise ActiveError('Invalid/ambiguous DISCOVER JSON') from exc
        if not isinstance(record, dict) or not isinstance(record.get('Signals'), list):
            raise ActiveError('Missing DISCOVER Signals')
        rows.extend(record['Signals'])
        if len(rows) > MAX_DISCOVERY_ENTRIES:
            raise ActiveError('DISCOVER signal limit exceeded')
    names = [row.get('name') for row in rows if isinstance(row, dict)]
    if len(names) != len(rows) or any(type(name) is not str for name in names):
        raise ActiveError('Malformed DISCOVER records')
    if len(set(names)) != len(names):
        raise ActiveError('Duplicate DISCOVER canonical names')
    selected = {}
    all_ids = {}
    by_name = {row['name']: row for row in rows}
    for row in rows:
        sid = row.get('id')
        if type(sid) is not int or not 0 <= sid <= 0xffffffff:
            raise ActiveError('DISCOVER contains invalid ID')
        all_ids.setdefault(sid, []).append(row)
    for item in plan['selected']:
        expected = item['canonical_candidate']
        if not CANONICAL_RE.fullmatch(expected) or expected not in by_name:
            raise ActiveError('Exact S05 canonical alias missing: ' + expected)
        row = by_name[expected]
        expected_type = item['type']
        expected_elements = item['elements']
        if (str(row.get('type', '')).lower() != expected_type or
                type(row.get('elements')) is not int or row['elements'] != expected_elements):
            raise ActiveError('DISCOVER type/size mismatch: ' + expected)
        # All aliases for this ID must agree on the type, element count and
        # verified S05 broker name shapes.  Same ID with an unrelated signal,
        # source, unknown function or different type fails closed.
        for other in all_ids[row['id']]:
            if (str(other.get('type', '')).lower() != expected_type or
                    type(other.get('elements')) is not int or
                    other['elements'] != expected_elements or
                    (other['name'].startswith('HelloWorldApp.Functions.GAMDisplay.') and
                     (type(row.get('dimensions')) is not int or row['dimensions'] != 0)) or
                    not _safe_same_memory_alias(item, expected, other, plan.get('profile'))):
                raise ActiveError('DISCOVER incompatible/ambiguous shared ID: ' + expected)
        pair = (item['source'], item['signal'])
        if pair in selected:
            raise ActiveError('Duplicate source/signal pair')
        selected[pair] = (expected, row['id'])
    if len({value[1] for value in selected.values()}) != len(selected):
        raise ActiveError('Selected target IDs overlap')
    return selected


def _line_command(wire, command, ack):
    wire.sendall((command + '\n').encode('ascii'))
    received = wire.line()
    if received != ack:
        raise ActiveError('Command refused or incomplete: ' + command.split(' ', 1)[0])


def _read_value(wire, name, dtype):
    wire.sendall(('VALUE ' + name + '\n').encode('ascii'))
    payload, terminator = wire.line(), wire.line()
    if dtype == 'float64':
        return parse_value_reply(payload, terminator, name)
    if dtype != 'uint32' or terminator != 'OK VALUE':
        raise ActiveError('Unsupported VALUE type/terminator')
    try:
        data = json.loads(payload, object_pairs_hook=h4._unique_json_pairs)
    except (ValueError, h4.ProtocolError) as exc:
        raise ActiveError('Malformed VALUE JSON') from exc
    if (not isinstance(data, dict) or set(data) != {'Name','Value','Elements','Truncated'} or
            data['Name'] != name or type(data['Elements']) is not int or data['Elements'] != 1 or
            data['Truncated'] is not False or type(data['Value']) is not str or
            not re.fullmatch(r'(?:0|[1-9][0-9]*)', data['Value']) or
            int(data['Value']) > 0xffffffff):
        raise ActiveError('VALUE uint32 identity, type or data invalid')
    return int(data['Value'])


def _observe_pair(wire, name, dtype, expected, gap, evidence=None, phase=None,
                  transition_from=None):
    """Require two consecutive exact VALUEs; tolerate bounded stale transition.

    Unchanged two reads for BASELINE and ordinary VALUE. Only FORCE and
    UNFORCE call with transition_from, permitting at most four readings
    (three 50 ms gaps in the private native runtime). Prior phase value is
    the ONLY admissible mismatch before the first target reading. Any other
    value or regression after the first target observation fails closed.
    Diagnostic trace records every authentic read, including on failure.
    """
    entry = {'phase': phase, 'name': name, 'expected': expected, 'readings': []}
    if evidence is not None:
        evidence.append(entry)
    # Preserve the pre-existing strict two-read behavior for ordinary VALUE
    # and BASELINE, including its complete two-reading diagnostics on failure.
    if transition_from is None:
        first = _read_value(wire, name, dtype)
        entry['readings'].append(first)
        gap()
        second = _read_value(wire, name, dtype)
        entry['readings'].append(second)
        entry['matches_expected'] = (expected is None or (first == expected and second == expected))
        if not entry['matches_expected']:
            raise ActiveError('VALUE did not demonstrate expected signal value')
        return [first, second]

    previous_was_expected = False
    observed_expected = False
    max_reads = 4
    for index in range(max_reads):
        if index:
            gap()
        value = _read_value(wire, name, dtype)
        entry['readings'].append(value)
        if expected is None or value == expected:
            if previous_was_expected:
                entry['matches_expected'] = True
                return entry['readings'][-2:]
            observed_expected = True
            previous_was_expected = True
        elif transition_from is not None and not observed_expected and value == transition_from:
            previous_was_expected = False
        else:
            entry['matches_expected'] = False
            raise ActiveError('VALUE did not demonstrate expected signal value')
    entry['matches_expected'] = False
    raise ActiveError('VALUE did not demonstrate expected signal value')


def execute_protocol(plan, catalog, wire, observe_udp, attest, gap):
    """Bounded H4-style phases over an injected transport, safe synthetic test seam.

    `wire`: sendall(bytes), line(), discover() (the original H4 TcpReplies interface).
    `observe_udp`: callback receiving selected source/ID mapping and expected-force
    map; must validate real H4 packets before returning a positive result.
    `attest`: H4 private process/TCP identity check, invoked before each FORCE.
    Any failure is retained; pending UNFORCE is attempted before returning.
    """
    if not callable(attest) or not callable(gap) or not callable(observe_udp):
        raise ActiveError('Missing bounded protocol callbacks')
    if plan['native_execution_authorized'] or plan['force_authorized']:
        raise ActiveError('No ACTIVE runtime authority in archived plan')
    result = {'active_status': 'NOT_DEMONSTRATED', 'force_ack': False,
              'force_effect_observed': False, 'unforce_ack': False,
              'restoration_observed': False, 'trace_status': 'NOT_REQUESTED',
              'monitor_status': 'NOT_REQUESTED', 'value_status': 'NOT_REQUESTED',
              'scientific_status': 'SEPARATE_ORIGINAL_VALIDATOR',
              'shutdown_status': 'NOT_DEMONSTRATED', 'timing_status': 'NOT_QUALIFIED',
              'same_cycle': 'NOT_VERIFIED',
              'value_probe_evidence': []}
    pending = None
    monitor_pending, trace_pending = [], []
    selected = {}
    errors = []
    try:
        wire.sendall(b'DISCOVER\n')
        selected = resolve_discovery(wire.discover(), plan)
        features = {(item['source'], item['signal']): h4.i11_features(item['operation'])
                    for item in plan['selected']}
        forced = [key for key, feats in features.items() if 'force' in feats]
        if len(forced) > 1:
            raise ActiveError('Only one FORCE target allowed')
        if forced:
            key = forced[0]
            name, _ = selected[key]
            row = catalog['signals'][key[1]]
            if (not row['force_preview_eligible'] or key[0] != row['data_source'] or
                    row['type'] != 'float64'):
                raise ActiveError('FORCE target no longer qualifies')
            baseline = exact_float64_decimal(str(row['expected']))
            forced_value = exact_float64_decimal(plan['force_values'][key[1]])
            result['baseline_observations'] = _observe_pair(
                wire, name, 'float64', baseline, gap, result['value_probe_evidence'], 'BASELINE')
            proof = attest()
            if proof is not True:
                raise ActiveError('H4 ownership attestation missing before FORCE')
            pending = (key, name, baseline)
            _line_command(wire, f'FORCE {name} {forced_value}', 'OK FORCE 1')
            result['force_ack'] = True
            result['forced_observations'] = _observe_pair(
                wire, name, 'float64', forced_value, gap, result['value_probe_evidence'], 'FORCED',
                transition_from=baseline)
            result['force_effect_observed'] = True
        # VALUE-only queries and VALUE phase of combinations. No scientific PASS claim.
        for key, feats in features.items():
            if 'value' in feats:
                name, _ = selected[key]
                row = catalog['signals'][key[1]]
                expected = (int(plan['force_values'][key[1]]) if pending and key == pending[0]
                            else row['expected'])
                result.setdefault('value_observations', {})[f'{key[0]}/{key[1]}'] = _observe_pair(
                    wire, name, row['type'], expected, gap, result['value_probe_evidence'],
                    'VALUE_' + key[0] + '/' + key[1])
        if any('value' in fs for fs in features.values()):
            result['value_status'] = 'OBSERVED_ONLY'
        # H4 I11 phase ordering: TRACE off before MONITOR on the untagged UDP channel.
        trace = [key for key, fs in features.items() if 'trace' in fs]
        if trace:
            for key in trace:
                trace_pending.append(key)  # Attempt may apply despite lost ACK.
                _line_command(wire, f'TRACE {selected[key][0]} 1 1', 'OK TRACE 1')
            observed = observe_udp({k:selected[k][1] for k in trace},
                                   {pending[0]: plan['force_values'][pending[0][1]]} if pending else {})
            if observed is not True:
                raise ActiveError('Selected TRACE UDP effect not verified')
            result['trace_status'] = 'TYPED_UDP_OBSERVED_ONLY'
            for key in trace:
                _line_command(wire, f'TRACE {selected[key][0]} 0 1', 'OK TRACE 1')
                trace_pending.remove(key)
        monitor = [key for key, fs in features.items() if 'monitor' in fs]
        if monitor:
            for key in monitor:
                monitor_pending.append(key)  # Attempt may apply despite lost ACK.
                _line_command(wire, f'MONITOR SIGNAL {selected[key][0]} {plan["monitor_period_ms"]}', 'OK MONITOR 1')
            observed = observe_udp({k:selected[k][1] for k in monitor},
                                   {pending[0]: plan['force_values'][pending[0][1]]} if pending else {})
            if observed is not True:
                raise ActiveError('Selected MONITOR UDP effect not verified')
            for key in monitor:
                _line_command(wire, f'UNMONITOR SIGNAL {selected[key][0]}', 'OK UNMONITOR 1')
                monitor_pending.remove(key)
            result['monitor_status'] = 'TYPED_UDP_OBSERVED_ONLY'
    except (ActiveError, h4.ProtocolError, OSError, ValueError, TypeError, KeyError) as exc:
        errors.append(str(exc))
    finally:
        for key in reversed(monitor_pending):
            try:
                _line_command(wire, f'UNMONITOR SIGNAL {selected[key][0]}', 'OK UNMONITOR 1')
            except (ActiveError, OSError, h4.ProtocolError) as exc:
                errors.append('UNMONITOR_CLOSEOUT_UNVERIFIED: ' + str(exc))
        for key in reversed(trace_pending):
            try:
                _line_command(wire, f'TRACE {selected[key][0]} 0 1', 'OK TRACE 1')
            except (ActiveError, OSError, h4.ProtocolError) as exc:
                errors.append('TRACE_OFF_UNVERIFIED: ' + str(exc))
        if pending:
            key, name, baseline = pending
            try:
                if attest() is not True:
                    raise ActiveError('Ownership lost before UNFORCE')
                _line_command(wire, f'UNFORCE {name}', 'OK UNFORCE 1')
                result['unforce_ack'] = True
                result['restored_observations'] = _observe_pair(
                    wire, name, 'float64', baseline, gap, result['value_probe_evidence'], 'RESTORED',
                    transition_from=forced_value)
                result['restoration_observed'] = True
            except (ActiveError, OSError, h4.ProtocolError) as exc:
                errors.append('UNFORCE_OR_RESTORATION_UNVERIFIED: ' + str(exc))
    if errors:
        result['errors'] = errors
    result['active_status'] = ('INJECTED_PROTOCOL_PASS' if not errors and
                               (not pending or (result['force_effect_observed'] and result['restoration_observed']))
                               else 'NOT_DEMONSTRATED')
    return result
