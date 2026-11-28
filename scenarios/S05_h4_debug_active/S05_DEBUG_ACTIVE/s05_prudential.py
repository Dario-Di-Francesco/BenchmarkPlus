"""S05 advisory geometry and historical recommendations (offline only).

The approved straight line is not a functional, semantic, safety or RT
qualification. No function here generates a scenario, opens a connection,
changes a plan, starts a process or grants native execution authority.
"""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import h4_i12_reuse as h4
from s05_tcp_preflight import evaluate_tcp_budget

CATALOG = Path(__file__).with_name('s05_prudential_cases.json')
CATALOG_SHA256 = '648b4931fee02801daec0771f899058267739af96df3df30cd19dc617da638f4'
HISTORICAL_PROTOCOLS = ('PLUS20_SIMULTANEOUS_20S', 'EXTREME_SIMULTANEOUS_95S')
KNOWN_PROTOCOLS = HISTORICAL_PROTOCOLS + (
    'COMBINED_95S_PRE_DISCOVER_OWNER', 'STUDENT_PRIVATE_SMOKE_SEQUENTIAL',
    'STUDENT_EXACT33_SEQUENTIAL')
LOAD = ('trace', 'monitor', 'force', 'value')


def load_catalog():
    """Read the pinned local evidence-derived catalog, never runtime results."""
    data = CATALOG.read_bytes()
    if hashlib.sha256(data).hexdigest() != CATALOG_SHA256:
        raise ValueError('Prudential catalog integrity mismatch')
    obj = json.loads(data)
    if obj['schema'] != 'S05_PRUDENTIAL_CATALOG_1' or len(obj['observations']) != 25:
        raise ValueError('Unsupported prudential catalog')
    return obj['observations']


def geometry(signals, frequency_hz):
    """Exact coordinate-only membership; generator validity is a separate check."""
    if (type(signals) is not int or type(frequency_hz) is not int or
            signals < 7 or not 1 <= frequency_hz <= 1_000_000):
        raise ValueError('Invalid S05 coordinates (integer S >= 7, 1 <= FREQ <= 1000000)')
    limit = Fraction(3799, 20) - Fraction(199, 378) * signals
    return {'signals': signals, 'frequency_hz': frequency_hz,
            'limit_hz': limit,
            'inside': 3780 * frequency_hz + 1990 * signals <= 718011}


def scenario_geometry(params):
    """Reuse the original generator's validation, without generating anything."""
    import s05
    p = s05.normalized_params(params)
    return geometry((p['M'] + 1) * p['P'] + 3, p['FREQ'])


def selection_identity(plan):
    return {(item['source'], item['signal']):
            (item['operation'], plan['force_values'].get(item['signal']))
            for item in plan['selected']}


def _sets(plan):
    sets = {key: set() for key in LOAD}
    for (source, signal), (operation, _) in selection_identity(plan).items():
        for key in h4.i11_features(operation):
            sets[key].add((source, signal))
    return sets


def _load_shape(plan):
    return Counter(tuple(sorted(h4.i11_features(item['operation'])))
                   for item in plan['selected'])


def _protocol_shape(plan, protocol):
    """Historical simultaneous observation is not the sequential menu policy."""
    s = _sets(plan)
    if protocol in HISTORICAL_PROTOCOLS + ('COMBINED_95S_PRE_DISCOVER_OWNER',):
        if not s['trace'] or not s['monitor'] or s['trace'] & s['monitor']:
            return False
        if protocol == 'EXTREME_SIMULTANEOUS_95S' and not s['force'] <= s['monitor']:
            return False
        # Original simultaneous controller reads every selected point (VALUE).
        if len(s['value']) != len(plan['selected']):
            return False
    return True


def make_request(params, plan, protocol_id, *, readback_ms=50):
    """Pure request for a named protocol. The existing menu supplies its own ID.

    Historical protocol IDs are only used to compare a proposed/observed
    simultaneous experiment, never to select the student native controller.
    """
    import s05
    p = s05.normalized_params(params)
    geo = scenario_geometry(p)
    if protocol_id not in KNOWN_PROTOCOLS or type(readback_ms) is not int or readback_ms < 0:
        raise ValueError('Unknown protocol or invalid readback')
    if plan['scenario'] != 'S05_' + s05.scenario_id(p) or plan['duration_s'] != p['DURATION']:
        raise ValueError('Plan/scenario identity mismatch')
    body = {k: v for k, v in plan.items() if k != 'plan_sha256'}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'),
                                      ensure_ascii=True).encode('ascii')).hexdigest()
    if digest != plan['plan_sha256']:
        raise ValueError('Plan integrity mismatch')
    if plan['profile'] not in ('MINIMAL', 'TEST'):
        raise ValueError('Unsupported profile')
    # Reuse the existing strict selection/count validator; no timing claim.
    counts = evaluate_tcp_budget(plan, protocol='exploratory',
                                 control_window_s=15.0, gap_s=.010)['counts']
    return {**geo, 'params': p, 'plan': plan, 'profile': plan['profile'],
            'protocol_id': protocol_id, 'readback_ms': readback_ms,
            'monitor_period_ms': plan['monitor_period_ms'],
            'load': {k: counts[k] for k in LOAD},
            'shape_compatible': _protocol_shape(plan, protocol_id)}


def _exact_plan(request, case):
    return (request['params'] == case['params'] and
            request['plan'] == case['plan'])


def _same_protocol(request, case):
    return (request['protocol_id'] == case['protocol_id'] and
            request['readback_ms'] == case['readback_ms'])


def _positive_candidate(case):
    geo = scenario_geometry(case['params'])
    return (case['protocol_id'] in HISTORICAL_PROTOCOLS and
            case['native_duration_s'] == (20 if case['protocol_id'] == HISTORICAL_PROTOCOLS[0] else 95) and
            case['tcp_gap_ms'] == 10 and
            geo['signals'] == case['signals'] and geo['frequency_hz'] == case['frequency_hz'] and
            case['classification'] == 'EXPLORATORY_FUNCTIONAL_PASS' and
            case['debug_complete'] is True and case['functional_status'] == 'PASS' and
            case['evidence_level'] == 'NATIVE_ARCHIVE_INCLUDED' and
            case['raw_evidence_verified'] is True and case['verified_positive'] is True and
            case['generable'] is True and
            case['owner_status'] == 'OWNED_LOOPBACK_TCP_ESTABLISHED' and
            case['closeout_status'] in ('CLEAN', 'VERIFIED_PRIVATE_SESSION_ENDED') and
            all(case['ack'].get(k) == case['force'] for k in
                ('force_ack_count', 'force_observed_count', 'unforce_ack_count', 'restored_count')) and
            geo['inside'] and
            _protocol_shape(case['plan'], case['protocol_id']))


def distance_squared(request, case):
    """Relative Euclidean distance squared; exact ordering without float ties."""
    return (Fraction(case['signals'] - request['signals'], request['signals']) ** 2 +
            Fraction(case['frequency_hz'] - request['frequency_hz'], request['frequency_hz']) ** 2)


def ranking_key(request, case):
    # The tie-break is the sum of absolute relative count differences; zero
    # requested counts use denominator 1, never divide by zero.
    load_difference = sum(Fraction(abs(case[k] - request['load'][k]),
                                   max(1, request['load'][k])) for k in LOAD[:3])
    return distance_squared(request, case), load_difference, case['case_id'], case['attempt']


def recommend(request, observations, *, required_params=None, minimum_load=None,
              required_selections=None):
    """Return nearest compatible, genuinely observed positive case, or None.

    By default preserve every operation count, profile, planned duration,
    MONITOR period, protocol and readback. Explicit minimum_load overrides
    only the named count's equality with >=. Additional hard requirements
    (parameters including 'signals', source/signal + operation/FORCE value)
    are filters, never weights. No implicit protocol/load relaxation.
    """
    required_params = dict(required_params or {})
    minimum_load = dict(minimum_load or {})
    required_selections = dict(required_selections or {})
    if set(required_params) - (set(request['params']) | {'signals'}):
        raise ValueError('Unknown required parameter')
    if (set(minimum_load) - set(LOAD) or any(type(v) is not int or v < 0
                                               for v in minimum_load.values())):
        raise ValueError('Invalid minimum Debug load')
    if not request['shape_compatible']:
        return None
    candidates = []
    for case in observations:
        if (not _positive_candidate(case) or not _same_protocol(request, case) or
                request['profile'] != case['profile'] or
                request['params']['DURATION'] != case['params']['DURATION'] or
                request['monitor_period_ms'] != case['monitor_period_ms']):
            continue
        if any(case[k] < minimum_load[k] if k in minimum_load else
               case[k] != request['load'][k] for k in LOAD):
            continue
        # Counts alone can hide different TRACE/MONITOR/FORCE overlap.
        # Preserve operation-combination distribution for exact-load requests.
        if not minimum_load and _load_shape(request['plan']) != _load_shape(case['plan']):
            continue
        fields = {**case['params'], 'signals': case['signals']}
        if any(fields[k] != v for k, v in required_params.items()):
            continue
        identities = selection_identity(case['plan'])
        if any(identities.get(k) != v for k, v in required_selections.items()):
            continue
        candidates.append(case)
    return min(candidates, key=lambda case: ranking_key(request, case)) if candidates else None


def recommend_creation(params, observations, *, required_params=None):
    """Application-only advice: Debug load and protocol are not selected yet.

    Prefer identical N/M/P, then approved relative S/FREQ distance. Resolve
    remaining ties by changed parameter count, relative parameter differences
    and historical ID. Return an intact observed case, never a projection.
    This is not the load-aware recommendation or a native authorization.
    """
    import s05
    request = s05.normalized_params(params)
    geo = scenario_geometry(request)
    required = dict(required_params or {})
    if set(required) - (set(request) | {'signals'}):
        raise ValueError('Unknown required parameter')
    if geo['inside']:
        return None
    def rank(case):
        actual = case['params']
        topology_changed = any(actual[k] != request[k] for k in ('N', 'M', 'P'))
        changed = sum(actual[k] != request[k] for k in request)
        relative = sum(Fraction(abs(actual[k] - request[k]), max(1, abs(request[k])))
                       for k in request if k != 'FREQ')
        return topology_changed, distance_squared(geo, case), changed, relative, case['case_id'], case['attempt']
    candidates = [c for c in observations if _positive_candidate(c) and
                  all(({**c['params'], 'signals': c['signals']})[k] == v
                      for k, v in required.items())]
    return min(candidates, key=rank) if candidates else None


def assess(request, observations, **requirements):
    """Separate geometry, exact historical evidence and recommendation."""
    matches = [c for c in observations if _exact_plan(request, c)]
    exact = [c for c in matches if _same_protocol(request, c)]
    other = [c for c in matches if not _same_protocol(request, c)]
    if not exact:
        status = 'NON_VERIFIED'
    elif any(c['classification'] != 'EXPLORATORY_FUNCTIONAL_PASS' for c in exact):
        status = 'OBSERVED_FAIL_OR_STOP'
    elif all(c['verified_positive'] for c in exact):
        status = 'OBSERVED_FUNCTIONAL_PASS_NOT_RT'
    else:
        status = 'REPORT_ONLY_OR_PARTIAL'
    alternative = None
    if not request['inside'] or status == 'OBSERVED_FAIL_OR_STOP':
        alternative = recommend(request, observations, **requirements)
    return {'geometry_status': 'INSIDE_PRUDENTIAL_MODEL' if request['inside'] else
            'OUTSIDE_PRUDENTIAL_MODEL', 'evidence_status': status,
            'exact': exact, 'same_plan_other_protocol': other,
            'same_coordinates_other_plan': [c for c in observations
                if c['signals'] == request['signals'] and c['frequency_hz'] == request['frequency_hz']
                and not _exact_plan(request, c)],
            'recommendation': alternative, 'native_execution_authorized': False}


def _print_geometry(geo):
    print('\n--- S05 PRUDENTIAL FRONTIER (ADVISORY ONLY) ---')
    print(f'Recorded signals (including 3 timing): {geo["signals"]}; nominal frequency: {geo["frequency_hz"]} Hz')
    limit = geo['limit_hz']
    print('Prudential frequency limit: ' + (f'{float(limit):.2f} Hz' if limit >= 0 else
                                           'no positive frequency at this signal count'))
    print('GEOMETRY=' + ('INSIDE_PRUDENTIAL_MODEL' if geo['inside'] else 'OUTSIDE_PRUDENTIAL_MODEL'))
    print('Inside is not a demonstrated PASS; outside is not proof of impossibility.')
    print('Linear reference plot: docs/S05_PRUDENTIAL_FRONTIER_REFERENCE.png')


def show_creation_preview(params):
    """Print a short student-facing preview, returning the historical option."""
    geo = scenario_geometry(params)
    print(f'Recorded signals: {geo["signals"]} | Frequency: {geo["frequency_hz"]} Hz')
    limit = geo['limit_hz']
    if geo['inside']:
        print('Configuration inside the prudential region (not a guarantee of PASS).')
        return None
    print('WARNING: Configuration outside the prudential region.')
    print('Prudential frequency limit: ' + (f'{float(limit):.2f} Hz' if limit >= 1 else
          'no positive frequency at this signal count'))
    case = recommend_creation(params, load_catalog())
    if case is None:
        print('No previously tested positive alternative is available.')
        return None
    print('Recommended configuration (historical functional PASS; semantic ' +
          str(case['semantic_status']) + '; not RT-qualified):')
    for key in ('N', 'M', 'P', 'FREQ', 'SEED', 'DURATION', 'CONST_VALUE'):
        old, new = params[key], case['params'][key]
        if old != new:
            print(f'  {key}: {old} -> {new}' + (' Hz' if key == 'FREQ' else ''))
    print(f'  Recorded signals: {geo["signals"]} -> {case["signals"]}')
    print('Historical Debug load: TRACE={trace}, MONITOR={monitor}, FORCE={force}'.format(**case))
    print('Debug choices and execution compatibility will be checked when you run.')
    print('Run can reuse the tested settings or accept your own selection through the general private route; a new run is exploratory.')
    return case


def _print_observation(case, label):
    print(f'{label}: case {case["case_id"]}/{case["attempt"]} | {case["signals"]} signals / '
          f'{case["frequency_hz"]} Hz | {case["protocol_id"]}')
    print(f'  Debug complete={case["debug_complete"]}; original status={case["status"]}; '
          f'functional={case["functional_status"] or "NOT_RECORDED_IN_REPORT"}; '
          f'semantic={case["semantic_status"] or "NOT_RECORDED_IN_REPORT"}; '
          f'evidence={case["evidence_level"]}; classification={case["classification"]}')
    print(f'  Original native duration={case["native_duration_s"]} s; MONITOR={case["monitor_period_ms"]} ms; '
          f'TCP gap={case["tcp_gap_ms"]} ms; readback={case["readback_ms"]} ms')
    if case['first_error']:
        print('  Original first error: ' + case['first_error'])
    if case['errors']:
        print('  Recorded errors: ' + '; '.join(case['errors']))


def _print_alternative(request, case):
    _print_observation(case, 'HISTORICAL_ALTERNATIVE_REQUIRES_EXPLICIT_ACCEPTANCE')
    print('  Already completed with functional PASS in the observed conditions; not RT-qualified.')
    print(f'  Relative Euclidean distance: {float(distance_squared(request, case))**.5:.6f}')
    print('  Exact alternative scenario: ' + case['scenario_id'])
    print('  Parameters (request -> alternative): ' + ', '.join(
        f'{k}={request["params"][k]} -> {v}' for k, v in case['params'].items()))
    print(f'  Recorded signals: {request["signals"]} -> {case["signals"]}; profile: {case["profile"]}')
    print('  Debug load (request -> alternative): ' + ', '.join(
        f'{k.upper()}={request["load"][k]} -> {case[k]}' for k in LOAD))
    print(f'  Historical protocol: {case["protocol_id"]}; native duration={case["native_duration_s"]} s; '
          f'MONITOR={case["monitor_period_ms"]} ms; TCP gap={case["tcp_gap_ms"]} ms; '
          f'readback={case["readback_ms"]} ms; simultaneous window=1.5 s')
    if case['scope']:
        print('  Historical timing: ' + ', '.join(f'{k}={case["scope"][k]}' for k in
              ('discovery_max_s','active_max_s','outer_watchdog_s') if k in case['scope']))
    print('  Plan SHA256: ' + case['plan_sha256'])
    print('  Archived configuration SHA256: ' + case['config_sha256'])
    before, after = selection_identity(request['plan']), selection_identity(case['plan'])
    removed = sorted(set(before) - set(after)); added = sorted(set(after) - set(before))
    changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    print(f'  Selection differences: removed={len(removed)}, added={len(added)}, changed={len(changed)}')
    for key in removed:
        print(f'    REMOVE {key[0]}/{key[1]} {before[key][0]}' +
              (f' FORCE={before[key][1]}' if before[key][1] is not None else ''))
    for key in added + changed:
        op, value = after[key]
        old = (f' (was {before[key][0]}, FORCE={before[key][1]})' if key in before else '')
        print(f'    {"CHANGE" if key in before else "ADD"} {key[0]}/{key[1]} {op}' +
              (f' FORCE={value}' if value is not None else '') + old)
    print('  Exact selection (all points and FORCE values):')
    for (source, signal), (op, value) in sorted(after.items()):
        print(f'    {source}/{signal} {op}' + (f' FORCE={value}' if value is not None else ''))
    print('  Evidence is tied to the original identity and protocol, not the coordinates alone.')
    print('  Select/create the recommended scenario to attempt a NEW private experiment; no permission granted to this request.')


def show_debug_review(plan, catalog, *, exact33=False, student=False):
    """Consultative integration: print evidence, never mutate selection or launch.

    This legacy review describes the old sequential path. A simultaneous historical
    alternative is shown only as a separate conditional comparison, not
    as an executable/equivalent student plan. No new prompt or auto-change.
    """
    geo = scenario_geometry(catalog['params'])
    if (geo['signals'] != len(catalog['signals']) or
            plan['profile'] != catalog['profile'] or
            plan['archived_config_sha256'] != catalog['archived_config_sha256']):
        raise ValueError('Plan and authenticated catalog identity mismatch')
    if student:
        protocol = 'STUDENT_EXACT33_SEQUENTIAL' if exact33 else 'STUDENT_PRIVATE_SMOKE_SEQUENTIAL'
        request = make_request(catalog['params'], plan, protocol)
        observations = load_catalog()
        result = assess(request, observations)
        print('Prudential region: ' + ('inside' if geo['inside'] else 'outside'))
        print('Evidence for these Debug settings and current protocol: ' + result['evidence_status'])
        for case in result['same_plan_other_protocol']:
            print(f'Historical Debug result (different protocol): functional={case["functional_status"]}; '
                  f'semantic={case["semantic_status"]}. Not equivalent to this run.')
        if not geo['inside'] or any(c['classification'] != 'EXPLORATORY_FUNCTIONAL_PASS'
                                     for c in result['same_plan_other_protocol']):
            print('No compatible observed alternative for the current student protocol.')
            for historical in HISTORICAL_PROTOCOLS:
                proposed = make_request(catalog['params'], plan, historical, readback_ms=50)
                case = recommend(proposed, observations)
                if case is not None:
                    print(f'Historical comparison only: {case["signals"]} signals / {case["frequency_hz"]} Hz; '
                          'functional PASS; semantic ' + str(case['semantic_status']))
                    changes = [f'{k}: {request["params"][k]} -> {v}' for k,v in case['params'].items()
                               if request['params'][k] != v]
                    print('  ' + '; '.join(changes))
                    print('Different Debug selections/protocol; not executable as this request.')
            print('To change the configuration, return to Create S05 scenario.')
        return
    _print_geometry(geo)
    print('Requested parameters: ' + ', '.join(f'{k}={v}' for k,v in catalog['params'].items()))
    protocol = 'STUDENT_EXACT33_SEQUENTIAL' if exact33 else 'STUDENT_PRIVATE_SMOKE_SEQUENTIAL'
    request = make_request(catalog['params'], plan, protocol)
    print('Student protocol: ' + protocol + ' (sequential TRACE/MONITOR policy)')
    print('Catalog scope: simultaneous experimental cases 56-79; original sequential evidence is not reclassified.')
    print('Requested Debug load: ' + ', '.join(f'{k.upper()}={v}' for k,v in request['load'].items()))
    print('Requested MONITOR period: ' + str(request['monitor_period_ms']) + ' ms')
    observations = load_catalog()
    assessment = assess(request, observations)
    print('EVIDENCE_FOR_CURRENT_PROTOCOL=' + assessment['evidence_status'])
    for case in assessment['exact']:
        _print_observation(case, 'EXACT_OBSERVATION')
    for case in assessment['same_plan_other_protocol']:
        _print_observation(case, 'SAME_PLAN_DIFFERENT_PROTOCOL_NOT_EQUIVALENT')
    for case in assessment['same_coordinates_other_plan']:
        _print_observation(case, 'SAME_COORDINATES_OTHER_PLAN_NOT_EQUIVALENT')
    if request['inside'] and not any(c['classification'] != 'EXPLORATORY_FUNCTIONAL_PASS'
                                     for c in assessment['same_plan_other_protocol']):
        return
    print('NO_COMPATIBLE_OBSERVED_ALTERNATIVE_FOR_CURRENT_STUDENT_PROTOCOL')
    # Compare separately by historical protocol; no pooling of incompatible
    # timing envelopes and no interpretation of a menu plan as simultaneous.
    print('Optional historical comparison only, if the different protocol and all shown changes are accepted:')
    any_reference = False
    for historical in HISTORICAL_PROTOCOLS:
        proposed = make_request(catalog['params'], plan, historical, readback_ms=50)
        case = recommend(proposed, observations)
        if case is not None:
            any_reference = True
            _print_alternative(proposed, case)
            print('  Tested settings may be reused, or edited, through the general private route for inside-region scenarios.')
        else:
            reason = ' (selected operations incompatible with this simultaneous protocol)' if not proposed['shape_compatible'] else ''
            print('  NO_COMPATIBLE_HISTORICAL_ALTERNATIVE: ' + historical + reason)
    if any_reference:
        print('To change parameters, return to the existing menu and explicitly choose/create a scenario.')
    print('The current request is unchanged. The original native eligibility and confirmation remain authoritative.')
