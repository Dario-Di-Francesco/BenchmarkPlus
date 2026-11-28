#!/usr/bin/env python3
"""Four sealed exploratory scenarios (two extremes, one reduced point and one ultra-high-frequency minimum-load point). Derived from original case68 adapter; runtime untouched."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import sys
import tarfile
import threading
import time

sys.dont_write_bytecode = True
BASE_MANIFEST_SHA='e3bb46cdf6e7e0643b5cd425ef4f3edcac0b78ce3cb4549e84f611288fe716d2'
# Only these four fixed scopes are accepted. No arbitrary parameter override.
CASES={
    69: dict(row=(200,3,5,3,11,10,10,500), signals=21, parent='64', wait=.050),
    70: dict(row=(5,24,30,12,40,36,36,500), signals=375, parent='65', wait=.250),
    71: dict(row=(77,20,20,8,33,30,30,500), signals=171, parent='60', wait=.050),
    72: dict(row=(1000,2,1,2,3,2,2,500), signals=7, parent='64', wait=.050),
}
CONNECT_S=10
DISCOVER_S=60
ACTIVE_S=20
NATIVE_S=95
OUTER_S=112
GAP_S=.010
BLOCKED_ENV=('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','MARTE2_ROOT','MARTE2_COMPONENTS_ROOT',
             'MARTE_APP','MARTE_ACADEMIC_RUNS_ROOT','MARTE_BENCHMARK_SUITE_ROOT',
             'BENCHMARK_SUITE_ROOT','S00_CONFIG','MARTE_TARGET','PYTHONPATH','PYTHONHOME',
             'SUDO_UID','BASH_ENV','ENV','H4_REAL_MARTE_APP','H4_DEBUGSERVICE_SO','H4_TCPLOGGER_SO')


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()


def save(path,data):
    with Path(path).open('x',encoding='utf-8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False,sort_keys=True)
        f.write('\n')


def physical(path):
    p=Path(path).absolute()
    if p.resolve(strict=True)!=p or any(re.fullmatch(r'[A-Za-z0-9._ -]+',v,re.ASCII) is None for v in p.parts[1:]):
        raise ValueError('Path must be physical and ASCII: '+str(p))
    return p


def verify_base(root):
    root=physical(root)
    manifest=root/'SHA256SUMS.txt'
    if manifest.is_symlink() or sha(manifest)!=BASE_MANIFEST_SHA:
        raise ValueError('Plus20 source manifest is not authenticated')
    seen=set()
    for line in manifest.read_text('ascii').splitlines():
        expected,rel=line.split('  ',1)
        if not re.fullmatch(r'[0-9a-f]{64}',expected) or rel in seen or Path(rel).is_absolute() or any(p in ('','.','..') for p in rel.split('/')):
            raise ValueError('Invalid manifest line')
        seen.add(rel)
        f=physical(root/rel)
        if not f.is_file() or f.is_symlink() or sha(f)!=expected:
            raise ValueError('Plus20 changed: '+rel)
    if len(seen)!=452 or (root/'runs').exists() or (root/'suite/common/runs_root.path').exists():
        raise ValueError('Unexpected static file count or existing native results')
    return root


def load_case(root, case):
    sys.path.insert(0,str(root))
    sys.path.insert(0,str(root/'suite/scenarios/S05_academic'))
    import h4_i12_reuse as h4
    import s05
    import s05_debug_idle_adapter as adapter
    import s05_active_runtime as rt
    import s05_exact33_native as native
    import s05_domain_explorer as domain
    from s05_active_bridge import revalidate_plan
    from s05_h4_selection import scenario_catalog
    from validate_s05_binary import validate
    from run_exact33_experiment import _other_marte_processes
    from s05_tcp_preflight import evaluate_tcp_budget
    meta=CASES[case]; row=meta['row']; freq,n,m,p,t,mo,f,period=row
    params=domain.params_for(row)
    # Generation only in the newly authenticated private copy.
    s05.SCENARIOS=root/'domain_cases/scenarios'
    parent=json.loads((root/'domain_cases'/ (meta['parent']+'.json')).read_text(encoding='ascii'))
    parent_catalog=revalidate_plan(s05,parent)
    if len(parent_catalog['signals']) != {'64':45,'65':375,'60':263}[meta['parent']]:
        raise ValueError('Historical provenance mismatch')
    status,folder,generated=s05.generate(params)
    scenario=folder.name
    catalog=scenario_catalog(s05,scenario,'MINIMAL')
    plan=domain.create_plan(catalog,row,simultaneous=True)
    info,config=adapter.checked_source(scenario,'MINIMAL')
    features={(r['source'],r['signal']):h4.i11_features(r['operation']) for r in plan['selected']}
    ts={k for k,v in features.items() if 'trace' in v}
    ms={k for k,v in features.items() if 'monitor' in v}
    fs={k for k,v in features.items() if 'force' in v}
    if (catalog['params']!=params or len(catalog['signals'])!=meta['signals']
        or (len(ts),len(ms),len(fs))!=(t,mo,f) or ts&ms or not fs<=ms
        or len(plan['selected'])!=t+mo or len(plan['force_values'])!=f
        or plan['scenario']!=scenario or plan['monitor_period_ms']!=period
        or not plan['duration_sufficient'] or plan['native_execution_authorized'] is not False
        or plan['force_authorized'] is not False):
        raise ValueError('Generated plan violates sealed extreme scope')
    budget=evaluate_tcp_budget(plan,protocol='exploratory',control_window_s=ACTIVE_S,
        reserve_s=4.0+2*meta['wait'],gap_s=GAP_S)
    if not budget['feasible']:
        raise ValueError('TCP control budget is not feasible')
    if revalidate_plan(s05,plan)!=catalog or s05.verify(scenario)!=info:
        raise ValueError('Post-generation authentication failed')
    return dict(locals(),s05=s05,adapter=adapter,rt=rt,native=native,domain=domain,h4=h4,
        plan=plan,catalog=catalog,info=info,config=config,ts=ts,ms=ms,scenario=scenario,
        validate=validate,_other_marte_processes=_other_marte_processes)


def setup(root,work,api):
    evidence=work/'evidence';evidence.mkdir(mode=0o700)
    setup=evidence/'setup';setup.mkdir()
    api['adapter'].prepare(api['scenario'],'MINIMAL',str(setup))
    derived=setup/'configuration_debug_idle.marte'
    if derived.read_bytes()!=api['config']+api['adapter'].DEBUG_APPEND:
        raise ValueError('Derived configuration differs from authenticated source')
    (work/'native_runs').mkdir(mode=0o700)
    case=api['case']; meta=api['meta']; freq,n,m,p,t,mo,f,period=meta['row']
    save(evidence/'scope.json',dict(schema='S05_EXTREME_EXPLORATORY_1',case_id=case,
        purpose='ONE_NEW_PRIVATE_SIMULTANEOUS_EXPLORATORY_RUN',historical_results_preserved=True,
        parent_case=meta['parent'],scenario=api['scenario'],plan_sha256=api['plan']['plan_sha256'],
        signals=meta['signals'],frequency_hz=freq,trace=t,monitor=mo,force=f,monitor_period_ms=period,
        tcp_gap_ms=10,readback_wait_ms=int(meta['wait']*1000),simultaneous_window_s=1.5,
        original_duration_s=20,discovery_max_s=DISCOVER_S,active_max_s=ACTIVE_S,
        native_max_s=NATIVE_S,outer_watchdog_s=OUTER_S,
        discovery_ownership_order='READ_ONLY_DISCOVER_THEN_STRICT_OWNER_BEFORE_MAPPING_AND_MUTATION',
        native_debug_sha256=sha(root/'suite/runtime/marte-debug/Build/x86-linux/Components/Interfaces/DebugService/libDebugService.so'),
        original_config_sha256=hashlib.sha256(api['config']).hexdigest(),
        derived_config_sha256=sha(derived),official_active_pass=False,real_time_qualified=False))
    if case==71:
        save(evidence/'comparison_reference.json',dict(reference_case=68,reference_signals=187,reference_frequency_hz=86,
            reference_plan_sha256='8d3520653e229b8951a6a7446282d4ac810d16168b7b4826203a49162cb19847',
            target_reduction_percent=10,actual_signals_reduction_percent=(187-171)*100/187,
            actual_frequency_reduction_percent=(86-77)*100/86,
            note='N and P kept fixed; historical plan provenance remains case60; no performance limit established for case68.'))
    save(evidence/'plan.json',api['plan'])
    save(evidence/'generated_scenario_info.json',api['info'])
    save(evidence/'historical_parent_plan.json',api['parent'])
    save(evidence/'tcp_budget.json',api['budget'])
    return derived,evidence


def environment(root,runs):
    extra=[k for k in BLOCKED_ENV if os.environ.get(k)]
    if extra: raise ValueError('Unexpected inherited environment: '+','.join(extra))
    env=dict(os.environ);suite=root/'suite'
    components=suite/'runtime/MARTe2-components'; debug=suite/'runtime/marte-debug/Build/x86-linux/Components/Interfaces'
    env.update(MARTE2_ROOT=str(suite/'runtime/MARTe2'),MARTE2_COMPONENTS_ROOT=str(components),
        MARTE_TARGET='x86-linux', MARTE_APP=str(suite/'launcher/h4_marte_app_wrapper.sh'),
        H4_REAL_MARTE_APP=str(suite/'runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'),
        H4_DEBUGSERVICE_SO=str(debug/'DebugService/libDebugService.so'),
        H4_TCPLOGGER_SO=str(debug/'TCPLogger/libTcpLogger.so'),
        MARTE_ACADEMIC_RUNS_ROOT=str(runs),PYTHONDONTWRITEBYTECODE='1',
        LD_LIBRARY_PATH=str(components/'Build/x86-linux/Components/GAMs/ConstantGAM'))
    return env


def preflight(api):
    if api['_other_marte_processes']()!=[] or api['h4'].i12_tcp_and_udp_ports_clear() is not True:
        raise ValueError('Preflight failed: foreign MARTe processes or busy/unverified ports')


def native_outputs(work,derived,api):
    runs=list((work/'native_runs').iterdir())
    if len(runs)!=1: raise ValueError('Expected one native run directory')
    run=physical(runs[0]);manifest=run/'results.sha256'
    if not manifest.is_file() or manifest.is_symlink():raise ValueError('No finalized native manifest')
    seen=set()
    for line in manifest.read_text('ascii').splitlines():
        expected,name=line.split('  ',1)
        if name in seen or not re.fullmatch(r'[A-Za-z0-9._ -]+',name) or name in ('.','..'):
            raise ValueError('Invalid native output name')
        seen.add(name); f=physical(run/name)
        if not f.is_file() or sha(f)!=expected:raise ValueError('Native output hash mismatch: '+name)
    if not {'run.log','runner_summary.txt','s05_output.bin','command.txt'}<=seen:
        raise ValueError('Native outputs incomplete')
    if (run/'configuration.marte').read_bytes()!=derived.read_bytes().replace(b'__MARTE_RUN_DIR__',str(run).encode('ascii')):
        raise ValueError('Executed native configuration mismatch')
    return run,api['validate'](api['scenario'],run/'s05_output.bin')


def pack(work,evidence,native_closed,case):
    files=[p for p in evidence.rglob('*') if p.is_file()]
    if native_closed:
        files += [p for p in (work/'native_runs').rglob('*') if p.is_file()]
    files=sorted(set(files))
    for p in files:
        if p.is_symlink() or p.resolve(strict=True)!=p:raise ValueError('Unsafe evidence path')
    manifest=evidence/'evidence.sha256'
    with manifest.open('x',encoding='ascii') as f:
        for p in files:f.write(sha(p)+'  '+p.relative_to(work).as_posix()+'\n')
    output=work/('RISULTATI_S05_CASO%d_%dHZ_%d_SEGNALI.tar.gz' % (case,CASES[case]['row'][0],CASES[case]['signals']))
    with tarfile.open(output,'x:gz') as out:
        for p in files+[manifest]:out.add(p,arcname=p.relative_to(work).as_posix(),recursive=False)
    return output


def run(root,work,api,derived,evidence):
    from s05_diag65_discovery import run_discovery
    from s05_diag65_metrics import ResourceSampler
    h4,rt,native=api['h4'],api['rt'],api['native']
    case=api['case']; meta=api['meta']
    result=dict(schema='S05_EXTREME_RESULT_1',status='INCOMPLETE',
                started_utc=datetime.now(timezone.utc).isoformat(),
                scenario=api['scenario'],case_id=str(case)+'_EXTREME_NEW',errors=[],
                readback_wait_ms=int(meta['wait']*1000),historical_results_preserved=True,
                official_active_pass=False,real_time_qualified=False)
    proc=session=sampler=control=udp=capture=None
    launch_time=discovery_start=discovery_end=active_start=active_end=None
    try:
        preflight(api)
        udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        udp.settimeout(.15)
        udp.bind(('127.0.0.1',h4.UDP_PORT))
        command=['bash',str(root/'suite/common/marte_runner.sh'),
                 api['scenario']+'_MINIMAL_CASE%d_EXTREME'%case,str(derived),'State1',str(NATIVE_S)]
        result['runner_command']=command
        capture=(evidence/'native_launcher.log').open('xb')
        proc=subprocess.Popen(command,cwd=root,env=environment(root,work/'native_runs'),
            stdout=capture,stderr=subprocess.STDOUT,start_new_session=True)
        launch_time=time.monotonic()
        result['native_started']=True
        session=h4.i12_record_private_session(proc)
        sampler=ResourceSampler(session,members=h4.i12_session_members,interval_s=.5,max_duration_s=min(OUTER_S,90.0))
        sampler.start()
        limit=time.monotonic()+CONNECT_S
        while time.monotonic()<limit and proc.poll() is None:
            try:
                control=socket.create_connection(('127.0.0.1',8080),timeout=.25)
                break
            except (ConnectionRefusedError,TimeoutError): time.sleep(.05)
        if control is None:raise ValueError('DebugService not listening within 10 s')
        # REUSE the original Plus20 ordering: one read-only DISCOVER, then
        # unchanged strict owner proof. Catalogue is UNTRUSTED until proof.
        print('DISCOVER up to 60s; no mutation before positive ownership.',flush=True)
        result['discovery_trusted']=False
        discovery_start=time.monotonic()
        outcome=run_discovery(control,process_alive=lambda:proc.poll() is None,timeout_s=DISCOVER_S)
        discovery_end=time.monotonic()
        result['discovery']=outcome.result
        (evidence/'discover_raw.bin').write_bytes(outcome.raw)
        save(evidence/'discovery_result.json',outcome.result)
        if not outcome.result['complete']:
            result['status']='DISCOVER_FAILED_NO_ACTIVE_COMMANDS'
            return 4
        proof=h4.i12_attest_force_tcp_owner(control,proc,session)
        pins=(proof['listener_inode'],proof['accepted_inode'],proof['leader_starttime'])
        result['tcp_owner']=proof
        result['discovery_trusted']=True
        def attest():
            fresh=h4.i12_attest_force_tcp_owner(control,proc,session)
            return (fresh['listener_inode'],fresh['accepted_inode'],fresh['leader_starttime'])==pins
        ids,missing=native.map_exact_forcing_and_passive(outcome.chunks,api['plan'],matrix_mode=True)
        if len(ids)!=len(api['plan']['selected']) or missing:raise ValueError('Authenticated mapping incomplete; FORCE forbidden')
        save(evidence/'mapping.json',{k[0]+'/'+k[1]:{'canonical':v[0],'id':v[1]} for k,v in ids.items()})
        if not attest():raise ValueError('Ownership changed after DISCOVER')
        transport=rt.H4Transport(control,rt.ObservedProcess(proc.pid))
        from s05_h4_live_view import PacedH4Wire,StudentView
        wire=PacedH4Wire(transport,StudentView(),interval=GAP_S,experimental_exact33=True)
        pairs=api['plan']['selected']
        trace=api['ts'];monitor=api['ms']
        forced={(k[0],k[1]):api['plan']['force_values'][k[1]] for k in ids if k[1] in api['plan']['force_values']}
        both=rt.SimultaneousUDP(udp,api['plan'],api['catalog'],{k:v[1] for k,v in ids.items()},forced,trace,monitor)
        def observe(active_ids, forced_values):
            return rt.receive_typed_phase(udp,api['plan'],api['catalog'],active_ids,forced_values)
        # Standalone trial: original controller is not allowed to weaken safety,
        # modify FORCE plans, or run a campaign without its separate native gates.
        active_start=time.monotonic()
        def track_end():
            # Original H4 transport must see runner termination / deadline.
            while proc.poll() is None and time.monotonic()<active_start+ACTIVE_S+5:
                time.sleep(.05)
            transport.capture.runner_done.set()
        threading.Thread(target=track_end,daemon=True).start()
        result['active_start_after_discovery_s']=active_start-discovery_end
        result['active_window_s']=ACTIVE_S
        result['control']=native.experiment_protocol(api['plan'],api['catalog'],wire,ids,
            attest,observe,lambda:time.sleep(meta['wait']),active_start+ACTIVE_S,
            matrix_mode=True,simultaneous=both)
        active_end=time.monotonic()
        result['status']='EXPLORATORY_COMPLETE' if result['control'].get('complete_observation') else 'EXPLORATORY_FAILED'
        print('CONTROL_STATUS='+result['status'],flush=True)
    except KeyboardInterrupt:
        result['status']='INTERRUPTED'
        result['errors'].append('KeyboardInterrupt during trial')
    except Exception as exc:
        result['status']='TRIAL_ERROR'
        result['errors'].append(type(exc).__name__+': '+str(exc))
    finally:
        if control is not None:
            try: control.close()
            except OSError as exc: result['errors'].append('Close TCP: '+str(exc))
        if udp is not None:
            try: udp.close()
            except OSError as exc: result['errors'].append('Close UDP: '+str(exc))
        if proc is not None:
            try:
                if result['status'] not in ('INTERRUPTED',):
                    while proc.poll() is None and time.monotonic()-launch_time<OUTER_S:
                        time.sleep(.25)
                result['closeout']=h4.i12_shutdown_and_audit_owned_session(proc,session)
                proc.wait(timeout=3)
                result['runner_returncode']=proc.returncode
            except Exception as exc:
                result['errors'].append('Closeout: '+type(exc).__name__+': '+str(exc))
        else:result['closeout']={'status':'NOT_STARTED'}
        native_closed=(proc is None or (proc.poll() is not None and result['closeout'].get('status') in ('CLEAN','RESIDUAL_SESSION_TERMINATED')))
        # A clean process exit without a port/foreign-process audit is not enough.
        try:
            ports=h4.i12_tcp_and_udp_ports_clear() is True
            others=api['_other_marte_processes']()
            result['postrun_ports_clear']=ports
            result['postrun_foreign_processes']=others
            if not ports or others!=[]:
                native_closed=False
                result['errors'].append('Postrun process/ports not clean or not verifiable')
        except Exception as exc:
            native_closed=False
            result['errors'].append('Postrun audit unavailable: '+str(exc))
        result['native_evidence_closed']=native_closed
        if sampler is not None:
            try:
                sampler.stop();result['resources']=sampler.write(evidence)
                if discovery_start is not None and discovery_end is not None:
                    result['resources_during_discovery']=sampler.phase_summary(discovery_start,discovery_end)
            except Exception as exc:result['errors'].append('Resource sampler: '+str(exc))
        if capture is not None:capture.close()
        if native_closed and proc is not None:
            try:
                nr,validation=native_outputs(work,derived,api)
                result['native_run']=str(nr)
                result['scientific_validation']=validation
                save(evidence/'validation_original.json',validation)
            except Exception as exc:result['errors'].append('Native outputs: '+str(exc))
        if result.get('control') is not None:
            save(evidence/'controller_result.json',result['control'])
        # Do not promote a controller success if closeout or evidence audit failed.
        if (result['status']=='EXPLORATORY_COMPLETE' and
            (result.get('closeout',{}).get('status')!='CLEAN' or not native_closed or result['errors'])):
            result['status']='EVIDENCE_OR_CLOSEOUT_INCOMPLETE'
        result['ended_utc']=datetime.now(timezone.utc).isoformat()
        result['official_active_pass']=False
        save(evidence/'result.json',result)
        with (evidence/'LEGGIMI_ESITO.txt').open('x',encoding='utf-8') as f:
            f.write('S05 CASE %d — %d SIGNALS, %d HZ, SIMULTANEOUS DEBUG\n' % (case,meta['signals'],meta['row'][0]))
            f.write('Esito: '+result['status']+'\n')
            f.write('Catalogo: '+result.get('discovery',{}).get('status','NON_AVVIATO')+'\n')
            if result.get('control'):
                v=result['control']
                count=meta['row'][6]
                f.write('; '.join(label+'='+str(v.get(key,0))+'/'+str(count) for label,key in
                    [('FORCE','force_ack_count'),('EFFECT','force_observed_count'),
                     ('UNFORCE','unforce_ack_count'),('RESTORED','restored_count')])+'\n')
                f.write('TRACE='+str(v.get('trace_status'))+'; MONITOR='+str(v.get('monitor_status'))+'\n')
            f.write('Scientific validation separate. Original historical STOP unchanged.\n')
            if result['errors']:f.write('Errors: '+repr(result['errors'])+'\n')
        try:
            archive=pack(work,evidence,native_closed,case)
            print('FILE_DA_INVIARMI='+str(archive),flush=True)
        except Exception as exc:
            print('ARCHIVE_ERROR='+str(exc)+'; retain '+str(evidence),flush=True)
        print('ESITO='+result['status'],flush=True)
        print('RIEPILOGO='+str(evidence/'LEGGIMI_ESITO.txt'),flush=True)
    return 0 if result['status']=='EXPLORATORY_COMPLETE' and native_closed else 4


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--case',type=int,choices=(69,70,71,72),required=True)
    p.add_argument('--prepare-only',action='store_true')
    args=p.parse_args()
    root=verify_base(args.root);work=physical(root.parent);case=args.case
    if not work.name.startswith('S05_EXTREME_%d_'%case):
        raise ValueError('Use the isolated installer for this test')
    api=load_case(root,case)
    derived,evidence=setup(root,work,api)
    meta=CASES[case]; freq,n,m,p,t,mo,f,period=meta['row']
    print('STATIC_CHECK=PASS; %d signals; %d Hz; TRACE%d MONITOR%d FORCE%d; TCP 10ms; readback %dms' %
          (meta['signals'],freq,t,mo,f,int(meta['wait']*1000)),flush=True)
    if args.prepare_only:
        print('PREPARED_ONLY=YES; NATIVE_EXECUTION=NO',flush=True)
        return 0
    if sys.platform!='linux' or platform.machine()!='x86_64' or os.geteuid()==0:
        raise ValueError('Native execution requires Ubuntu x86-64, normal user; no sudo')
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError('Native execution requires local terminal confirmation')
    preflight(api)
    confirm=input('Type RUN S05 CASE%d EXTREME ONCE to launch (otherwise cancel): '%case).strip()
    if confirm!='RUN S05 CASE%d EXTREME ONCE'%case:
        print('CANCELLED=YES; NATIVE_EXECUTION=NO',flush=True)
        return 2
    return run(root,work,api,derived,evidence)


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,RuntimeError) as exc:
        print('S05_EXTREME_STOP='+str(exc),file=sys.stderr)
        raise SystemExit(3)
