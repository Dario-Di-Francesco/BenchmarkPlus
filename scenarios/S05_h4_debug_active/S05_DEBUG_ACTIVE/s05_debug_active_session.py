#!/usr/bin/env python3
"""S05 ACTIVE offline protocol/policy core; no sockets, subprocesses or MARTe2.

One scalar (G_1.Out.S_1), one MINIMAL scenario, exact DISCOVER, FORCE,
observed VALUE, UNFORCE and observed restoration. Adapted in scope from the
I12 R1.4.1 trial-only reference, NOT an approval to use its trial gates.
A separately reviewed native bridge must provide a bounded line transport,
private process/socket attestation and strict lifecycle before real execution.
"""

from decimal import Decimal, InvalidOperation
import json
import math
import re

import h4_i12_reuse as h4  # directly reuse the original I12 duplicate-key validator

CANONICAL = 'HelloWorldApp.Functions.G_1.Out.S_1'
MAX_RESPONSE = 64 * 1024
MAX_EXACT_INTEGER = 2 ** 53
MIN_DURATION = 10
RUNTIME_AUTHORIZED = False  # Documentary Human GO covers offline implementation only.


class ActiveError(ValueError):
    pass


def _pairs(items):
    try:
        return h4._unique_json_pairs(items)
    except h4.ProtocolError as exc:
        raise ActiveError(str(exc)) from exc


def exact_float64_decimal(value):
    """Accept only finite exactly representable integer float64 demonstration values.

    The MARTe2 data type is float64; choosing integer values avoids formatting
    ambiguity in a short student demo. This is deliberately narrower than all
    possible float64 values and is not a generic signal converter.
    """
    if type(value) is not str or len(value) > 64 or not re.fullmatch(
            r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?', value, re.ASCII):
        raise ActiveError('Invalid float64 decimal syntax')
    try:
        decimal = Decimal(value)
    except InvalidOperation as exc:
        raise ActiveError('Invalid float64 decimal') from exc
    if not decimal.is_finite() or decimal != decimal.to_integral_value() or abs(decimal) > MAX_EXACT_INTEGER:
        raise ActiveError('Value must be a finite exact integer within float64 range')
    number = float(decimal)
    if not math.isfinite(number) or Decimal(int(number)) != decimal:
        raise ActiveError('float64 conversion is not exact')
    return int(number)


def static_plan(s05, identifier, profile):
    """Read, verify and classify one archived S05 scenario; never regenerate it."""
    info = s05.verify(identifier)
    params = info['params']
    model = s05.make_model(params)  # in-memory inspection of authentic deterministic generator
    if profile != 'MINIMAL' or params['N'] != 2 or params['M'] != 1 or params['P'] != 2:
        raise ActiveError('First ACTIVE demo permits N=2, M=1, P=2, MINIMAL only')
    copies = model['copies']
    outputs = copies[0]['outputs']
    target = outputs[0]
    roots = {root['name'] for root in model['roots']}
    writers = [signal for signal in model['writer_signals'] if signal['name'] == 'S_1']
    if (copies[0]['gam'] != 'G_1' or target['name'] != 'S_1' or
            target['source'] != 'DDB_1' or target['producer'] != 'G_1' or
            target['from_signal'] not in roots or 'S_1' not in model['unread_outputs'] or
            len(writers) != 1 or writers[0]['source'] != 'DDB_1' or
            writers[0]['type'] != 'float64' or writers[0]['value'] != target['value']):
        raise ActiveError('S_1 graph or writer is not the approved static topology')
    baseline = int(target['value'])
    if abs(baseline) > MAX_EXACT_INTEGER - 1000:
        raise ActiveError('No safely representable demonstration value')
    return dict(scenario_id=identifier, profile=profile, type='float64', elements=1,
                source='DDB_1', producer='G_1', consumer='IOGAM_Writer',
                canonical_candidate=CANONICAL, baseline=baseline,
                suggested_force=baseline + 1000,
                archived_config_sha256=info['profiles'][profile]['sha256'],
                duration_s=params['DURATION'], duration_sufficient=params['DURATION'] >= MIN_DURATION,
                runtime_mapping_verified=False, native_force_authorized=False)


def select_discovered_target(parts, plan):
    """I12-style discovery with stricter exact S05 alias/type/ID matching."""
    if not parts or not isinstance(parts, (list, tuple)):
        raise ActiveError('No DISCOVER responses')
    records = []
    for part in parts:
        if type(part) is not str or len(part) > MAX_RESPONSE:
            raise ActiveError('Invalid DISCOVER frame')
        try:
            obj = json.loads(part, object_pairs_hook=_pairs)
        except (ValueError, TypeError) as exc:
            raise ActiveError('Malformed DISCOVER JSON') from exc
        if not isinstance(obj, dict) or not isinstance(obj.get('Signals'), list):
            raise ActiveError('DISCOVER Signals missing')
        records.extend(obj['Signals'])
        if len(records) > 4096:
            raise ActiveError('DISCOVER catalog too large')
    if any(not isinstance(row, dict) for row in records):
        raise ActiveError('Malformed DISCOVER signal record')
    exact = [row for row in records if row.get('name') == plan['canonical_candidate']]
    if len(exact) != 1:
        raise ActiveError('Target not uniquely DISCOVERed')
    target = exact[0]
    sid = target.get('id')
    if (str(target.get('type', '')).lower() != 'float64' or
            type(target.get('elements')) is not int or target['elements'] != 1 or
            type(sid) is not int or not 0 <= sid <= 0xFFFFFFFF):
        raise ActiveError('Target type, scalar size or ID mismatch')
    if sum(1 for row in records if row.get('id') == sid) != 1:
        raise ActiveError('DISCOVER ID shared by another alias')
    return target['name'], sid


def parse_value_reply(payload, terminator, expected_name):
    """I12 VALUE framing adapted to single float64 (not its uint32 parser)."""
    if terminator != 'OK VALUE' or type(payload) is not str or len(payload) > MAX_RESPONSE:
        raise ActiveError('VALUE terminator or frame invalid')
    try:
        obj = json.loads(payload, object_pairs_hook=_pairs)
    except (ValueError, TypeError) as exc:
        raise ActiveError('Malformed VALUE JSON') from exc
    if not isinstance(obj, dict) or set(obj) != {'Name', 'Value', 'Elements', 'Truncated'}:
        raise ActiveError('Unexpected VALUE schema')
    if (obj['Name'] != expected_name or type(obj['Elements']) is not int or
            obj['Elements'] != 1 or obj['Truncated'] is not False or
            type(obj['Value']) is not str):
        raise ActiveError('VALUE identity/type/truncation mismatch')
    return exact_float64_decimal(obj['Value'])


def _read_discovery(wire):
    chunks, part = [], []
    total = 0
    for _ in range(4096):
        line = wire.line()
        if not isinstance(line, str):
            raise ActiveError('Non-text DISCOVER line')
        total += len(line)
        if total > MAX_RESPONSE:
            raise ActiveError('DISCOVER exceeds bounded limit')
        if line in ('OK DISCOVER_PART', 'OK DISCOVER'):
            if not part:
                raise ActiveError('Empty DISCOVER part')
            chunks.append('\n'.join(part))
            if line == 'OK DISCOVER':
                return chunks
            part = []
        elif line.startswith('ERR') or line.startswith('ERROR'):
            raise ActiveError('DISCOVER service rejection')
        else:
            part.append(line)
    raise ActiveError('DISCOVER has too many frames')


def _value(wire, canonical):
    wire.sendall(('VALUE ' + canonical + '\n').encode('ascii'))
    return parse_value_reply(wire.line(), wire.line(), canonical)


def _double_observation(wire, canonical, expected, pause):
    first = _value(wire, canonical)
    pause()
    second = _value(wire, canonical)
    if first != expected or second != expected:
        raise ActiveError('Two observations do not confirm the expected value')
    return (first, second)


def exercise_protocol_offline(wire, plan, force_value, attest, pause):
    """Inject fake line transport in offline tests. NEVER creates a network client.

    Live use is prohibited by this candidate. A separately approved bridge
    would also need process death checks, bounded real I/O, lifecycle and
    end-of-run evidence integration. This function only tests protocol logic.
    """
    if RUNTIME_AUTHORIZED or not callable(attest) or not callable(pause):
        raise ActiveError('Offline protocol injection contract invalid')
    if plan['runtime_mapping_verified'] or plan['native_force_authorized']:
        raise ActiveError('Offline plan cannot claim native authority')
    if not plan['duration_sufficient']:
        raise ActiveError('Scenario duration is insufficient for future ACTIVE smoke')
    forced = exact_float64_decimal(str(force_value))
    if forced != plan['suggested_force'] or forced == plan['baseline']:
        raise ActiveError('Only the prevalidated demonstration value is accepted')
    result = {'force_ack': False, 'effect_observed': False,
              'unforce_ack': False, 'restoration_observed': False,
              'scientific_status': 'NOT_TESTED', 'shutdown_status': 'NOT_TESTED',
              'timing_status': 'NOT_QUALIFIED'}
    wire.sendall(b'DISCOVER\n')
    canonical, _ = select_discovered_target(_read_discovery(wire), plan)
    result['baseline_observations'] = _double_observation(wire, canonical, plan['baseline'], pause)
    if attest() is not True:
        raise ActiveError('Private service ownership not verified')
    sent = False
    failure = None
    try:
        sent = True  # uncertainty after writing requires UNFORCE attempt
        wire.sendall(('FORCE ' + canonical + ' ' + str(forced) + '\n').encode('ascii'))
        if wire.line() != 'OK FORCE 1':
            raise ActiveError('FORCE ACK missing or ambiguous')
        result['force_ack'] = True
        result['forced_observations'] = _double_observation(wire, canonical, forced, pause)
        result['effect_observed'] = True
    except (ActiveError, OSError) as exc:
        failure = str(exc)
    finally:
        if sent:
            try:
                if attest() is not True:
                    raise ActiveError('Lost ownership; UNFORCE cannot be safely addressed')
                wire.sendall(('UNFORCE ' + canonical + '\n').encode('ascii'))
                if wire.line() != 'OK UNFORCE 1':
                    raise ActiveError('UNFORCE ACK missing or ambiguous')
                result['unforce_ack'] = True
                result['restored_observations'] = _double_observation(wire, canonical, plan['baseline'], pause)
                result['restoration_observed'] = True
            except (ActiveError, OSError) as exc:
                result['closeout_error'] = str(exc)
    if failure:
        result['force_error'] = failure
    result['status'] = ('OFFLINE_SIMULATED_SEQUENCE_PASS'
                        if result['effect_observed'] and result['restoration_observed'] else
                        'OFFLINE_SIMULATED_SEQUENCE_FAIL')
    return result
