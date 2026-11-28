"""Independent steady-state Debug observation oracle for generated S05 copy DAGs.

Only the generalized student route uses this catalog view. The scientific
archive, plan, normal baseline, native wire and original validator are unchanged.
No observed value is used as an expected value.
"""
from s05_debug_active_session import ActiveError, exact_float64_decimal
import h4_i12_reuse as h4


def build_phase_catalog(s05, plan, catalog):
    """Verify the archived DAG and calculate all stable values in topological order."""
    info = s05.verify(plan['scenario'])
    if (catalog['scenario_id'] != plan['scenario'] or catalog['params'] != info['params'] or
            catalog['profile'] != plan['profile'] or
            info['profiles'][plan['profile']]['sha256'] != plan['archived_config_sha256'] or
            catalog['archived_config_sha256'] != plan['archived_config_sha256']):
        raise ActiveError('DAG scenario/catalog identity mismatch')
    model = s05.make_model(info['params'])
    for field in ('roots', 'copies', 'writer_signals', 'unread_outputs'):
        if info[field] != model[field]:
            raise ActiveError('DAG archive mismatch: ' + field)
    signals = catalog['signals']
    writer = {row['name']: row for row in model['writer_signals']}
    if set(signals) != set(writer):
        raise ActiveError('DAG catalog does not cover the original writer signals')
    for name, row in writer.items():
        c = signals[name]
        if (c['name'], c['data_source'], c['type'], c['elements'], c['expected']) != (
                name, row['source'], row['type'], 1, row.get('value')):
            raise ActiveError('DAG catalog baseline/type mismatch: ' + name)
    selected = set()
    forced = set()
    for row in plan['selected']:
        name = row['signal']
        if (name in selected or name not in signals or row['source'] != signals[name]['data_source'] or
                row['type'] != signals[name]['type'] or row['elements'] != 1):
            raise ActiveError('DAG requires unique authenticated producing signals')
        selected.add(name)
        if 'force' in h4.i11_features(row['operation']):
            if signals[name]['type'] != 'float64' or not signals[name]['force_preview_eligible']:
                raise ActiveError('DAG FORCE target is not eligible: ' + name)
            forced.add(name)
    if set(plan['force_values']) != forced:
        raise ActiveError('DAG FORCE targets do not match plan')
    overrides = {name: exact_float64_decimal(value) for name, value in plan['force_values'].items()}
    if any(value == signals[name]['expected'] for name, value in overrides.items()):
        raise ActiveError('DAG FORCE equals baseline')
    values = {}
    rows = {}
    def add(row, parent=None):
        name = row['name']
        if name in rows or (parent is not None and parent not in values):
            raise ActiveError('DAG is not in verified topological order: ' + name)
        baseline = signals[name]['expected']
        if baseline != row['value'] or (parent is not None and baseline != rows[parent]['baseline']):
            raise ActiveError('DAG inconsistent copy baseline: ' + name)
        inherited = baseline if parent is None else values[parent]
        value = overrides.get(name, inherited)
        origin = name if name in overrides else (rows[parent]['force_origin'] if parent is not None else None)
        values[name] = value
        rows[name] = dict(source=row['source'], parent=parent, baseline=baseline,
                          force_origin=origin, expected_while_forced=value,
                          expected_after_unforce=baseline, directly_forced=name in overrides,
                          selected=name in selected)
    for row in model['roots']:
        add(row)
    for copy in model['copies']:
        if len(copy['inputs']) != len(copy['outputs']):
            raise ActiveError('DAG copy arity mismatch')
        for source, target in zip(copy['inputs'], copy['outputs']):
            if target['from_signal'] != source['name'] or source['name'] not in values:
                raise ActiveError('DAG copy edge mismatch')
            add(target, source['name'])
    if set(values) != {name for name, row in signals.items() if row['type'] == 'float64'}:
        raise ActiveError('DAG float64 coverage mismatch')
    # Never mutate the authenticated baseline catalog passed to TCP readback
    # and restoration checks. Timing signals retain their original typed-only check.
    phase_catalog = dict(catalog, signals={name: dict(row) for name, row in signals.items()})
    for name, value in values.items():
        phase_catalog['signals'][name]['expected'] = value
    evidence = dict(schema='S05_DAG_OBSERVATION_ORACLE_1', scenario=plan['scenario'],
                    plan_sha256=plan['plan_sha256'], config_sha256=plan['archived_config_sha256'],
                    phase='STABLE_WITH_ALL_REQUESTED_FORCES_ACTIVE',
                    timing_signals='TYPE_ONLY_NO_SAME_CYCLE_OR_RT_CLAIM',
                    signals=rows)
    return phase_catalog, evidence
