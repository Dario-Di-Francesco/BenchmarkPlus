#!/usr/bin/env python3
"""S04-H4 standalone V2: three-profile serial DEBUG_IDLE orchestration and validation.

A fresh campaign is created beneath the already registered results directory of an
installed S04 Core/H4 suite. The existing H4 launcher is invoked unmodified: its
per-run validator and integrity safeguards remain intact. This program DOES invoke the separate S04-H4 campaign validator AFTER recording
campaign evidence, and fails closed on any validation error. It does NOT invoke
or modify the S04 Core orchestrator or its Academic analyzer.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys

import s04h4_validator_v2 as validator

PIN = {
    'runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex': '183d9f4f73ac2da14a8195494606919383ed7e33ff8ad834d32f23b4549b51de',
    'runtime/MARTe2/Build/x86-linux/Core/MARTe2.so': 'f1c39cd2c34211a72f6e164becd8f4baa6e7e1fd037fc2b587fd9a542d66d80b',
    'runtime/MARTe2-components/Build/x86-linux/Components/GAMs/ConstantGAM/ConstantGAM.so': '3c14932fe3bfba6bf634b61150fc74972ef02702d5b9af66a331a3a43afb3a5f',
    'runtime/MARTe2-components/Build/x86-linux/Components/GAMs/IOGAM/IOGAM.so': 'b940891700cc708a4ba4229326a76a026d60e1efb0377168420c2fc886729a53',
    'runtime/MARTe2-components/Build/x86-linux/Components/DataSources/LinuxTimer/LinuxTimer.so': '2d3837bc8ad0aa1d6708041950f4c0a4f2531e12ec06b9e6f371f1a4fc497188',
    'runtime/MARTe2-components/Build/x86-linux/Components/DataSources/FileDataSource/FileDataSource.so': '215d89438bcfcaf1944589589bcba64aa2c4d1c1f9110563138ada9976dd8b23',
    'runtime/MARTe2-components/Build/x86-linux/Components/DataSources/LoggerDataSource/LoggerDataSource.so': '15d3afbf2a98ea90bc15df7f3f206e1ac5e240fc58afbebd30e1c3c4d446c67e',
    'launcher/marte_benchmark_launcher_s03h4.sh': '6eb79065346b1f70bce7e0b4a94355a5e3805836cf83a37d5149af40b9670333',
    'scenarios/S03H4_debug_idle/validate.sh': '9d0568c4f374be348edfb028e17cbff0fd87bb77a936f5d0f808a291f6cdebb2',
    'launcher/h4_marte_app_wrapper.sh': '5a3e16885e9ece494bbe87748b5583c3289d7ade29f6ec004fb0b7a6657c7246',
    'configurations/generated/S03H4/debug_idle_from_s03h3_minimal.marte': '15acdebfcd9e63773a78e1adeaa50d2be725fc1753741247eab92665fbd66925',
    'configurations/generated/S03H4/debug_idle_from_s03h3_test.marte': 'aeb9805d06a6d6e8d6645d26f9bef5a4a6659ceb581965e98d8876906aaa6f38',
    'configurations/generated/S03H4/debug_idle_from_s03h3_diagnostic.marte': '98b234eb37e32757eb8f810cf6d73d6fc415946115ffa130ee24c5db2c734027',
    'scenarios/S03H4_debug_idle/verify_h4_extended_profile.py': 'd4b28a531ea13288e9c8caf15265b31b16c7ee1a4ade8bc62d78f878ea094ac5',
    'runtime/marte-debug/Build/x86-linux/Components/Interfaces/DebugService/libDebugService.so': '9e3fbd177ad7bc7c67a2bc1e7a1df6d888f0c083b1572806b66ef358ddd16756',
    'runtime/marte-debug/Build/x86-linux/Components/Interfaces/TCPLogger/libTcpLogger.so': 'c8581ac86a8217cf89ea7c708a2d1f9316f258223fdbf27f932eacc4f6174f0b',
}
# The native launcher additionally checks its own historical H3/H4 dependencies.
PROFILES = ('MINIMAL', 'TEST', 'DIAGNOSTIC')
PURPOSES = ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST')
NAMESPACE = '.s04h4_standalone_v2'
MAX_RUNS = 100  # Operational guardrail; ACCEPTANCE itself is 10.
MIN_DURATION = 5  # Native S03-H4 validator demands >=50 samples at 10 Hz.
MAX_DURATION = 60  # Controlled pilot: larger durations require separate review.
EXPLICIT_RC = 14   # H4: functional and semantic PASS, timing NOT VALID.
F02_RE = re.compile(r'^[A-Za-z0-9._ -]+$', re.ASCII)


class Stop(Exception):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise Stop(message)


def f02(path: str) -> Path:
    require(path.startswith('/') and path != '/', 'ABSOLUTE_PATH_REQUIRED')
    require(all(part not in ('', '.', '..') and F02_RE.fullmatch(part) for part in path[1:].split('/')),
            'UNSAFE_PATH_SYNTAX')
    return Path(path)


def physical_directory(path: str, *, owner: bool = True) -> Path:
    lexical = f02(path)
    # Do not accept a symlink in any path component, not just the leaf.
    item = Path('/')
    for part in lexical.parts[1:]:
        item = item / part
        require(not item.is_symlink(), 'SYMLINK_PATH_REJECTED:' + str(item))
    require(lexical.is_dir(), 'DIRECTORY_NOT_FOUND:' + str(lexical))
    require(str(lexical.resolve(strict=True)) == path, 'ALIASED_DIRECTORY')
    if owner:
        require(lexical.stat().st_uid == os.getuid(), 'WRONG_DIRECTORY_OWNER')
    return lexical


def checked_file(path: Path, expected: str | None = None, executable: bool = False) -> str:
    require(not path.is_symlink(), 'SOURCE_SYMLINK:' + str(path))
    parent = physical_directory(str(path.parent), owner=False)
    require(not (parent.stat().st_mode & 0o022), 'WRITABLE_SOURCE_PARENT')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        start = os.fstat(fd)
        require(stat.S_ISREG(start.st_mode) and start.st_uid == os.getuid() and
                not (start.st_mode & 0o022) and start.st_nlink == 1, 'UNSAFE_SOURCE:' + str(path))
        h = hashlib.sha256()
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
        end = os.fstat(fd)
        require((start.st_dev, start.st_ino, start.st_size, start.st_mtime_ns, start.st_ctime_ns) ==
                (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns, end.st_ctime_ns),
                'SOURCE_CHANGED:' + str(path))
        if executable:
            require(bool(start.st_mode & 0o100), 'LAUNCHER_NOT_EXECUTABLE:' + str(path))
        digest = h.hexdigest()
        if expected:
            require(digest == expected, 'SOURCE_HASH_MISMATCH:' + str(path))
        return digest
    finally:
        os.close(fd)


def registration(suite: Path) -> Path:
    record = suite / 'common/runs_root.path'
    require(not record.is_symlink(), 'RESULTS_REGISTRATION_SYMLINK')
    checked_file(record)
    require(stat.S_IMODE(record.stat().st_mode) == 0o600, 'RESULTS_REGISTRATION_NOT_PRIVATE')
    data = record.read_bytes()
    require(data.endswith(b'\n') and data.count(b'\n') == 1 and len(data) < 1024,
            'RESULTS_REGISTRATION_INVALID')
    root = physical_directory(data[:-1].decode('ascii'))
    require(not (root == suite or root in suite.parents or suite in root.parents), 'RESULTS_SUITE_OVERLAP')
    require(os.access(root, os.R_OK | os.W_OK | os.X_OK) and
            not (root.stat().st_mode & 0o022), 'RESULTS_ROOT_NOT_WRITABLE_OR_UNSAFE')
    return root


def admission(suite_path: str) -> tuple[Path, Path]:
    suite = physical_directory(suite_path)
    # Bind admission to the suite containing this engine, not to a developer's home.
    # The installer supplies the authenticated suite and separately registered results root.
    require(not Path(__file__).is_symlink(), 'ENGINE_MODULE_SYMLINK_REJECTED')
    module_suite = Path(__file__).resolve(strict=True).parents[2]
    require(suite == module_suite, 'SUITE_NOT_CURRENT_ENGINE_INSTALLATION')
    require((suite / 'scenarios/S04_academic/orchestrate_s04.sh').is_file(), 'S04_CORE_NOT_FOUND')
    for relative, digest in PIN.items():
        checked_file(suite / relative, digest, executable=relative.startswith('launcher/'))
    base = suite / 'runtime/MARTe2'
    components = suite / 'runtime/MARTe2-components'
    for rel in ('Build/x86-linux/App/MARTeApp.ex', 'Build/x86-linux/Core/MARTe2.so'):
        checked_file(base / rel, executable=rel.endswith('.ex'))
    for rel in ('Build/x86-linux/Components/GAMs/ConstantGAM/ConstantGAM.so',
                'Build/x86-linux/Components/GAMs/IOGAM/IOGAM.so',
                'Build/x86-linux/Components/DataSources/LinuxTimer/LinuxTimer.so',
                'Build/x86-linux/Components/DataSources/FileDataSource/FileDataSource.so',
                'Build/x86-linux/Components/DataSources/LoggerDataSource/LoggerDataSource.so'):
        checked_file(components / rel)
    return suite, registration(suite)


def root_snapshot(root: Path) -> dict[str, tuple[int, int, int, int]]:
    # Preserve existing entries by inode/metadata identity; never traverse them.
    result = {}
    with os.scandir(root) as scan:
        for entry in scan:
            if entry.name == NAMESPACE:
                continue
            require(F02_RE.fullmatch(entry.name) is not None, 'UNSAFE_ROOT_ENTRY')
            s = entry.stat(follow_symlinks=False)
            result[entry.name] = (s.st_dev, s.st_ino, s.st_mode, s.st_ctime_ns)
    return result


def create_exclusive_dir(parent: Path, name: str) -> Path:
    require(F02_RE.fullmatch(name) is not None and name not in ('.', '..'), 'UNSAFE_LEAF_NAME')
    parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.mkdir(name, mode=0o700, dir_fd=parent_fd)
        info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), 'NEW_DIRECTORY_IDENTITY_FAIL')
    finally:
        os.close(parent_fd)
    return parent / name


def create_private_namespace(root: Path) -> tuple[Path, int]:
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        try:
            os.mkdir(NAMESPACE, 0o700, dir_fd=fd)
        except FileExistsError:
            pass
        ns_fd = os.open(NAMESPACE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        ns_info = os.fstat(ns_fd)
        require(ns_info.st_uid == os.getuid() and stat.S_IMODE(ns_info.st_mode) == 0o700,
                'UNSAFE_CAMPAIGN_NAMESPACE')
    finally:
        os.close(fd)
    return root / NAMESPACE, ns_fd


def new_file(dirpath: Path, name: str, data: bytes):
    require('/' not in name and name not in ('.', '..'), 'INVALID_FILE_NAME')
    fd = os.open(dirpath, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        out = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                      0o600, dir_fd=fd)
        try:
            with os.fdopen(out, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            pass
    finally:
        os.close(fd)


def write_json(dirpath: Path, name: str, value: dict):
    new_file(dirpath, name, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode('utf-8'))


def run_child(suite: Path, root: Path, camp: Path, index: int, duration: int, profile: str) -> tuple[int, str, str]:
    child_dir = create_exclusive_dir(camp, 'run_' + str(index).zfill(3))
    tmp = create_exclusive_dir(child_dir, 'tmp')
    clean = {
        'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
        'MARTE2_ROOT': str(suite / 'runtime/MARTe2'),
        'MARTE2_COMPONENTS_ROOT': str(suite / 'runtime/MARTe2-components'),
        'MARTE_TARGET': 'x86-linux',
        'MARTE_APP': str(suite / 'runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'),
        'H4_DEBUGSERVICE_SO': str(suite / 'runtime/marte-debug/Build/x86-linux/Components/Interfaces/DebugService/libDebugService.so'),
        'H4_TCPLOGGER_SO': str(suite / 'runtime/marte-debug/Build/x86-linux/Components/Interfaces/TCPLogger/libTcpLogger.so'),
        'MARTE_ACADEMIC_RUNS_ROOT': str(root),
        'TMPDIR': str(tmp),
    }
    args = ['/bin/bash', str(suite / 'launcher/marte_benchmark_launcher_s03h4.sh'), 'S03H4', str(duration), profile]
    output = child_dir / 'launcher_stdout.txt'
    error = child_dir / 'launcher_stderr.txt'
    with open(output, 'xb') as stdout, open(error, 'xb') as stderr:
        proc = subprocess.Popen(args, cwd=suite, env=clean, stdout=stdout, stderr=stderr, close_fds=True)
        try:
            rc = proc.wait()
        except BaseException:
            proc.send_signal(signal.SIGINT)
            proc.wait()
            raise
    stdout_data = output.read_text(encoding='utf-8', errors='replace')
    stderr_data = error.read_text(encoding='utf-8', errors='replace')
    new_file(child_dir, 'launcher_rc.txt', (str(rc) + '\n').encode('ascii'))
    return rc, stdout_data, stderr_data


def parse_final(stdout: str, stderr: str, profile: str) -> tuple[str, str | None]:
    lines = (stdout + '\n' + stderr).splitlines()
    claims = [line[len('RUN_DIR='):] for line in lines if line.startswith('RUN_DIR=')]
    require(claims and len(set(claims)) == 1, 'RUN_DIR_MISSING_OR_CONFLICTING')
    runpath = claims[0]
    require(runpath.startswith('/') and not any(x in runpath for x in '\x00\r\n'), 'INVALID_RUN_DIR_CLAIM')
    final = [line[len('FINAL_RESULT='):] for line in lines if line.startswith('FINAL_RESULT=')]
    require(bool(final), 'NO_FINAL_LAUNCHER_RESULT')
    require(len(set(final)) == 1, 'CONFLICTING_FINAL_LAUNCHER_RESULT')
    return runpath, final[-1]


def verify_delta(root: Path, before: dict, after: dict, claimed: str, profile: str) -> None:
    path = f02(claimed)
    require(path.parent == root, 'FOREIGN_RESULT_DIRECTORY')
    require(path.name.endswith('_S03H4_' + profile + '_launcher') and
            re.fullmatch(r'[0-9]{8}_[0-9]{6}_S03H4_' + profile + r'_launcher', path.name),
            'INVALID_RUN_NAME')
    require(set(after) - set(before) == {path.name} and
            all(after.get(k) == v for k, v in before.items()), 'UNEXPECTED_ROOT_DELTA')
    require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid(),
            'UNSAFE_RUN_DIRECTORY')
    require((path.stat().st_dev, path.stat().st_ino) == after[path.name][:2], 'RUN_DIRECTORY_CHANGED')


def write_manifest(camp: Path):
    lines = []
    for file in sorted(camp.rglob('*')):
        require(not file.is_symlink(), 'CAMPAIGN_SYMLINK')
        if file.is_file():
            checked_file(file)
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            lines.append(digest + '  ' + file.relative_to(camp).as_posix() + '\n')
    new_file(camp, 'manifest.sha256', ''.join(lines).encode('ascii'))


def execute(suite: Path, root: Path, purpose: str, profile: str, count: int, duration: int) -> int:
    ns, nsfd = create_private_namespace(root)
    lockfd = None
    try:
        lockfd = os.open('.campaign.lock', os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=nsfd)
        lk = os.fstat(lockfd)
        require(stat.S_ISREG(lk.st_mode) and lk.st_uid == os.getuid() and
                stat.S_IMODE(lk.st_mode) == 0o600, 'UNSAFE_CAMPAIGN_LOCK')
        try:
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('CAMPAIGN_LOCK_BUSY')
        cid = ('S04_DEBUG_IDLE_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ') +
               '_' + str(duration) + 'X' + str(count) + '_' + profile + '_' + secrets.token_hex(4))
        camp = create_exclusive_dir(ns, cid)
        print('CAMPAIGN_DIR=' + str(camp), flush=True)
        write_json(camp, 'campaign.json', {
            'campaign_id': cid, 'suite_root': str(suite), 'results_root': str(root),
            'scenario': 'S03H4', 'mode': 'DEBUG_IDLE', 'profile': profile, 'purpose': purpose,
            'count': count, 'duration_seconds': duration,
            'stage': 'S04_H4_STANDALONE_V2', 'campaign_validator': 'S04_H4_VALIDATOR_V2_POST_RUN',
            'per_run_h4_validator': 'EXISTING_LAUNCHER_UNCHANGED',
            'measurement_eligibility': 'NO', 'human_acceptance': 'NO',
        })
        before = root_snapshot(root)
        completed = 0
        abort = None
        for idx in range(1, count + 1):
            child_rc = None
            try:
                require(root_snapshot(root) == before, 'INTER_RUN_ROOT_CHANGED')
                # Recheck the pinned launcher and libraries before EVERY invocation.
                for relative, digest in PIN.items():
                    checked_file(suite / relative, digest)
                rc, stdout, stderr = run_child(suite, root, camp, idx, duration, profile)
                child_rc = rc
                after = root_snapshot(root)
                claimed, final = parse_final(stdout, stderr, profile)
                verify_delta(root, before, after, claimed, profile)
                # This is operational acceptance of the native launcher status, NOT
                # scientific revalidation. 14 is not a clean/real-time PASS.
                require(rc == EXPLICIT_RC and final == 'FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID',
                        'UNEXPECTED_H4_LAUNCHER_STATUS:' + str(rc) + ':' + str(final))
                write_json(camp / ('run_' + str(idx).zfill(3)), 'invocation.json', {
                    'index': idx, 'launcher_rc': rc, 'launcher_final_result': final,
                    'run_directory': claimed, 'run_directory_attributed': True,
                    'orchestrator_validated_science': False,
                })
                # Replay only the actual S03-H4 log of this attributed run.
                # This is a user-visible copy of captured evidence, not a fabricated trace.
                runlog_path = Path(claimed) / 'run.log'
                checked_file(runlog_path)
                display_run_log(runlog_path, profile, idx, count)
                completed += 1
                before = after
                print('RUN_' + str(idx) + '=LAUNCHED_AND_ATTRIBUTED RC=' + str(rc), flush=True)
            except (Stop, OSError, UnicodeError, ValueError, subprocess.SubprocessError) as error:
                abort = str(error)
                print('ABORT_REASON=' + abort, file=sys.stderr, flush=True)
                child = camp / ('run_' + str(idx).zfill(3))
                if child.is_dir() and not child.is_symlink():
                    for key, leaf in (('FAILED_LAUNCHER_STDOUT', 'launcher_stdout.txt'),
                                      ('FAILED_LAUNCHER_STDERR', 'launcher_stderr.txt'),
                                      ('FAILED_LAUNCHER_RC_FILE', 'launcher_rc.txt')):
                        path = child / leaf
                        if path.is_file() and not path.is_symlink():
                            print(key + '=' + str(path), file=sys.stderr, flush=True)
                if child_rc is not None:
                    print('FAILED_LAUNCHER_RC=' + str(child_rc), file=sys.stderr, flush=True)
                break
        status = 'COMPLETED' if not abort and completed == count else 'ABORTED'
        write_json(camp, 'orchestration_summary.json', {
            'status': status, 'requested': count, 'completed': completed,
            'abort_reason': abort, 'campaign_validator': 'POST_RUN_VALIDATOR_REQUIRED',
            'scientific_campaign_pass': 'PENDING_VALIDATION', 'measurement_eligibility': 'NO',
        })
        write_manifest(camp)
        print('ORCHESTRATOR_STATUS=' + status)
        print('RUNS_COMPLETED=' + str(completed) + '/' + str(count))
        if status != 'COMPLETED':
            print('S04_H4_VALIDATOR=NOT_RUN')
            print('MEASUREMENT_ELIGIBILITY=NO')
            return 20
        # Read-only validation AFTER the immutable campaign manifest exists.
        # Validation never writes into the original run or campaign folders.
        try:
            report = validator.validate_campaign(root, cid)
            require(report['campaign_status'] == 'PASS_LOCAL_FUNCTIONAL_SEMANTIC_REPEATABILITY' and
                    report['runs_requested'] == count and report['runs_validated'] == count and
                    len(report['runs']) == count and report['profile'] == profile,
                    'INVALID_VALIDATOR_REPORT')
        except (Stop, validator.Invalid, OSError, ValueError, UnicodeError, KeyError, TypeError) as error:
            print('S04_H4_VALIDATOR=FAIL')
            print('VALIDATOR_REASON=' + str(error))
            print('MEASUREMENT_ELIGIBILITY=NO')
            return 22
        print('S04_H4_VALIDATOR=PASS')
        for run in report['runs']:
            print('RUN_' + str(run['run_index']) + '_VALIDATION=PASS SAMPLES=' + str(run['samples']))
        print('RUNS_VALIDATED=' + str(report['runs_validated']) + '/' + str(report['runs_requested']))
        print('CAMPAIGN_VALIDATION=' + report['campaign_status'])
        print('REPEATABILITY_STATUS=PASS')
        print('CAMPAIGN_LIFECYCLE_STATUS=COMPLETED')
        print('EVIDENCE_INTEGRITY_STATUS=PASS')
        print('RUNS_REQUESTED=' + str(count))
        print('RUNS_OBSERVED=' + str(completed))
        print('VERIFICATION_STATUS=PASS_LOCAL')
        print('ACADEMIC_QUALIFICATION_ELIGIBILITY=NO')
        print('MEASUREMENT_ELIGIBILITY=NO')
        print('HUMAN_ACCEPTANCE=NO')
        return 0
    finally:
        if lockfd is not None:
            os.close(lockfd)
        os.close(nsfd)


def display_run_log(path: Path, profile: str, index: int, count: int) -> None:
    """Replay the captured H4 run.log only after run attribution; do not rewrite it."""
    data = path.read_bytes()
    print(f"\n===== S04-H4 {profile} RUN {index}/{count} -- run.log START =====", flush=True)
    sys.stdout.write(data.decode('utf-8', errors='replace'))
    if data and not data.endswith(b'\n'):
        sys.stdout.write('\n')
    print(f"===== S04-H4 {profile} RUN {index}/{count} -- run.log END =====", flush=True)


def run_workflow(suite_path: str, purpose: str, profile: str, runs: int | None,
                 duration: int | None, execute_requested: bool) -> int:
    """Single engine entry point for either interactive standalone or CLI preflight."""
    try:
        require(purpose in PURPOSES, 'INVALID_PURPOSE')
        require(profile in PROFILES, 'INVALID_PROFILE')
        if purpose != 'AD_HOC_TEST':
            require(runs is None and duration is None, 'PRESET_OVERRIDES_FORBIDDEN')
            runs, duration = (3 if purpose == 'DEVELOPMENT' else 10), 8
        else:
            require(type(runs) is int and type(duration) is int, 'AD_HOC_POSITIVE_INTEGERS_REQUIRED')
        require(1 <= runs <= MAX_RUNS, 'RUN_COUNT_OUT_OF_SCOPE_1_TO_100')
        require(MIN_DURATION <= duration <= MAX_DURATION,
                'DURATION_OUT_OF_SCOPE_5_TO_60_SECONDS_S03H4_MIN_50_SAMPLES')
        suite, root = admission(suite_path)
        print('PRECHECK=PASS')
        print('PINNED_SUITE=' + str(suite))
        print('REGISTERED_RUNS_ROOT=' + str(root))
        print('SCENARIO=S03H4')
        print('MODE=DEBUG_IDLE')
        print('PURPOSE=' + purpose)
        print('PROFILE=' + profile)
        print('RUNS=' + str(runs))
        print('DURATION=' + str(duration))
        if not execute_requested:
            print('PRECHECK_ONLY=YES')
            print('MARTe2_EXECUTED=NO')
            return 0
        os.umask(0o077)
        return execute(suite, root, purpose, profile, runs, duration)
    except (Stop, OSError, UnicodeError, ValueError, TypeError) as error:
        print('ORCHESTRATOR_STATUS=STOP', file=sys.stderr)
        print('STOP_REASON=' + str(error), file=sys.stderr)
        return 20


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite-root', required=True)
    parser.add_argument('--purpose', choices=PURPOSES, required=True)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--runs', type=int)
    parser.add_argument('--duration', type=int)
    parser.add_argument('--execute', action='store_true', help='Explicitly start real S03-H4 runs')
    args = parser.parse_args()
    return run_workflow(args.suite_root, args.purpose, args.profile,
                        args.runs, args.duration, args.execute)


if __name__ == '__main__':
    sys.exit(main())
