#!/usr/bin/env python3
"""S05 ACTIVE one-verdict assessor for a fully finalized H3-owned run.

This module NEVER executes MARTe2, opens a debug socket, or issues FORCE.
It reuses the Stage 2 dynamic S05 binary/protocol validator and the H4 R4.2
single-verdict principle. A manifest must exist before assessment, and the
original H3 result manifest is never rewritten. The official JSON is published
*after* H3 finalization and binds its exact manifest SHA-256.

A completed trial with insufficient clean-shutdown proof is an ACTIVE FAIL,
not a functional PASS. Missing/altered manifests are pre-evaluation BLOCKED.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from s05_active_runtime import read_plan
from s05_active_validation import evaluate_components, _unique_json, ValidationError

SCHEMA = 'S05_ACTIVE_SINGLE_VERDICT_V1'
OUTPUT = 's05_active_result.json'
MAX_MANIFEST = 65536
MAX_TEXT = 2097152
MAX_FILES = 200
MAX_FILE_SIZE = 512 * 1024 * 1024
REQUIRED_FILES = frozenset({
    'active_plan.json', 'active_session.txt', 's05_output.bin',
    's05_summary.txt', 'validation.txt', 'debug_idle_validation.txt',
    'runner_summary.txt', 'run.log', 'command.txt', 'hashes.sha256',
    'configuration_debug_idle.marte',
})


class EvidenceBlocked(ValidationError):
    """Evidence is not a valid finalized run: no official verdict is issued."""


def require(value, code):
    if not value:
        raise EvidenceBlocked(code)


def regular(directory, name, cap=MAX_FILE_SIZE):
    require(re.fullmatch(r'[A-Za-z0-9._ -]+', name, re.ASCII) is not None and
            name not in ('.', '..'), 'INVALID_EVIDENCE_NAME')
    item = directory / name
    require(not item.is_symlink() and item.is_file(), 'MISSING_OR_UNSAFE_EVIDENCE:' + name)
    info = item.stat()
    require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= cap,
            'EMPTY_OR_OVERSIZED_EVIDENCE:' + name)
    return item


def read_text(directory, name):
    return regular(directory, name, MAX_TEXT).read_text(encoding='utf-8')


def hash_file(path):
    before = path.stat()
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            'EVIDENCE_CHANGED_DURING_HASH:' + path.name)
    return h.hexdigest()


def verify_manifest(run):
    """Require the H3 finalized manifest to cover every non-excluded output."""
    require(run.is_absolute() and run.is_dir() and not run.is_symlink() and
            run.resolve(strict=True) == run, 'UNSAFE_OR_NONPHYSICAL_RUN_DIRECTORY')
    data = regular(run, 'results.sha256', MAX_MANIFEST).read_text(encoding='ascii')
    entries = {}
    for line in data.splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ -]+)', line, re.ASCII)
        require(match is not None, 'MALFORMED_RUN_MANIFEST')
        digest, name = match.groups()
        require(name not in entries and name not in ('results.sha256', OUTPUT, 'configuration.marte') and
                not name.startswith('.results_'), 'DUPLICATE_OR_FORBIDDEN_MANIFEST_ENTRY')
        entries[name] = digest
        require(len(entries) <= MAX_FILES, 'TOO_MANY_RUN_FILES')
    require(REQUIRED_FILES <= entries.keys(), 'MISSING_REQUIRED_RUN_EVIDENCE')
    actual = {p.name for p in run.iterdir()}
    # configuration.marte is explicitly excluded by unchanged H3 finalization.
    require(actual - {'results.sha256', 'configuration.marte', OUTPUT} == entries.keys(),
            'UNSEALED_OR_MISSING_RUN_OUTPUT')
    regular(run, 'configuration.marte')
    for name, digest in entries.items():
        require(hash_file(regular(run, name)) == digest, 'HASH_MISMATCH:' + name)
    return {'run_manifest_sha256': hashlib.sha256(data.encode('ascii')).hexdigest(),
            'manifest_entry_count': len(entries)}


def parse_fields(content):
    result = {}
    for line in content.splitlines():
        if re.fullmatch(r'[A-Z][A-Z0-9_]*=.*', line, re.ASCII):
            k, v = line.split('=', 1)
            require(k not in result, 'DUPLICATE_SUMMARY_FIELD:' + k)
            result[k] = v
    return result


def controller_json(content):
    found = [line.split('=', 1)[1] for line in content.splitlines()
             if line.startswith('S05_PRIVATE_ACTIVE_RESULT=')]
    if len(found) != 1:
        raise ValidationError('EXPECTED_EXACTLY_ONE_PRIVATE_ACTIVE_CONTROLLER_RESULT')
    result = json.loads(found[0], object_pairs_hook=_unique_json)
    if type(result) is not dict:
        raise ValidationError('INVALID_CONTROLLER_JSON_TYPE')
    return result


def evaluate_run(run_dir):
    """Assess a finalized run without writing. Manifest failure is BLOCKED."""
    run = Path(run_dir)
    seal = verify_manifest(run)
    # Only this mode can produce an ACTIVE result; discovery-only is separate.
    summary = parse_fields(read_text(run, 's05_summary.txt'))
    require(summary.get('EXECUTION_MODE') == '--active-private-once', 'NOT_AN_ACTIVE_EVALUATED_SESSION')
    require(summary.get('RUN_DIR') == str(run), 'RUN_PATH_IDENTITY_MISMATCH')
    from s05_active_runtime import HERE
    # The archived plan must remain one of the scenario-approved plans.
    plan, _ = read_plan(run / 'active_plan.json')
    require(summary.get('SCENARIO_ID') == plan['scenario'] and
            summary.get('PROFILE') == plan['profile'], 'PLAN_AND_RUN_IDENTITY_MISMATCH')
    import s05
    source = s05.scenario_folder(plan['scenario']) / s05.PROFILE_FILES[plan['profile']]
    require(summary.get('SOURCE_CONFIG_SHA256') == hash_file(regular(source.parent, source.name)),
            'SOURCE_CONFIG_IDENTITY_MISMATCH')
    require(summary.get('DERIVED_CONFIG_SHA256') == hash_file(regular(run, 'configuration_debug_idle.marte')),
            'DERIVED_CONFIG_IDENTITY_MISMATCH')
    validator_fields = parse_fields(read_text(run, 'validation.txt'))
    debug_fields = parse_fields(read_text(run, 'debug_idle_validation.txt'))
    runner_text = read_text(run, 'runner_summary.txt')
    log = read_text(run, 'run.log')
    failures = []

    def check(ok, reason):
        if not ok:
            failures.append(reason)

    check(summary.get('ACTIVE_CONTROLLER_RC') == '0', 'ACTIVE_CONTROLLER_NONZERO')
    check(summary.get('RUNNER_RC') == '0', 'RUNNER_FAILED')
    check(summary.get('ACTIVE_STATUS') == 'OBSERVED_FORCE_AND_UNFORCE', 'ACTIVE_NOT_OBSERVED')
    check(summary.get('DEBUG_SERVICE_MARKERS_STATUS') == 'PASS' and
          debug_fields.get('DEBUG_IDLE_STATUS') == 'PASS', 'DEBUGSERVICE_MARKERS_NOT_VERIFIED')
    check(summary.get('UNKNOWN_RUNTIME_ERROR_COUNT') == '0', 'UNKNOWN_RUNTIME_ERRORS')
    check(summary.get('RUNNER_REAPED') == 'YES', 'RUNNER_COMPLETION_NOT_ATTESTED')
    check(summary.get('CLOSEOUT_PORTS_CLEAR') == 'PASS', 'DEBUG_PORTS_NOT_CLEARED')
    shutdown_pair = (summary.get('SHUTDOWN_STATUS'), summary.get('MARTE_EXIT_CODE'))
    check(shutdown_pair in (('CLEAN','0'), ('CLEAN_PLANNED_TIMEOUT','124')),
          'SHUTDOWN_NOT_CLEAN')
    check(summary.get('KNOWN_SHUTDOWN_PATTERN_COUNT', '0') == '0',
          'KNOWN_SHUTDOWN_ERROR_PRESENT')
    check(summary.get('TIMING_STATUS') == 'NOT_QUALIFIED' and
          summary.get('MEASUREMENT_ELIGIBILITY') == 'NO', 'TIMING_SCOPE_MISMATCH')
    check(validator_fields.get('FUNCTIONAL_BINARY_STATUS') == summary.get('FUNCTIONAL_STATUS') and
          validator_fields.get('SEMANTIC_BINARY_STATUS') == summary.get('SEMANTIC_STATUS'),
          'ORIGINAL_VALIDATOR_SUMMARY_MISMATCH')
    check('Exit code MARTe:      ' + summary.get('MARTE_EXIT_CODE', '?') in runner_text,
          'RUNNER_EXIT_STATUS_MISMATCH')
    for marker in ('Started application in state State1', 'Application starting',
                   'Application recieved SIGINT.', 'Application successfully stopped.',
                   'Application terminated'):
        check(marker in log, 'MISSING_MARTE_CLOSEOUT_LOG_MARKER:' + marker)
    try:
        protocol = controller_json(read_text(run, 'active_session.txt'))
        components = evaluate_components(plan, run/'s05_output.bin', protocol)
        check(components.get('component_status') == 'PASS',
              'ACTIVE_COMPONENTS_FAILED:' + components.get('reason', 'UNKNOWN'))
    except (ValidationError, ValueError, TypeError, KeyError, OSError) as exc:
        components = {'component_status':'FAIL', 'reason':str(exc)}
        check(False, 'ACTIVE_CONTROLLER_EVIDENCE_FAILED:' + str(exc))
    # Recheck the complete immutable H3 file set after potentially expensive
    # binary/plan validation, so concurrent modifications cannot be accepted.
    require(verify_manifest(run) == seal, 'RUN_EVIDENCE_CHANGED_DURING_ASSESSMENT')
    report = {
        'schema':SCHEMA,
        'verdict':'S05_ACTIVE_FAIL' if failures else 'S05_ACTIVE_PASS',
        'scope':'S05_DEBUG_ACTIVE_PRIVATE_SCENARIO',
        'rt_qualification':'OUT_OF_SCOPE_NOT_VALIDATED',
        'same_cycle':'NOT_VERIFIED',
        'scenario':plan['scenario'],
        'profile':plan['profile'],
        'run_dir':str(run),
        'run_manifest_sha256':seal['run_manifest_sha256'],
        'manifest_entry_count':seal['manifest_entry_count'],
        'components':components,
        'shutdown_status':summary.get('SHUTDOWN_STATUS', 'NOT_DEMONSTRATED'),
        'reasons':failures,
    }
    return report


def publish(report, run_dir):
    """Write exactly one post-manifest report, without editing H3 sealed files."""
    run = Path(run_dir)
    target = run / OUTPUT
    # H3's results.sha256 cannot include its own post-finalization assessor.
    # The report instead binds the exact final original manifest digest.
    require(not target.exists() and not target.is_symlink(), 'OFFICIAL_REPORT_ALREADY_EXISTS')
    payload = (json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + '\n').encode('ascii')
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as dest:
        dest.write(payload)
        dest.flush()
        os.fsync(dest.fileno())
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description='Assess a fully sealed S05 ACTIVE run (no native execution)')
    parser.add_argument('--run-dir', required=True, type=Path)
    parser.add_argument('--publish', action='store_true', help='Publish one official report only after H3 finalization')
    args = parser.parse_args(argv)
    try:
        report = evaluate_run(args.run_dir)
        if args.publish:
            path = publish(report, args.run_dir)
            print('S05_ACTIVE_REPORT=' + str(path))
        print('S05_ACTIVE_VERDICT=' + report['verdict'])
        if report['reasons']:
            print('S05_ACTIVE_REASONS=' + ';'.join(report['reasons']))
        return 0 if report['verdict'] == 'S05_ACTIVE_PASS' else 1
    except (EvidenceBlocked, OSError, ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        print('S05_ACTIVE_ASSESSMENT_BLOCKED=' + str(exc), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
