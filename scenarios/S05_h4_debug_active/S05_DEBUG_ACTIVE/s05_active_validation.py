#!/usr/bin/env python3
"""Read-only, dynamic S05 ACTIVE validation components (R0.7 Stage 2).

Reuse the untouched S05 FileWriter validator for structural, counter, time and
cycle-time verification, and the H4 R4.2 three-phase FORCE validation idea.
The normal S05 semantic validator deliberately reports a forced mismatch;
we never erase or relabel that result. All *other* signals must remain normal.

This is NOT an authoritative native-session verdict: shutdown, manifest,
provenance and cross-file lifecycle attestation still require Stage 3.
No MARTe2 execution, commands, sockets or writes are performed here.
"""
import argparse
import json
import math
from pathlib import Path
import struct
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / 'suite' / 'scenarios' / 'S05_academic'))

import h4_i12_reuse as h4
import s05
import validate_s05_binary as original
from s05_active_bridge import revalidate_plan
from s05_debug_active_session import ActiveError, exact_float64_decimal

SCHEMA = 'S05_ACTIVE_VALIDATION_COMPONENTS_V1'
MAX_BINARY_BYTES = 512 * 1024 * 1024  # Bounded offline educational assessment.
MIN_RECORDS = 50  # Reuse the H4 R4.2 ACTIVE minimum, not the S05 normal minimum of 2.


class ValidationError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise ValidationError(code)


def _float(value):
    require(type(value) in (int, float) and math.isfinite(value), 'NONFINITE_OR_NONNUMERIC_VALUE')
    return float(value)


def _force_targets(plan, catalog):
    """All signal names and baseline values come from the authenticated S05 model."""
    chosen = {}
    for row in plan['selected']:
        if 'force' not in h4.i11_features(row['operation']):
            continue
        name = row['signal']
        expected = catalog['signals'][name]
        require(expected['force_preview_eligible'] and row['source'] == expected['data_source'] and
                row['type'] == 'float64' and name not in chosen,
                'FORCE_TARGET_NOT_QUALIFIED')
        # The original Stage 2 binary proof assumes all unforced signals stay
        # unchanged. R_* and intermediate S_* can change their downstream
        # dependents. Do not misclassify those experiments as valid until a
        # separate graph/dependency-aware ACTIVE validator is proven.
        require(expected['leaf'] and expected['producer'].startswith('G_'),
                'DEPENDENCY_AWARE_FORCE_VALIDATION_NOT_YET_QUALIFIED:' + name)
        forced = exact_float64_decimal(plan['force_values'][name])
        baseline = exact_float64_decimal(str(expected['expected']))
        require(forced != baseline, 'FORCE_EQUAL_TO_BASELINE')
        chosen[name] = {'baseline': baseline, 'forced': forced}
    require(len(chosen) <= 1 and len(chosen) == len(plan['force_values']), 'FORCE_PLAN_UNSUPPORTED')
    return chosen


def validate_binary(plan, binary_path):
    """Validate the entire S05 FileWriter payload using a *dynamic* writer manifest.

    Functional checks remain authoritative in untouched S05 scientific code.
    ACTIVE values are checked independently and strictly for every record.
    """
    catalog = revalidate_plan(s05, plan)
    forced = _force_targets(plan, catalog)
    path = Path(binary_path)
    require(not path.is_symlink() and path.is_file(), 'BINARY_UNSAFE_OR_MISSING')
    before = path.stat()
    require(0 < before.st_size <= MAX_BINARY_BYTES, 'BINARY_SIZE_UNSUPPORTED')
    normal = original.validate(plan['scenario'], path, minimum=MIN_RECORDS)
    require(normal.get('FUNCTIONAL_BINARY_STATUS') == 'PASS' and
            normal.get('HEADER_STATUS') == 'PASS' and
            normal.get('RECORD_LAYOUT_STATUS') == 'PASS' and
            normal.get('COUNTER_STATUS') == 'PASS' and
            normal.get('TIME_STATUS') == 'PASS' and
            normal.get('CYCLE_TIME_STATUS') == 'PASS',
            'S05_ORIGINAL_FUNCTIONAL_CHECK_FAILED:' + normal.get('FIRST_ERROR_CODE', 'UNKNOWN'))
    # Do not whitelist the original semantic mismatch without confirming it
    # arose first on an explicitly forced signal; the full scan below checks
    # every unforced signal even if the original stopped at the first error.
    if forced:
        require(normal.get('FIRST_ERROR_CODE') in ('NONE', 'SIGNAL_VALUE_MISMATCH') and
                (normal.get('FIRST_ERROR_CODE') == 'NONE' or normal.get('SIGNAL_NAME') in forced),
                'UNAUTHORIZED_ORIGINAL_SEMANTIC_MISMATCH')
    else:
        require(normal.get('BINARY_STATUS') == 'PASS', 'S05_ORIGINAL_SEMANTIC_CHECK_FAILED')

    metadata = s05.verify(plan['scenario'])['writer_signals']
    require(len(metadata) > 3, 'S05_WRITER_METADATA_MISSING')
    names = [item['name'] for item in metadata]
    require(len(names) == len(set(names)), 'WRITER_DUPLICATE_SIGNAL')
    require(set(forced) <= set(names), 'FORCE_ABSENT_FROM_WRITER')
    layout = struct.Struct('<' + ''.join(original.TYPE[item['type']][1] for item in metadata))
    header_bytes = 4 + original.HEADER_SIGNAL_BYTES * len(metadata)
    require((before.st_size-header_bytes) % layout.size == 0, 'BINARY_RECORD_ALIGNMENT')
    n = (before.st_size-header_bytes) // layout.size
    require(n >= MIN_RECORDS, 'INSUFFICIENT_ACTIVE_RECORDS')
    phase_state = {name: 0 for name in forced}  # 0=before, 1=forcing, 2=after
    spans = {name: {'start': None, 'end': None, 'samples': 0} for name in forced}
    with path.open('rb') as inp:
        inp.seek(header_bytes)
        for i in range(n):
            data = inp.read(layout.size)
            require(len(data) == layout.size, 'SHORT_BINARY_RECORD')
            fields = layout.unpack(data)
            for idx in range(3, len(metadata)):
                name = metadata[idx]['name']
                observed = _float(fields[idx])
                baseline = _float(metadata[idx]['value'])
                if name not in forced:
                    require(observed == baseline, 'UNFORCED_SIGNAL_CHANGED:' + name)
                    continue
                target = forced[name]['forced']
                require(observed in (baseline, target), 'FORCED_SIGNAL_UNEXPECTED_VALUE:' + name)
                state = phase_state[name]
                if observed == target:
                    require(state != 2, 'FORCE_NONCONTIGUOUS:' + name)
                    if state == 0:
                        require(i >= 1, 'FORCE_NO_BASELINE_BEFORE:' + name)
                        phase_state[name] = 1
                        spans[name]['start'] = i
                    spans[name]['end'] = i
                    spans[name]['samples'] += 1
                elif state == 1:
                    phase_state[name] = 2
    for name, span in spans.items():
        require(phase_state[name] == 2 and span['samples'] >= 2 and
                span['end'] is not None and span['end'] < n-1,
                'FORCE_OR_UNFORCE_NOT_RECORDED:' + name)
        span['before_samples'] = span['start']
        span['after_samples'] = n - span['end'] - 1
        span['first_forced_record'] = span.pop('start') + 1  # 1-based
        span['last_forced_record'] = span.pop('end') + 1
        span['baseline'] = forced[name]['baseline']
        span['forced_value'] = forced[name]['forced']
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            'BINARY_CHANGED_DURING_ASSESSMENT')
    return {
        'binary_active_status': 'PASS',
        'normal_s05_functional_status': normal['FUNCTIONAL_BINARY_STATUS'],
        'normal_s05_semantic_status': normal['SEMANTIC_BINARY_STATUS'],
        'normal_s05_first_error': normal['FIRST_ERROR_CODE'],
        'records': n, 'signal_count': len(metadata), 'force_phases': spans,
        'unforced_signals_verified': [name for name in names[3:] if name not in forced],
    }


def validate_protocol(plan, evidence):
    """Cross-check typed R0.6 controller evidence against selected H4 operations.

    Controller evidence alone is never an authoritative result; the caller
    still needs authenticated native lifecycle evidence and shutdown proof.
    """
    catalog = revalidate_plan(s05, plan)
    forced = _force_targets(plan, catalog)
    require(type(evidence) is dict and not evidence.get('errors'), 'CONTROLLER_ERRORS_OR_INVALID')
    require(evidence.get('active_status') == 'NATIVE_PROTOCOL_OBSERVED_NOT_SCIENTIFIC_PASS' and
            evidence.get('session_ownership') == 'OWNED_LOOPBACK_TCP_ESTABLISHED' and
            evidence.get('mapping_status') == 'VERIFIED_SELECTED_CANONICAL_AND_TYPES',
            'ACTIVE_CONTROLLER_IDENTITY_OR_STATUS_UNVERIFIED')
    require(evidence.get('scientific_status') == 'SEPARATE_ORIGINAL_VALIDATOR' and
            evidence.get('timing_status') == 'NOT_QUALIFIED' and
            evidence.get('same_cycle') == 'NOT_VERIFIED', 'ACTIVE_PROTOCOL_SCOPE_UNVERIFIED')
    features = {(x['source'], x['signal']): h4.i11_features(x['operation']) for x in plan['selected']}
    by_feat = {f: {f'{p}/{n}' for (p,n),s in features.items() if f in s}
               for f in ('value','trace','monitor','force')}
    expected = {'value': 'OBSERVED_ONLY', 'trace': 'TYPED_UDP_OBSERVED_ONLY',
                'monitor': 'TYPED_UDP_OBSERVED_ONLY'}
    for feat, status in expected.items():
        require(evidence.get(feat + '_status') == (status if by_feat[feat] else 'NOT_REQUESTED'),
                'MISSING_' + feat.upper() + '_OBSERVATION')
    value_observations = evidence.get('value_observations', {})
    require(type(value_observations) is dict and set(value_observations) == by_feat['value'],
            'VALUE_SIGNAL_COVERAGE_MISMATCH')
    for key, values in value_observations.items():
        source, name = key.split('/', 1)
        baseline = catalog['signals'][name]['expected']
        expected_value = forced[name]['forced'] if name in forced else baseline
        if expected_value is not None:
            require(type(values) is list and len(values) == 2 and
                    all(_float(x) == float(expected_value) for x in values),
                    'VALUE_SAMPLES_INCORRECT:' + key)
        else:
            require(type(values) is list and len(values) == 2 and
                    all(type(x) is int and 0 <= x <= 2**32-1 for x in values),
                    'VALUE_UINT32_SAMPLES_INVALID:' + key)
    if forced:
        name = next(iter(forced))
        base, target = forced[name]['baseline'], forced[name]['forced']
        require(all(evidence.get(x) is True for x in
                    ('force_ack','force_effect_observed','unforce_ack','restoration_observed')),
                'FORCE_OR_UNFORCE_UNVERIFIED')
        for field, expected_value in (('baseline_observations', base),
                                      ('forced_observations', target),
                                      ('restored_observations', base)):
            arr = evidence.get(field)
            require(type(arr) is list and len(arr) == 2 and
                    all(_float(x) == expected_value for x in arr),
                    'INVALID_' + field.upper())
    else:
        require(evidence.get('force_ack') is False and evidence.get('unforce_ack') is False and
                evidence.get('force_effect_observed') is False and
                evidence.get('restoration_observed') is False, 'UNREQUESTED_FORCE_EVIDENCE')
    return {'protocol_components_status': 'PASS',
            'observed_operations': {k:sorted(v) for k,v in by_feat.items()},
            'force_and_unforce_observed': bool(forced)}


def evaluate_components(plan, binary, protocol_evidence=None):
    """Evaluate components only; intentionally NEVER emits S05_ACTIVE_PASS."""
    report = {'schema': SCHEMA, 'active_verdict': 'NOT_ISSUED_OFFLINE',
              'rt_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED',
              'native_session_validation': 'NOT_PERFORMED'}
    try:
        report['binary'] = validate_binary(plan, binary)
        if protocol_evidence is not None:
            report['protocol'] = validate_protocol(plan, protocol_evidence)
            report['component_status'] = 'PASS'
        else:
            report['component_status'] = 'BINARY_ONLY_PASS'
    except (ValidationError, ActiveError, ValueError, TypeError, KeyError, OSError,
            struct.error, s05.ScenarioError) as exc:
        report['component_status'] = 'FAIL'
        report['reason'] = str(exc)
    return report


def _unique_json(pairs):
    doc = {}
    for key, value in pairs:
        require(key not in doc, 'DUPLICATE_JSON_FIELD')
        doc[key] = value
    return doc


def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline S05 dynamic ACTIVE component validation; no native verdict')
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--protocol-json', type=Path)
    args = parser.parse_args(argv)
    try:
        from s05_active_runtime import read_plan
        plan, _ = read_plan(args.plan)
        protocol = None
        if args.protocol_json:
            p = args.protocol_json
            require(not p.is_symlink() and p.is_file() and p.stat().st_size <= 2*1024*1024,
                    'UNSAFE_PROTOCOL_EVIDENCE')
            protocol = json.loads(p.read_text(encoding='ascii'), object_pairs_hook=_unique_json)
        result = evaluate_components(plan, args.binary, protocol)
    except (ValidationError, ActiveError, ValueError, OSError, TypeError, s05.ScenarioError) as exc:
        result = {'schema': SCHEMA, 'component_status': 'FAIL', 'reason': str(exc),
                  'active_verdict': 'NOT_ISSUED_OFFLINE',
                  'rt_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED'}
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    return 0 if result['component_status'] in ('PASS','BINARY_ONLY_PASS') else 1


if __name__ == '__main__':
    sys.exit(main())
