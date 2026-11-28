#!/usr/bin/env python3
"""Offline-only setup of ONE academic S05 20 Hz/20 s ACTIVE comparison.

Uses the original generator/model; writes a fresh scenario and private plan
only in this extracted S05_DEBUG_ACTIVE copy. Never starts MARTe2 or a socket.
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'suite/scenarios/S05_academic'))
import s05
import start
from s05_h4_selection import scenario_catalog, make_s05_plan
from s05_active_runtime import read_plan, require_private_smoke


def prepare():
    start.check_payload()
    params = s05.normalized_params(dict(N=2,M=1,P=2,SEED=12345,FREQ=20,
                                        DURATION=20,CONST_VALUE=1000))
    status, folder, info = s05.generate(params)
    ident = 'S05_' + info['scenario_id']
    catalog = scenario_catalog(s05, ident, 'MINIMAL')
    plan = make_s05_plan(catalog,
        {'R_1': ('DDB_0',), 'S_1': ('DDB_1',)},
        {'R_1': 'trace_monitor_value', 'S_1': 'trace_value_monitor_force'},
        {'S_1': '2001'})
    require_private_smoke(plan, catalog)
    filename = HERE/'S05_PRIVATE_ACTIVE_20HZ.json'
    data = (json.dumps(plan, sort_keys=True, separators=(',', ':'),ensure_ascii=True)+'\n').encode('ascii')
    if filename.is_symlink():
        raise ValueError('Plan may not be a symlink')
    if filename.exists():
        if filename.read_bytes() != data:
            raise ValueError('Existing 20 Hz plan differs; no overwrite')
    else:
        with filename.open('xb') as stream:
            stream.write(data)
    read_plan(filename)
    start.register_results()
    print('S05_20HZ_SCENARIO='+ident)
    print('S05_20HZ_PLAN='+str(filename))
    print('FREQ=20 Hz  DURATION=20 s  S_1=2001 (float64)')
    print('NATIVE_EXECUTION=NO')
    print('S05_20HZ_PREPARATION=PASS')


if __name__=='__main__':
    try:
        prepare()
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print('S05_20HZ_PREPARATION=BLOCKED: '+str(exc), file=sys.stderr)
        raise SystemExit(3)
