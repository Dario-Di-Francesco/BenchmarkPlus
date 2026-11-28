#!/usr/bin/env python3
"""Read-only Benchmark+ prerequisite diagnostics; not scientific/RT qualification.

The only network operation is an optional unprivileged private namespace probe;
loopback is enabled inside that namespace only. No host-network modification,
installation, elevation, external traffic, or MARTe2 execution is performed.
"""
from __future__ import annotations

import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BASE_TOOLS = (
    'bash', 'sha256sum', 'timeout', 'realpath', 'readlink', 'stat',
    'flock', 'tee', 'cut', 'date', 'sed', 'awk', 'grep', 'find',
    'sort', 'wc', 'tar', 'gzip', 'cp', 'mkdir', 'head', 'tail',
    'dirname', 'basename', 'cat', 'env', 'sleep', 'rm', 'mktemp', 'tr',
)


def os_release() -> tuple[str, str]:
    try:
        values = {}
        for raw in Path('/etc/os-release').read_text(encoding='utf-8').splitlines():
            if '=' in raw and not raw.startswith('#'):
                key, value = raw.split('=', 1)
                values[key] = value.strip().strip('"')
        return values.get('ID', ''), values.get('VERSION_ID', '')
    except OSError:
        return '', ''


RUNTIME_FAMILIES = {
    'MAIN': ROOT / 'runtime',
    'S05_IDLE': ROOT / 'scenarios/S05_h4_debug_idle/S05_DEBUG_IDLE/suite/runtime',
    'S05_ACTIVE': ROOT / 'scenarios/S05_h4_debug_active/S05_DEBUG_ACTIVE/suite/runtime',
    'S06_IDLE': ROOT / 'scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE/suite/runtime',
    'S06_ACTIVE': ROOT / 'scenarios/S06_h4_debug_active/S05_DEBUG_ACTIVE/suite/runtime',
}
ACTIVE_SYSTEM_PATH = '/usr/bin:/bin'
ACTIVE_TOOLS = ('bash', 'python3', 'timeout', 'tee', 'sha256sum', 'cut', 'sed',
                'head', 'grep', 'date', 'dirname', 'cat', 'env', 'sleep',
                'mkdir', 'cp', 'rm', 'stat')


def python_probe(python, *, isolated=False, rendering=False):
    if not python or not Path(python).is_absolute() or not os.access(python, os.X_OK):
        return False, 'Interpreter unavailable: ' + str(python)
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    env.pop('PYTHONHOME', None)
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1', MPLBACKEND='Agg')
    code = ('import sys; print(sys.executable, sys.version.split()[0], flush=True); '
            'sys.exit(2) if sys.version_info < (3, 10) else None')
    if rendering:
        code += (f'; sys.path.insert(0, {str(ROOT / "statistics")!r}); '
                 'from statistics_academic.r2_portability import rendering_status; '
                 'records = rendering_status(); print(records); '
                 'sys.exit(2) if any(row[1] != "IMPORT_OK" for row in records) else None')
    try:
        with tempfile.TemporaryDirectory(prefix='benchmark-host-check-') as config_dir:
            env['MPLCONFIGDIR'] = config_dir
            result = subprocess.run(
                [python, *(['-I'] if isolated else []), '-B', '-c', code],
                cwd=ROOT, env=env, capture_output=True, text=True,
                timeout=20, check=False, stdin=subprocess.DEVNULL,
            )
        details = (result.stdout.strip() + '\n' + result.stderr.strip()).strip()
        return result.returncode == 0, ' | '.join(details.splitlines())[:480]
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f'{python}: {type(error).__name__}'


def suite_verified():
    try:
        result = subprocess.run(
            [sys.executable, '-I', '-B', str(ROOT / 'benchmark.py'), '--verify-only'],
            capture_output=True, text=True, timeout=30, check=False, stdin=subprocess.DEVNULL,
        )
        return result.returncode == 0 and 'R4_SUITE_INTEGRITY=PASS' in result.stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return False


def runtime_dependency_probe(runtime, ldd):
    if not ldd:
        return 'UNVERIFIED', 'ldd unavailable'
    elves = sorted((*runtime.rglob('*.ex'), *runtime.rglob('*.so')))
    if len(elves) != 9:
        return 'UNVERIFIED', f'Expected nine bundled ELF files; found {len(elves)}'
    env = os.environ.copy()
    env.pop('LD_PRELOAD', None)
    env.pop('LD_AUDIT', None)
    env['LC_ALL'] = 'C'
    # Every independent runtime resolves against its own libraries.
    env['LD_LIBRARY_PATH'] = os.pathsep.join(str(p) for p in sorted({elf.parent for elf in elves}))
    for elf in elves:
        try:
            result = subprocess.run([ldd, str(elf)], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=5,
                                    check=False, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as error:
            return 'UNVERIFIED', f'{elf.name}: {type(error).__name__}'
        output = result.stdout + result.stderr
        if result.returncode or 'not found' in output:
            lines = [x.strip() for x in output.splitlines() if 'not found' in x]
            return 'MISSING_OR_UNRESOLVED', f"{elf.name}: {' | '.join(lines[:3]) or 'ldd failure'}"
    return 'PASS_STATIC_LOOKUP_ONLY', '9 bundled files'


def bash_probe(bash):
    if not bash:
        return False
    try:
        result = subprocess.run([bash, '-c', 'printf "%s" "${BASH_VERSINFO[0]}"'],
                                capture_output=True, text=True, timeout=5,
                                check=False, stdin=subprocess.DEVNULL)
        return result.returncode == 0 and result.stdout.isascii() and result.stdout.isdecimal() and int(result.stdout) >= 5
    except (OSError, subprocess.TimeoutExpired):
        return False


def debug_port_probe(ss):
    if not ss:
        return 'UNVERIFIED_NO_SS'
    try:
        for opts in (('-H', '-ltn', 'sport = :8080'), ('-H', '-uan', 'sport = :8081')):
            result = subprocess.run([ss, *opts], capture_output=True, text=True,
                                    timeout=5, check=False, stdin=subprocess.DEVNULL)
            if result.returncode:
                return 'UNVERIFIED'
            if result.stdout.strip():
                return 'OCCUPIED'
        return 'CLEAR_AT_CHECK'
    except (OSError, subprocess.TimeoutExpired):
        return 'UNVERIFIED'


def private_namespace_probe() -> str:
    """Mirror the S04 R4.2-B private loopback prerequisite, never use sudo."""
    if any(shutil.which(tool) is None for tool in ('unshare', 'ip', 'sh')):
        return 'MISSING_TOOLS'
    try:
        result = subprocess.run(
            ['unshare', '-Urn', '--', 'sh', '-c',
             'ip link set lo up && test -z "$(ip -o -4 addr show scope global)"'],
            capture_output=True, text=True, timeout=10, check=False,
            stdin=subprocess.DEVNULL,
        )
        return 'PASS' if result.returncode == 0 else 'NOT_PERMITTED_OR_FAILED'
    except (OSError, subprocess.TimeoutExpired):
        return 'NOT_PERMITTED_OR_FAILED'


def main() -> int:
    system, release = os_release()
    amd64 = sys.platform == 'linux' and platform.machine().lower() in ('x86_64', 'amd64')
    reference = amd64 and system == 'ubuntu' and release == '22.04'
    print('HOST_CHECK_PLATFORM=' + ('REFERENCE_COMPATIBLE' if reference else 'OUTSIDE_TESTED_REFERENCE'))
    print(f'HOST_CHECK_PLATFORM_DETAILS={system or "unknown"} {release or "unknown"}; {platform.machine()}')
    non_root = os.geteuid() != 0
    print('HOST_CHECK_NON_ROOT=' + ('PASS' if non_root else 'REQUIRED_FOR_PRIVATE_FEATURES'))
    home = str(Path.home())
    physical_home = os.path.realpath(home)
    f02_home = all(re.fullmatch(r'/[A-Za-z0-9._ -]+(?:/[A-Za-z0-9._ -]+)*', p, re.ASCII)
                   and not {'.', '..'}.intersection(p[1:].split('/')) for p in (home, physical_home))
    print('HOST_CHECK_F02_HOME=' + ('PASS' if f02_home else 'UNSUPPORTED_PHYSICAL_HOME_PATH'))

    missing = [name for name in BASE_TOOLS if shutil.which(name) is None]
    print('HOST_CHECK_REQUIRED_TOOLS=' + ('PASS' if not missing else 'MISSING:' + ','.join(missing)))
    bash_ready = bash_probe(shutil.which('bash'))
    print('HOST_CHECK_BASH_5_PLUS=' + ('PASS' if bash_ready else 'UNAVAILABLE'))
    python = shutil.which('python3')
    menu_python, detail = python_probe(python)
    print(f'HOST_CHECK_MENU_PYTHON={"PASS" if menu_python else "UNAVAILABLE"} | {detail}')
    active_python, detail = python_probe('/usr/bin/python3', isolated=True)
    print(f'HOST_CHECK_S06_ACTIVE_SYSTEM_PYTHON={"PASS" if active_python else "UNAVAILABLE"} | {detail}')
    active_missing = [name for name in ACTIVE_TOOLS if not shutil.which(name, path=ACTIVE_SYSTEM_PATH)]
    print('HOST_CHECK_S06_ACTIVE_SYSTEM_TOOLS=' + ('PASS' if not active_missing else 'MISSING:' + ','.join(active_missing)))

    proc_net = all(os.access(name, os.R_OK) for name in ('/proc/net/tcp', '/proc/net/udp'))
    proc_active = proc_net and os.access('/proc/self/stat', os.R_OK)
    loader = os.path.isfile('/lib64/ld-linux-x86-64.so.2')
    print('HOST_CHECK_PROC_NET=' + ('PASS' if proc_net else 'UNAVAILABLE'))
    print('HOST_CHECK_S06_ACTIVE_PROC=' + ('PASS' if proc_active else 'UNAVAILABLE'))
    print('HOST_CHECK_X86_64_ELF_INTERPRETER=' + ('PASS' if loader else 'UNAVAILABLE'))
    ss = shutil.which('ss')
    ports = debug_port_probe(ss)
    print('HOST_CHECK_DEBUG_PORT_TOOL_SS=' + ('PASS' if ss else 'MISSING'))
    print('HOST_CHECK_HOST_DEBUG_PORTS_TCP_8080_UDP_8081=' + ports)
    isolation_missing = [name for name in ('unshare', 'ip', 'sh') if not shutil.which(name)]
    print('HOST_CHECK_S04_ACTIVE_ISOLATION_TOOLS=' +
          ('PASS' if not isolation_missing else 'MISSING:' + ','.join(isolation_missing)))
    isolated = (private_namespace_probe() if reference and non_root and not isolation_missing
                else 'NOT_PROBED_ON_THIS_HOST')
    print('HOST_CHECK_S04_ACTIVE_UNPRIVILEGED_LOOPBACK_NAMESPACE=' + isolated)

    render, detail = python_probe(python, isolated=True, rendering=True)
    print(f'HOST_CHECK_STATISTICS_CHARTS_PDF={"PASS" if render else "UNAVAILABLE"} | {detail}')
    h4_python = os.environ.get('STATISTICS_H4_PYTHON') or python
    h4_render = render
    if h4_python != python:
        h4_render, detail = python_probe(h4_python, rendering=True)
    print(f'HOST_CHECK_S04_IDLE_STATISTICS_CHARTS_PDF={"PASS" if h4_render else "UNAVAILABLE"} | {detail}')

    verified = amd64 and loader and suite_verified()
    ldd = shutil.which('ldd')
    runtime_ready = {}
    for family, directory in RUNTIME_FAMILIES.items():
        status, detail = (runtime_dependency_probe(directory, ldd) if verified
                          else ('UNVERIFIED', 'requires authenticated suite, Linux amd64 and ELF interpreter'))
        runtime_ready[family] = status == 'PASS_STATIC_LOOKUP_ONLY'
        print(f'HOST_CHECK_BUNDLED_ELF_{family}={status} | {detail}')
    print('HOST_CHECK_BUNDLED_ELF=' +
          ('PASS_STATIC_LOOKUP_ONLY' if all(runtime_ready.values()) else 'NOT_FULLY_VERIFIED'))

    gui = bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))
    viewers = [name for name in ('evince', 'atril', 'okular', 'xpdf', 'zathura', 'mupdf', 'xdg-open')
               if shutil.which(name)]
    print('HOST_CHECK_CONCISE_DESKTOP=' +
          ('OPTIONAL_BACKEND_CHECKED_AT_DISPLAY' if gui and render else 'OPTIONAL_TERMINAL_FALLBACK'))
    print('HOST_CHECK_PDF_AUTO_OPEN=' +
          ('AVAILABLE_REQUEST_ONLY:' + ','.join(viewers) if gui and viewers else 'OPTIONAL_NOT_AVAILABLE'))
    print('HOST_CHECK_PDF_VIEWER_CLOSE_WAIT=NOT_GUARANTEED_ON_ALL_DESKTOPS')
    print('HOST_CHECK_OPTIONAL_IDLE_POPPLER=' +
          ('AVAILABLE' if all(os.access('/usr/bin/' + x, os.X_OK)
                              for x in ('pdftotext', 'pdftoppm')) else 'UNAVAILABLE'))

    base = reference and f02_home and not missing and bash_ready and menu_python
    readiness = {
        'CORE': base and runtime_ready['MAIN'],
        'MAIN_DEBUG_IDLE': base and runtime_ready['MAIN'] and proc_net and ports == 'CLEAR_AT_CHECK',
        'S03_S04_ACTIVE': base and non_root and runtime_ready['MAIN'] and proc_net and isolated == 'PASS',
        'S05_IDLE': base and runtime_ready['S05_IDLE'] and ports == 'CLEAR_AT_CHECK',
        'S06_IDLE': base and runtime_ready['S06_IDLE'] and ports == 'CLEAR_AT_CHECK',
        'S05_ACTIVE': base and non_root and runtime_ready['S05_ACTIVE'] and proc_active and ports != 'OCCUPIED',
        'S06_ACTIVE': reference and f02_home and non_root and active_python and not active_missing
                      and runtime_ready['S06_ACTIVE'] and proc_active and ports != 'OCCUPIED',
        'STATISTICS_JSON_AND_CONCISE_TERMINAL': reference and f02_home and menu_python,
        'STATISTICS_PDF': reference and f02_home and menu_python and render,
        'S04_IDLE_STATISTICS_PDF': reference and f02_home and menu_python and h4_render,
    }
    for feature, ready in readiness.items():
        print(f'HOST_CHECK_{feature}_STATIC_PREREQUISITES=' +
              ('PASS_WITH_MODULE_GATES_PENDING' if ready else 'NOT_READY'))
    full = all(readiness.values())
    print('HOST_CHECK_FULL_SUITE_STATIC_PREREQUISITES=' + ('YES' if full else 'NO'))
    print('HOST_CHECK_MARTE_EXECUTED=NO')
    print('HOST_CHECK_REALTIME_QUALIFICATION=NO')
    if not full:
        print('HOST_CHECK_ACTION=Review docs/R4_REQUIREMENTS.md for prerequisites of the chosen feature.')
    print('HOST_CHECK_LIMIT=Module gates check native conditions at launch. Installation space is checked '
          'against the chosen destinations by the installer. Results storage varies by run.')
    return 0 if full else 2


if __name__ == '__main__':
    raise SystemExit(main())
