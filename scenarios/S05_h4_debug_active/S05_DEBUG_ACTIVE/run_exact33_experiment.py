#!/usr/bin/env python3
"""One exact, non-qualified, real Ubuntu exploratory S05 session.

Uses an isolated temporary copy, scenario and plan pins, private Linux process
session and original H3 runner; sends the user's exact 30 FORCE values only on
one explicit keyboard confirmation. Never renames experimental observations PASS.
"""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'suite/scenarios/S05_academic'))
import s05
import start
import h4_i12_reuse as h4
from s05_exact33_prepare import prepare, ID, EXPECTED_SHA
from s05_exact33_native import EXACT33_TCP_GAP_S


def _other_marte_processes():
    own = os.getpid()
    result = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal() or int(entry.name) == own:
            continue
        try:
            data = (entry/'cmdline').read_bytes().replace(b'\x00',b' ').decode('utf-8','replace')
        except (OSError, ValueError):
            continue
        # Prevent colliding with a foreign debug target, but not the current
        # interpreter, which may have the experimental entry name in argv.
        if (re.search(r'(?:^|/| )MARTeApp\.ex(?: |$)', data) or
                re.search(r'(?:^|/| )s05_h4_debug_active_entry\.sh(?: |$)', data)):
            result.append((entry.name,data[:130]))
    return result


def _result_directory(log):
    """Find the H3-owned RUN_DIR in a private session log (may be printed twice)."""
    if not log.is_file() or log.is_symlink():
        raise ValueError('Private S05 session log unavailable or unsafe: ' + str(log))
    private_runs = log.parent
    if (private_runs.name != 'runs' or private_runs.parent.name != 'S05_DEBUG_ACTIVE' or
            private_runs.is_symlink() or not private_runs.is_dir() or
            private_runs.resolve(strict=True) != private_runs):
        raise ValueError('S05 log must reside inside a physical private S05 runs directory')
    if not log.name.startswith('s05_exact33_experiment_') or not log.name.endswith('.log'):
        raise ValueError('Not an exact33 experiment log')
    data = log.read_text(encoding='utf-8', errors='replace')
    paths = [ln.split('=', 1)[1].strip() for ln in data.splitlines()
             if ln.startswith('RUN_DIR=') and ln.split('=', 1)[1].strip()]
    # The unchanged runner and the experiment launcher both emit RUN_DIR.
    # Duplicate *identical* entries are normal. Conflicting values are not.
    unique = list(dict.fromkeys(paths))
    if len(unique) > 1:
        raise ValueError('Inconsistent RUN_DIR entries in the native session log')
    if not unique:
        return None, data
    run = Path(unique[0])
    if (run.parent != private_runs or run.is_symlink() or not run.is_dir() or
            run.resolve(strict=True) != run):
        raise ValueError('Untrusted or missing run results path: ' + str(run))
    return run, data


def _read_original(run, name):
    """Never synthesize scientific results; display the original immutable files."""
    path = run / name
    if not path.is_file() or path.is_symlink():
        return None
    return path.read_text(encoding='utf-8', errors='replace').rstrip('\n')


def _render_old_s05_output(log, *, verbose=False, h4_style=False):
    """Show exploratory ACTIVE evidence first, then unchanged original S05 files."""
    run, data = _result_directory(log)
    print('\n' + '=' * 60)
    print('S05 ACADEMIC — ORIGINAL EXECUTION RESULTS')
    print('=' * 60)
    if run is None:
        print('S05 run directory not found in this launcher log.')
        print('Original launcher output follows; no missing data will be inferred.')
        print(data.rstrip('\n'))
        return False
    print('Results folder:', run)
    print('\n' + '=' * 60)
    print('MARTe DEBUG ACTIVE — EXPLORATORY EVIDENCE')
    print('=' * 60)
    control = _read_original(run, 'active_session.txt')
    if control is None:
        print('Controller evidence file: NOT AVAILABLE')
    else:
        records = [ln.split('=', 1)[1] for ln in control.splitlines()
                   if ln.startswith('S05_EXACT33_RESULT=')]
        if len(records) == 1:
            try:
                result = json.loads(records[0])
                if not isinstance(result, dict):
                    raise ValueError('Controller result must be an object')
                for name in ('scenario', 'selected_count', 'mapped_signal_count',
                             'force_requested', 'status', 'force_ack_count',
                             'force_observed_count', 'unforce_ack_count',
                             'restored_count', 'trace_status', 'monitor_status'):
                    value = result.get(name)
                    print(name.replace('_', ' ').title() + ':',
                          value if value is not None else 'NOT AVAILABLE')
                errors = result.get('errors')
                if errors is None:
                    print('Controller errors: NOT AVAILABLE')
                elif not isinstance(errors, list):
                    print('Controller errors: MALFORMED; see active_session.txt')
                else:
                    print('Controller errors:', json.dumps(errors, ensure_ascii=True))
                verdict = result.get('official_active_verdict')
                print('Recorded official ACTIVE verdict field:',
                      verdict if verdict is not None else 'NOT AVAILABLE')
            except (ValueError, TypeError):
                print('Controller result: MALFORMED; see active_session.txt')
        else:
            print('Controller result: NOT AVAILABLE OR NOT UNIQUE')
            for row in control.splitlines()[-18:]:
                print(row[:600])
    print('Official ACTIVE verdict: NOT ISSUED by this exploratory report')
    for filename, label in (
        ('s05_summary.txt', 'ORIGINAL S05 RUN SUMMARY'),
        ('runner_summary.txt', 'ORIGINAL S05 COMMON RUNNER SUMMARY'),
        ('validation.txt', 'ORIGINAL S05 SCIENTIFIC BINARY VALIDATION'),
        ('debug_idle_validation.txt',
         'MARTe DEBUG INITIALIZATION — H4 LOG MARKERS (NOT AN ACTIVE VERDICT)'),
    ):
        print('\n' + '=' * 60)
        print(label)
        print('=' * 60)
        if filename == 'validation.txt':
            print('Scientific validation is separate from controller evidence; original statuses are retained.')
        body = _read_original(run, filename)
        print(body if body is not None else f'{filename}: NOT AVAILABLE')
    # Runtime log is the native MARTe2 output, not a reconstructed report.
    log_content = _read_original(run, 'run.log')
    print('\n' + '=' * 60)
    print('MARTe2 ORIGINAL RUNTIME LOG' + (' — RETAINED' if h4_style else
          ('' if verbose else ' — LAST 60 LINES')))
    print('=' * 60)
    if log_content is None:
        print('run.log: NOT AVAILABLE')
    elif h4_style:
        print('Full original run.log retained. VERBOSE mode streams MARTe2 lines live.')
    else:
        native_lines = log_content.splitlines()
        if not verbose and len(native_lines) > 60:
            print(f'{len(native_lines) - 60} earlier log lines not displayed; original file retained.')
            native_lines = native_lines[-60:]
        print('\n'.join(native_lines))
    print('Original S05 scientific results are unchanged; ACTIVE evidence is presented separately.')
    return True


def _finish_exact33(launcher_rc, log, *, verbose=False):
    """Do not let an absent report or failed final passive port audit return success."""
    rendered = _render_old_s05_output(log, verbose=verbose)
    try:
        clear = h4.i12_tcp_and_udp_ports_clear() is True
    except (h4.ProtocolError, OSError, ValueError) as exc:
        print('After run — port audit unavailable: ' + str(exc), file=sys.stderr)
        clear = False
    print('After run — ports clear:', 'YES' if clear else 'NO / NOT VERIFIED')
    if not clear:
        print('STOP: closeout not verified; no further native run authorized.')
    return 0 if launcher_rc == 10 and clear and rendered else 4


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run',action='store_true',help='Real local exploratory session after typed confirmation')
    mode.add_argument('--show-log',type=Path,help='Read-only: show original S05 output from prior private experiment')
    ap.add_argument('--full-runtime-log',action='store_true',help='Display full original run.log (otherwise last 60 lines)')
    args=ap.parse_args()
    try:
        if sys.platform != 'linux' or os.uname().machine != 'x86_64':
            raise ValueError('Only private Ubuntu/Linux x86-64 is supported')
        for key in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','MARTE2_ROOT',
                    'MARTE2_COMPONENTS_ROOT','MARTE_APP','MARTE_ACADEMIC_RUNS_ROOT',
                    'MARTE_BENCHMARK_SUITE_ROOT','BENCHMARK_SUITE_ROOT','S00_CONFIG','MARTE_TARGET'):
            if os.environ.get(key):
                raise ValueError('Fresh terminal required; inherited runtime override: '+key)
        os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
        if args.show_log is not None:
            start.check_payload()
            return 0 if _render_old_s05_output(args.show_log,verbose=args.full_runtime_log) else 4
        with redirect_stdout(io.StringIO()):
            path, plan, catalog = prepare()
        if not h4.i12_tcp_and_udp_ports_clear():
            raise ValueError('TCP 8080 / UDP 8081 busy or unverifiable; no native execution')
        others = _other_marte_processes()
        if others:
            raise ValueError('Other MARTe2 process(es) active: '+str(others))
        binary = HERE/'suite/runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'
        launcher = HERE/'suite/launcher/s05_h4_experimental_exact33_entry.sh'
        if (not binary.is_file() or not os.access(binary,os.X_OK) or binary.is_symlink() or
                not launcher.is_file() or launcher.is_symlink()):
            raise ValueError('Local MARTe2/experiment launcher missing or not executable')
        print('\n=== S05 ACADEMIC — DEBUG ACTIVE SESSION ===')
        print('Scenario: '+ID+' | MINIMAL | 22 Hz | 20 seconds')
        print('33 signals; 30 simultaneous requested R/S FORCE values; TRACE 33; MONITOR 30 at 500 ms')
        print(f'EXPERIMENTAL TCP GAP: {EXACT33_TCP_GAP_S * 1000:.0f} ms (other S05 runs stay at 30 ms).')
        if EXACT33_TCP_GAP_S == 0.010:
            print('WARNING: 10 ms approaches DebugService 100 cmd/s disconnect threshold.')
        print('STOP after any unverified UNFORCE/restoration or uncleared process/port; no auto-retry.')
        print('Plan SHA-256: '+EXPECTED_SHA)
        print('Reusing all 30 previously selected FORCE values; no re-entry required.')
        print('Exploratory run: individual FORCE effects and shutdown are not yet qualified.')
        print('No sudo, REAL, CODAC, Golden, PREINSTALL or network outside loopback.')
        answer = input('Type RUN EXACT 33 to launch real MARTe2 (otherwise cancel): ').strip()
        if answer != 'RUN EXACT 33':
            print('EXPERIMENT_CANCELLED=YES; MARTe2 not started')
            return 0
        configuration = s05.scenario_folder(ID) / s05.PROFILE_FILES['MINIMAL']
        validator = HERE/'suite/scenarios/S05_academic/validate_s05_binary.py'
        command = ['bash',str(launcher),ID,'MINIMAL',str(configuration),'20',
                   str(validator),str(path),'--experimental-exact-33']
        fd, filepath=tempfile.mkstemp(prefix='s05_exact33_experiment_',suffix='.log',dir=start.RUNS)
        print('S05 native launcher log:', filepath)
        with os.fdopen(fd,'wb') as out:
            proc=subprocess.run(command,cwd=HERE,stdout=out,stderr=subprocess.STDOUT,
                                start_new_session=True,check=False)
        print('S05 launcher exit code:', proc.returncode)
        return _finish_exact33(proc.returncode, Path(filepath), verbose=args.full_runtime_log)
    except (OSError,ValueError,RuntimeError,s05.ScenarioError) as exc:
        print('S05 exploratory report / run unavailable: '+str(exc),file=sys.stderr)
        return 3


if __name__=='__main__':
    sys.exit(main())
