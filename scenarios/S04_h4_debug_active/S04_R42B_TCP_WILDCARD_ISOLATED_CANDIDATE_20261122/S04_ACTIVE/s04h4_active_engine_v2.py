#!/usr/bin/env python3
"""S04 ACTIVE V2, direct reuse of the actual S04 DEBUG_IDLE V2 engine.

Imports S04 IDLE V2 source without changing its originals. Reuses its
registered runs-root, physical/symlink controls, exclusive creation, JSON
writing, SHA manifest, locking and final campaign-validation pattern.
Reuses R4.2 unchanged for scientific validation; S04 aggregates official V2 results.

Integrated candidate: explicit TTY-approved native campaigns, all R4.2 operations.
"""
from __future__ import annotations
import datetime as dt
import fcntl
import os
from pathlib import Path
import secrets
import stat

import s04h4_engine_v2 as idle_engine  # exact R5.2 S04 IDLE engine, reused
import s04h4_active_validator_v2 as active_validator
from s04h4_r42_single_verdict_check import validate_run as check_active, Refused
from s04h4_active_campaign import Campaign, Prepared, Receipt, Stop, fingerprint_plan

NAMESPACE = '.s04h4_active_v2'


def snapshot(root: Path) -> dict:
    """Reuse S04 IDLE snapshot; only exclude our own campaign namespace."""
    answer = idle_engine.root_snapshot(root)
    answer.pop(NAMESPACE, None)
    return answer


def namespace(root: Path) -> Path:
    """Reuse S04 IDLE's exclusive directory creation and physical checks."""
    try:
        path = idle_engine.create_exclusive_dir(root, NAMESPACE)
    except FileExistsError:
        path = idle_engine.physical_directory(str(root / NAMESPACE))
    info = path.stat()
    idle_engine.require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                        'ACTIVE_NAMESPACE_NOT_PRIVATE')
    return path


def run_campaign(campaign: Campaign, producer, suite: Path, root: Path, *,
                 synthetic_fixture: bool = False,
                 synthetic_evaluator=None, native_campaign: bool = False) -> dict:
    """One S04 campaign, one configuration, N automatic owner calls, full S04 validation.

    `synthetic_fixture` is used only by unit tests; no user CLI permits passing
    synthetic producers or treating their evidence as a real scientific PASS.
    """
    suite = Path(suite)
    root = Path(root)
    if not isinstance(campaign, Campaign):
        raise Stop('INVALID_S04_CAMPAIGN')
    if synthetic_fixture and synthetic_evaluator is None:
        raise Stop('SYNTHETIC_TEST_REQUIRES_EXPLICIT_EVALUATOR')
    if not synthetic_fixture and synthetic_evaluator is not None:
        raise Stop('TEST_EVALUATOR_FORBIDDEN_FOR_REAL_CAMPAIGN')
    # Native runs require a separately invoked explicit opt-in. The R4.2
    # owner collects TTY consent for the exact approved plan and run count.
    # No operation is removed here; S03-H4 enforces the original restrictions.
    if not synthetic_fixture:
        if not native_campaign:
            raise Stop('NATIVE_R42_CAMPAIGN_REQUIRES_EXPLICIT_OPT_IN')
        from s04h4_r42_campaign_owner import R42CampaignOwner
        if (type(producer) is not R42CampaignOwner or
                producer.runtime_profile != 'r52' or
                producer.purpose != campaign.purpose or producer.runs != campaign.runs):
            raise Stop('NATIVE_R42_OWNER_OR_RUNTIME_SCOPE_MISMATCH')
        # Check suite identity and registered private results before ANY write.
        suite = idle_engine.physical_directory(str(suite))
        root = idle_engine.registration(suite)
        if producer.suite != suite:
            raise Stop('NATIVE_R42_SUITE_MISMATCH')
        producer.h4.i12_runtime_layout_for_args(
            __import__('argparse').Namespace(suite_root=suite, runtime_profile='r52'))
        if not producer.h4.i12_tcp_and_udp_ports_clear():
            raise Stop('NATIVE_R42_PORTS_NOT_CLEAR')
    else:
        root = idle_engine.physical_directory(str(root))
    home = namespace(root)
    lock_path = home / '.campaign.lock'
    lockfd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        info = os.fstat(lockfd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise Stop('UNSAFE_S04_CAMPAIGN_LOCK')
        try:
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Stop('ANOTHER_S04_ACTIVE_CAMPAIGN_RUNNING') from exc
        uid = 'S04_DEBUG_ACTIVE_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + secrets.token_hex(5)
        camp = idle_engine.create_exclusive_dir(home, uid)
        before = snapshot(root)
        completed = 0
        reason = None
        prepared: Prepared | None = None
        observed = []
        try:
            prepared = producer.prepare_once(camp)  # S03-H4 menus ONCE, not per run.
            if not isinstance(prepared, Prepared):
                raise Stop('OWNER_DID_NOT_RETURN_VALID_PREPARED_PLAN')
            fingerprint_plan(prepared, camp)
            # FORCE and all per-signal operations are handled only by R4.2.
            for idx in range(1, campaign.runs + 1):
                if snapshot(root) != before:
                    raise Stop('RESULTS_ROOT_CHANGED_BETWEEN_RUNS:' + str(idx))
                fingerprint_plan(prepared, camp)
                # Only the authenticated S03-H4 owner may execute a native run.
                receipt = producer.execute_once(prepared, idx, camp)
                fingerprint_plan(prepared, camp)  # no plan replacement during a native session
                if not isinstance(receipt, Receipt) or receipt.index != idx:
                    raise Stop('OWNER_RECEIPT_MISSING_OR_MISATTRIBUTED:' + str(idx))
                if receipt.raw_rc != 0 or not receipt.closeout_verified or not receipt.resources_clear or receipt.measurement_eligibility != 'NO':
                    raise Stop('OWNER_RUN_OR_CLOSEOUT_FAILED:' + str(idx))
                if not receipt.evidence_dir or receipt.evidence_dir in observed:
                    raise Stop('MISSING_OR_REUSED_NATIVE_EVIDENCE:' + str(idx))
                report = check_active(Path(receipt.evidence_dir), root, prepared.path,
                                      scientific_evaluator=synthetic_evaluator,
                                      synthetic_fixture=synthetic_fixture)
                if report.get('status') != 'ACTIVE_R42_V2_VERIFIED':
                    raise Stop('S04_R42_RUN_VALIDATOR_REFUSED:' + str(idx))
                folder = idle_engine.create_exclusive_dir(camp, f'run_{idx:03d}')
                idle_engine.write_json(folder, 'receipt.json', vars(receipt))
                idle_engine.write_json(folder, 'validation.json', report)
                completed += 1
                observed.append(receipt.evidence_dir)
                before = snapshot(root)
                label = ('SYNTHETIC_STRUCTURE_ONLY' if synthetic_fixture else 'H4_ACTIVE_PASS_VERIFIED')
                print(f'S04_ACTIVE_RUN_{idx}=' + label, flush=True)
        except (Stop, idle_engine.Stop, active_validator.old.Invalid, Refused, OSError, ValueError,
                UnicodeError, TypeError, AttributeError, KeyboardInterrupt) as exc:
            reason = str(exc)
            print('S04_ACTIVE_ABORT=' + reason, flush=True)
        # The old S04's campaign metadata + manifest + post-run validation pattern.
        idle_engine.write_json(camp, 'campaign.json', {
            'campaign_id': uid, 'scenario': 'S03H4', 'mode': 'DEBUG_ACTIVE',
            'producer': 'S03H4_ACTIVE_OWNER', 'purpose': campaign.purpose,
            'runs': campaign.runs, 'suite_root': str(suite), 'results_root': str(root),
            'plan_sha256': prepared.sha256 if prepared else None,
            'measurement_eligibility': 'NO', 'synthetic_fixture': synthetic_fixture,
            'single_verdict_schema': 'H4_ACTIVE_SINGLE_VERDICT_V2',
        })
        status = 'COMPLETED' if reason is None and completed == campaign.runs else 'ABORTED'
        idle_engine.write_json(camp, 'orchestration_summary.json', {
            'status': status, 'requested': campaign.runs, 'completed': completed,
            'abort_reason': reason, 'measurement_eligibility': 'NO',
            'scientific_campaign_pass': 'NOT_CLAIMED',
        })
        idle_engine.write_manifest(camp)
        try:
            validation = active_validator.validate_campaign(root, uid,
                                                         synthetic_evaluator=synthetic_evaluator)
        except (active_validator.old.Invalid, OSError, TypeError, ValueError) as exc:
            validation = {'status': 'INVALID', 'reason': str(exc)}
        expected = ('SYNTHETIC_R42_STRUCTURE_VERIFIED_ONLY' if synthetic_fixture
                    else 'S04_ACTIVE_CAMPAIGN_PASS')
        if status == 'COMPLETED' and validation['status'] != expected:
            status = 'ABORTED'
            reason = 'AGGREGATE_VALIDATOR_REFUSED:' + validation['status']
        return {'status': status, 'campaign_dir': str(camp), 'runs_requested': campaign.runs,
                'runs_validated': completed, 'plan_sha256': prepared.sha256 if prepared else None,
                'reason': reason, 'aggregate_validation': validation,
                'scientific_campaign_pass': ('NOT_CLAIMED' if synthetic_fixture else
                    'ALL_OFFICIAL_H4_ACTIVE_PASS' if status == 'COMPLETED' else 'NOT_CLAIMED'),
                'measurement_eligibility': 'NO',
                'synthetic_fixture': synthetic_fixture}
    finally:
        # In-process approval must not survive even a failed or cancelled trial.
        # Synthetic producers need no cancel() interface.
        try:
            if not synthetic_fixture:
                producer.cancel()
        finally:
            os.close(lockfd)
