"""Read-only adapter for authentic S04 R4.2-B ACTIVE campaigns.

Do not reuse the S04 Core or DEBUG_IDLE scientific decision rules. The
unchanged, SHA-pinned ACTIVE producer validator remains the only authority.
This adapter never launches a producer, network service, MARTe2 or FORCE.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import re
import stat
import sys

# SHA of the UNMODIFIED R4.2-B source manifest shipped inside the English
# portable student R1 candidate. A matching user-supplied manifest alone is
# never trusted: its own bytes must first match this independently pinned SHA.
R42B_MANIFEST_SHA256 = '3b2e0c04d8ed6b4555e0be032c8e827bd9f9dffde172d85ba975f76c95e3b6a3'
REQUIRED = frozenset({
    'S04_ACTIVE/s04h4_active_validator_v2.py',
    'S04_ACTIVE/s04h4_validator_v2.py',
    'S04_ACTIVE/s04h4_r42_single_verdict_check.py',
    'S03H4_R42/validator/validate_h4_active_primary.py',
    'S03H4_R42/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py',
})
_ID = re.compile(r'S04_DEBUG_ACTIVE_\d{8}T\d{6}Z_[0-9a-f]{10}\Z', re.ASCII)
_MAN = re.compile(r'([0-9a-f]{64})  ([A-Za-z0-9_./ -]+)\Z', re.ASCII)
MAX_SOURCE_FILE = 5_000_000


class ActiveError(Exception):
    """Refusal; never downgrade this failure to an unverified PASS."""


def require(condition, code):
    if not condition:
        raise ActiveError(code)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def physical_dir(directory):
    original = Path(directory)
    require(original.is_absolute(), 'PHYSICAL_ASCII_ABSOLUTE_PATH_REQUIRED')
    path = original.absolute()
    value = str(path)
    require(str(original) == value and all(32 <= ord(c) < 127 for c in value),
            'PHYSICAL_ASCII_ABSOLUTE_PATH_REQUIRED')
    require('..' not in Path(directory).parts, 'PATH_TRAVERSAL_REFUSED')
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), 'SYMLINKED_ANCESTOR_REFUSED')
    require(path.is_dir(), 'DIRECTORY_UNAVAILABLE')
    return path


def regular(path, limit=MAX_SOURCE_FILE):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit and before.st_size >= 0,
                'SOURCE_FILE_INVALID')
        require(before.st_nlink == 1, 'LINKED_SOURCE_REFUSED')
        chunks = []
        remaining = limit + 1
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            chunks.append(block)
            remaining -= len(block)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'SOURCE_CHANGED_DURING_READ')
        blob = b''.join(chunks)
        require(len(blob) <= limit, 'SOURCE_FILE_TOO_LARGE')
        return blob
    finally:
        os.close(fd)


def verify_producer(producer_root):
    """Verify the pinned 23-file producer BEFORE importing executable code."""
    root = physical_dir(producer_root)
    manifest = regular(root / 'SHA256SUMS.txt', 65536)
    require(sha(manifest) == R42B_MANIFEST_SHA256, 'R42B_MANIFEST_IDENTITY_FAILED')
    entries = {}
    for line in manifest.decode('ascii').splitlines():
        match = _MAN.fullmatch(line)
        require(match is not None, 'SOURCE_MANIFEST_SYNTAX_INVALID')
        digest, name = match.groups()
        relative = Path(name)
        require('..' not in relative.parts and not relative.is_absolute() and name not in entries,
                'SOURCE_MANIFEST_PATH_INVALID')
        entries[name] = digest
    require(len(entries) == 23 and REQUIRED.issubset(entries), 'SOURCE_MANIFEST_MEMBERS_INVALID')
    for name, digest in entries.items():
        target = root / name
        require(not target.is_symlink(), 'SOURCE_SYMLINK_REFUSED')
        # Check file and intervening physical ancestors before read.
        for ancestor in target.parents:
            if ancestor == root:
                break
            require(not ancestor.is_symlink(), 'SOURCE_PARENT_SYMLINK_REFUSED')
        require(sha(regular(target)) == digest, 'R42B_SOURCE_DIGEST_FAILED:' + name)
    return root


def native_validator(producer_root):
    root = verify_producer(producer_root)
    source = root / 'S04_ACTIVE'
    sys.dont_write_bytecode = True
    for name in ('s04h4_validator_v2', 's04h4_r42_single_verdict_check',
                 's04h4_active_validator_v2'):
        module = sys.modules.get(name)
        if module is not None:
            require(str(Path(module.__file__).absolute().parent) == str(source),
                    'FOREIGN_R42B_MODULE_LOADED')
    # The original validator's imports are intentionally reused unchanged.
    sys.path.insert(0, str(source))
    try:
        spec = importlib.util.spec_from_file_location('s04h4_active_validator_v2',
                                                       source / 's04h4_active_validator_v2.py')
        require(spec is not None and spec.loader is not None, 'R42B_VALIDATOR_UNAVAILABLE')
        module = importlib.util.module_from_spec(spec)
        sys.modules['s04h4_active_validator_v2'] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(source))


def _source_snapshot(paths, old):
    """Fingerprint every JSON actually presented, plus producer campaign manifest."""
    return {str(path): sha(old.regular(path)) for path in paths}


def _require_absent(path):
    """An unrequested FORCE file must not exist, including a dangling link."""
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise ActiveError('UNREQUESTED_FORCE_EVIDENCE_PRESENT')


def _operation_evidence(plan, official, controller, force_file, old):
    """Project authenticated native results; absence never excuses requested FORCE.

    Call only after native admission and the saved controller/official digests.
    The native validator remains the authority for scientific validity.
    """
    requested = plan['configuration']['force_values']
    require(type(requested) is dict, 'ACTIVE_FORCE_PLAN_INVALID')
    needs_force = bool(requested)
    features = official.get('requested_features')
    require(type(features) is dict and features.get('force') is needs_force,
            'ACTIVE_FORCE_REQUEST_DISAGREES')
    old_science = controller.get('original_h4_scientific_status')
    if needs_force:
        force = old.get_json(force_file)
        require(type(force) is dict and force == controller.get('force_result'),
                'ACTIVE_FORCE_EVIDENCE_DISAGREES')
        require(type(old_science) is dict and type(old_science.get('overall_status')) is str,
                'LEGACY_SCIENTIFIC_STATUS_MISSING')
        # Preserve the original FORCE report projection and native checks.
        monitor = force.get('monitor_observation') or {}
        trace = force.get('trace_observation') or {}
        counts = trace.get('counts') or {}
        restoration_status = force.get('restoration_status', 'UNKNOWN')
        restoration_verified = force.get('restoration_verified') is True
        closeout = force.get('private_session_closeout') or {}
        trace_count_basis = 'FORCE_TRACE_COUNTS' if features.get('trace') else 'NOT_REQUESTED'
    else:
        _require_absent(force_file)
        require(controller.get('force_result') is None and
                official.get('force_values_verified_in_file') == {},
                'UNREQUESTED_FORCE_EVIDENCE_PRESENT')
        force = {}
        # These fields belong to the baseline (non-FORCE) controller result.
        monitor = controller.get('monitor_result') or {}
        trace = controller.get('trace_result') or {}
        counts = trace.get('udp_entries_after_last_ack') or {}
        restoration_status = 'NOT_REQUESTED'
        restoration_verified = None
        closeout = controller.get('private_session_closeout') or {}
        trace_count_basis = 'BASELINE_UDP_ENTRIES_AFTER_LAST_ACK' if features.get('trace') else 'NOT_REQUESTED'
    if old_science is None:
        # Do not synthesize a legacy scientific verdict from H4_ACTIVE_PASS.
        legacy_status = legacy_crosscheck = 'NOT_RECORDED'
    else:
        require(type(old_science) is dict and type(old_science.get('overall_status')) is str,
                'LEGACY_SCIENTIFIC_STATUS_INVALID')
        legacy_status = old_science['overall_status']
        legacy_crosscheck = old_science.get('crosscheck_status', 'UNKNOWN')
    return {
        'force_requested': needs_force,
        'legacy_scientific_status': legacy_status,
        'legacy_crosscheck_status': legacy_crosscheck,
        'restoration_status': restoration_status,
        'restoration_verified': restoration_verified,
        'closeout_status': closeout.get('status', 'UNKNOWN'),
        'force_values': force.get('values_requested') or {},
        'verified_force_values_in_file': official.get('force_values_verified_in_file') or {},
        'monitor_samples_by_signal': monitor.get('samples_by_signal') or {},
        'trace_observations_by_signal': counts,
        'trace_count_basis': trace_count_basis,
        'force_ack_count': len(force.get('force_acks') or []),
        'unforce_ack_count': len(force.get('unforce_acks') or []),
        'monitor_period_ms': monitor.get('period_ms'),
        'monitor_period_accuracy_validated': monitor.get('period_accuracy_validated') is True,
        'trace_real_time_validated': trace.get('real_time_validated') is True,
    }


def acquire(results_root, campaign_id, producer_root):
    root = physical_dir(results_root)
    require(bool(_ID.fullmatch(campaign_id)), 'ACTIVE_CAMPAIGN_ID_INVALID')
    module = native_validator(producer_root)
    try:
        native = module.validate_campaign(root, campaign_id)
    except Exception as exc:
        raise ActiveError('NATIVE_ACTIVE_ADMISSION_FAILED') from exc
    require(native.get('status') == 'S04_ACTIVE_CAMPAIGN_PASS' and
            native.get('synthetic_fixture') is False and
            native.get('rt_eligibility') == 'NO', 'NATIVE_ACTIVE_ADMISSION_FAILED')
    old = module.old
    campaign = physical_dir(root / '.s04h4_active_v2' / campaign_id)
    meta = old.get_json(campaign / 'campaign.json')
    summary = old.get_json(campaign / 'orchestration_summary.json')
    plan = old.get_json(campaign / 'prepared_plan.json')
    require(meta.get('results_root') == str(root), 'RECORDED_RESULTS_ROOT_MISMATCH')
    require(meta.get('purpose') in ('AD_HOC_TEST', 'DEVELOPMENT', 'ACCEPTANCE'),
            'ACTIVE_PURPOSE_NOT_SUPPORTED')
    count = native['runs_requested']
    require(type(count) is int and 1 <= count <= 100 and count == native['runs_validated'],
            'ACTIVE_RUN_COUNT_INVALID')
    require(meta['runs'] == count and
            (meta['purpose'] not in ('DEVELOPMENT', 'ACCEPTANCE') or
             count == {'DEVELOPMENT': 3, 'ACCEPTANCE': 10}[meta['purpose']]),
            'ACTIVE_PURPOSE_RUN_COUNT_MISMATCH')
    require(summary.get('status') == 'COMPLETED' and
            summary.get('completed') == count and
            summary.get('scientific_campaign_pass') == 'NOT_CLAIMED',
            'ACTIVE_SUMMARY_NOT_ADMISSIBLE')
    require(plan.get('schema') == 'S04_R42_PREPARED_PLAN_V1', 'ACTIVE_PLAN_INVALID')
    paths = [campaign / name for name in ('campaign.json', 'prepared_plan.json',
                                          'orchestration_summary.json', 'manifest.sha256')]
    rows = []
    absent_force_files = []
    for idx in range(1, count + 1):
        base = campaign / f'run_{idx:03d}'
        receipt = old.get_json(base / 'receipt.json')
        saved = old.get_json(base / 'validation.json')
        evidence = physical_dir(receipt['evidence_dir'])
        official_file = evidence / 'h4_active_result.json'
        controller_file = evidence / 'h4_i10_result.json'
        force_file = evidence / 'h4_i12_force_result.json'
        official = module.old.get_json(official_file)
        controller = module.old.get_json(controller_file)
        require(sha(old.regular(official_file)) == saved['official_sha256'] and
                sha(old.regular(controller_file)) == saved['controller_sha256'],
                'ACTIVE_REPORT_DIGEST_MISMATCH')
        require(saved.get('schema') == 'H4_ACTIVE_SINGLE_VERDICT_V2' and
                saved.get('status') == 'ACTIVE_R42_V2_VERIFIED' and
                saved.get('verdict') == 'H4_ACTIVE_PASS' and
                official.get('verdict') == 'H4_ACTIVE_PASS',
                'ACTIVE_RUN_VERDICT_MISMATCH')
        observation = _operation_evidence(plan, official, controller, force_file, old)
        for group in (observation['monitor_samples_by_signal'],
                      observation['trace_observations_by_signal']):
            require(type(group) is dict and len(group) <= 64, 'ACTIVE_SIGNAL_MAP_INVALID')
            for signal, samples in group.items():
                require(type(signal) is str and len(signal) <= 160 and
                        type(samples) is int and 0 <= samples <= 100_000_000,
                        'ACTIVE_SIGNAL_COUNT_INVALID')
        rows.append({
            'index': idx,
            'active_verdict': saved['verdict'],
            'active_verification': saved['status'],
            **observation,
            'measurement_eligibility': receipt.get('measurement_eligibility'),
            'rt_qualification': official.get('rt_qualification'),
            'same_cycle': official.get('same_cycle'),
            'binary_records_reported': (official.get('binary') or {}).get('records'),
            'official_sha256': saved['official_sha256'],
            'controller_sha256': saved['controller_sha256'],
        })
        paths.extend([base / 'receipt.json', base / 'validation.json',
                      official_file, controller_file])
        if observation['force_requested']:
            paths.append(force_file)
        else:
            absent_force_files.append(force_file)
    fingerprints = _source_snapshot(paths, old)
    return {'producer': Path(producer_root).absolute(), 'root': root,
            'campaign': campaign, 'meta': meta, 'summary': summary,
            'plan': plan, 'rows': rows, 'native': native,
            'module': module, 'fingerprints': fingerprints,
            'absent_force_files': tuple(absent_force_files),
            'manifest_sha256': fingerprints[str(campaign / 'manifest.sha256')],
            'campaign_json_sha256': fingerprints[str(campaign / 'campaign.json')]}


def recheck(context):
    """Fresh native validation and byte fingerprint comparison before publishing."""
    verify_producer(context['producer'])
    try:
        current = context['module'].validate_campaign(context['root'], context['meta']['campaign_id'])
    except Exception as exc:
        raise ActiveError('NATIVE_ACTIVE_RECHECK_FAILED') from exc
    require(current == context['native'], 'ACTIVE_VALIDATOR_RESULT_CHANGED')
    for path in context['absent_force_files']:
        _require_absent(path)
    if _source_snapshot((Path(path) for path in context['fingerprints']), context['module'].old) != context['fingerprints']:
        raise ActiveError('ACTIVE_INPUT_CHANGED_BEFORE_PUBLICATION')
