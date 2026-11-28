#!/usr/bin/env python3
"""S06 IDLE candidate: thin, authenticated one-shot adapter for S05 Debug IDLE.

This file is an isolated proposal, NOT a released/public S05 API.  It reuses the
original debug_run_once and evidence readers; it never implements a MARTe runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import types


class Refused(ValueError):
    pass


# Trust anchors from the complete, independently authenticated S05 R1.1 payload.
# A self-declared SHA256SUMS.txt is not itself proof of the installed source.
S05_BOOTSTRAP_SHA256 = {
    'SHA256SUMS.txt': 'b686dfafba6f5f2866d54a6f1c739e183ae1b89946aadb14c98c5383da54f42f',
    'start.py': '4bfd81c2f9fc4716be30ec7e67601a41a27be1e9251c5d21518e87e5e067b48c',
}


def authenticated_bytes(path, expected):
    """Read a single immutable snapshot from a no-follow descriptor before import."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), 'S05_BOOTSTRAP_NOT_REGULAR')
        content = stream.read()
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            'S05_BOOTSTRAP_CHANGED_DURING_READ')
    require(hashlib.sha256(content).hexdigest() == expected, 'S05_BOOTSTRAP_SHA_MISMATCH:' + path.name)
    return content


def trusted_start(root):
    """Execute only the verified source bytes, never unverified import caches."""
    authenticated_bytes(root / 'SHA256SUMS.txt', S05_BOOTSTRAP_SHA256['SHA256SUMS.txt'])
    path = root / 'start.py'
    source = authenticated_bytes(path, S05_BOOTSTRAP_SHA256['start.py'])
    module = types.ModuleType('start')
    module.__file__ = str(path)
    exec(compile(source, str(path), 'exec'), module.__dict__)
    return module


def require(condition, message):
    if not condition:
        raise Refused(message)


def snapshot(root):
    """Observe only direct children; preserve previous entries and their identities."""
    result = {}
    with os.scandir(root) as scan:
        for entry in scan:
            require(re.fullmatch(r'[A-Za-z0-9._ -]+', entry.name, re.ASCII),
                    'UNSAFE_RESULTS_ENTRY')
            meta = entry.stat(follow_symlinks=False)
            result[entry.name] = (meta.st_dev, meta.st_ino, meta.st_mode, meta.st_ctime_ns)
    return result


def attributed_run(root, before, after, scenario, profile):
    new = set(after) - set(before)
    require(len(new) == 1 and all(after.get(k) == v for k, v in before.items()),
            'ONE_SHOT_RESULT_DELTA_UNEXPECTED')
    name = next(iter(new))
    require(re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[1-9][0-9]*)?_' + re.escape(scenario) + '_' +
                         re.escape(profile) + r'_DEBUG_IDLE', name, re.ASCII),
            'ONE_SHOT_RUN_NAME_UNEXPECTED')
    run_dir = root / name
    meta = run_dir.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.getuid() and
            (meta.st_dev, meta.st_ino) == after[name][:2],
            'ONE_SHOT_RUN_DIRECTORY_UNSAFE')
    return run_dir


def verify_scientific_fail(s05, menu, identifier, profile, info, root, run_dir, rc):
    """Preserve genuine S05 FAIL as evidence, not as operational PASS.

    Scientific assessment remains exclusively in original validation.txt.  This
    routine authenticates provenance, evidence and status consistency only.
    """
    require(rc == 2, 'SCIENTIFIC_FAIL_RC_MISMATCH')
    require(run_dir.parent == root and not run_dir.is_symlink(), 'RESULTS_ROOT_MISMATCH')
    menu.check_results_manifest(run_dir)
    fields = menu.parse_fields(run_dir / 's05_summary.txt')
    validation = menu.parse_fields(run_dir / 'validation.txt')
    debug = menu.parse_fields(run_dir / 'debug_idle_validation.txt')
    source_sha = info['profiles'][profile]['sha256']
    expected = {
        'EXECUTION_MODE': 'DEBUG_IDLE', 'SCENARIO_ID': identifier,
        'PROFILE': profile, 'RUN_DIR': str(run_dir),
        'SOURCE_CONFIG_SHA256': source_sha, 'FINAL_RESULT': 'FAIL',
        'BLOCK_REASON': 'SCIENTIFIC_VALIDATION_FAIL',
        'VALIDATOR_RC': '2', 'MEASUREMENT_ELIGIBILITY': 'NO',
        'TIMING_STATUS': 'NOT_QUALIFIED',
    }
    require(all(fields.get(k) == v for k, v in expected.items()),
            'SCIENTIFIC_FAIL_SUMMARY_CONTRADICTION')
    require(validation.get('SCENARIO') == identifier and
            validation.get('BINARY_STATUS') == 'FAIL',
            'SCIENTIFIC_FAIL_VALIDATOR_CONTRADICTION')
    require(fields.get('FUNCTIONAL_STATUS') == validation.get('FUNCTIONAL_BINARY_STATUS') and
            fields.get('SEMANTIC_STATUS') == validation.get('SEMANTIC_BINARY_STATUS') and
            ('FAIL' in (fields.get('FUNCTIONAL_STATUS'), fields.get('SEMANTIC_STATUS'))),
            'SCIENTIFIC_FAIL_NOT_PROVEN')
    require(fields.get('DEBUG_IDLE_STATUS') == debug.get('DEBUG_IDLE_STATUS') and
            debug.get('DEBUG_IDLE_ASSESSMENT') == 'H4_LOG_MARKERS_ONLY',
            'DEBUG_MARKER_STATUS_CONTRADICTION')
    # Reuse the original S05 read-only derivation, command and log verifier.
    from s05_h4_debug_evidence import evaluate
    marker_counts = evaluate(identifier, profile, str(run_dir))
    marker_pass = all(marker_counts.values())
    require((fields['DEBUG_IDLE_STATUS'] == 'PASS') == marker_pass,
            'DEBUG_MARKER_COUNTS_CONTRADICTION')
    require(fields['DEBUG_IDLE_STATUS'] in ('PASS', 'NOT_DEMONSTRATED'),
            'UNKNOWN_DEBUG_IDLE_STATUS')
    return {'fields': fields, 'validation': validation, 'debug': debug,
            'run_dir': str(run_dir)}


def preflight(root, identifier, profile):
    require(root.is_absolute() and root.is_dir() and not root.is_symlink() and
            str(root.resolve(strict=True)) == str(root), 'S05_ROOT_MUST_BE_PHYSICAL')
    require(root.name == 'S05_DEBUG_IDLE', 'S05_BUNDLE_ROOT_REQUIRED')
    # Verify signed-off S05 R1.1 entry point and manifest before running any S05 code.
    start = trusted_start(root)
    require(start.ROOT == root, 'S05_START_MODULE_MISMATCH')
    start.check_payload()  # Original full SHA-256 manifest; no writes.
    # PYTHONDONTWRITEBYTECODE alone prevents writes, not loading stale bytecode.
    # A non-directory prefix forces subsequent imports to use verified .py sources.
    sys.pycache_prefix = '/dev/null/s06_idle_no_bytecode_cache'
    sys.path.insert(0, str(root))
    scenario_module = root / 'suite/scenarios/S05_academic'
    sys.path.insert(0, str(scenario_module))
    import s05
    import debug_idle_menu as menu
    require(s05.suite_root() == root / 'suite', 'S05_SUITE_ROOT_MISMATCH')
    require(profile in s05.PROFILE_FILES, 'INVALID_S05_PROFILE')
    info = s05.verify(identifier)  # Original immutable scenario verification.
    launcher = menu.debug_intake(s05)  # Original, pinned Debug IDLE launcher.
    record = root / 'suite/common/runs_root.path'
    registered = record.is_file() and not record.is_symlink()
    if registered:
        results_root = Path(s05.menu_results_root(str(launcher)))
        require(results_root == start.expected_results_root(), 'S05_RESULTS_ROOT_MISMATCH')
    else:
        results_root = None
    return start, s05, menu, info, launcher, results_root


def emit(data):
    print('ONE_SHOT_JSON=' + json.dumps(data, sort_keys=True, separators=(',', ':')), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s05-root', required=True)
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--profile', choices=('MINIMAL', 'TEST', 'DIAGNOSTIC'), required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--check', action='store_true', help='Read-only source and scenario preflight')
    action.add_argument('--execute', action='store_true', help='Native execution: separately approved only')
    args = parser.parse_args(argv)
    try:
        root = Path(args.s05_root)
        start, s05, menu, info, launcher, results_root = preflight(root, args.scenario, args.profile)
        record = {
            'scenario': args.scenario, 'profile': args.profile,
            'source_sha256': info['profiles'][args.profile]['sha256'],
            'duration_seconds': info['params']['DURATION'],
        }
        if args.check:
            emit({**record, 'status': 'PREFLIGHT',
                  'results_root': str(results_root) if results_root else None,
                  'registered': results_root is not None, 'native_executed': False})
            return 0
        # Human approval for code construction is NOT approval of native execution.
        require(os.environ.get('S06_IDLE_NATIVE_GO') == 'YES',
                'NATIVE_MARTE2_EXECUTION_NOT_AUTHORIZED')
        require(results_root is not None, 'START_S05_STANDALONE_ONCE_TO_REGISTER_RESULTS')
        before = snapshot(results_root)
        rc, result = menu.debug_run_once(
            s05, args.scenario, args.profile, info, launcher, str(results_root))
        after = snapshot(results_root)
        run_dir = attributed_run(results_root, before, after, args.scenario, args.profile)
        if result is not None:
            require(result['run_dir'] == str(run_dir) and rc in (0, 10),
                    'ACCEPTED_RUN_ATTRIBUTION_OR_RC_MISMATCH')
            outcome = 'SCIENTIFIC_PASS'  # shutdown kept as separate field
        else:
            result = verify_scientific_fail(s05, menu, args.scenario, args.profile,
                                            info, results_root, run_dir, rc)
            outcome = 'SCIENTIFIC_FAIL'
        # Do not alter native result files, even on scientific FAIL.
        emit({**record, 'status': outcome, 's05_exit_code': rc,
              'run_dir': str(run_dir), 'final_result': result['fields']['FINAL_RESULT'],
              'shutdown_status': result['fields']['SHUTDOWN_STATUS'],
              'marte_exit_code': result['fields']['MARTE_EXIT_CODE'],
              'debug_idle_status': result['fields']['DEBUG_IDLE_STATUS'],
              'measurement_eligibility': 'NO', 'native_executed': True})
        return rc
    except (Refused, OSError, ValueError, RuntimeError, UnicodeError, ImportError) as exc:
        print('ONE_SHOT_STATUS=BLOCKED', file=sys.stderr)
        print('ONE_SHOT_BLOCK_REASON=' + str(exc), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
