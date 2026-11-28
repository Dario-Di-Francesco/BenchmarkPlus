#!/usr/bin/env python3
"""Student-facing S04 R4.2-B menu, isolated offline candidate only.

This is a *launcher*, not an alteration of S03-H4, S04 campaign logic,
scientific validators, MARTe2 libraries, or the installed Benchmark Suite.
Never invokes native MARTe2 outside a fresh loopback-only network namespace.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys

CANDIDATE_NAME = 'S04_R42B_TCP_WILDCARD_ISOLATED_CANDIDATE_20261122'
EXPECTED_MANIFEST_SHA256 = '0a028a1966d8fac1e5b54db0016babef7a79f35aec6b516ff95ce13804a999e9'
EXPECTED_FILE_COUNT = 23
CAMPAIGN_ENTRY = 'S04_ACTIVE/s04h4_r42_campaign.py'


class MenuRefusal(Exception):
    """Preparation/safety refusal; no native session started."""


def stdin_is_tty() -> bool:
    return sys.stdin.isatty()


# Approved F02 ASCII path syntax from the Benchmark+ installer contract.
F02_PART = re.compile(r'[A-Za-z0-9._ -]+', re.ASCII)
SUITE_ENV = 'BENCHMARK_SUITE_ROOT'


def physical_directory(path: Path, *, require_owner: bool = True) -> Path:
    """Reject host-specific aliasing, unsafe path syntax and symlink components."""
    expanded = path.expanduser().absolute()
    if not expanded.is_absolute() or str(expanded) == '/':
        raise MenuRefusal('ABSOLUTE_DIRECTORY_REQUIRED')
    if any(part in ('', '.', '..') or F02_PART.fullmatch(part) is None
           for part in expanded.parts[1:]):
        raise MenuRefusal('F02_UNSUPPORTED_PATH: ' + str(expanded))
    current = Path('/')
    for part in expanded.parts[1:]:
        current /= part
        if current.is_symlink():
            raise MenuRefusal('SYMLINK_DIRECTORY_REJECTED: ' + str(current))
    if not expanded.is_dir():
        raise MenuRefusal('DIRECTORY_NOT_FOUND: ' + str(expanded))
    if expanded.resolve(strict=True) != expanded:
        raise MenuRefusal('ALIASED_DIRECTORY_REJECTED: ' + str(expanded))
    if require_owner and expanded.stat().st_uid != os.getuid():
        raise MenuRefusal('DIRECTORY_OWNER_MISMATCH: ' + str(expanded))
    return expanded


def locate_candidate(bundle_root: Path, explicit: Path | None) -> Path:
    """Default: sibling of this script, never a developer-specific test folder."""
    selected = explicit if explicit is not None else bundle_root / CANDIDATE_NAME
    return physical_directory(selected)


def locate_suite(bundle_root: Path, explicit: Path | None) -> Path:
    """Discover only documented portable locations; reject ambiguous installs."""
    if explicit is not None:
        return physical_directory(explicit)
    configured = os.environ.get(SUITE_ENV)
    if configured:
        return physical_directory(Path(configured))
    places = (bundle_root.parent / 'Benchmark Suite', Path.home() / 'Benchmark Suite')
    found = []
    for place in places:
        if place.is_dir():
            candidate = physical_directory(place)
            if candidate not in found:
                found.append(candidate)
    if len(found) != 1:
        raise MenuRefusal('SUITE_DISCOVERY_AMBIGUOUS_OR_MISSING; '
                          'use --suite-root or BENCHMARK_SUITE_ROOT')
    return found[0]


def host_reference_status() -> tuple[bool, dict[str, str]]:
    """Read host prerequisites; probe only a transient unprivileged namespace."""
    details = {}
    release = {}
    try:
        for line in Path('/etc/os-release').read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.startswith('#'):
                key, value = line.split('=', 1)
                release[key] = value.strip().strip('"')
    except OSError:
        pass
    reference_ok = (sys.platform == 'linux'
                    and platform.machine().lower() in ('x86_64', 'amd64')
                    and release.get('ID') == 'ubuntu'
                    and release.get('VERSION_ID') == '22.04')
    details['REFERENCE_PLATFORM'] = ('PASS' if reference_ok else 'OUTSIDE_DECLARED_REFERENCE')
    python_ok = sys.version_info >= (3, 10)
    details['PYTHON_3_10_PLUS'] = 'PASS' if python_ok else 'FAIL'
    required = ('unshare', 'ip', 'sh', 'bash')
    missing = [utility for utility in required if shutil.which(utility) is None]
    details['ISOLATION_TOOLS'] = ('PASS' if not missing else 'MISSING:' + ','.join(missing))
    base_tools = ('sha256sum', 'timeout', 'realpath', 'readlink', 'stat',
                  'flock', 'tee', 'cut', 'date', 'sed', 'awk', 'grep',
                  'find', 'sort', 'wc', 'tar', 'gzip', 'cp', 'mkdir',
                  'head', 'tail')
    missing_base = [utility for utility in base_tools if shutil.which(utility) is None]
    details['R4_BASELINE_TOOLS'] = ('PASS' if not missing_base
                                   else 'MISSING:' + ','.join(missing_base))
    proc_ok = Path('/proc/net/tcp').is_file() and Path('/proc/net/udp').is_file()
    details['LINUX_PROC_NET'] = 'PASS' if proc_ok else 'FAIL'
    try:
        physical_directory(Path.home())
        details['F02_PHYSICAL_HOME'] = 'PASS'
    except MenuRefusal as error:
        details['F02_PHYSICAL_HOME'] = 'FAIL:' + str(error)
    bash_ok = False
    if 'bash' not in missing:
        try:
            result = subprocess.run(['bash', '-c', 'printf "%s" "${BASH_VERSINFO[0]}"'],
                                    capture_output=True, text=True, timeout=5, check=False)
            bash_ok = result.returncode == 0 and result.stdout.isascii() and result.stdout.isdecimal() and int(result.stdout) >= 5
        except (OSError, subprocess.TimeoutExpired):
            pass
    details['BASH_5_PLUS'] = 'PASS' if bash_ok else 'FAIL'
    namespace_ok = False
    if not missing:
        try:
            result = subprocess.run(
                ['unshare', '-Urn', '--', 'sh', '-c',
                 'ip link set lo up && test -z "$(ip -o -4 addr show scope global)"'],
                capture_output=True, text=True, timeout=10, check=False,
            )
            namespace_ok = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    details['UNPRIVILEGED_LOOPBACK_NAMESPACE'] = 'PASS' if namespace_ok else 'FAIL'
    details['R4_INSTALLER_BASELINE_REQUIREMENTS'] = 'SEE_INSTALLED_HOST_CHECK'
    details['REALTIME_QUALIFICATION'] = 'NOT_VALIDATED'
    return (reference_ok and python_ok and not missing and not missing_base
            and proc_ok and bash_ok and namespace_ok
            and details['F02_PHYSICAL_HOME'] == 'PASS'), details


def print_host_status() -> int:
    good, details = host_reference_status()
    for key, value in details.items():
        print('S04_HOST_' + key + '=' + value)
    print('S04_HOST_READY_FOR_PRIVATE_MENU=' + ('YES' if good else 'NO'))
    return 0 if good else 2


def verify_candidate(candidate: Path) -> Path:
    """Authenticate unchanged R4.2-B package against a *pinned* 23-file manifest."""
    manifest = candidate / 'SHA256SUMS.txt'
    if manifest.is_symlink() or not manifest.is_file():
        raise MenuRefusal('CANDIDATE_MANIFEST_MISSING_OR_SYMLINK')
    content = manifest.read_bytes()
    if hashlib.sha256(content).hexdigest() != EXPECTED_MANIFEST_SHA256:
        raise MenuRefusal('CANDIDATE_MANIFEST_SHA256_MISMATCH')
    found: set[str] = set()
    for line in content.decode('ascii').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if match is None:
            raise MenuRefusal('INVALID_CANDIDATE_MANIFEST_FORMAT')
        expected, name = match.groups()
        relative = PurePosixPath(name)
        if (relative.is_absolute() or not relative.parts or
                any(part in ('', '.', '..') for part in relative.parts) or
                name in found):
            raise MenuRefusal('INVALID_CANDIDATE_MANIFEST_PATH')
        found.add(name)
        path = candidate.joinpath(*relative.parts)
        if path.is_symlink() or not path.is_file():
            raise MenuRefusal(f'CANDIDATE_FILE_MISSING_OR_SYMLINK: {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise MenuRefusal(f'CANDIDATE_FILE_SHA256_MISMATCH: {name}')
    if len(found) != EXPECTED_FILE_COUNT or CAMPAIGN_ENTRY not in found:
        raise MenuRefusal('UNEXPECTED_CANDIDATE_MANIFEST_CONTENT')
    return candidate / CAMPAIGN_ENTRY


def choose_campaign(ask=input):
    """Pure terminal menu; returns (purpose, runs), or None on cancellation."""
    print('\n' + '=' * 62)
    print(' MARTe Debug ACTIVE — S04 | Academic Campaign Menu')
    print(' R4.2-B experimental, private network-isolated version')
    print('=' * 62)
    print('  1 - AD_HOC_TEST   | Choose from 1 to 100 runs')
    print('  2 - DEVELOPMENT   | 3 runs')
    print('  3 - ACCEPTANCE    | 10 runs')
    print('  0 - Exit without launching MARTe2')
    while True:
        choice = ask('Select campaign [0]: ').strip()
        if choice in ('', '0'):
            return None
        if choice == '2':
            return 'DEVELOPMENT', 3
        if choice == '3':
            return 'ACCEPTANCE', 10
        if choice == '1':
            while True:
                value = ask('AD_HOC_TEST — number of runs [1-100, 0 to cancel]: ').strip()
                if value == '0':
                    return None
                if value.isascii() and value.isdecimal() and 1 <= int(value) <= 100:
                    return 'AD_HOC_TEST', int(value)
                print('Invalid count. Enter an integer from 1 to 100, or 0 to cancel.')
        else:
            print('Invalid selection. Choose 0, 1, 2, or 3.')


def native_command(entry: Path, suite: Path, purpose: str, runs: int) -> list[str]:
    """All native launches MUST create a new user+network namespace first."""
    command = [
        'unshare', '-Urn', '--', 'sh', '-c',
        'ip link set lo up && exec "$@"', 'sh',
        sys.executable, '-B', str(entry),
        '--suite-root', str(suite), '--purpose', purpose,
    ]
    if purpose == 'AD_HOC_TEST':
        command += ['--runs', str(runs)]
    command.append('--native-campaign')
    return command


def main(argv=None, ask=input) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-dir', type=Path,
                        help='Override bundled authenticated R4.2-B candidate directory')
    parser.add_argument('--suite-root', type=Path, default=None,
                        help='Existing installed Benchmark Suite (otherwise use environment/default discovery)')
    parser.add_argument('--check-host', action='store_true',
                        help='Check Ubuntu, tools and transient network namespace; no MARTe2 launch')
    args = parser.parse_args(argv)
    try:
        if args.check_host:
            return print_host_status()
        if not stdin_is_tty():
            raise MenuRefusal('INTERACTIVE_TTY_REQUIRED')
        if Path(__file__).is_symlink():
            raise MenuRefusal('MENU_SCRIPT_SYMLINK_REJECTED')
        bundle_root = Path(__file__).absolute().parent
        physical_directory(bundle_root)
        candidate = locate_candidate(bundle_root, args.candidate_dir)
        entry = verify_candidate(candidate)
        suite = locate_suite(bundle_root, args.suite_root)
        print(f'Authenticated unchanged R4.2-B candidate: {EXPECTED_FILE_COUNT}/{EXPECTED_FILE_COUNT} files')
        print(f'Existing suite: {suite}')
        choice = choose_campaign(ask)
        if choice is None:
            print('S04_MENU_CANCELLED=YES — no MARTe2 process started')
            return 0
        purpose, runs = choice
        print('\n' + '-' * 62)
        print(f'Campaign: {purpose} | serial runs: {runs}')
        print('Next: original S03-H4 guided signal/operation menu (once).')
        print('Native MARTe2 will NOT start until the later H4 approval.')
        print('All native sessions run in a NEW loopback-only network namespace.')
        print('No REAL/CODAC/Golden; no real-time qualification.')
        print('Stop on any failed run or unverified restoration; no retries.')
        print('-' * 62)
        if ask('Continue to guided setup? [y/N]: ').strip().lower() != 'y':
            print('S04_MENU_CANCELLED=YES — no MARTe2 process started')
            return 0
        for utility in ('unshare', 'sh', 'ip'):
            if shutil.which(utility) is None:
                raise MenuRefusal(f'NETWORK_ISOLATION_UTILITY_MISSING: {utility}')
        child_env = os.environ.copy()
        child_env['PYTHONDONTWRITEBYTECODE'] = '1'
        # No fallback to host networking is permitted if unshare/ip fails.
        result = subprocess.run(native_command(entry, suite, purpose, runs),
                                env=child_env, check=False)
        if result.returncode:
            print(f'S04_MENU_CAMPAIGN_FAILED_RC={result.returncode}', file=sys.stderr)
            return result.returncode if result.returncode > 0 else 2
        print('S04_MENU_CAMPAIGN_EXIT=0')
        return 0
    except (MenuRefusal, OSError, UnicodeError, ValueError, EOFError, KeyboardInterrupt) as exc:
        print(f'S04_MENU_REFUSED={exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
