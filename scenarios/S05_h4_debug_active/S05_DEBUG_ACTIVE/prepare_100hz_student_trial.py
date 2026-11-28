#!/usr/bin/env python3
"""OFFLINE preparation of the already proven private S05 100 Hz student trial.

Creates one authentic scenario and one ordinary student-saved plan. The plan
never grants native execution; running it requires a separate UI confirmation
and the existing private launcher + require_private_smoke gates. No sockets.
"""
import sys
from pathlib import Path

HERE=Path(__file__).absolute().parent
sys.path.insert(0,str(HERE/'suite/scenarios/S05_academic'))
import s05
import start
from debug_active_menu import save_offline_plan
from s05_h4_selection import scenario_catalog, make_s05_plan
from s05_student_private_launch import checked_private_plan


def prepare():
    start.check_payload()
    params=s05.normalized_params(dict(N=2,M=1,P=2,SEED=12345,FREQ=100,
                                      DURATION=20,CONST_VALUE=1000))
    _, _, info=s05.generate(params)
    identifier='S05_'+info['scenario_id']
    catalog=scenario_catalog(s05,identifier,'MINIMAL')
    plan=make_s05_plan(catalog,
        {'R_1':('DDB_0',), 'S_1':('DDB_1',)},
        {'R_1':'trace_monitor_value', 'S_1':'trace_value_monitor_force'},
        {'S_1':'2001'},monitor_period_ms=500)
    start.register_results()
    saved=save_offline_plan(plan,start.RUNS)
    checked_private_plan(saved,start.RUNS)
    print('S05_100HZ_SCENARIO='+identifier)
    print('OFFLINE_PLAN_SAVED='+str(saved))
    print('FREQ=100 Hz  DURATION=20 s  S_1=2001 (float64)')
    print('NATIVE_EXECUTION=NO')
    print('S05_STUDENT_MENU_PREPARATION=PASS')

if __name__=='__main__':
    try:
        prepare()
    except (OSError,ValueError,RuntimeError,KeyError) as exc:
        print('S05_STUDENT_MENU_PREPARATION=BLOCKED: '+str(exc),file=sys.stderr)
        raise SystemExit(3)
