"""Debug IDLE only; derived from tested R0 menu. No ACTIVE client or Core run branch."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

DEBUG_LAUNCHER_SHA = '1279f6a8b4bff74e9e134bf21c0fe6e20036ee1a1a71b2d5c7aa23fc277edbca'  # pinned R1.2.1 candidate launcher (native pending)
DEBUG_PROFILES = {'1': 'MINIMAL', '2': 'TEST', '3': 'DIAGNOSTIC'}
ENV_CLEAR = (
    'MARTE2_ROOT', 'MARTE2_COMPONENTS_ROOT', 'MARTE_APP',
    'MARTE_ACADEMIC_RUNS_ROOT', 'MARTE_BENCHMARK_SUITE_ROOT',
    'BENCHMARK_SUITE_ROOT', 'LD_PRELOAD', 'LD_AUDIT', 'LD_LIBRARY_PATH',
    'H4_REAL_MARTE_APP', 'H4_DEBUGSERVICE_SO', 'H4_TCPLOGGER_SO',
)

class MenuError(ValueError):
    pass


def file_sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def debug_intake(s05):
    """Require the locally authenticated H4 candidate launcher, not an arbitrary shell."""
    launcher = s05.suite_root() / 'launcher' / 's05_h4_debug_idle_entry.sh'
    if (launcher.is_symlink() or not launcher.is_file() or
            not os.access(launcher, os.X_OK) or file_sha(launcher) != DEBUG_LAUNCHER_SHA):
        raise MenuError('Tested S05 H4 Debug IDLE launcher missing or not authenticated')
    return launcher


def check_ports():
    """Reuse the private-trial check; no TCP redesign or service manipulation."""
    ss = shutil.which('ss')
    if not ss:
        raise MenuError('ss is required to check availability of Debug ports')
    for opts in (('-H', '-ltn', 'sport = :8080'), ('-H', '-uan', 'sport = :8081')):
        process = subprocess.run([ss, *opts], capture_output=True, text=True, check=False)
        if process.returncode != 0 or process.stdout.strip():
            raise MenuError('H4 Debug port 8080/8081 unavailable; no execution attempted')


def parse_fields(path):
    if path.is_symlink() or not path.is_file():
        raise MenuError('Missing or symlinked evidence: ' + path.name)
    fields = {}
    for row in path.read_text(encoding='ascii').splitlines():
        if '=' not in row:
            raise MenuError('Malformed run evidence: ' + path.name)
        key, value = row.split('=', 1)
        if not key or key in fields:
            raise MenuError('Duplicated or empty evidence key: ' + path.name)
        fields[key] = value
    return fields


def check_results_manifest(run_dir):
    manifest = run_dir / 'results.sha256'
    if manifest.is_symlink() or not manifest.is_file():
        raise MenuError('Final results.sha256 missing or symlinked')
    names = set()
    for row in manifest.read_text(encoding='ascii').splitlines():
        matched = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ -]+)', row, re.ASCII)
        if not matched or matched.group(2) in names:
            raise MenuError('Results SHA-256 manifest malformed or duplicated')
        name = matched.group(2)
        names.add(name)
        evidence = run_dir / name
        if (evidence.is_symlink() or not evidence.is_file() or
                file_sha(evidence) != matched.group(1)):
            raise MenuError('Results SHA-256 mismatch: ' + name)
    mandatory = {
        'configuration_debug_idle.marte', 'debug_idle_derivation.json',
        'debug_idle_validation.txt', 'validation.txt', 's05_output.bin',
        's05_summary.txt', 'run.log', 'runner_summary.txt', 'command.txt',
    }
    if not mandatory <= names:
        raise MenuError('Missing required evidence from results SHA-256 manifest')
    return names


def verify_debug_result(s05, identifier, profile, info, root, reported_dirs, rc):
    """Independent read-only acceptance; launcher RC alone is never proof."""
    if not reported_dirs or len(set(reported_dirs)) != 1:
        raise MenuError('Missing or contradictory RUN_DIR from H4 runner')
    run_dir = Path(reported_dirs[0])
    if not s05.f02_absolute(str(run_dir)) or run_dir.is_symlink():
        raise MenuError('H4 results directory is not an F02 absolute physical path')
    if not run_dir.is_dir() or str(run_dir.resolve(strict=True)) != str(run_dir):
        raise MenuError('H4 results directory is not physical')
    if run_dir.parent != Path(root):
        raise MenuError('H4 results are outside installer-registered results root')
    check_results_manifest(run_dir)
    fields = parse_fields(run_dir / 's05_summary.txt')
    validation = parse_fields(run_dir / 'validation.txt')
    debug = parse_fields(run_dir / 'debug_idle_validation.txt')
    source_sha = info['profiles'][profile]['sha256']
    expected = {
        'EXECUTION_MODE': 'DEBUG_IDLE',
        'SCENARIO_ID': identifier, 'PROFILE': profile,
        'SOURCE_CONFIG_SHA256': source_sha,
        'RUN_DIR': str(run_dir), 'FUNCTIONAL_STATUS': 'PASS',
        'SEMANTIC_STATUS': 'PASS', 'VALIDATOR_RC': '0',
        'DEBUG_IDLE_STATUS': 'PASS', 'DEBUG_IDLE_VALIDATOR_RC': '0',
        'UNKNOWN_RUNTIME_ERROR_COUNT': '0',
        'MEASUREMENT_ELIGIBILITY': 'NO',
    }
    if any(fields.get(key) != value for key, value in expected.items()):
        raise MenuError('H4 result summary does not match validated requested run')
    if (validation.get('BINARY_STATUS') != 'PASS' or
            validation.get('SEMANTIC_BINARY_STATUS') != 'PASS' or
            validation.get('FUNCTIONAL_BINARY_STATUS') != 'PASS' or
            debug.get('DEBUG_IDLE_STATUS') != 'PASS' or
            debug.get('DEBUG_IDLE_ASSESSMENT') != 'H4_LOG_MARKERS_ONLY'):
        raise MenuError('Scientific or Debug evidence not demonstrated')
    expected_result = ('PASS' if rc == 0 else
                       'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if rc == 10 else '')
    accepted_shutdown = (('KNOWN_ANOMALY',) if rc == 10 else
                         ('CLEAN', 'NO_ERRORS_REPORTED'))
    if (not expected_result or fields.get('FINAL_RESULT') != expected_result or
            fields.get('SHUTDOWN_STATUS') not in accepted_shutdown):
        raise MenuError('Process return code does not agree with shutdown evidence')
    # No new certification: source, derivative and H4 marker checks belong to
    # the already authenticated R1.2 intake and per-run evidence validator.
    return dict(fields=fields, validation=validation, debug=debug, run_dir=str(run_dir))


def debug_run_once(s05, identifier, profile, info, launcher, results_root):
    """One H4 run via the original pinned private-trial wrapper and H3 runner."""
    check_ports()
    source = s05.scenario_folder(identifier) / s05.PROFILE_FILES[profile]
    validator = Path(s05.__file__).absolute().parent / 'validate_s05_binary.py'
    if (source.is_symlink() or validator.is_symlink() or
            not validator.is_file() or
            file_sha(source) != info['profiles'][profile]['sha256']):
        raise MenuError('S05 archived profile or validator changed before Debug run')
    environment = os.environ.copy()
    for key in ENV_CLEAR:
        environment.pop(key, None)
    environment['S05_H4_REAL_RUN_APPROVED'] = 'YES'
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    cmd = [str(launcher), identifier, profile, str(source),
           str(info['params']['DURATION']), str(validator)]
    seen = []
    print('\n=== Live MARTe Debug IDLE execution (also saved in run.log) ===', flush=True)
    try:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors='replace', bufsize=1,
                              env=environment) as process:
            assert process.stdout is not None
            for line in process.stdout:
                print(line, end='', flush=True)
                if line.startswith('RUN_DIR='):
                    seen.append(line.removeprefix('RUN_DIR=').strip())
            rc = process.wait()
    except OSError as exc:
        raise MenuError('S05 H4 launcher unavailable: ' + str(exc)) from exc
    try:
        result = verify_debug_result(s05, identifier, profile, info, results_root, seen, rc)
    except (OSError, UnicodeError, RuntimeError, ValueError) as exc:
        print('DEBUG_IDLE_RESULT_VERIFICATION=FAIL: ' + str(exc))
        return rc if rc not in (0, 10) else 3, None
    if file_sha(source) != info['profiles'][profile]['sha256']:
        print('DEBUG_IDLE_RESULT_VERIFICATION=FAIL: archived source changed after run')
        return 3, None
    print('DEBUG_IDLE_RESULT_VERIFICATION=PASS')
    return rc, result


def menu_run(s05):
    """Select an archived scenario and profile; Debug IDLE only."""
    print('\n=== Run S05 Scenario ===')
    identifiers = s05.saved_scenarios()
    if not identifiers:
        print('No archived scenarios. Choose Create S05 Scenario first.')
        return
    for index, identifier in enumerate(identifiers, 1):
        print(f'{index}) {identifier}')
    raw = input('Scenario number (0 to cancel): ').strip()
    if raw == '0':
        print('CANCELLED: no execution attempted')
        return
    if not raw.isascii() or not raw.isdecimal() or int(raw) not in range(1, len(identifiers) + 1):
        print('Invalid scenario selection. No execution attempted.')
        return
    identifier = identifiers[int(raw) - 1]
    info = s05.verify(identifier)
    print('1) MINIMAL\n2) TEST\n3) DIAGNOSTIC')
    profile_raw = input('Profile (0 to cancel): ').strip()
    if profile_raw == '0':
        print('CANCELLED: no execution attempted')
        return
    profile = DEBUG_PROFILES.get(profile_raw)
    if profile is None:
        print('Invalid profile. No execution attempted.')
        return
    launcher = debug_intake(s05)
    app = s05.suite_root() / 'runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'
    if not app.is_file() or app.is_symlink():
        raise MenuError('H4 native MARTeApp missing')
    results_root = s05.menu_results_root(str(launcher))
    params = info['params']
    print(f'Scenario: {identifier}')
    print(f'Profile: {profile} ({info["profiles"][profile]["filename"]})')
    print("Mode: MARTe Debug IDLE")
    print(f'N={params["N"]} M={params["M"]} P={params["P"]}, '
          f'FREQ={params["FREQ"]} Hz, DURATION={params["DURATION"]} s')
    print(f'MARTe2: {app}')
    print(f'Results directory: {results_root}')
    print('Run once; RT measurement is not qualified. Known shutdown anomalies remain visible.')
    if input('Start MARTe2 execution? [y/N]: ').strip().lower() != 'y':
        print('CANCELLED: no execution attempted')
        return
    code, result = debug_run_once(s05, identifier, profile, info, launcher, results_root)
    s05.print_menu_summary(code, result or {})
    if result:
        print(f'DEBUG_IDLE_STATUS={result["fields"]["DEBUG_IDLE_STATUS"]}')
        print('DEBUG_IDLE_ASSESSMENT=H4_LOG_MARKERS_ONLY')
