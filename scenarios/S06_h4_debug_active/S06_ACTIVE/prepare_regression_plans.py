#!/usr/bin/env python3
"""Prepare original historical plans in a fresh local S06 copy. OFFLINE ONLY.
The output is a plan and a private prepared request, never a native approval.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import s06_active_engine as engine

PREPARATION_ROOT = None


def guard(event,args):
    if event=='subprocess.Popen':
        executable,argv,cwd,env=args
        argv=list(argv)
        expected=str(engine.SOURCE/'s05_general_run.py')
        if (len(argv)==7 and Path(executable).resolve()==Path(sys.executable).resolve()
                and argv[1:5]==['-I','-B',expected,'--worker']
                and argv[6]=='--prepare-only' and Path(argv[5]).parent==PREPARATION_ROOT
                and Path(cwd)==Path(argv[5])):
            return
        raise RuntimeError('Offline preparation refuses non-preparation children')
    if event.startswith('socket.') or event in ('os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','os.kill','os.killpg','pty.spawn','os.startfile'):
        raise RuntimeError('Offline preparation refused '+event)


def main():
    global PREPARATION_ROOT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',choices=('01','02','03','04','05','06','S06_113','ALL'),default='ALL')
    parser.add_argument('--materialize',action='store_true',help='Additionally prepare one offline private runtime request per plan')
    args=parser.parse_args();sys.addaudithook(guard);os.umask(0o077)
    source=engine.load_source();source['start'].register_results()
    PREPARATION_ROOT=engine.registered_root(source)
    from s05_h4_selection import scenario_catalog,make_s05_plan
    from debug_active_menu import save_offline_plan
    from s05_active_bridge import revalidate_plan
    reqs=json.loads((engine.HERE/'fixtures/S05_STABILITY_REQUESTS.json').read_text())
    old=json.loads((engine.HERE/'fixtures/R1_1_12_113_SIGNAL_PLAN_ORIGINAL.json').read_text())
    if args.case in ('S06_113','ALL'):
        params=dict(N=10,M=10,P=10,SEED=222,CONST_VALUE=222,FREQ=20,DURATION=20)
        _,folder,info=source['s05'].generate(params);cat=scenario_catalog(source['s05'],folder.name,old['profile'])
        plan=make_s05_plan(cat,{r['signal']:(r['source'],) for r in old['selected']},old['operations'],old['force_values'],old['monitor_period_ms'])
        if plan['archived_config_sha256']!=old['archived_config_sha256'] or plan['selected']!=old['selected'] or plan['force_values']!=old['force_values']:
            raise ValueError('Prior S06 113-signal selection/model changed')
        reqs.append(dict(case='S06_113',params=params,plan=plan,label='Prior S06 successful 113-signal selection; new scope'))
    for req in reqs:
        if args.case not in ('ALL',req['case']):continue
        folder,identifier,info=source['names'].create(source['s05'],req['params'])
        plan=req['plan'];cat=revalidate_plan(source['s05'],plan)
        scope=source['scope'](source['s05'],plan,cat)
        if 'scope' in req and req['scope']!=scope:raise ValueError('Historical SEMANTIC scope changed')
        saved=save_offline_plan(plan,engine.registered_root(source));pre=engine.preflight(source,saved,folder.name)
        print('REGRESSION_CASE='+req['case']+' LABEL='+req['label'])
        print('SCENARIO_NAME='+folder.name);print('PLAN_FILE='+str(saved));print('PLAN_SHA256='+plan['plan_sha256'])
        print('PLAN_COUNTS='+json.dumps(scope['budget']['counts'],sort_keys=True))
        print('SCOPE='+json.dumps(scope,sort_keys=True))
        print('PREPARATION_AUTHORITY=OFFLINE_ONLY; NATIVE_EXECUTION=NO',flush=True)
        if args.materialize:
            rc=source['launch'](source['s05'],engine.registered_root(source),plan,cat,scope,prepare_only=True,display_mode='concise',scenario_name=folder.name)
            if rc!=0:return rc
    print('S06_REGRESSION_PLAN_PREPARATION=PASS; NATIVE_EXECUTION=NO')
    return 0
if __name__=='__main__':sys.exit(main())
