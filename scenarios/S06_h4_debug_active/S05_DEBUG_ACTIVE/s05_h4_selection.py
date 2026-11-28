"""S05 dynamic catalog and student plan, adapting S03-H4 I11/I12 selection only.

READ-ONLY OFFLINE PLANNING. No socket, subprocess, MARTe2, FORCE or UNFORCE.
I12's feature-combination table and validation are imported verbatim from
h4_i12_reuse.py; unlike H4's fixed sentinel catalog, S05 signals are derived
from the authenticated scenario.json and the unchanged S05 generator model.
"""
import hashlib
import json
import re

import h4_i12_reuse as h4
from s05_debug_active_session import ActiveError, exact_float64_decimal

# Plan size is bounded to match the native reader and avoid unbounded memory use.
# Signal and point counts follow the authenticated S05 scenario, NOT H4's
# historical five-sentinel/two-source (ten-pair) catalog.
MAX_PLAN_BYTES = 2 * 1024 * 1024
POINT_RE = re.compile(r'(?:DDB_[0-9]+|Timings|FileWriter|Display)\Z', re.ASCII)
NAME_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z', re.ASCII)


def scenario_catalog(s05, identifier, profile):
    """Read authentic model and archived config; never create/modify scenarios."""
    info = s05.verify(identifier)
    if profile not in ('MINIMAL', 'TEST') or profile not in info['profiles']:
        raise ActiveError('Unknown S05 execution profile')
    model = s05.make_model(info['params'])
    all_signals = {x['name']: x for x in model['roots'] + model['outputs']}
    # Verify the model is still described by the immutable archived manifest.
    for key in ('roots', 'copies', 'unread_outputs', 'writer_signals'):
        if info[key] != model[key]:
            raise ActiveError('Scenario model/archived metadata mismatch: ' + key)
    catalog = {}
    leaves = set(model['unread_outputs'])
    for row in model['writer_signals']:
        name, source, dtype = row['name'], row['source'], row['type']
        if not NAME_RE.fullmatch(name) or not POINT_RE.fullmatch(source):
            raise ActiveError('Unsupported source or signal in authenticated scenario')
        if name in catalog:
            raise ActiveError('Duplicate signal in scenario writer metadata')
        original = all_signals.get(name)
        if dtype == 'float64':
            if not original or row['value'] != original['value'] or row['source'] != original['source']:
                raise ActiveError('Float signal topology does not match S05 model')
            producer = original['producer']
            expected = original['value']
        elif dtype == 'uint32' and name in ('Counter','Time','State1_Thread1_CycleTime'):
            producer = 'GAMTimer' if name in ('Counter','Time') else 'Timings'
            expected = None
        else:
            raise ActiveError('Unsupported scenario signal type or name')
        points = [source, 'FileWriter']
        if profile != 'MINIMAL':
            points.append('Display')
        if len(set(points)) != len(points):
            raise ActiveError('Duplicate scenario point')
        # All authenticated scalar R_* roots and S_* copy outputs are FORCE
        # candidates in the student planner in both MINIMAL and TEST. This is
        # NOT native authority: the private execution gate is independent.
        force_candidate = (dtype == 'float64' and source.startswith('DDB_') and
                           ((name.startswith('R_') and producer == 'ConstantGAM') or
                            (name.startswith('S_') and producer.startswith('G_'))))
        catalog[name] = {
            'name': name, 'type': dtype, 'elements': 1, 'points': tuple(points),
            'producer': producer, 'data_source': source, 'expected': expected,
            'leaf': name in leaves, 'force_preview_eligible': force_candidate,
        }
    return {'scenario_id': identifier, 'profile': profile,
            'archived_config_sha256': info['profiles'][profile]['sha256'],
            'params': dict(info['params']), 'signals': catalog,
            'native_authorized': False, 'runtime_discovery_verified': False}


def make_s05_plan(catalog, choices, operations, force_values=None, monitor_period_ms=500):
    """H4-style multi-signal, selected-point and per-signal command planning.

    choices: {signal: (source_point, ...)}. Each signal may be selected at >1
    point, with one I11 operation combination per signal (the H4 rule).
    Any authenticated float64 R_* or S_* scalar may be selected for FORCE
    at its own producing DDB. Multiple distinct FORCE targets are representable
    in an OFFLINE plan. No plan grants real runtime authority; the separately
    guarded private native smoke remains pinned to its original single S_1.
    """
    if type(catalog) is not dict or type(choices) is not dict or not choices:
        raise ActiveError('Empty/invalid selection')
    if type(operations) is not dict or set(operations) != set(choices):
        raise ActiveError('Every selected signal needs one operation')
    if not isinstance(force_values, dict):
        if force_values is not None:
            raise ActiveError('Invalid FORCE mapping')
        force_values = {}
    known = catalog['signals']
    if any(name not in known for name in choices):
        raise ActiveError('Selected signal is outside the authenticated scenario')
    selected = []
    forced = []
    features = set()
    for name, row in known.items():
        if name not in choices:
            continue
        points = choices[name]
        if not isinstance(points, (tuple, list)) or not points or len(set(points)) != len(points):
            raise ActiveError('Empty/duplicate selection points')
        if any(type(point) is not str or point not in row['points'] for point in points):
            raise ActiveError('Source point outside the scenario')
        op = operations[name]
        if type(op) is not str:
            raise ActiveError('Invalid operation name')
        try:
            fs = h4.i11_features(op)  # original H4 I11 operation combinations
        except ValueError as exc:
            raise ActiveError(str(exc)) from exc
        features.update(fs)
        for point in points:
            item = {'source': point, 'signal': name, 'type': row['type'],
                    'elements': row['elements'], 'operation': op,
                    'canonical_candidate': 'HelloWorldApp.Data.' + point + '.' + name,
                    'runtime_verified': False}
            selected.append(item)
            if 'force' in fs:
                if not row['force_preview_eligible'] or point != row['data_source']:
                    raise ActiveError('FORCE requires an authenticated float64 R/S signal at its producing DDB')
                forced.append((name, point))
    # The distinct-signal limit is the authenticated catalog size; each
    # signal can have any subset of its declared observation points.
    # A shared signal at two points still counts as ONE distinct signal.
    # There is no arbitrary one-target limit in OFFLINE student planning.
    # Actual native execution remains bounded by require_private_smoke().
    if set(force_values) != {name for name, point in forced}:
        raise ActiveError('Missing or extra FORCE values')
    chosen_force = {}
    for name, point in forced:
        value = exact_float64_decimal(force_values[name])
        baseline = known[name]['expected']
        if value == baseline:
            raise ActiveError('FORCE value must be different from baseline')
        chosen_force[name] = str(value)
    if monitor_period_ms not in h4.MONITOR_PERIOD_CHOICES:
        raise ActiveError('Unsupported I12 MONITOR period')
    duration = catalog['params']['DURATION']
    min_seconds = (15 if {'monitor','trace'} <= features else
                   12 if 'monitor' in features else 10 if 'trace' in features else 8)
    min_seconds = min_seconds if forced else (5 if 'monitor' in features else 1)
    # Preserve H4 semantics: pre-runtime duration insufficiency is never a PASS.
    runtime_duration_sufficient = duration >= min_seconds
    canonical_plan = {
        'schema': 'S05-H4-SELECTION-PREVIEW-1', 'scenario': catalog['scenario_id'],
        'profile': catalog['profile'], 'duration_s': duration,
        'archived_config_sha256': catalog['archived_config_sha256'],
        'selected': selected, 'operations': {name: operations[name] for name in choices},
        'force_values': chosen_force, 'monitor_period_ms': monitor_period_ms,
        'duration_minimum_s': min_seconds,
        'duration_sufficient': runtime_duration_sufficient,
        'runtime_mapping_verified': False, 'native_execution_authorized': False,
        'force_authorized': False, 'udp_float64_verified': False,
        'scientific_validator_unchanged': True,
        'phase_policy': 'TRACE_OFF_BEFORE_MONITOR_IF_BOTH;NO_SAME_CYCLE_CLAIM',
    }
    encoded = json.dumps(canonical_plan, sort_keys=True, separators=(',', ':'),
                         ensure_ascii=True).encode('ascii')
    canonical_plan['plan_sha256'] = hashlib.sha256(encoded).hexdigest()
    if len(json.dumps(canonical_plan, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True).encode('ascii')) > MAX_PLAN_BYTES:
        raise ActiveError('Selection plan exceeds bounded 2 MiB document size')
    return canonical_plan


def single_force_test_plan(catalog, selection_plan):
    """Adapt the R0.1 mock FORCE/UNFORCE engine to a chosen S05 terminal output.

    This does NOT grant network execution or a verified native mapping.
    """
    forced = [x for x in selection_plan['selected']
              if 'force' in h4.i11_features(x['operation'])]
    if len(forced) != 1:
        raise ActiveError('Exactly one FORCE selection required for mock exercise')
    item = forced[0]
    name = item['signal']
    row = catalog['signals'][name]
    return dict(scenario_id=catalog['scenario_id'], profile=catalog['profile'],
                canonical_candidate=item['canonical_candidate'],
                type='float64', elements=1, source=item['source'],
                producer=row['producer'], consumer='IOGAM_Writer',
                baseline=row['expected'],
                suggested_force=int(selection_plan['force_values'][name]),
                archived_config_sha256=catalog['archived_config_sha256'],
                duration_s=selection_plan['duration_s'],
                duration_sufficient=selection_plan['duration_sufficient'],
                runtime_mapping_verified=False, native_force_authorized=False)
