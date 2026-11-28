"""Offline unit tests for original R4.2 guided configuration and campaign grant.

Mock functions never open a network socket or launch MARTe2. These tests
prove only the API control flow, consent lifecycle and safety gates.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'S04_ACTIVE'))
from s04h4_active_campaign import Campaign, Stop, fingerprint_plan
from s04h4_r42_campaign_owner import R42CampaignOwner, load_owner


class FauxTTY:
    def isatty(self): return True


class OwnerContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.camp = self.root / 'campaign'
        self.camp.mkdir(mode=0o700)
        self.owner = R42CampaignOwner(self.root, 'DEVELOPMENT', 3)
        self.h4 = self.owner.h4
        self.tty = mock.patch.object(self.h4.sys, 'stdin', FauxTTY())
        self.tty.start()
        self.addCleanup(self.tty.stop)
        self.input = mock.patch('builtins.input', return_value='y')
        self.input.start()
        self.addCleanup(self.input.stop)

    def guided_menu(self, force=False, monitor=False):
        ops = 'trace_value_monitor_force' if force else ('monitor_value' if monitor else 'value')
        def selections(*, advanced_sources=False):
            self.assertFalse(advanced_sources)
            return ('DDB1', {'ddb1': ('SentinelScalarA',)},
                    {'SentinelScalarA': ops},
                    {'SentinelScalarA': '2256'} if force else {})
        patches = [
            mock.patch.object(self.h4, 'i11_choose_guided_per_signal', side_effect=selections),
            mock.patch.object(self.h4, 'choose_profile_interactively', return_value='MINIMAL'),
            mock.patch.object(self.h4, 'choose_view_interactively', return_value='concise'),
            mock.patch.object(self.h4, 'choose_duration_interactively', return_value='20' if force else '10'),
            mock.patch.object(self.h4, 'choose_monitor_period_interactively', return_value=250),
        ]
        for p in patches:
            p.start(); self.addCleanup(p.stop)

    def test_original_r42_hash_is_preserved(self):
        original = BASE / 'S03H4_R42/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py'
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),
                         'c294f6b855055415f605a6f4a739bd7006eb813ad9b6f91809c6cb1c0f299fbc')

    def test_existing_one_run_approval_prompt_is_unchanged(self):
        self.guided_menu()
        args = argparse.Namespace(suite_root=self.root, runtime_profile='r52', advanced_sources=False,
            operation=None, trace_target=None, ddb1_signals=None, filewriter_signals=None,
            profile=None, view=None, duration=None, monitor_period_ms=500, plan_only=True)
        with mock.patch.object(self.h4, 'run_i10', side_effect=AssertionError('MARTe2 must not start')):
            self.assertEqual(self.h4.i10_one_session(args), 0)
        self.assertEqual(args.trace_plan['targets'][0]['signal'], 'SentinelScalarA')

    def test_real_r42_menu_plan_is_approved_once_and_persisted_privately(self):
        self.guided_menu(monitor=True)
        prepared = self.owner.prepare_once(self.camp)
        fingerprint_plan(prepared, self.camp)
        stored = json.loads(prepared.path.read_text())
        self.assertEqual(stored['configuration']['per_signal_operations'], {'SentinelScalarA':'monitor_value'})
        self.assertEqual(stored['configuration']['monitor_period_ms'], 250)
        self.assertEqual(stored['configuration']['trace_plan']['duration_s'], 10)
        self.assertEqual(prepared.path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(prepared.has_force)
        with self.assertRaisesRegex(Stop, 'ALREADY_PREPARED'):
            self.owner.prepare_once(self.camp)
        self.assertTrue(self.owner._authorized)

    def test_cancel_before_plan_writes_nothing(self):
        self.guided_menu()
        with mock.patch('builtins.input', return_value='n'):
            with self.assertRaisesRegex(Stop, 'STUDENT_CANCELLED'):
                self.owner.prepare_once(self.camp)
        self.assertFalse((self.camp / 'prepared_plan.json').exists())
        self.assertFalse(self.owner._authorized)

    def test_not_interactive_preparation_refused(self):
        with mock.patch.object(self.h4.sys, 'stdin', io.StringIO('y\n')):
            with self.assertRaisesRegex(Stop, 'INTERACTIVE_TTY_REQUIRED'):
                self.owner.prepare_once(self.camp)
        self.assertFalse((self.camp / 'prepared_plan.json').exists())

    def test_prepared_plan_tampering_rejected_before_execute(self):
        self.guided_menu()
        prepared = self.owner.prepare_once(self.camp)
        prepared.path.write_text(prepared.path.read_text().replace('SentinelScalarA', 'SentinelScalarB'))
        with self.assertRaisesRegex(Stop, 'PREPARED_PLAN_CHANGED'):
            self.owner.execute_once(prepared, 1, self.camp)

    def test_force_selected_uses_original_runtime_without_an_s04_block(self):
        self.guided_menu(force=True)
        prepared = self.owner.prepare_once(self.camp)
        self.assertTrue(prepared.has_force)
        doc = json.loads(prepared.path.read_text())
        self.assertEqual(doc['configuration']['force_values'], {'SentinelScalarA':'2256'})
        # Mock the native call; this is NOT real FORCE. The test proves there
        # is no secondary S04-only FORCE restriction, while runtime checks remain.
        with mock.patch.object(self.h4, 'i12_student_assert_real_runtime_admission', return_value={}), \
             mock.patch.object(self.h4, 'i12_tcp_and_udp_ports_clear', return_value=True), \
             mock.patch.object(self.h4, 'run_i10', side_effect=ValueError('MOCK_NATIVE_STOP')) as native:
            with self.assertRaisesRegex(ValueError, 'MOCK_NATIVE_STOP'):
                self.owner.execute_once(prepared, 1, self.camp)
        native.assert_called_once()
        self.assertFalse(self.owner._authorized)

    def test_owner_grant_enforces_serial_indices_no_retries(self):
        self.guided_menu()
        prepared = self.owner.prepare_once(self.camp)
        with self.assertRaisesRegex(Stop, 'GRANT_INVALID_OR_REPLAYED'):
            self.owner.execute_once(prepared, 2, self.camp)
        self.assertEqual(self.owner._next, 1)

    def test_native_approval_lifecycle_under_fully_mocked_run(self):
        self.guided_menu()
        prepared = self.owner.prepare_once(self.camp)
        seen = []
        def mock_run(args):
            self.assertTrue(args._student_session_authorized)
            seen.append(self.owner._snapshot)
            idx=len(seen)
            evidence=self.root / ('fake-evidence-%03d' % idx)
            evidence.mkdir(mode=0o700)
            controller={'private_session_closeout':{
                 'status':'CLEAN','ports_clear':True,'remaining_pids':[]}}
            official={'verdict':'H4_ACTIVE_PASS'}
            for name,data in [('h4_i10_result.json',controller),('h4_active_result.json',official)]:
                (evidence/name).write_text(json.dumps(data))
            args._last_evidence_dir=evidence
            return 0
        with (mock.patch.object(self.h4, 'i12_student_assert_real_runtime_admission', return_value={}),
              mock.patch.object(self.h4, 'run_i10', side_effect=mock_run),
              mock.patch.object(self.h4, 'i12_tcp_and_udp_ports_clear', return_value=True),
              mock.patch.object(self.h4, 'i12_show_integrated_active_validation', return_value=0)):
            for idx in (1,2,3):
                receipt=self.owner.execute_once(prepared,idx,self.camp)
                self.assertEqual(receipt.raw_rc,0)
                self.assertTrue(receipt.closeout_verified)
                self.assertFalse(self.owner._args._student_session_authorized)
            with self.assertRaisesRegex(Stop,'GRANT_INVALID_OR_REPLAYED'):
                self.owner.execute_once(prepared,3,self.camp)
        self.assertEqual(len(set(seen)),1)
        self.assertFalse(self.owner._authorized)
        # No native socket or force commands were executed in this mock.

    def test_failed_native_owner_revokes_grant_no_retry(self):
        self.guided_menu()
        prepared=self.owner.prepare_once(self.camp)
        with mock.patch.object(self.h4,'i12_student_assert_real_runtime_admission',side_effect=ValueError('preflight')):
            with self.assertRaisesRegex(ValueError,'preflight'):
                self.owner.execute_once(prepared,1,self.camp)
        self.assertFalse(self.owner._authorized)
        with self.assertRaisesRegex(Stop,'GRANT_INVALID_OR_REPLAYED'):
            self.owner.execute_once(prepared,1,self.camp)

    def test_in_memory_plan_change_revokes_authorization(self):
        self.guided_menu()
        prepared=self.owner.prepare_once(self.camp)
        self.owner._args.monitor_period_ms=250
        with self.assertRaisesRegex(Stop,'PLAN_CHANGED'):
            self.owner.execute_once(prepared,1,self.camp)
        self.assertFalse(self.owner._authorized)


if __name__ == '__main__': unittest.main()


class FullOwnerOrchestratorOfflineTests(unittest.TestCase):
    """Actual R4.2 preparation + actual S04 3-run engine; runtime entirely mocked."""

    def test_one_guided_configuration_three_synthetic_runs(self):
        from s04h4_active_engine_v2 import run_campaign
        from s04h4_active_campaign import Receipt
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'Benchmark Results'
            root.mkdir(mode=0o700)
            suite = Path(tmp) / 'Suite'
            suite.mkdir(mode=0o700)
            producer = R42CampaignOwner(suite, 'DEVELOPMENT', 3)
            h4 = producer.h4
            evidence_root = root.parent / (root.name + '-h4-active-evidence')
            evidence_root.mkdir(mode=0o700)
            fake_calls = []
            official = {
                'schema':'H4_ACTIVE_SINGLE_VERDICT_V2', 'verdict':'H4_ACTIVE_PASS',
                'scope':'S03H4_DDB1_ONLY',
                'validation': {'functional':'PASS','semantic':'PASS','data_integrity':'PASS','closeout':'PASS'},
                'rt_qualification':'OUT_OF_SCOPE_NOT_VALIDATED',
                'history_excluded_from_authoritative_verdict':True,
            }
            def fake_run(args):
                self.assertTrue(args._student_session_authorized)
                idx = len(fake_calls) + 1
                fake_calls.append(idx)
                evidence = evidence_root / ('h4_i10_synthetic_%03d' % idx)
                evidence.mkdir(mode=0o700)
                ctrl = {
                    'trace_plan':args.trace_plan, 'operation':args.operation,
                    'per_signal_operations':args.per_signal_operations,
                    'private_session_closeout':{'status':'CLEAN','ports_clear':True,'remaining_pids':[]},
                }
                for filename, data in [('h4_i10_result.json',ctrl),('h4_active_result.json',official)]:
                    f = evidence / filename
                    f.write_text(json.dumps(data, sort_keys=True))
                    f.chmod(0o600)
                args._last_evidence_dir = evidence
                return 0
            def fixture_eval(evidence, runs_root):
                status = json.loads((evidence / 'h4_active_result.json').read_text())
                return status, 0
            with (mock.patch.object(h4.sys, 'stdin', FauxTTY()),
                  mock.patch('builtins.input', return_value='y'),
                  mock.patch.object(h4, 'i11_choose_guided_per_signal',
                                    return_value=('DDB1', {'ddb1':('SentinelScalarA',)},
                                                  {'SentinelScalarA':'value'}, {})) as menu,
                  mock.patch.object(h4, 'choose_profile_interactively', return_value='MINIMAL'),
                  mock.patch.object(h4, 'choose_view_interactively', return_value='concise'),
                  mock.patch.object(h4, 'choose_duration_interactively', return_value='10'),
                  mock.patch.object(h4, 'i12_student_assert_real_runtime_admission', return_value={}),
                  mock.patch.object(h4, 'run_i10', side_effect=fake_run),
                  mock.patch.object(h4, 'i12_show_integrated_active_validation', return_value=0),
                  mock.patch.object(h4, 'i12_tcp_and_udp_ports_clear', return_value=True)):
                result = run_campaign(Campaign.select('DEVELOPMENT'), producer, suite, root,
                                      synthetic_fixture=True, synthetic_evaluator=fixture_eval)
            self.assertEqual(menu.call_count, 1)
            self.assertEqual(fake_calls, [1,2,3])
            self.assertEqual(result['status'], 'COMPLETED')
            self.assertEqual(result['runs_validated'], 3)
            self.assertEqual(result['aggregate_validation']['status'],
                             'SYNTHETIC_R42_STRUCTURE_VERIFIED_ONLY')
            self.assertEqual(result['scientific_campaign_pass'], 'NOT_CLAIMED')
