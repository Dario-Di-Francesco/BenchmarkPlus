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

class TraceOffLifecycleTests(unittest.TestCase):
    """Synthetic protocol tests; no socket, native process or real timer."""
    def setUp(self):
        self.h4 = load_owner()
        self.selected = {f'ddb1.{n}': ('HelloWorldApp.Data.DDB1.' + n, i)
                         for i, n in enumerate(self.h4.SIGNAL_CATALOG)}

    def exercise(self, count, *, now=0.0, duration=20, early_exit=False, bad_ack=None):
        from unittest.mock import Mock
        h4=self.h4
        capture=Mock(); process=Mock(); control=Mock(); replies=Mock(); view=Mock()
        keys=tuple(self.selected)[:count]
        clock=[now]; sent=[]; logged=[]; disarmed=[]
        process.poll.side_effect=lambda: 0 if early_exit and clock[0]>=0.5 else None
        capture.runner_done.is_set.return_value=False
        capture.live_preview.disarm.side_effect=lambda: disarmed.append(clock[0])
        control.sendall.side_effect=lambda data: sent.append((clock[0], data))
        def ack():
            if bad_ack==len(sent): raise h4.ProtocolError('synthetic bad TRACE ACK')
        replies.trace_ack.side_effect=ack
        view.show.side_effect=lambda line: logged.append(line)
        error=None
        with patch.object(h4.time,'monotonic',side_effect=lambda:clock[0]), \
             patch.object(h4.time,'sleep',side_effect=lambda s:clock.__setitem__(0,clock[0]+s)):
            try:
                h4.i11_finish_trace_without_monitor_or_force(capture,process,control,replies,
                       self.selected,keys,view,0.0,duration)
            except h4.ProtocolError as exc: error=str(exc)
        return keys,sent,logged,disarmed,error

    def test_trace_off_one_two_three_and_all_five(self):
        for count in (1,2,3,5):
            with self.subTest(count=count):
                keys,sent,logged,disarmed,error=self.exercise(count)
                self.assertIsNone(error)
                self.assertEqual([x[1] for x in sent],[("TRACE "+self.selected[k][0]+" 0 1\n").encode() for k in keys])
                self.assertEqual(logged,['TRACE OFF ACK '+k for k in keys])
                self.assertTrue(all(18.49<=ts<20 for ts,_ in sent))
                self.assertEqual(len(disarmed),1)

    def test_late_value_phase_stops_immediately_when_live(self):
        keys,sent,logged,disarmed,error=self.exercise(2,now=19.0)
        self.assertIsNone(error);self.assertEqual([x[0] for x in sent],[19.0,19.0])
        self.assertEqual(len(disarmed),1)

    def test_early_native_exit_never_fabricates_ack(self):
        keys,sent,logged,disarmed,error=self.exercise(2,early_exit=True)
        self.assertIn('TRACE_OFF_RUNTIME_ENDED',error)
        self.assertEqual(sent,[]);self.assertEqual(logged,[]);self.assertEqual(len(disarmed),1)

    def test_partial_ack_refusal_is_not_success_or_retry(self):
        keys,sent,logged,disarmed,error=self.exercise(3,bad_ack=2)
        self.assertIn('bad TRACE ACK',error);self.assertEqual(len(sent),2)
        self.assertEqual(logged,['TRACE OFF ACK '+keys[0]])
        self.assertEqual(len(disarmed),1)

    def test_existing_combined_stop_helper_exact_command_and_ack(self):
        from unittest.mock import Mock
        h4=self.h4; control=Mock(); replies=Mock(); view=Mock()
        keys=tuple(self.selected)[:2]
        h4.i11_stop_trace(control,replies,self.selected,keys,view)
        self.assertEqual(replies.trace_ack.call_count,2)
        self.assertEqual(control.sendall.call_count,2)
        self.assertEqual([call.args[0] for call in view.show.call_args_list],['TRACE OFF ACK '+k for k in keys])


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
                         '151396c33172faa428f8f55177994373b6ba2c88df6a803d47dd920900f44980')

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
