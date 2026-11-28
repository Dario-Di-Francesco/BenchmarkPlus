"""Offline fixtures only. NEVER starts MARTe2; synthetic PASS has no native authority."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1] / 'S04_ACTIVE'
sys.path.insert(0, str(BASE))
from s04h4_active_campaign import Campaign, Prepared, Receipt
from s04h4_active_engine_v2 import run_campaign
from s04h4_active_validator_v2 import validate_campaign
from s04h4_r42_single_verdict_check import Refused, validate_run, validator_r42

CONFIG = {
    'trace_plan': {'schema_version': 2, 'scenario': 'S03H4', 'target': 'DDB1',
                   'profile': 'MINIMAL', 'view': 'concise', 'duration_s': 10,
                   'targets': [{'source': 'DDB1', 'signal': 'SentinelScalarA'}]},
    'operation': 'per_signal', 'per_signal_operations': {'SentinelScalarA': 'value'},
    'force_values': {}, 'monitor_period_ms': 500,
}
OFFICIAL = {
    'schema': 'H4_ACTIVE_SINGLE_VERDICT_V2', 'verdict': 'H4_ACTIVE_PASS',
    'scope': 'S03H4_DDB1_ONLY', 'validation': {
        'functional': 'PASS', 'semantic': 'PASS', 'data_integrity': 'PASS', 'closeout': 'PASS'},
    'rt_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED',
    'history_excluded_from_authoritative_verdict': True,
}


def write_json(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True) + '\n', encoding='utf-8')
    path.chmod(0o600)


class FixtureProducer:
    def __init__(self, root, *, fail_index=None, corrupt_index=None, wrong_plan_index=None,
                 missing_index=None, force=False):
        self.root = root
        self.fail_index = fail_index
        self.corrupt_index = corrupt_index
        self.wrong_plan_index = wrong_plan_index
        self.missing_index = missing_index
        self.force = force
        self.calls = []
        self.prepare_count = 0
        self.evidence_root = root.parent / (root.name + '-h4-active-evidence')
        self.evidence_root.mkdir(mode=0o700)

    def prepare_once(self, camp):
        self.prepare_count += 1
        config = dict(CONFIG)
        if self.force:
            config['per_signal_operations'] = {'SentinelScalarA': 'value_force'}
            config['force_values'] = {'SentinelScalarA': 2256}
        raw = {'schema': 'S04_R42_PREPARED_PLAN_V1', 'configuration': config}
        plan = camp / 'prepared_plan.json'
        write_json(plan, raw)
        return Prepared(plan, hashlib.sha256(plan.read_bytes()).hexdigest(),
                        self.force, 'R42_SYNTHETIC_TEST_ONLY')

    def execute_once(self, prepared, index, camp):
        self.calls.append(index)
        evidence = self.evidence_root / ('h4_i10_fixture_%03d' % index)
        evidence.mkdir(mode=0o700)
        status = dict(OFFICIAL)
        if index == self.fail_index:
            status['verdict'] = 'H4_ACTIVE_FAIL'
        controller = {k: CONFIG[k] for k in ('trace_plan', 'operation', 'per_signal_operations')}
        if self.force:
            controller['per_signal_operations'] = {'SentinelScalarA': 'value_force'}
        if self.force:
            controller['force_result'] = {'values_requested': {'SentinelScalarA': 2256}}
        if index == self.wrong_plan_index:
            controller['operation'] = 'monitor'
        write_json(evidence / 'h4_active_result.json', status)
        if index != self.missing_index:
            write_json(evidence / 'h4_i10_result.json', controller)
        if index == self.corrupt_index:
            (evidence / 'h4_active_result.json').write_text('{invalid json\n')
        return Receipt(index, 0, 'UNUSED_SYNTHETIC', 'UNUSED_SYNTHETIC', str(evidence),
                       True, True, 'NO')


def synthetic_evaluate(evidence, runs_root):
    report = json.loads((evidence / 'h4_active_result.json').read_text())
    return report, (0 if report['verdict'] == 'H4_ACTIVE_PASS' else 1)


class OfflineCampaignTests(unittest.TestCase):
    def setUp(self):
        self.context = tempfile.TemporaryDirectory()
        self.addCleanup(self.context.cleanup)
        self.base = Path(self.context.name)
        self.root = self.base / 'Benchmark Results'
        self.root.mkdir(mode=0o700)
        self.suite = self.base / 'Benchmark Suite'
        self.suite.mkdir(mode=0o700)

    def run_case(self, campaign, **bad):
        producer = FixtureProducer(self.root, **bad)
        result = run_campaign(campaign, producer, self.suite, self.root,
                              synthetic_fixture=True, synthetic_evaluator=synthetic_evaluate)
        return producer, result

    def test_reference_r42_code_is_authenticated(self):
        self.assertEqual(validator_r42().__name__, 'h4_active_primary_r42_s04')

    def test_development_three_without_reconfiguration(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(result['aggregate_validation']['status'], 'SYNTHETIC_R42_STRUCTURE_VERIFIED_ONLY')
        self.assertEqual(producer.prepare_count, 1)
        self.assertEqual(producer.calls, [1,2,3])
        self.assertEqual(result['scientific_campaign_pass'], 'NOT_CLAIMED')

    def test_acceptance_ten_without_reconfiguration(self):
        producer, result = self.run_case(Campaign.select('ACCEPTANCE'))
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(producer.calls, list(range(1,11)))
        self.assertEqual(producer.prepare_count, 1)

    def test_ad_hoc_seven_without_reconfiguration(self):
        producer, result = self.run_case(Campaign.select('AD_HOC_TEST',7))
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(producer.calls, list(range(1,8)))

    def test_force_failure_stops_at_second_run_without_retry(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'), fail_index=2, force=True)
        self.assertEqual(result['status'], 'ABORTED')
        self.assertEqual(producer.calls, [1,2])
        self.assertEqual(result['runs_validated'], 1)
        self.assertEqual(result['aggregate_validation']['status'], 'INCOMPLETE')

    def test_corrupted_official_evidence_stops(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'), corrupt_index=2)
        self.assertEqual(result['status'], 'ABORTED')
        self.assertEqual(producer.calls, [1,2])

    def test_missing_native_controller_evidence_stops(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'), missing_index=1)
        self.assertEqual(result['status'], 'ABORTED')
        self.assertEqual(producer.calls, [1])

    def test_wrong_experiment_configuration_stops(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'), wrong_plan_index=2)
        self.assertEqual(result['status'], 'ABORTED')
        self.assertEqual(producer.calls, [1,2])

    def test_modified_manifest_is_rejected(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        camp = Path(result['campaign_dir'])
        (camp / 'run_001' / 'receipt.json').write_text('{}\n')
        with self.assertRaisesRegex(Exception, 'MANIFEST'):
            validate_campaign(self.root, camp.name, synthetic_evaluator=synthetic_evaluate)

    def test_tampered_official_verdict_rejected_on_revalidation(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        evidence = producer.evidence_root / 'h4_i10_fixture_001' / 'h4_active_result.json'
        report = json.loads(evidence.read_text())
        report['rt_qualification'] = 'VALIDATED'
        write_json(evidence, report)
        with self.assertRaisesRegex(Exception, 'FALSE_REAL_TIME'):
            validate_campaign(self.root, Path(result['campaign_dir']).name,
                              synthetic_evaluator=synthetic_evaluate)

    def test_native_r42_validator_rejects_synthetic_positive_claim(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        path = Path(result['campaign_dir']) / 'prepared_plan.json'
        evidence = producer.evidence_root / 'h4_i10_fixture_001'
        # No fake evaluator: the real R4.2 validator must reject invented data.
        with self.assertRaisesRegex(Exception, 'AUTHORITATIVE_ACTIVE_RESULT_CHANGED_OR_DISAGREES'):
            validate_run(evidence, self.root, path)

    def test_missing_monitor_period_is_not_guessed(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        path = Path(result['campaign_dir']) / 'prepared_plan.json'
        obj = json.loads(path.read_text())
        obj['configuration']['per_signal_operations'] = {'SentinelScalarA': 'monitor_value'}
        write_json(path, obj)
        with self.assertRaisesRegex(Exception, 'EXECUTED_PLAN_DIFFERS_FROM_APPROVED'):
            validate_run(producer.evidence_root / 'h4_i10_fixture_001', self.root, path,
                         scientific_evaluator=synthetic_evaluate, synthetic_fixture=True)

    def test_different_force_value_is_rejected(self):
        producer, result = self.run_case(Campaign.select('AD_HOC_TEST', 1), force=True)
        path = Path(result['campaign_dir']) / 'prepared_plan.json'
        evidence = producer.evidence_root / 'h4_i10_fixture_001'
        controller = json.loads((evidence / 'h4_i10_result.json').read_text())
        controller['force_result']['values_requested']['SentinelScalarA'] = 9999
        write_json(evidence / 'h4_i10_result.json', controller)
        with self.assertRaisesRegex(Exception, 'EXECUTED_PLAN_DIFFERS_FROM_APPROVED'):
            validate_run(evidence, self.root, path, scientific_evaluator=synthetic_evaluate, synthetic_fixture=True)

    def test_missing_one_verdict_stops_aggregate(self):
        producer, result = self.run_case(Campaign.select('DEVELOPMENT'))
        (producer.evidence_root / 'h4_i10_fixture_002' / 'h4_active_result.json').unlink()
        with self.assertRaises(Exception):
            validate_campaign(self.root, Path(result['campaign_dir']).name,
                              synthetic_evaluator=synthetic_evaluate)

    def test_duplicate_json_key_rejected(self):
        producer, result = self.run_case(Campaign.select('AD_HOC_TEST', 1))
        path = producer.evidence_root / 'h4_i10_fixture_001' / 'h4_active_result.json'
        path.write_text('{"schema":"H4_ACTIVE_SINGLE_VERDICT_V2","schema":"bad"}')
        with self.assertRaisesRegex(Exception, 'DUPLICATE_JSON_KEY'):
            validate_run(path.parent, self.root, Path(result['campaign_dir']) / 'prepared_plan.json',
                         scientific_evaluator=synthetic_evaluate, synthetic_fixture=True)

    def test_synthetic_evaluator_is_required_explicitly(self):
        with self.assertRaisesRegex(Exception, 'SYNTHETIC_TEST_REQUIRES'):
            run_campaign(Campaign.select('DEVELOPMENT'), None, self.suite, self.root,
                         synthetic_fixture=True)

    def test_real_native_execution_is_blocked_before_side_effects(self):
        self.assertFalse((self.root / '.s04h4_active_v2').exists())
        with self.assertRaisesRegex(Exception, 'NATIVE_R42_CAMPAIGN_REQUIRES_EXPLICIT_OPT_IN'):
            run_campaign(Campaign.select('DEVELOPMENT'), None, self.suite, self.root)
        self.assertFalse((self.root / '.s04h4_active_v2').exists())

    def test_preset_cannot_be_overridden(self):
        with self.assertRaisesRegex(Exception, 'PRESET_RUN_OVERRIDE'):
            Campaign.select('DEVELOPMENT', 10)


if __name__ == '__main__':
    unittest.main()
