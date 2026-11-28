"""Student UI -> existing S05/H4 private native launcher, explicitly scoped.

Besides the preexisting single-S_1 smoke, exactly one transcript-locked
33/30 plan may use the separate exploratory launcher. General/native release
remains disabled. No runtime proof or new FORCE privilege is inferred.
"""
from collections import deque
from pathlib import Path
import subprocess
import threading
import tempfile

import h4_i12_reuse as h4
import s05_active_runtime as runtime
from s05_debug_active_session import ActiveError
from s05_exact33_prepare import EXPECTED_SHA
from s05_exact33_native import check_exact

ROOT = Path(__file__).absolute().parent
SUITE = ROOT / 'suite'
MAX_PLANS = 256


class StudentLaunchError(ValueError):
    pass


def _display_student_line(raw, mode):
    """Mirror H4-style events, and MARTe2 live lines in VERBOSE only.

    The raw launcher stdout is never rewritten, truncated, or parsed as an
    authority decision. This function only selects terminal presentation.
    """
    if raw.startswith(b'[S05-H4][DEBUG] '):
        return raw.decode('utf-8', 'replace')
    if mode == 'verbose' and raw.startswith((b'[Information -', b'[Debug -',
                    b'[Warning -', b'[FatalError -', b'[OSError -',
                    b'[NoError -', b'[Error -')):
        return '[S05-H4][MARTe2] ' + raw.decode('utf-8', 'replace')
    return None


def _mirror_student_log(filename, finished, mode):
    """Best-effort real-time display; launcher and evidence never wait on it."""
    try:
        with filename.open('rb') as source:
            remaining = bytearray()
            while True:
                chunk = source.read(65536)
                if chunk:
                    remaining.extend(chunk)
                    while b'\n' in remaining:
                        n = remaining.index(b'\n') + 1
                        line = bytes(remaining[:n]); del remaining[:n]
                        shown = _display_student_line(line, mode)
                        if shown is not None:
                            print(shown, end='', flush=True)
                elif finished.is_set():
                    if remaining:
                        shown = _display_student_line(bytes(remaining), mode)
                        if shown is not None:
                            print(shown, end='\n', flush=True)
                    return
                else:
                    finished.wait(0.05)
    except (OSError, ValueError):
        # UI failure must not change the native controller or its safety exit.
        return


def registered_root(runs_root):
    """Accept only the separately registered, physical student results root."""
    root = Path(runs_root)
    record = SUITE / 'common/runs_root.path'
    if (not root.is_absolute() or root.is_symlink() or not root.is_dir() or
            root.resolve(strict=True) != root or record.is_symlink() or not record.is_file() or
            record.read_bytes() != (str(root) + '\n').encode('ascii')):
        raise StudentLaunchError('Student results root not registered or unsafe')
    plans = root / 'plans'
    if plans.is_symlink() or not plans.is_dir() or plans.resolve(strict=True) != plans:
        raise StudentLaunchError('No safe saved plans directory. Use Plan first.')
    return root, plans


def saved_plans(runs_root):
    """List only files produced by offline plan saving; never follow links."""
    _, folder = registered_root(runs_root)
    files = sorted(folder.iterdir())
    if len(files) > MAX_PLANS:
        raise StudentLaunchError('Too many saved plan entries')
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise StudentLaunchError('Unsafe saved plan entry')
    return [p for p in files if p.suffix == '.json']


def checked_private_plan(plan_path, runs_root):
    """Authenticate plan; preserve runtime's strict private one-shot policy."""
    _, folder = registered_root(runs_root)
    path = Path(plan_path)
    if (not path.is_absolute() or path.parent != folder or path.is_symlink() or
            not path.is_file()):
        raise StudentLaunchError('Plan must be a regular file inside registered plans')
    plan, catalog = runtime.read_plan(str(path))
    expected = f"{plan['scenario']}_{plan['profile']}_{plan['plan_sha256'][:16]}.json"
    if path.name != expected:
        raise StudentLaunchError('Saved plan filename and authenticated content disagree')
    if plan['plan_sha256'] == EXPECTED_SHA:
        check_exact(plan, catalog)  # one transcript-locked exploratory case
    else:
        runtime.require_private_smoke(plan, catalog)  # original gate unchanged
    return plan, catalog


def launcher_arguments(s05, plan, catalog, path):
    """Prepare arguments only; original launcher owns runtime and integrity."""
    scenario = plan['scenario']
    profile = plan['profile']
    # verify() is read-only and checks archived original profiles.
    s05.verify(scenario)
    config = s05.scenario_folder(scenario) / s05.PROFILE_FILES[profile]
    validator = SUITE / 'scenarios/S05_academic/validate_s05_binary.py'
    exact = plan['plan_sha256'] == EXPECTED_SHA
    if exact:
        check_exact(plan, catalog)
    launcher = SUITE / ('launcher/s05_h4_experimental_exact33_entry.sh' if exact
                        else 'launcher/s05_h4_debug_active_entry.sh')
    if (not config.is_file() or config.is_symlink() or not validator.is_file() or
            validator.is_symlink() or launcher.is_symlink() or not launcher.is_file()):
        raise StudentLaunchError('Authenticated source / launcher not available')
    if plan['duration_s'] != catalog['params']['DURATION']:
        raise StudentLaunchError('Scenario duration changed')
    return [
        'bash', str(launcher), scenario, profile, str(config),
        str(plan['duration_s']), str(validator), str(path),
        '--experimental-exact-33' if exact else '--active-private-once',
    ]


def execute_saved_private_trial(s05, runs_root, selected, confirmed, display_mode=None):
    """No execution without literal confirmation; never trust plan flags."""
    if confirmed != 'RUN PRIVATE ACTIVE':
        raise StudentLaunchError('Explicit private-native confirmation absent')
    root, _ = registered_root(runs_root)
    plan, catalog = checked_private_plan(selected, root)
    command = launcher_arguments(s05, plan, catalog, Path(selected))
    # Use the exact I12 port check also enforced by the H3/H4 launcher.
    if not h4.i12_tcp_and_udp_ports_clear():
        raise StudentLaunchError('Debugger TCP/UDP ports occupied or unverifiable')
    # Unique, non-overwriting log. Real runner writes only to registered private
    # root and verifies session ownership / binary hashes independently.
    prefix = 's05_exact33_experiment_' if plan['plan_sha256'] == EXPECTED_SHA else 'student_active_'
    fd, filename = tempfile.mkstemp(prefix=prefix, suffix='.log', dir=root)
    from os import fdopen
    with fdopen(fd, 'wb') as log:
        if plan['plan_sha256'] == EXPECTED_SHA and display_mode in ('concise', 'verbose'):
            # Keep the ORIGINAL subprocess.run lifecycle and session isolation.
            # An observer reads only the separate student launcher capture:
            # it cannot alter TCP, MARTe2, H3-runner evidence, or a child PID.
            finished = threading.Event()
            observer = threading.Thread(target=_mirror_student_log,
                                        args=(Path(filename), finished, display_mode),
                                        daemon=True)
            observer.start()
            try:
                completed = subprocess.run(
                    command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, check=False,
                )
            finally:
                finished.set()
                observer.join(timeout=3)
        else:
            completed = subprocess.run(
                command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, check=False,
            )
    rc = completed.returncode
    result = {'launcher_rc': rc, 'log': str(filename),
              'run_dir': None, 'official_verdict': None, 'official_reasons': None}
    with open(filename, 'r', encoding='utf-8', errors='replace') as source:
        for line in source:
            for prefix, key in (
                ('RUN_DIR=', 'run_dir'),
                ('S05_ACTIVE_VERDICT=', 'official_verdict'),
                ('S05_ACTIVE_REASONS=', 'official_reasons'),
            ):
                if line.startswith(prefix):
                    result[key] = line[len(prefix):].strip()
    return result


def menu_saved_private_trial(s05, runs_root):
    """One explicit, scoped action selected from saved student plan files."""
    try:
        options = saved_plans(runs_root)
        if not options:
            print('NO_SAVED_PLANS: use option 2 to create and save a plan first.')
            return
        print('\n=== Saved S05 ACTIVE plans ===')
        for i, file in enumerate(options, 1):
            try:
                plan, _ = checked_private_plan(file, runs_root)
                status = 'PRIVATE_TRIAL_ELIGIBLE'
                detail = f"{plan['scenario']} {plan['profile']} {plan['duration_s']} s"
            except (StudentLaunchError, ActiveError, ValueError, OSError) as exc:
                status = 'OFFLINE_ONLY_OR_INVALID'
                detail = str(exc)[:100]
            print(f'{i}) {file.name} [{status}] {detail}')
        print('Only the already tested 100/20 Hz private S05 R_1/S_1 FORCE scope can run.')
        choice = input('Choose a saved plan to check/run (0 to cancel): ').strip()
        if choice == '0':
            print('CANCELLED: no MARTe2 execution')
            return
        if not choice.isascii() or not choice.isdecimal() or not 1 <= int(choice) <= len(options):
            raise StudentLaunchError('Invalid plan number')
        selected = options[int(choice)-1]
        plan, catalog = checked_private_plan(selected, runs_root)
        # Validate command paths and scope BEFORE asking for live authority.
        launcher_arguments(s05, plan, catalog, selected)
        print('\n--- PRIVATE NATIVE EXPERIMENT ---')
        print('SCENARIO=' + plan['scenario'])
        print('PROFILE=' + plan['profile'])
        print('FREQUENCY_HZ=' + str(catalog['params']['FREQ']))
        print('DURATION_S=' + str(plan['duration_s']))
        print('FORCE_VALUES=' + str(plan['force_values']))
        print('This launches real local MARTe2, TCP/UDP, and sends the approved FORCE/UNFORCE.')
        print('The existing launcher verifies integrity, ownership and runtime evidence.')
        print('KNOWN_SHUTDOWN_ANOMALY may cause official S05_ACTIVE_FAIL.')
        confirmation = input('Type RUN PRIVATE ACTIVE to execute, anything else to cancel: ').strip()
        if confirmation != 'RUN PRIVATE ACTIVE':
            print('CANCELLED: no MARTe2 execution')
            return
        report = execute_saved_private_trial(s05, runs_root, selected, confirmation)
        print('STUDENT_LAUNCHER_RC=' + str(report['launcher_rc']))
        print('STUDENT_LOG=' + report['log'])
        print('RUN_DIR=' + str(report['run_dir'] or 'NOT_CREATED'))
        print('S05_ACTIVE_VERDICT=' + str(report['official_verdict'] or 'NOT_ISSUED'))
        print('S05_ACTIVE_REASONS=' + str(report['official_reasons'] or 'NOT_AVAILABLE'))
        print('Never interpret a nonzero exit or a known shutdown issue as a clean official PASS.')
    except (EOFError, KeyboardInterrupt):
        print('\nCANCELLED: no new launch requested')
    except (StudentLaunchError, ActiveError, ValueError, OSError) as exc:
        print('STUDENT_PRIVATE_LAUNCH_BLOCKED=' + str(exc))
