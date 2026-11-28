#!/usr/bin/env python3
"""S06 IDLE = serial S04-style campaigns of immutable S05 Debug IDLE runs.

Separate, offline-constructed candidate: S06 CORE, legacy S04, S05 sources,
installer and general menu remain untouched. No native execution by default.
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
import stat
import subprocess
import tarfile
import sys

HERE = Path(__file__).absolute().parent
REFERENCE = HERE / 'reference_s04'
PIN = {
    's04h4_engine_v2.py': '02232baa9a2146db34d1a3a60b51077feb7db3449b1f8e7ffdd166bdf64e9f23',
    's04h4_validator_v2.py': '300000786298b3848d3ccc23922e9530955f2bc13a2916be196f4fcc59fa2daa',
}
for name, expected in PIN.items():
    entry = REFERENCE / name
    if (entry.is_symlink() or not entry.is_file() or
            hashlib.sha256(entry.read_bytes()).hexdigest() != expected):
        raise RuntimeError('PINNED_S04_REFERENCE_MISMATCH:' + name)
# SHA-pinned source must not be bypassed by stale/malicious local bytecode.
sys.pycache_prefix = '/dev/null/s06_idle_no_bytecode_cache'
sys.path.insert(0, str(REFERENCE))
import s04h4_engine_v2 as h4  # Reuse the V2.1.1 safety primitives.

NAMESPACE = '.s06_idle_v1'

def _expected_s06_idle_results(s05_root):
    """Expected namespace based only on installed Benchmark+ registration."""
    base_file = s05_root.parents[2] / 'common/runs_root.path'
    require(not base_file.is_symlink() and base_file.is_file(),
            'BENCHMARK_RESULTS_REGISTRATION_MISSING')
    raw = base_file.read_bytes()
    require(len(raw) < 1024 and raw.endswith(b'\n') and raw.count(b'\n') == 1,
            'BENCHMARK_RESULTS_REGISTRATION_INVALID')
    root = h4.physical_directory(raw[:-1].decode('ascii'))
    require(root != s05_root.parents[2] and
            root not in s05_root.parents[2].parents and
            s05_root.parents[2] not in root.parents,
            'BENCHMARK_RESULTS_OVERLAP_INSTALL')
    return root / 'S06_DEBUG_IDLE'

PURPOSES = ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST')
PROFILES = ('MINIMAL', 'TEST', 'DIAGNOSTIC')


def require(condition, message):
    if not condition:
        raise h4.Stop(message)


def read_report(stdout):
    reports = [line[len('ONE_SHOT_JSON='):] for line in stdout.splitlines()
               if line.startswith('ONE_SHOT_JSON=')]
    require(len(reports) == 1, 'EXPECTED_EXACTLY_ONE_ONE_SHOT_REPORT')
    try:
        record = json.loads(reports[0])
    except (ValueError, TypeError) as exc:
        raise h4.Stop('MALFORMED_ONE_SHOT_REPORT') from exc
    require(isinstance(record, dict), 'ONE_SHOT_REPORT_NOT_OBJECT')
    return record


def one_shot(s05_root, scenario, profile, execute=False, out=None, err=None):
    command = [sys.executable, str(HERE / 's05_one_shot.py'),
               '--s05-root', str(s05_root), '--scenario', scenario,
               '--profile', profile, '--execute' if execute else '--check']
    # Explicit, minimal child environment. Never merge ELF libraries from S04.
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'PYTHONDONTWRITEBYTECODE': '1'}
    if execute:
        env['S06_IDLE_NATIVE_GO'] = 'YES'
    if out is None:
        done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding='utf-8', errors='replace', env=env, check=False)
        return done.returncode, done.stdout, done.stderr
    # Preserve the exact unaltered child stream in campaign evidence.
    with out.open('xb') as stdout, err.open('xb') as stderr:
        done = subprocess.run(command, stdout=stdout, stderr=stderr,
                              env=env, check=False)
    return done.returncode, out.read_text(encoding='utf-8', errors='replace'), \
        err.read_text(encoding='utf-8', errors='replace')


def root_snapshot(root):
    # V2.1.1 already ignores its own S04 namespace; S06 excludes only its own.
    snap = h4.root_snapshot(root)
    snap.pop(NAMESPACE, None)
    return snap


def prepare_namespace(root):
    try:
        namespace = h4.create_exclusive_dir(root, NAMESPACE)
    except FileExistsError:
        namespace = root / NAMESPACE
    require(not namespace.is_symlink(), 'S06_NAMESPACE_SYMLINK')
    folder = h4.physical_directory(str(namespace))
    require(stat.S_IMODE(folder.stat().st_mode) == 0o700,
            'S06_NAMESPACE_NOT_PRIVATE')
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    return namespace, fd


def check_run_delta(root, before, after, claimed, scenario, profile):
    path = h4.f02(claimed)
    require(path.parent == root, 'FOREIGN_RUN_DIRECTORY')
    name = path.name
    require(re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[1-9][0-9]*)?_' + re.escape(scenario) + '_' +
                         re.escape(profile) + r'_DEBUG_IDLE', name, re.ASCII),
            'INCORRECT_S05_RUN_NAME')
    require(set(after) - set(before) == {name} and
            all(after.get(k) == v for k, v in before.items()),
            'S05_RESULTS_ROOT_CHANGED_UNEXPECTEDLY')
    require(path.is_dir() and not path.is_symlink() and
            path.stat().st_uid == os.getuid() and
            (path.stat().st_dev, path.stat().st_ino) == after[name][:2],
            'S05_RUN_IDENTITY_CHANGED')
    return path


def check_run_report(report, rc, scenario, profile, source_sha, duration):
    for key, value in {'scenario': scenario, 'profile': profile,
                       'source_sha256': source_sha, 'duration_seconds': duration,
                       'measurement_eligibility': 'NO', 'native_executed': True}.items():
        require(report.get(key) == value, 'ONE_SHOT_CONTRACT_MISMATCH:' + key)
    require(report.get('s05_exit_code') == rc, 'ONE_SHOT_RC_MISMATCH')
    if rc in (0, 10):
        require(report.get('status') == 'SCIENTIFIC_PASS',
                'S05_SCIENCE_PASS_NOT_AUTHENTICATED')
        expected = 'PASS' if rc == 0 else 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY'
        require(report.get('final_result') == expected, 'S05_PASS_CLASSIFICATION_MISMATCH')
        require(report.get('debug_idle_status') == 'PASS', 'S05_IDLE_MARKERS_NOT_PASS')
        expected_shutdown = ('KNOWN_ANOMALY',) if rc == 10 else ('CLEAN', 'NO_ERRORS_REPORTED')
        require(report.get('shutdown_status') in expected_shutdown,
                'S05_RC_SHUTDOWN_CONTRADICTION')
    elif rc == 2:
        require(report.get('status') == 'SCIENTIFIC_FAIL' and
                report.get('final_result') == 'FAIL', 'S05_SCIENTIFIC_FAIL_NOT_AUTHENTICATED')
    else:
        raise h4.Stop('UNEXPECTED_NATIVE_RUN_RC:' + str(rc))
    require(report.get('shutdown_status') in
            ('KNOWN_ANOMALY', 'CLEAN', 'NO_ERRORS_REPORTED', 'NOT_DEMONSTRATED'),
            'UNKNOWN_SHUTDOWN_STATUS')
    return report['status']


def validate_manifest(campaign):
    """Read back this campaign's immutable manifest; never rerun S05 science."""
    record = campaign / 'manifest.sha256'
    h4.checked_file(record)
    names = set()
    for row in record.read_text(encoding='ascii').splitlines():
        hit = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ /-]+)', row, re.ASCII)
        require(hit is not None, 'CAMPAIGN_MANIFEST_MALFORMED')
        rel = Path(hit.group(2))
        require(not rel.is_absolute() and '..' not in rel.parts and
                rel.as_posix() not in names, 'CAMPAIGN_MANIFEST_PATH_INVALID')
        names.add(rel.as_posix())
        h4.checked_file(campaign / rel, hit.group(1))
    actual = {p.relative_to(campaign).as_posix() for p in campaign.rglob('*') if p.is_file()}
    require(actual - {'manifest.sha256', 'campaign_status.txt'} == names, 'CAMPAIGN_MANIFEST_INCOMPLETE')
    return True



def capture_original_run(source, child):
    """Copy independently authenticated S05 artifacts as Core does, not just a summary.

    Scientific validation remains exclusively in the original S05 one-shot.
    This only checks the original SHA manifest and captures byte-identical evidence.
    """
    require(source.is_dir() and not source.is_symlink(), 'S05_SOURCE_RUN_NOT_DIRECTORY')
    inventory = {}
    for entry in sorted(source.iterdir()):
        require(re.fullmatch(r'[A-Za-z0-9._-]+', entry.name, re.ASCII) is not None,
                'S05_SOURCE_UNSAFE_NAME')
        state = entry.lstat()
        require(stat.S_ISREG(state.st_mode) and state.st_uid == os.getuid() and
                state.st_nlink == 1, 'S05_SOURCE_NOT_PRIVATE_REGULAR:' + entry.name)
        digest = h4.checked_file(entry)
        data = entry.read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest and
                h4.checked_file(entry) == digest, 'S05_SOURCE_MUTATED:' + entry.name)
        h4.new_file(child, entry.name, data)
        h4.checked_file(child / entry.name, digest)
        inventory[entry.name] = digest
    require('run.log' in inventory and 's05_summary.txt' in inventory and
            'validation.txt' in inventory and 'results.sha256' in inventory,
            'S05_ORIGINAL_EVIDENCE_MISSING')
    manifest = (child / 'results.sha256').read_text(encoding='ascii').splitlines()
    seen = set()
    for row in manifest:
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._-]+)', row, re.ASCII)
        require(match is not None and match.group(2) not in seen and
                inventory.get(match.group(2)) == match.group(1),
                'S05_ORIGINAL_MANIFEST_MISMATCH')
        seen.add(match.group(2))
    require('run.log' in seen and 's05_summary.txt' in seen and
            'validation.txt' in seen, 'S05_ORIGINAL_MANIFEST_REQUIRED_EVIDENCE_MISSING')
    return inventory


def display_run_log(log_bytes, profile, index, total):
    """S06 Core R16 UX: replay the captured, SHA-checked log AFTER each run."""
    name = f'S06 IDLE {profile} RUN {index}/{total}'
    try:
        print(f'\n===== {name} -- run.log START =====', flush=True)
        sys.stdout.write(log_bytes.decode('utf-8', errors='replace'))
        if log_bytes and not log_bytes.endswith(b'\n'):
            sys.stdout.write('\n')
        print(f'===== {name} -- run.log END =====', flush=True)
    except (OSError, UnicodeError):
        # Terminal disconnection does not change evidence or verdict.
        pass


def archive_and_verify(namespace, campaign, identifier):
    """Core-style external tar + SHA sidecar; no extraction or evidence alteration."""
    validate_manifest(campaign)
    manifest_lines = (campaign / 'manifest.sha256').read_text(encoding='ascii').splitlines()
    expected = {}
    for row in manifest_lines:
        digest, relative = row.split('  ', 1)
        expected[relative] = digest
    name = identifier + '.tar.gz'
    nsfd = os.open(namespace, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=nsfd)
        with os.fdopen(fd, 'wb') as dst:
            with tarfile.open(fileobj=dst, mode='w:gz') as archive:
                for relative in [*sorted(expected), 'manifest.sha256']:
                    file = campaign / relative
                    digest = h4.checked_file(file)
                    require(relative == 'manifest.sha256' or digest == expected[relative],
                            'CAMPAIGN_CHANGED_DURING_ARCHIVE')
                    meta = tarfile.TarInfo(relative)
                    meta.size = file.stat().st_size
                    meta.mode = 0o600
                    # Keep a no-follow descriptor while streaming the pinned member.
                    source_fd = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                    with os.fdopen(source_fd, 'rb') as original:
                        opened = os.fstat(original.fileno())
                        require(stat.S_ISREG(opened.st_mode) and opened.st_uid == os.getuid() and
                                opened.st_nlink == 1 and opened.st_size == meta.size,
                                'S06_ARCHIVE_SOURCE_CHANGED:' + relative)
                        archive.addfile(meta, original)
                        closed = os.fstat(original.fileno())
                        require((opened.st_dev, opened.st_ino, opened.st_size,
                                 opened.st_mtime_ns, opened.st_ctime_ns) ==
                                (closed.st_dev, closed.st_ino, closed.st_size,
                                 closed.st_mtime_ns, closed.st_ctime_ns),
                                'S06_ARCHIVE_SOURCE_CHANGED_WHILE_READING:' + relative)
            dst.flush()
            os.fsync(dst.fileno())
    finally:
        os.close(nsfd)
    archive_file = namespace / name
    sha = h4.checked_file(archive_file)
    h4.new_file(namespace, name + '.sha256', (sha + '  ' + name + '\n').encode('ascii'))
    # Independently read the tar, only as a stream. No unsafe tar extraction.
    with tarfile.open(archive_file, 'r:gz') as reader:
        members = reader.getmembers()
        require(len(members) == len(expected) + 1 and
                {m.name for m in members} == set(expected) | {'manifest.sha256'},
                'S06_ARCHIVE_MEMBER_SET_MISMATCH')
        for member in members:
            require(member.isfile() and member.mode == 0o600,
                    'S06_ARCHIVE_UNSAFE_MEMBER')
            payload = reader.extractfile(member)
            require(payload is not None, 'S06_ARCHIVE_MEMBER_UNREADABLE')
            hash_value = hashlib.sha256()
            for chunk in iter(lambda: payload.read(1024 * 1024), b''):
                hash_value.update(chunk)
            require(hash_value.hexdigest() == h4.checked_file(campaign / member.name),
                    'S06_ARCHIVE_SOURCE_MISMATCH:' + member.name)
    require(h4.checked_file(archive_file, sha) == sha,
            'S06_ARCHIVE_CHANGED_AFTER_VERIFICATION')
    return sha


def final_products(namespace, campaign, identifier, results_root, requested, attributed,
                   failures, shutdown_count, abort_reason):
    """Produce Core-like evidence, keeping Debug IDLE-specific science separate."""
    lifecycle = 'ABORTED' if abort_reason else 'COMPLETED'
    science = 'INCOMPLETE' if abort_reason else ('FAIL' if failures else 'PASS')
    h4.write_json(campaign, 'final_snapshot.json', root_snapshot(results_root))
    h4.write_json(campaign, 'completion.json', {
        'invocations_completed': attributed, 'abort_reason': abort_reason,
    })
    analysis = {
        'PRODUCER': 'S06_IDLE_ORCHESTRATOR',
        'SOURCE_KIND': 'S05_DEBUG_IDLE',
        'REPEATABILITY_STATUS': 'INCONCLUSIVE' if abort_reason else science,
        'S05_SCIENTIFIC_VERDICT': 'INCOMPLETE' if abort_reason else science,
        'CAMPAIGN_LIFECYCLE_STATUS': 'FINALIZATION_INCOMPLETE',
        'RUNS_REQUESTED': requested, 'RUNS_OBSERVED': attributed,
        'SCIENTIFIC_FAILURES': failures,
        'KNOWN_SHUTDOWN_ANOMALIES': shutdown_count,
        'ABORT_REASON': abort_reason,
        'ACADEMIC_QUALIFICATION_ELIGIBILITY': 'NO',
        'MEASUREMENT_ELIGIBILITY': 'NO', 'TIMING_STATUS': 'NOT_QUALIFIED',
        'NOTE': 'S05 Debug IDLE science is owned by the original S05 validator; not an S04 scientific revalidation.',
    }
    h4.write_json(campaign, 'analysis.json', analysis)
    h4.new_file(campaign, 'report.txt', (
        'S06 MARTe Debug IDLE provisional academic repeatability reconstruction\n'
        'FINAL_STATE_SOURCE=READ_ONLY_RECONSTRUCTION_AND_TERMINAL\n'
        'CAMPAIGN_LIFECYCLE_STATUS=FINALIZATION_INCOMPLETE\n'
        'ACADEMIC_QUALIFICATION_ELIGIBILITY=NO\n'
        'MEASUREMENT_ELIGIBILITY=NO\n'
        'KNOWN_LIMITATIONS=UNQUALIFIED_REAL_TIME_AND_KNOWN_SHUTDOWN_ANOMALIES\n'
    ).encode('ascii'))
    h4.write_manifest(campaign)
    sha = archive_and_verify(namespace, campaign, identifier)
    h4.new_file(campaign, 'campaign_status.txt', (
        f'CAMPAIGN_LIFECYCLE_STATUS={lifecycle}\n'
        'MANIFEST_SHA256=' + h4.checked_file(campaign / 'manifest.sha256') + '\n'
        'ARCHIVE_SHA256=' + sha + '\n'
    ).encode('ascii'))
    validate_manifest(campaign)  # Reverify after the terminal was published.
    # The terminal is intentionally OUTSIDE the manifest/tar, as in S06 Core.
    terminal = (campaign / 'campaign_status.txt').read_text(encoding='ascii').splitlines()
    require(terminal == [
        'CAMPAIGN_LIFECYCLE_STATUS=' + lifecycle,
        'MANIFEST_SHA256=' + h4.checked_file(campaign / 'manifest.sha256'),
        'ARCHIVE_SHA256=' + h4.checked_file(namespace / (identifier + '.tar.gz')),
    ], 'S06_TERMINAL_STATUS_NOT_AUTHENTICATED')
    sidecar = (namespace / (identifier + '.tar.gz.sha256')).read_text(encoding='ascii')
    require(sidecar == sha + '  ' + identifier + '.tar.gz\n',
            'S06_ARCHIVE_SIDECAR_NOT_AUTHENTICATED')
    require('campaign_status.txt' not in (campaign / 'manifest.sha256').read_text(encoding='ascii'),
            'S06_TERMINAL_MUST_NOT_BE_INSIDE_MANIFEST')
    return analysis, lifecycle, science

def execute(s05_root, results_root, scenario, profile, purpose, count, preflight):
    namespace, nsfd = prepare_namespace(results_root)
    lockfd = None
    try:
        lockfd = os.open('.campaign.lock', os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=nsfd)
        mode = os.fstat(lockfd)
        require(stat.S_ISREG(mode.st_mode) and mode.st_uid == os.getuid() and
                stat.S_IMODE(mode.st_mode) == 0o600, 'UNSAFE_CAMPAIGN_LOCK')
        try:
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise h4.Stop('S06_CAMPAIGN_LOCK_BUSY') from exc
        identifier = ('S06_IDLE_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ') +
                      '_' + scenario + '_' + profile + '_' + purpose + '_' + secrets.token_hex(4))
        campaign = h4.create_exclusive_dir(namespace, identifier)
        print('CAMPAIGN_DIR=' + str(campaign), flush=True)
        h4.write_json(campaign, 'campaign.json', {
            'campaign_id': identifier, 'stage': 'S06_IDLE_REUSE_FIRST_CANDIDATE',
            'source': 'S05_DEBUG_IDLE_R1_1', 's05_root': str(s05_root),
            's05_results_root': str(results_root), 'scenario': scenario,
            'scenario_profile_sha256': preflight['source_sha256'],
            'profile': profile, 'purpose': purpose, 'count': count,
            'duration_seconds': preflight['duration_seconds'],
            'mode': 'DEBUG_IDLE', 'run_policy': 'CONTINUE_AUTHENTIC_SCIENTIFIC_FAIL',
            'operational_policy': 'STOP_AND_PRESERVE_PARTIAL',
            'retry_policy': 'NO_AUTOMATIC_RETRY',
            'scientific_validator': 'ORIGINAL_S05_UNCHANGED',
            'measurement_eligibility': 'NO', 'human_acceptance': 'NO',
        })
        before = root_snapshot(results_root)
        valid = 0
        failed = 0
        shutdown_anomalies = 0
        abort_reason = None
        for index in range(1, count + 1):
            child = h4.create_exclusive_dir(campaign, f'run_{index:03d}')
            try:
                require(root_snapshot(results_root) == before, 'INTER_RUN_RESULTS_ROOT_CHANGED')
                prc, pout, perr = one_shot(s05_root, scenario, profile)
                require(prc == 0, 'S05_PREFLIGHT_CHANGED:' + perr.strip()[:200])
                check = read_report(pout)
                require(check == preflight, 'S05_SCENARIO_OR_BUNDLE_CHANGED_BETWEEN_RUNS')
                rc, stdout, stderr = one_shot(
                    s05_root, scenario, profile, execute=True,
                    out=child / 'launcher_stdout.txt', err=child / 'launcher_stderr.txt')
                h4.new_file(child, 'launcher_rc.txt', (str(rc) + '\n').encode('ascii'))
                report = read_report(stdout)
                status = check_run_report(report, rc, scenario, profile,
                                          preflight['source_sha256'], preflight['duration_seconds'])
                after = root_snapshot(results_root)
                attributed = check_run_delta(results_root, before, after,
                                             report['run_dir'], scenario, profile)
                originals = capture_original_run(attributed, child)
                h4.write_json(child, 'capture.json', {
                    'source_run_dir': str(attributed), 'source_file_sha256': originals,
                    'source_run_dir_attributed': True, 'source_kind': 'S05_DEBUG_IDLE',
                    'original_s05_science_preserved': True,
                })
                h4.write_json(child, 'invocation.json', {
                    'index': index, 's05_exit_code': rc, 'scenario': scenario,
                    'profile': profile, 'status': status,
                    'reported_run_dir': str(attributed), 'run_directory_attributed': True,
                    'scientific_validator_reimplemented': False,
                    'final_result': report['final_result'],
                    'debug_idle_status': report['debug_idle_status'],
                    'marte_exit_code': report['marte_exit_code'],
                    'shutdown_status': report['shutdown_status'],
                    'measurement_eligibility': 'NO',
                })
                valid += 1
                failed += status == 'SCIENTIFIC_FAIL'
                shutdown_anomalies += report['shutdown_status'] == 'KNOWN_ANOMALY'
                h4.write_json(child, 'local_analysis.json', {
                    'S05_PROVENANCE': 'YES',
                    'S05_SCIENTIFIC_VERDICT': 'FAIL' if status == 'SCIENTIFIC_FAIL' else 'PASS',
                    'S05_SHUTDOWN_STATUS': report['shutdown_status'],
                    'DEBUG_IDLE_STATUS': report['debug_idle_status'],
                    'RUN_VERDICT': 'FAIL' if status == 'SCIENTIFIC_FAIL' else 'PASS',
                    'MEASUREMENT_ELIGIBILITY': 'NO',
                    'SOURCE_KIND': 'S05_DEBUG_IDLE',
                })
                before = after
                print(f'RUN_{index}=ATTRIBUTED STATUS={status} S05_RC={rc}', flush=True)
                print(f'S06_RUN={index}/{count} S05_RC={rc} SCIENCE=' +
                      ('FAIL' if status == 'SCIENTIFIC_FAIL' else 'PASS') +
                      ' RUN_VERDICT=' +
                      ('FAIL' if status == 'SCIENTIFIC_FAIL' else 'PASS'), flush=True)
                display_run_log((child / 'run.log').read_bytes(), profile, index, count)
                if status == 'SCIENTIFIC_FAIL':
                    print('S06_SCIENTIFIC_FAIL_RECORDED=YES; CONTINUE_POLICY=SCIENTIFIC_ONLY', flush=True)
            except (h4.Stop, OSError, ValueError, UnicodeError, KeyError, TypeError,
                    subprocess.SubprocessError) as exc:
                abort_reason = f'RUN_{index}:{exc}'
                print('ABORT_REASON=' + abort_reason, file=sys.stderr, flush=True)
                break
        orchestration = 'COMPLETED' if abort_reason is None and valid == count else 'ABORTED'
        scientific = ('INCOMPLETE' if orchestration == 'ABORTED' else
                      'FAIL' if failed else 'PASS')
        h4.write_json(campaign, 'orchestration_summary.json', {
            'orchestration_status': orchestration, 'scientific_campaign_status': scientific,
            'requested': count, 'attributed_runs': valid, 'scientific_failures': failed,
            'known_shutdown_anomalies': shutdown_anomalies,
            'abort_reason': abort_reason, 'measurement_eligibility': 'NO',
            's05_science_preserved': True,
        })
        analysis, lifecycle, final_science = final_products(
            namespace, campaign, identifier, results_root, count,
            valid, failed, shutdown_anomalies, abort_reason)
        require(final_science == scientific and lifecycle == orchestration,
                'CAMPAIGN_TERMINAL_CONTRACT_INCONSISTENT')
        print('PRODUCER=S06_IDLE_ORCHESTRATOR')
        print('CAMPAIGN_LIFECYCLE_STATUS=' + lifecycle)
        print('REPEATABILITY_STATUS=' + analysis['REPEATABILITY_STATUS'])
        print('VERIFICATION_STATUS=PASS')
        print('VERIFICATION_REASON=VERIFIED_LOCAL_CAMPAIGN_PRODUCTS')
        print('ORCHESTRATION_STATUS=' + orchestration)
        print('SCIENTIFIC_CAMPAIGN_STATUS=' + scientific)
        print(f'RUNS_ATTRIBUTED={valid}/{count}')
        print('KNOWN_SHUTDOWN_ANOMALIES=' + str(shutdown_anomalies))
        print('EVIDENCE_INTEGRITY_STATUS=PASS_LOCAL_CAMPAIGN')
        print('TIMING_STATUS=NOT_QUALIFIED')
        print('MEASUREMENT_ELIGIBILITY=NO')
        print('HUMAN_ACCEPTANCE=NO')
        # Core emits a machine-readable reconstruction alongside the human report.
        details = dict(analysis,
            CAMPAIGN_LIFECYCLE_STATUS=lifecycle,
            VERIFICATION_STATUS='PASS',
            EVIDENCE_INTEGRITY_STATUS='PASS_LOCAL_CAMPAIGN',
            S05_KNOWN_SHUTDOWN_COUNT=shutdown_anomalies,
            ORCHESTRATOR_WORKFLOW_RC=20 if orchestration == 'ABORTED' else 0)
        print('DETAILS_JSON=' + json.dumps(details, sort_keys=True, separators=(',', ':')))
        print('ORCHESTRATOR_WORKFLOW_RC=' + str(details['ORCHESTRATOR_WORKFLOW_RC']))
        # Like Core, workflow RC=0 can coexist with authentic scientific FAIL.
        return 20 if orchestration == 'ABORTED' else 0
    finally:
        if lockfd is not None:
            os.close(lockfd)
        os.close(nsfd)


def workflow(s05_root, scenario, profile, purpose, runs, execute_requested):
    try:
        require(purpose in PURPOSES and profile in PROFILES, 'INVALID_PURPOSE_OR_PROFILE')
        require(re.fullmatch(
            r'(?:S05_[0-9a-f]{12}|'
            r'S05_DEBUG_IDLE_N[0-9]+_M[0-9]+_P[0-9]+'
            r'_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+'
            r'_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)',
            scenario, re.ASCII) is not None, 'INVALID_S05_SCENARIO_ID')
        if purpose != 'AD_HOC_TEST':
            require(runs is None, 'PRESET_RUNS_OVERRIDE_FORBIDDEN')
            runs = 3 if purpose == 'DEVELOPMENT' else 10
        require(type(runs) is int and runs > 0,
                'RUN_COUNT_REQUIRES_POSITIVE_INTEGER')
        root = h4.physical_directory(s05_root)
        require(root.name == 'S05_DEBUG_IDLE', 'S05_BUNDLE_ROOT_REQUIRED')
        rc, stdout, stderr = one_shot(root, scenario, profile)
        require(rc == 0, 'S05_READ_ONLY_PREFLIGHT_FAILED:' + stderr.strip()[:250])
        preflight = read_report(stdout)
        require(preflight.get('status') == 'PREFLIGHT' and not preflight.get('native_executed') and
                preflight.get('scenario') == scenario and preflight.get('profile') == profile and
                type(preflight.get('duration_seconds')) is int and preflight['duration_seconds'] > 0 and
                re.fullmatch(r'[0-9a-f]{64}', preflight.get('source_sha256', '')),
                'S05_PREFLIGHT_CONTRACT_INVALID')
        registered = preflight.get('registered') is True
        results_root = None
        if registered:
            results_root = h4.registration(root / 'suite')
            require(str(results_root) == preflight['results_root'] and
                    results_root == h4.physical_directory(preflight['results_root']) and
                    results_root == _expected_s06_idle_results(root),
                    'S05_RESULTS_REGISTRATION_INCONSISTENT')
        print('S06_IDLE_PREFLIGHT=PASS')
        print('SCENARIO_ID=' + scenario)
        print('PROFILE=' + profile)
        print('SCENARIO_PROFILE_SHA256=' + preflight['source_sha256'])
        print('DURATION_FROM_ARCHIVE=' + str(preflight['duration_seconds']))
        print('PURPOSE=' + purpose)
        print('SERIAL_RUNS=' + str(runs))
        print('S05_RESULTS_REGISTERED=' + ('YES' if registered else 'NO'))
        print('NATIVE_EXECUTED=NO' if not execute_requested else 'NATIVE_EXECUTION_REQUESTED=YES')
        if not execute_requested:
            return 0
        require(os.environ.get('S06_IDLE_NATIVE_GO') == 'YES',
                'NATIVE_MARTE2_EXECUTION_NOT_AUTHORIZED')
        require(registered and results_root is not None,
                'S05_RESULTS_REGISTRATION_REQUIRED')
        os.umask(0o077)
        return execute(root, results_root, scenario, profile, purpose, runs, preflight)
    except (h4.Stop, OSError, ValueError, UnicodeError, TypeError, KeyError,
            RuntimeError, subprocess.SubprocessError) as exc:
        print('S06_IDLE_STATUS=STOP', file=sys.stderr)
        print('STOP_REASON=' + str(exc), file=sys.stderr)
        return 20


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s05-root', required=True)
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--purpose', choices=PURPOSES, required=True)
    parser.add_argument('--runs', type=int)
    parser.add_argument('--execute', action='store_true',
                        help='Native run requires a later, separate Human GO')
    opts = parser.parse_args(argv)
    return workflow(opts.s05_root, opts.scenario, opts.profile, opts.purpose,
                    opts.runs, opts.execute)


if __name__ == '__main__':
    sys.exit(main())
