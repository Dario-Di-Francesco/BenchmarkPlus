"""Offline-only FORCE transition tests for the existing S04 R4.2 campaign engine.

These are test fixtures, NOT a MARTe Debug emulator or a scientific validator.
The injected evaluator asserts synthetic FORCE/UNFORCE observations. The real
R4.2 validator remains authoritative for genuine native evidence.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_r42_s04_offline_campaign import (
    CONFIG, OFFICIAL, FixtureProducer, write_json,
)
from s04h4_active_campaign import Campaign
from s04h4_active_engine_v2 import run_campaign
from s04h4_active_validator_v2 import validate_campaign

BASELINE = {'SentinelScalarA': 324508639, 'SentinelScalarB': 610839776}
VALUES = {'SentinelScalarA': '2256', 'SentinelScalarB': '3556'}
AUDIT_FILE = 'synthetic_force_transitions_TEST_ONLY.json'


class ForceTransitionProducer(FixtureProducer):
    """Test-only evidence producer, reusing Phase C's existing fixture."""

    def __init__(self, root, *, fault=None, fault_index=None, dual=False):
        super().__init__(root, force=True)
        self.fault = fault
        self.fault_index = fault_index
        self.signals = tuple(BASELINE) if dual else ('SentinelScalarA',)
        self.force_still_active = False
        self.restorations = []

    def prepare_once(self, camp):
        prepared = super().prepare_once(camp)
        obj = json.loads(prepared.path.read_text(encoding='utf-8'))
        cfg = obj['configuration']
        cfg['trace_plan']['targets'] = [
            {'source': 'DDB1', 'signal': s} for s in self.signals
        ]
        cfg['per_signal_operations'] = {s: 'value_force' for s in self.signals}
        cfg['force_values'] = {s: VALUES[s] for s in self.signals}
        write_json(prepared.path, obj)
        return replace(prepared, sha256=hashlib.sha256(prepared.path.read_bytes()).hexdigest())

    def execute_once(self, prepared, index, camp):
        if self.force_still_active:
            raise AssertionError('TEST BUG: NEXT RUN STARTED BEFORE VERIFIED UNFORCE')
        receipt = super().execute_once(prepared, index, camp)
        evidence = Path(receipt.evidence_dir)
        controller = json.loads((evidence / 'h4_i10_result.json').read_text(encoding='utf-8'))
        cfg = json.loads(prepared.path.read_text(encoding='utf-8'))['configuration']
        controller['trace_plan'] = cfg['trace_plan']
        controller['per_signal_operations'] = cfg['per_signal_operations']
        pairs = ['ddb1.' + s for s in self.signals]
        audit = {
            'schema': 'S04_SYNTHETIC_FORCE_AUDIT_TEST_ONLY',
            'session_index': index,
            'values_requested': {s: VALUES[s] for s in self.signals},
            'baseline_observed': {p: [[BASELINE[s]], [BASELINE[s]]]
                                  for p, s in zip(pairs, self.signals)},
            'force_acks': pairs,
            'observed_during_force': {p: [[int(VALUES[s])], [int(VALUES[s])]]
                                      for p, s in zip(pairs, self.signals)},
            'unforce_acks': pairs[::-1],
            'observed_after_unforce': {p: [[BASELINE[s]], [BASELINE[s]]]
                                       for p, s in zip(pairs, self.signals)},
            'restoration_verified': True,
            'restoration_status': 'VERIFIED',
            'private_session_closeout': {
                'status': 'CLEAN', 'ports_clear': True, 'remaining_pids': []
            },
            'event_order': [
                'BASELINE_OBSERVED', 'FORCE_ACK', 'FORCE_OBSERVED',
                'UNFORCE_ACK', 'BASELINE_RESTORED', 'CLOSEOUT_CLEAN'
            ],
        }
        if index == self.fault_index:
            target = 'ddb1.' + self.signals[0]
            if self.fault == 'force_no_effect':
                audit['observed_during_force'][target] = [[BASELINE[self.signals[0]]] for _ in range(2)]
            elif self.fault == 'restoration_missing':
                audit['observed_after_unforce'].pop(target)
                # A claimed VERIFIED flag is insufficient without observations.
            elif self.fault == 'unforce_ack_missing':
                audit['unforce_acks'].remove(target)
            elif self.fault == 'closeout_dirty':
                audit['private_session_closeout']['ports_clear'] = False
            elif self.fault == 'event_order_wrong':
                audit['event_order'][2], audit['event_order'][3] = audit['event_order'][3], audit['event_order'][2]
            elif self.fault == 'force_value_changed':
                audit['values_requested'][self.signals[0]] = '9999'
            else:
                raise AssertionError('Unrecognized synthetic fault')
        controller['force_result'] = audit
        write_json(evidence / 'h4_i10_result.json', controller)
        write_json(evidence / AUDIT_FILE, audit)
        self.force_still_active = not synthetic_force_audit_valid(audit, self.signals, index)
        if not self.force_still_active:
            self.restorations.append(index)
        return receipt


def synthetic_force_audit_valid(audit, signals, idx):
    """Strict TEST-ONLY observation assertions. Never called for native runs."""
    pairs = ['ddb1.' + s for s in signals]
    return (
        audit.get('schema') == 'S04_SYNTHETIC_FORCE_AUDIT_TEST_ONLY'
        and audit.get('session_index') == idx
        and audit.get('event_order') == [
            'BASELINE_OBSERVED', 'FORCE_ACK', 'FORCE_OBSERVED',
            'UNFORCE_ACK', 'BASELINE_RESTORED', 'CLOSEOUT_CLEAN'
        ]
        and audit.get('values_requested') == {s: VALUES[s] for s in signals}
        and audit.get('baseline_observed') == {
            'ddb1.' + s: [[BASELINE[s]], [BASELINE[s]]] for s in signals
        }
        and audit.get('force_acks') == pairs
        and audit.get('observed_during_force') == {
            'ddb1.' + s: [[int(VALUES[s])], [int(VALUES[s])]] for s in signals
        }
        and audit.get('unforce_acks') == pairs[::-1]
        and audit.get('observed_after_unforce') == {
            'ddb1.' + s: [[BASELINE[s]], [BASELINE[s]]] for s in signals
        }
        and audit.get('restoration_verified') is True
        and audit.get('restoration_status') == 'VERIFIED'
        and audit.get('private_session_closeout') == {
            'status': 'CLEAN', 'ports_clear': True, 'remaining_pids': []
        }
    )


def synthetic_force_evaluate(evidence, runs_root):
    # This callback is injected ONLY with synthetic_fixture=True; its output can
    # never be used as a genuine native H4_ACTIVE_PASS.
    audit = json.loads((evidence / AUDIT_FILE).read_text(encoding='utf-8'))
    recorded = json.loads((evidence / 'h4_i10_result.json').read_text(encoding='utf-8'))
    official = json.loads((evidence / 'h4_active_result.json').read_text(encoding='utf-8'))
    pairs = recorded['trace_plan']['targets']
    signals = tuple(x['signal'] for x in pairs)
    valid = (recorded.get('force_result') == audit and
             synthetic_force_audit_valid(audit, signals, audit.get('session_index')))
    if not valid:
        # Recompute FAIL instead of believing a forged or stale stored PASS.
        result = deepcopy(OFFICIAL)
        result['verdict'] = 'H4_ACTIVE_FAIL'
        result['validation']['semantic'] = 'FAIL'
        return result, 1
    return official, 0


class ForceCampaignTransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='s04_force_offline_')
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root = base / 'Benchmark Results'
        self.root.mkdir(mode=0o700)
        self.suite = base / 'Benchmark Suite'
        self.suite.mkdir(mode=0o700)

    def campaign(self, purpose, n=None, **options):
        producer = ForceTransitionProducer(self.root, **options)
        result = run_campaign(Campaign.select(purpose, n), producer, self.suite, self.root,
                              synthetic_fixture=True,
                              synthetic_evaluator=synthetic_force_evaluate)
        return producer, result

    def check_positive(self, purpose, n=None, *, dual=False):
        producer, result = self.campaign(purpose, n, dual=dual)
        count = Campaign.select(purpose, n).runs
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(result['runs_validated'], count)
        self.assertEqual(producer.prepare_count, 1)
        self.assertEqual(producer.calls, list(range(1, count + 1)))
        self.assertEqual(producer.restorations, list(range(1, count + 1)))
        self.assertFalse(producer.force_still_active)
        self.assertEqual(result['aggregate_validation']['status'],
                         'SYNTHETIC_R42_STRUCTURE_VERIFIED_ONLY')
        self.assertEqual(result['scientific_campaign_pass'], 'NOT_CLAIMED')
        self.assertEqual(result['measurement_eligibility'], 'NO')
        evidence_paths = [
            producer.evidence_root / ('h4_i10_fixture_%03d' % idx)
            for idx in range(1, count + 1)
        ]
        self.assertEqual(len(set(evidence_paths)), count)
        for idx, path in enumerate(evidence_paths, 1):
            self.assertTrue((path / AUDIT_FILE).is_file())
            receipt = json.loads((Path(result['campaign_dir']) / ('run_%03d' % idx) /
                                  'receipt.json').read_text(encoding='utf-8'))
            self.assertEqual(Path(receipt['evidence_dir']), path)
        return producer, result

    def test_development_three_force_restored_every_run(self):
        self.check_positive('DEVELOPMENT')

    def test_acceptance_ten_force_restored_every_run(self):
        self.check_positive('ACCEPTANCE')

    def test_adhoc_seven_force_restored_every_run(self):
        self.check_positive('AD_HOC_TEST', 7)

    def test_two_scalar_signals_force_three_runs(self):
        self.check_positive('DEVELOPMENT', dual=True)

    def check_failure(self, fault, index, expected_calls):
        producer, result = self.campaign('DEVELOPMENT', fault=fault, fault_index=index)
        self.assertEqual(result['status'], 'ABORTED')
        self.assertEqual(producer.calls, expected_calls)
        self.assertEqual(result['runs_validated'], index - 1)
        self.assertEqual(result['aggregate_validation']['status'], 'INCOMPLETE')
        self.assertEqual(result['scientific_campaign_pass'], 'NOT_CLAIMED')
        self.assertNotIn(3, producer.calls)
        return producer, result

    def test_force_command_without_observed_effect_aborts_first(self):
        self.check_failure('force_no_effect', 1, [1])

    def test_failed_restoration_aborts_second_no_retry(self):
        producer, _ = self.check_failure('restoration_missing', 2, [1, 2])
        self.assertEqual(producer.restorations, [1])
        self.assertTrue(producer.force_still_active)

    def test_unforce_ack_missing_aborts_second(self):
        self.check_failure('unforce_ack_missing', 2, [1, 2])

    def test_dirty_closeout_aborts_second(self):
        self.check_failure('closeout_dirty', 2, [1, 2])

    def test_wrong_phase_order_aborts_first(self):
        self.check_failure('event_order_wrong', 1, [1])

    def test_requested_force_value_changed_aborts_second(self):
        self.check_failure('force_value_changed', 2, [1, 2])

    def test_postcampaign_force_audit_tamper_rejected(self):
        producer, result = self.check_positive('DEVELOPMENT')
        evidence = producer.evidence_root / 'h4_i10_fixture_002'
        audit = json.loads((evidence / AUDIT_FILE).read_text(encoding='utf-8'))
        audit['observed_after_unforce']['ddb1.SentinelScalarA'] = [[123], [123]]
        write_json(evidence / AUDIT_FILE, audit)
        with self.assertRaisesRegex(Exception, 'AUTHORITATIVE_ACTIVE_RESULT_CHANGED_OR_DISAGREES'):
            validate_campaign(self.root, Path(result['campaign_dir']).name,
                              synthetic_evaluator=synthetic_force_evaluate)

    def test_true_r42_validator_does_not_certify_synthetic_force_data(self):
        producer, result = self.check_positive('AD_HOC_TEST', 1)
        from s04h4_r42_single_verdict_check import validate_run
        with self.assertRaisesRegex(Exception, 'AUTHORITATIVE_ACTIVE_RESULT_CHANGED_OR_DISAGREES'):
            validate_run(producer.evidence_root / 'h4_i10_fixture_001', self.root,
                         Path(result['campaign_dir']) / 'prepared_plan.json')


if __name__ == '__main__':
    unittest.main()
