#!/usr/bin/env python3
"""Recreate exactly the user's 2026-11-22 MINIMAL 33-signal plan (OFFLINE).

No native execution. This is a single-case reproducibility fixture, not a new
S05 feature or a generalized permission grant. Preserves the user's 30 values.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'suite/scenarios/S05_academic'))
import s05
from s05_h4_selection import scenario_catalog, make_s05_plan
from debug_active_menu import save_offline_plan

ID = 'S05_215d6522377d'
EXPECTED_SHA = 'f6c0b974f9864cdefc6c37978e8a414d3842333344645a5c7913dc9d171936cf'
PARAMS = dict(N=5, M=5, P=5, SEED=222, FREQ=22, DURATION=20, CONST_VALUE=222)
# Reproduced verbatim from the supplied 2026-11-22 terminal transcript.
FORCE_VALUES = {
    'R_1': '2222', 'R_2': '2111', 'R_3': '555', 'R_4': '888', 'R_5': '888',
    'S_1': '55555', 'S_2': '5555', 'S_3': '777', 'S_4': '7785', 'S_5': '852',
    'S_6': '963', 'S_7': '52', 'S_8': '741', 'S_9': '562', 'S_10': '75',
    'S_11': '752', 'S_12': '847', 'S_13': '44445', 'S_14': '52222',
    'S_15': '8884', 'S_16': '555158', 'S_17': '5552282',
    'S_18': '5558191195', 'S_19': '151511', 'S_20': '1515489',
    'S_21': '5519519', 'S_22': '519515', 'S_23': '1918798',
    'S_24': '78865', 'S_25': '45613213',
}


def exact_plan():
    catalog = scenario_catalog(s05, ID, 'MINIMAL')
    if catalog['params'] != PARAMS or len(catalog['signals']) != 33 or len(FORCE_VALUES) != 30:
        raise ValueError('S05 33-signal scenario is not the transcript scenario')
    selection = {k: (v['data_source'],) for k, v in catalog['signals'].items()}
    operations = {k: 'trace_value_monitor_force' if k in FORCE_VALUES else 'combined'
                  for k in selection}
    plan = make_s05_plan(catalog, selection, operations, FORCE_VALUES, monitor_period_ms=500)
    if (plan['plan_sha256'] != EXPECTED_SHA or not plan['duration_sufficient'] or
            len(plan['selected']) != 33 or len(plan['force_values']) != 30):
        raise ValueError('Transcript plan SHA-256 mismatch; abort exact experiment')
    return plan, catalog


def prepare():
    import start
    start.check_payload()
    start.register_results()
    status, folder, info = s05.generate(PARAMS)
    if info['scenario_id'] != ID[4:]:
        raise ValueError('Deterministic original S05 generator scenario ID mismatch')
    plan, catalog = exact_plan()
    saved = save_offline_plan(plan, start.RUNS)
    print('EXPERIMENT_SCENARIO=' + ID)
    print('EXPERIMENT_GENERATOR=' + status)
    print('SIGNALS=33 FORCE_TARGETS=30 FREQUENCY_HZ=22 DURATION_S=20')
    print('PROFILE=MINIMAL MONITOR_PERIOD_MS=500 DISPLAY=CONCISE')
    print('EXACT_PLAN_SHA256=' + plan['plan_sha256'])
    print('EXPERIMENT_PLAN=' + str(saved))
    print('EXPERIMENT_PREPARED=PASS')
    print('NATIVE_EXECUTION=NO')
    return saved, plan, catalog


if __name__ == '__main__':
    try:
        prepare()
    except (ValueError, OSError, RuntimeError, s05.ScenarioError) as exc:
        print('EXPERIMENT_PREP_BLOCKED=' + str(exc), file=sys.stderr)
        sys.exit(3)
