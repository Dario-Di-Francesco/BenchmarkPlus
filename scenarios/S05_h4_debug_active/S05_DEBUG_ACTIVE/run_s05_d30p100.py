#!/usr/bin/env python3
"""Prepare and launch ONE isolated S05 D30P100 30/30/30 100-ms experimental test.

This is an explicit user-requested private candidate, NOT the standard S05
student menu, a release, a real-time benchmark, or an official ACTIVE PASS.
Requires physical isolated Ubuntu x86-64, original pinned runtime and explicit
interactive consent. Never auto-retries after any failure.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

HERE=Path(__file__).absolute().parent
sys.path.insert(0,str(HERE/'suite/scenarios/S05_academic'))
import s05
import start
import h4_i12_reuse as h4
from s05_d30p100_prepare import prepare, d30p100_plan, ID, FORCE_VALUES, EXPECTED_SHA
from s05_d30p100_native import check_d30p100
from s05_tcp_preflight import (require_tcp_budget, print_tcp_budget, EXPERIMENT_CONTROL_WINDOW_S)
from s05_student_private_launch import _mirror_student_log


def _other_marte_processes():
    """Reject collisions. Never stop unrelated processes."""
    found=[]
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal() or int(entry.name)==os.getpid():
            continue
        try: data=(entry/'cmdline').read_bytes().replace(b'\x00',b' ').decode('utf-8','replace')
        except (OSError,ValueError): continue
        if (re.search(r'(?:^|/| )MARTeApp\.ex(?: |$)',data) or
                re.search(r'(?:^|/| )s05_h4_.*entry\.sh(?: |$)',data)):
            found.append((entry.name,data[:120]))
    return found


def _environment_check():
    if sys.platform!='linux' or os.uname().machine!='x86_64':
        raise ValueError('Only private Linux x86-64 is supported')
    if HERE.is_symlink() or HERE.resolve(strict=True)!=HERE:
        raise ValueError('Not a physical private S05 directory')
    for key in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','MARTE2_ROOT',
                'MARTE2_COMPONENTS_ROOT','MARTE_APP','MARTE_ACADEMIC_RUNS_ROOT',
                'MARTE_BENCHMARK_SUITE_ROOT','BENCHMARK_SUITE_ROOT','S00_CONFIG','MARTE_TARGET'):
        if os.environ.get(key):
            raise ValueError('Fresh terminal required; inherited environment: '+key)
    if not h4.i12_tcp_and_udp_ports_clear():
        raise ValueError('TCP 8080 or UDP 8081 busy/unverifiable')
    foreign=_other_marte_processes()
    if foreign: raise ValueError('Other MARTe2 process active: '+str(foreign))
    binary=HERE/'suite/runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'
    launcher=HERE/'suite/launcher/s05_h4_experimental_d30p100_entry.sh'
    for f in (binary, launcher):
        if not f.is_file() or f.is_symlink():
            raise ValueError('Private binary or launcher missing/untrusted: '+str(f))
    if not os.access(binary,os.X_OK):
        raise ValueError('Bundled MARTeApp is not executable')
    return launcher


def _report_from_launcher_log(logfile):
    text=logfile.read_text(encoding='utf-8',errors='replace')
    paths=[line.split('=',1)[1].strip() for line in text.splitlines() if line.startswith('RUN_DIR=')]
    # The H3 common runner and private wrapper may print the *same* run directory.
    # Accept repeated identical absolute paths, NEVER conflicting or absent paths.
    if not paths or len(set(paths))!=1:
        print('RUN_DIR=NOT_UNAMBIGUOUS; original launcher log retained')
        return
    folder=Path(paths[0]); root=start.RUNS
    if (not folder.is_absolute() or folder.parent!=root or folder.is_symlink() or
            not folder.is_dir() or folder.resolve(strict=True)!=folder):
        print('RUN_DIR=UNSAFE_OR_MISSING; launcher log retained')
        return
    print('RESULTS_DIRECTORY='+str(folder))
    for filename, label in (
        ('runner_summary.txt','S05 ORIGINAL RUNNER SUMMARY'),
        ('validation.txt','S05 ORIGINAL SCIENTIFIC VALIDATOR'),
        ('debug_idle_validation.txt','S05 ORIGINAL DEBUG IDLE'),
        ('s05_summary.txt','S05 ORIGINAL RUN SUMMARY')):
        f=folder/filename
        print('\n=== '+label+' ===')
        if f.is_file() and not f.is_symlink() and f.stat().st_size<150000:
            print(f.read_text(encoding='utf-8',errors='replace'))
        else: print('NOT AVAILABLE — see original preserved results')
    f=folder/'active_session.txt'
    print('\n=== S05 D30P100 EXPERIMENTAL ACTIVE SUMMARY ===')
    if not f.is_file() or f.is_symlink() or f.stat().st_size>2*1024*1024:
        print('Controller result unavailable; no official verdict')
        return
    entries=[line.split('=',1)[1] for line in f.read_text(encoding='utf-8',errors='replace').splitlines()
             if line.startswith('S05_D30P100_RESULT=')]
    if len(entries)!=1:
        print('Controller result missing/ambiguous; no official verdict')
        return
    try:
        data=json.loads(entries[0])
        for k in ('status','force_requested','force_ack_count','force_observed_count',
                  'unforce_ack_count','restored_count','trace_status','monitor_status','errors'):
            print(k.upper()+'='+json.dumps(data.get(k),ensure_ascii=True))
    except (ValueError,TypeError):
        print('Malformed controller evidence; no official verdict')
    print('OFFICIAL_S05_ACTIVE_VERDICT=NOT_ISSUED_EXPLORATORY_D30P100')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true',help='Read-only integrity, exact scenario and plan check; no launch')
    args=p.parse_args(argv)
    try:
        start.check_payload()
        plan,catalog=d30p100_plan()
        check_d30p100(plan,catalog)
        tcp_report=require_tcp_budget(plan, protocol='exploratory',
                                      control_window_s=EXPERIMENT_CONTROL_WINDOW_S)
        print('\n=== S05 MARTe DEBUG ACTIVE — D30P100 EXPERIMENT ===')
        print('Scenario: '+ID+' | MINIMAL | 22 Hz | 20 seconds')
        print('30 selected debug signals / 33 scientific signals')
        print('TRACE=30, MONITOR=30 (100 ms), FORCE=30, VALUE=30')
        for name,value in FORCE_VALUES.items():
            print(f'  {name}: original={catalog["signals"][name]["expected"]}; FORCE={value}; UNFORCE=required')
        print('PLAN_SHA256='+EXPECTED_SHA)
        print('CONFIDENCE=EXPERIMENTAL_ONLY; scientific, shutdown and ACTIVE separate')
        print('NO_REAL_TARGET_WRITES=YES; no sudo; runtime only in private copy')
        print_tcp_budget(tcp_report)
        if args.check:
            print('D30P100_STATIC_PLAN=PASS; PORTS_NOT_CHECKED; NATIVE_EXECUTION=NO')
            return 0
        _environment_check()
        print('WARNING: real local FORCE will be sent if you explicitly confirm. No auto-retry.')
        if input('Type RUN S05 D30P100 to launch (anything else cancels): ').strip()!='RUN S05 D30P100':
            print('CANCELLED: no MARTe2 started')
            return 0
        # Recheck immediately before allocation; confirmation never bypasses guards.
        start.check_payload()
        launcher=_environment_check()
        saved,plan,catalog=prepare()
        check_d30p100(plan,catalog)
        config=s05.scenario_folder(ID)/s05.PROFILE_FILES['MINIMAL']
        validator=HERE/'suite/scenarios/S05_academic/validate_s05_binary.py'
        command=['bash',str(launcher),ID,'MINIMAL',str(config),'20',str(validator),
                 str(saved),'--experimental-d30p100']
        fd,filename=tempfile.mkstemp(prefix='s05_d30p100_experiment_',suffix='.log',dir=start.RUNS)
        log_path=Path(filename)
        print('NATIVE_LAUNCHER_LOG='+str(log_path),flush=True)
        finished=threading.Event()
        observer=threading.Thread(target=_mirror_student_log,args=(log_path,finished,'concise'),daemon=True)
        observer.start()
        try:
            with os.fdopen(fd,'wb') as output:
                proc=subprocess.run(command,cwd=HERE,stdout=output,stderr=subprocess.STDOUT,
                                    start_new_session=True,check=False)
        finally:
            finished.set(); observer.join(timeout=3)
        print('NATIVE_LAUNCHER_RC='+str(proc.returncode))
        _report_from_launcher_log(log_path)
        print('CLOSEOUT_PORTS_CLEAR=' + ('YES' if h4.i12_tcp_and_udp_ports_clear() else 'NO'))
        print('OFFICIAL_S05_ACTIVE_VERDICT=NOT_ISSUED_EXPLORATORY_D30P100')
        return 0 if proc.returncode==10 else 4
    except (OSError,ValueError,RuntimeError,s05.ScenarioError) as exc:
        print('S05_D30P100_BLOCKED='+str(exc),file=sys.stderr)
        return 3

if __name__=='__main__':
    sys.exit(main())
