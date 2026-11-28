#!/usr/bin/env python3
"""ACTIVE-specific validation, reusing the unmodified S04 DEBUG_IDLE V2 validator IO.

This is a campaign validator, not a scientific H4 reclassification. The
historical DEBUG_IDLE scientific/binary checks are intentionally NOT applied
to ACTIVE FORCE evidence. All inputs are read-only, including native runs.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any

import s04h4_validator_v2 as old
from s04h4_r42_single_verdict_check import validate_run as check_active

NAMESPACE = '.s04h4_active_v2'


def validate_campaign(results_root: Path, campaign_id: str, *, synthetic_evaluator=None) -> dict[str, Any]:
    # Existing S04 V2 canonical read helpers and SHA manifest engine.
    root = old.directory(Path(results_root))
    if not campaign_id.startswith('S04_DEBUG_ACTIVE_') or '/' in campaign_id or '..' in campaign_id:
        raise old.Invalid('ACTIVE_CAMPAIGN_ID_INVALID')
    camp = old.directory(root / NAMESPACE / campaign_id)
    old.no_symlink_tree(camp)
    meta = old.get_json(camp / 'campaign.json')
    summary = old.get_json(camp / 'orchestration_summary.json')
    old.ensure(meta.get('campaign_id') == campaign_id, 'ACTIVE_CAMPAIGN_ID_MISMATCH')
    old.ensure(meta.get('scenario') == 'S03H4' and meta.get('mode') == 'DEBUG_ACTIVE',
               'NOT_ACTIVE_CAMPAIGN')
    old.ensure(meta.get('producer') == 'S03H4_ACTIVE_OWNER', 'UNKNOWN_ACTIVE_PRODUCER')
    old.ensure(meta.get('measurement_eligibility') == 'NO', 'FALSE_RT_CLAIM')
    old.ensure(meta.get('single_verdict_schema') == 'H4_ACTIVE_SINGLE_VERDICT_V2',
               'OLD_ACTIVE_VERDICT_SCHEMA_FORBIDDEN')
    old.ensure(meta.get('synthetic_fixture') is True or synthetic_evaluator is None,
               'SYNTHETIC_EVALUATOR_FORBIDDEN_FOR_REAL_CAMPAIGN')
    requested = meta.get('runs')
    old.ensure(type(requested) is int and 1 <= requested <= 100, 'RUN_COUNT_INVALID')
    old.ensure(summary.get('requested') == requested, 'SUMMARY_REQUESTED_MISMATCH')
    completed = summary.get('completed')
    old.ensure(type(completed) is int and 0 <= completed <= requested, 'COMPLETED_COUNT_INVALID')
    old.ensure(summary.get('measurement_eligibility') == 'NO', 'SUMMARY_FALSE_RT_CLAIM')
    old.ensure(summary.get('status') in ('COMPLETED', 'ABORTED'), 'INVALID_SUMMARY_STATUS')

    manifest_files = {'campaign.json', 'orchestration_summary.json'}
    for idx in range(1, completed + 1):
        manifest_files |= {f'run_{idx:03d}/receipt.json', f'run_{idx:03d}/validation.json'}
    expected_top = {'campaign.json', 'orchestration_summary.json', 'manifest.sha256'} | {
        f'run_{idx:03d}' for idx in range(1, completed + 1)}
    if (camp / 'prepared_plan.json').is_file():
        expected_top.add('prepared_plan.json')
    old.ensure({item.name for item in camp.iterdir()} == expected_top, 'CAMPAIGN_MEMBER_SET_CHANGED')
    for idx in range(1, completed + 1):
        child = old.directory(camp / f'run_{idx:03d}')
        old.ensure({item.name for item in child.iterdir()} == {'receipt.json', 'validation.json'},
                   'RUN_MEMBER_SET_CHANGED')
    # Original S04 IDLE manifest checking: SHA-256 and exact member set.
    # prepared_plan.json is a producer document, not a scientific verdict.
    if (camp / 'prepared_plan.json').is_file():
        manifest_files.add('prepared_plan.json')
    entries = old.manifest_check(camp, 'manifest.sha256', manifest_files)
    path = camp / 'prepared_plan.json'
    if completed:
        old.ensure(path.is_file(), 'PREPARED_PLAN_MISSING')
        old.ensure(hashlib.sha256(old.regular(path)).hexdigest() == meta.get('plan_sha256'),
                   'PREPARED_PLAN_CHANGED')

    seen = set()
    reports = []
    for idx in range(1, completed + 1):
        child = old.directory(camp / f'run_{idx:03d}')
        receipt = old.get_json(child / 'receipt.json')
        saved_validation = old.get_json(child / 'validation.json')
        old.ensure(receipt.get('index') == idx and receipt.get('raw_rc') == 0,
                   'BAD_OWNER_RECEIPT')
        old.ensure(receipt.get('measurement_eligibility') == 'NO' and
                   receipt.get('closeout_verified') is True and
                   receipt.get('resources_clear') is True, 'INCOMPLETE_CLOSEOUT')
        declared = receipt.get('evidence_dir')
        old.ensure(isinstance(declared, str) and declared.startswith('/'), 'BAD_EVIDENCE_PATH')
        evidence = old.directory(Path(declared))
        old.ensure(str(evidence) not in seen and evidence != camp, 'REUSED_EVIDENCE')
        seen.add(str(evidence))
        # Verify again, not just trust the orchestrator's stored verdict.
        fresh = check_active(evidence, root, path, scientific_evaluator=synthetic_evaluator,
                             synthetic_fixture=meta.get('synthetic_fixture') is True)
        old.ensure(fresh == saved_validation, 'EVIDENCE_CHANGED_SINCE_RUN')
        old.ensure(fresh.get('status') == 'ACTIVE_R42_V2_VERIFIED',
                   'ACTIVE_EVIDENCE_NOT_VALIDATED:' + str(fresh.get('status')))
        old.ensure(fresh.get('verdict') == 'H4_ACTIVE_PASS',
                   'OFFICIAL_H4_ACTIVE_VERDICT_NOT_PASS')
        reports.append({'index': idx, 'status': fresh['status'],
                        'verdict': fresh['verdict'], 'schema': fresh['schema']})
    completed_ok = (summary.get('status') == 'COMPLETED' and completed == requested and
                    len(reports) == requested)
    if completed_ok:
        result_status = ('SYNTHETIC_R42_STRUCTURE_VERIFIED_ONLY' if meta.get('synthetic_fixture') is True
                         else 'S04_ACTIVE_CAMPAIGN_PASS')
    else:
        result_status = 'INCOMPLETE'
    return {'campaign_id': campaign_id,
            'status': result_status,
            'runs_requested': requested, 'runs_validated': len(reports),
            'per_run': reports, 'manifest_entries': entries,
            'native_h4_scientific_campaign_pass': ('NOT_CLAIMED' if meta.get('synthetic_fixture') is True
                 else 'ALL_OFFICIAL_H4_ACTIVE_PASS' if completed_ok else 'NOT_CLAIMED'),
            'synthetic_fixture': meta.get('synthetic_fixture') is True,
            'rt_eligibility': 'NO', 'source_origin_independently_attested': 'NO'}
