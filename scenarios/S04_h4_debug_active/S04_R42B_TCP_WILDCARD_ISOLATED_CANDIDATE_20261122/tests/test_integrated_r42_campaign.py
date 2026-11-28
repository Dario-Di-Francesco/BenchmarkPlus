"""Targeted integrated R4.2 preservation + native admission tests.

Only mock/stub experiments run here: no MARTe2, no real sockets, no FORCE.
"""
from __future__ import annotations
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'S04_ACTIVE'))
from s04h4_active_campaign import Campaign, Prepared
from s04h4_active_engine_v2 import run_campaign
from s04h4_r42_campaign_owner import R42CampaignOwner, load_owner
from s04h4_r42_campaign import main, verify_environment

class FauxTTY:
    def isatty(self): return True

class IntegratedCandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='s04_integrated_offline_')
        self.addCleanup(self.tmp.cleanup)
        base=Path(self.tmp.name)
        self.suite=base/'suite'
        (self.suite/'common').mkdir(parents=True,mode=0o700)
        self.root=base/'results'
        self.root.mkdir(mode=0o700)
        path=self.suite/'common/runs_root.path'
        path.write_text(str(self.root)+'\n',encoding='ascii')
        path.chmod(0o600)

    def test_r42b_source_hash_is_pinned(self):
        source=HERE/'S03H4_R42/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py'
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),
                         'c294f6b855055415f605a6f4a739bd7006eb813ad9b6f91809c6cb1c0f299fbc')

    def test_original_five_signals_and_15_operation_choices(self):
        h4=load_owner()
        self.assertEqual(tuple(h4.SIGNAL_CATALOG),
                         ('SentinelScalarA','SentinelScalarB','SentinelVector','Counter','Time'))
        self.assertEqual(len(h4.I11_MENU),15)
        self.assertEqual({f for _,_,fs in h4.I11_MENU for f in fs},
                         {'trace','value','monitor','force'})
        self.assertEqual(set(h4.I12_FORCE_SUPPORTED),{'SentinelScalarA','SentinelScalarB'})
        self.assertEqual(h4.MONITOR_PERIOD_CHOICES,(100,250,500,1000))
        self.assertEqual(h4.PROFILES,('MINIMAL','TEST'))

    def test_original_mixed_five_signal_force_plan_is_valid(self):
        h4=load_owner()
        selections={'ddb1':tuple(h4.SIGNAL_CATALOG)}
        operations={
            'SentinelScalarA':'trace_value_monitor_force',
            'SentinelScalarB':'value_force',
            'SentinelVector':'trace_monitor',
            'Counter':'value',
            'Time':'combined',
        }
        plan=h4.make_trace_plan('DDB1','MINIMAL','concise','30',selections)
        features,_,_=h4.i11_mixed_scopes(plan,operations)
        self.assertEqual(features,{'trace','value','monitor','force'})
        h4.i11_check_feature_constraints(features,plan['duration_s'],250)
        h4.i12_validate_force_plan(plan,operations,{'SentinelScalarA':'2256','SentinelScalarB':'3556'})

    def test_one_original_guided_plan_preserves_all_five_signals_and_mixed_force(self):
        owner=R42CampaignOwner(self.suite,'DEVELOPMENT',3)
        names=tuple(owner.h4.SIGNAL_CATALOG)
        ops={'SentinelScalarA':'trace_value_monitor_force',
             'SentinelScalarB':'value_force',
             'SentinelVector':'trace_monitor',
             'Counter':'value',
             'Time':'combined'}
        values={'SentinelScalarA':'2256','SentinelScalarB':'3556'}
        camp=self.root/'five_signals'
        camp.mkdir(mode=0o700)
        with patch.object(owner.h4.sys,'stdin',FauxTTY()), \
             patch('builtins.input',return_value='y'), \
             patch.object(owner.h4,'i11_choose_guided_per_signal',return_value=(
                 'DDB1',{'ddb1':names},ops,values)) as menu, \
             patch.object(owner.h4,'choose_profile_interactively',return_value='MINIMAL'), \
             patch.object(owner.h4,'choose_view_interactively',return_value='concise'), \
             patch.object(owner.h4,'choose_duration_interactively',return_value='30'), \
             patch.object(owner.h4,'choose_monitor_period_interactively',return_value=250), \
             patch.object(owner.h4,'run_i10',side_effect=AssertionError('NO_NATIVE_LAUNCH')), \
             contextlib.redirect_stdout(io.StringIO()):
            prepared=owner.prepare_once(camp)
        menu.assert_called_once()
        plan=json.loads(prepared.path.read_text())['configuration']
        self.assertEqual(len(plan['trace_plan']['targets']),5)
        self.assertEqual(plan['per_signal_operations'],ops)
        self.assertEqual(plan['force_values'],values)
        self.assertEqual(plan['monitor_period_ms'],250)
        self.assertTrue(prepared.has_force)
        owner.cancel()

    def test_all_campaign_modes_available(self):
        self.assertEqual(Campaign.select('DEVELOPMENT').runs,3)
        self.assertEqual(Campaign.select('ACCEPTANCE').runs,10)
        self.assertEqual(Campaign.select('AD_HOC_TEST',7).runs,7)
        self.assertEqual(Campaign.select('AD_HOC_TEST',100).runs,100)
        with self.assertRaisesRegex(Exception,'PRESET_RUN_OVERRIDE'):
            Campaign.select('DEVELOPMENT',10)

    def test_advanced_filewriter_guided_menu_is_preserved(self):
        owner=R42CampaignOwner(self.suite,'AD_HOC_TEST',1,advanced_sources=True)
        with patch.object(owner.h4.sys,'stdin',FauxTTY()), \
             patch('builtins.input',return_value='y'), \
             patch.object(owner.h4,'i11_choose_guided_per_signal',return_value=(
                 'DDB1',{'ddb1':('SentinelScalarA',)},
                 {'SentinelScalarA':'value'},{})) as menu, \
             patch.object(owner.h4,'choose_profile_interactively',return_value='MINIMAL'), \
             patch.object(owner.h4,'choose_view_interactively',return_value='concise'), \
             patch.object(owner.h4,'choose_duration_interactively',return_value='10'):
            camp=self.root/'campaign'
            camp.mkdir(mode=0o700)
            p=owner.prepare_once(camp)
            self.assertIsInstance(p,Prepared)
            self.assertTrue(menu.call_args.kwargs['advanced_sources'])
            owner.cancel()

    def test_native_scope_requires_opt_in_before_writes(self):
        owner=R42CampaignOwner(self.suite,'DEVELOPMENT',3)
        with self.assertRaisesRegex(Exception,'EXPLICIT_OPT_IN'):
            run_campaign(Campaign.select('DEVELOPMENT'),owner,self.suite,self.root)
        self.assertFalse((self.root/'.s04h4_active_v2').exists())

    def test_native_rejects_fake_owner_before_writes(self):
        with self.assertRaisesRegex(Exception,'OWNER_OR_RUNTIME_SCOPE_MISMATCH'):
            run_campaign(Campaign.select('DEVELOPMENT'),object(),self.suite,self.root,
                         native_campaign=True)
        self.assertFalse((self.root/'.s04h4_active_v2').exists())

    def test_native_rejects_busy_ports_before_writes(self):
        owner=R42CampaignOwner(self.suite,'ACCEPTANCE',10)
        with patch.object(owner.h4,'i12_runtime_layout_for_args',return_value={'references':{}}), \
             patch.object(owner.h4,'i12_tcp_and_udp_ports_clear',return_value=False):
            with self.assertRaisesRegex(Exception,'NATIVE_R42_PORTS_NOT_CLEAR'):
                run_campaign(Campaign.select('ACCEPTANCE'),owner,self.suite,self.root,
                             native_campaign=True)
        self.assertFalse((self.root/'.s04h4_active_v2').exists())

    def test_native_force_campaign_reaches_owner_without_secondary_force_denial(self):
        owner=R42CampaignOwner(self.suite,'DEVELOPMENT',3)
        def prepare(camp):
            content=b'{}\n'; target=camp/'prepared_plan.json'
            fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            try: os.write(fd,content)
            finally: os.close(fd)
            return Prepared(target,hashlib.sha256(content).hexdigest(),True,'R42')
        with patch.object(owner.h4,'i12_runtime_layout_for_args',return_value={'references':{}}), \
             patch.object(owner.h4,'i12_tcp_and_udp_ports_clear',return_value=True), \
             patch.object(owner,'prepare_once',side_effect=prepare), \
             patch.object(owner,'execute_once',side_effect=ValueError('MOCK_NATIVE_ABORT')) as execute, \
             contextlib.redirect_stdout(io.StringIO()):
            result=run_campaign(Campaign.select('DEVELOPMENT'),owner,self.suite,self.root,
                                native_campaign=True)
        execute.assert_called_once()
        self.assertEqual(result['status'],'ABORTED')
        self.assertEqual(result['runs_validated'],0)
        self.assertEqual(result['reason'],'MOCK_NATIVE_ABORT')
        self.assertEqual(result['scientific_campaign_pass'],'NOT_CLAIMED')

    def test_native_preset_modes_reach_one_time_prepare_only(self):
        for purpose,runs in [('DEVELOPMENT',3),('ACCEPTANCE',10),('AD_HOC_TEST',7)]:
            with self.subTest(purpose=purpose):
                owner=R42CampaignOwner(self.suite,purpose,runs)
                with patch.object(owner.h4,'i12_runtime_layout_for_args',return_value={'references':{}}), \
                     patch.object(owner.h4,'i12_tcp_and_udp_ports_clear',return_value=True), \
                     patch.object(owner,'prepare_once',return_value=None) as prepare, \
                     patch.object(owner,'execute_once') as execute, \
                     contextlib.redirect_stdout(io.StringIO()):
                    outcome=run_campaign(Campaign.select(purpose,runs if purpose=='AD_HOC_TEST' else None),
                                         owner,self.suite,self.root,native_campaign=True)
                prepare.assert_called_once()
                execute.assert_not_called()
                self.assertEqual(outcome['status'],'ABORTED')
                self.assertEqual(outcome['runs_validated'],0)

    def test_campaign_cli_requires_tty_for_native_execution(self):
        with patch('sys.stdin',io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            rc=main(['--suite-root',str(self.suite),'--purpose','DEVELOPMENT','--native-campaign'])
        self.assertEqual(rc,2)
        self.assertFalse((self.root/'.s04h4_active_v2').exists())

    def test_original_validator_refuses_advanced_filewriter_active_pass(self):
        # This is an ORIGINAL R4.2 V2 scientific scope rule, not an S04 reduction.
        h4=load_owner()
        validator_source=HERE/'S03H4_R42/validator/validate_h4_active_primary.py'
        text=validator_source.read_text()
        self.assertIn("plan.get('target') == 'DDB1'",text)
        self.assertIn("x['source'] == 'DDB1'",text)
        self.assertTrue(h4.i11_choose_guided_per_signal.__code__.co_varnames[0]=='advanced_sources')

if __name__=='__main__': unittest.main()
