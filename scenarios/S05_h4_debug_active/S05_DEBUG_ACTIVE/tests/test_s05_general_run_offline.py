"""General private admission, menu and protocol selection. No native action."""
import contextlib
import copy
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'suite/scenarios/S05_academic')]
import s05
import s05_general_run as general
import s05_student_flow as flow
import s05_prudential as prudential
from s05_h4_selection import scenario_catalog,make_s05_plan

class GeneralRunTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.runs=self.root/'runs';self.runs.mkdir(mode=0o700)
        mock=patch.object(s05,'SCENARIOS',self.root/'scenarios');mock.start();self.addCleanup(mock.stop)
        mock=patch.object(general.subprocess,'Popen',side_effect=AssertionError('real process forbidden'));mock.start();self.addCleanup(mock.stop)
        self.history={c['case_id']:c for c in prudential.load_catalog() if c['attempt']=='original'}

    def cat(self, params, profile='MINIMAL'):
        _,folder,_=s05.generate(params)
        return scenario_catalog(s05,folder.name,profile)

    def plan(self,cat,ops,forces=None,period=500):
        return make_s05_plan(cat,{n:(cat['signals'][n]['data_source'],) for n in ops},ops,forces,period)

    def capture(self,fn,answers,*args,**kwargs):
        with patch('builtins.input',side_effect=answers),contextlib.redirect_stdout(io.StringIO()) as out:
            result=fn(*args,**kwargs)
        return result,out.getvalue()

    def test_student_final_confirmation(self):
        for value in ('y', 'Y', ' y '):
            self.assertTrue(self.capture(general._confirm_student_launch,[value])[0])
        for value in ('', 'n', 'N', '1', 'yes', 'RUN S05 PRIVATE ONCE', 'p'):
            self.assertFalse(self.capture(general._confirm_student_launch,[value])[0])
        with patch('builtins.input',side_effect=EOFError):
            self.assertFalse(general._confirm_student_launch())

    def test_student_summary_force_and_partial_resources(self):
        result = dict(status='EXPLORATORY_COMPLETE', native_evidence_closed=True,
                      closeout={'status':'CLEAN'},
                      scientific_validation={'FUNCTIONAL_BINARY_STATUS':'PASS','SEMANTIC_BINARY_STATUS':'FAIL'},
                      dynamic_scientific_validation={'DYNAMIC_SEMANTIC_BINARY_STATUS':'PASS_BOUNDED_TRANSITIONS'},
                      resources={'status':'DEGRADED','elapsed_s':90,'duration_limit_reached':True,
                                 'complete_process_cpu_intervals':174,'group_cpu_valid_intervals':176})
        saved = copy.deepcopy(result)
        _, out = self.capture(general._print_student_summary,[],result,{'force_values':{'R_1':'1'}},{'native_s':105})
        self.assertEqual(result,saved)
        for text in ('Unforced static comparison: FAIL','COMPLETE (applicable checks passed)',
                     'PASS_BOUNDED_TRANSITIONS','exact intra-cycle order is not demonstrated',
                     'duration limit reached','174/176','90.000 s','105 s','DEGRADED'):
            self.assertIn(text,out)

    def test_student_summary_does_not_hide_failed_or_missing_validation(self):
        for dynamic in ('FAIL','NOT_DEMONSTRATED','PASS'):
            result = dict(status='EXPLORATORY_FAILED', native_evidence_closed=False,
                          closeout={'status':'CLOSEOUT_UNVERIFIED'},
                          scientific_validation={'FUNCTIONAL_BINARY_STATUS':'PASS','SEMANTIC_BINARY_STATUS':'FAIL'},
                          dynamic_scientific_validation={'DYNAMIC_SEMANTIC_BINARY_STATUS':dynamic})
            _,out = self.capture(general._print_student_summary,[],result,{'force_values':{'R_1':'1'}},{'native_s':20})
            self.assertIn('NOT ACCEPTED',out);self.assertIn('CLOSEOUT_UNVERIFIED',out)
            self.assertIn('Resource sampling: NOT AVAILABLE',out)
        result['status']='EXPLORATORY_COMPLETE'
        _,out=self.capture(general._print_student_summary,[],result,{'force_values':{}},{'native_s':20})
        self.assertIn('No FORCE was requested. The static check did not establish a PASS.',out)
        self.assertIn('NOT ACCEPTED',out)
        result['scientific_validation']['SEMANTIC_BINARY_STATUS']='PASS'
        result['closeout']={'status':'CLEAN'};result['native_evidence_closed']=True
        _,out=self.capture(general._print_student_summary,[],result,{'force_values':{}},{'native_s':20})
        self.assertIn('COMPLETE (applicable checks passed)',out)

    def test_student_summary_resource_warning_is_not_always_duration_limit(self):
        result=dict(status='EXPLORATORY_FAILED',closeout={'status':'RESIDUAL_SESSION_TERMINATED'},
                    resources={'status':'DEGRADED','elapsed_s':2,'duration_limit_reached':False,
                               'complete_process_cpu_intervals':1,'group_cpu_valid_intervals':2,
                               'samples_with_warnings':1,'sampler_errors':[]})
        _,out=self.capture(general._print_student_summary,[],result,{'force_values':{}},{'native_s':20})
        self.assertIn('Sampler warnings or errors',out);self.assertIn('1/2',out)
        self.assertIn('not a normal CLEAN closeout',out)
        self.assertNotIn('duration limit reached',out)
        self.assertIn('NOT ACCEPTED',out)

    def test_all_five_historical_positive_plans_admitted(self):
        for k in (61,62,63,64,71):
            case=self.history[k];cat=self.cat(case['params']);scope=general.eligibility(s05,case['plan'],cat)
            self.assertTrue(scope['budget']['feasible']);self.assertEqual(scope['mode'],'SIMULTANEOUS_DISJOINT')
            self.assertEqual(scope['gap_s'],.030)

    def test_user_case64_manual_load_is_admitted_not_reduced(self):
        cat=self.cat(self.history[64]['params'])
        ops={n:('trace_value_monitor_force' if n.startswith('S_') and int(n[2:])>=11 else 'combined') for n in cat['signals']}
        plan=self.plan(cat,ops,{n:'2' for n,op in ops.items() if op=='trace_value_monitor_force'},250)
        scope=general.eligibility(s05,plan,cat)
        self.assertEqual({k:scope['budget']['counts'][k] for k in prudential.LOAD},dict(trace=45,monitor=26,force=26,value=45))
        self.assertEqual(scope['mode'],'SEQUENTIAL_PHASES');self.assertTrue(scope['budget']['feasible'])
        with patch.object(flow,'select_signals',return_value=(plan,'verbose')),patch.object(general,'launch') as launch:
            _,out=self.capture(flow.run_scenario,['1','0','1'],s05,cat['scenario_id'],self.runs)
        launch.assert_called_once_with(s05,self.runs,plan,cat,scope,prepare_only=False,display_mode='verbose')
        self.assertIn('Prudential region: INSIDE',out);self.assertNotIn('NATIVE_EXECUTION=BLOCKED',out)

    def test_user_case71_manual_load_is_admitted_not_reduced(self):
        cat=self.cat(self.history[71]['params'])
        ops={n:('trace_value_monitor_force' if n.startswith('S_') and (67<=int(n[2:])<=119 or 151<=int(n[2:])<=160) else 'combined') for n in cat['signals']}
        plan=self.plan(cat,ops,{n:'2' for n,op in ops.items() if op=='trace_value_monitor_force'},250)
        scope=general.eligibility(s05,plan,cat)
        self.assertEqual({k:scope['budget']['counts'][k] for k in prudential.LOAD},dict(trace=171,monitor=63,force=63,value=171))
        self.assertEqual(scope['mode'],'SEQUENTIAL_PHASES');self.assertGreater(scope['active_s'],20)
        self.assertEqual(plan['force_values'],{n:'2' for n in ops if ops[n]=='trace_value_monitor_force'})

    def test_new_inside_scenario_not_in_history_admitted(self):
        cat=self.cat(dict(N=5,M=5,P=5,SEED=55,FREQ=150,DURATION=22,CONST_VALUE=222))
        self.assertEqual(general.historical_settings(cat),[])
        plan=self.plan(cat,{'R_1':'combined','S_1':'value_monitor_force'},{'S_1':'2'})
        scope=general.eligibility(s05,plan,cat);self.assertEqual(scope['mode'],'SIMULTANEOUS_DISJOINT')
        with patch.object(flow,'select_signals',return_value=(plan,'concise')),patch.object(general,'launch') as launch:
            self.capture(flow.run_scenario,['1','p'],s05,cat['scenario_id'],self.runs)
        launch.assert_called_once_with(s05,self.runs,plan,cat,scope,prepare_only=True,display_mode='concise')

    def test_test_profile_is_exploratory_not_whitelist(self):
        cat=self.cat(dict(N=3,M=3,P=3,SEED=7,FREQ=80,DURATION=20,CONST_VALUE=10),'TEST')
        plan=self.plan(cat,{'S_1':'combined'});self.assertTrue(general.eligibility(s05,plan,cat)['budget']['feasible'])

    def test_outside_and_tamper_rejected(self):
        case=self.history[78];cat=self.cat(case['params'])
        with self.assertRaisesRegex(ValueError,'Outside'):
            general.eligibility(s05,case['plan'],cat)
        case=self.history[64];cat=self.cat(case['params']);bad=copy.deepcopy(case['plan']);bad['force_values'][next(iter(bad['force_values']))]='2'
        with self.assertRaisesRegex(ValueError,'tampered'):
            general.eligibility(s05,bad,cat)

    def test_original_duration_minimum_explicit_change(self):
        cat=self.cat(dict(N=2,M=1,P=2,SEED=9,FREQ=90,DURATION=3,CONST_VALUE=10))
        plan=self.plan(cat,{'R_1':'combined','S_1':'value_monitor_force'},{'S_1':'2'})
        self.assertFalse(plan['duration_sufficient'])
        with patch.object(flow,'select_signals',return_value=(plan,'concise')),patch.object(general,'launch') as launch:
            _,out=self.capture(flow.run_scenario,['1','y','p'],s05,cat['scenario_id'],self.runs)
        new_plan,new_cat=launch.call_args.args[2:4]
        self.assertEqual(new_cat['params'],dict(cat['params'],DURATION=15));self.assertEqual(new_plan['force_values'],plan['force_values'])
        self.assertEqual(new_plan['selected'],plan['selected']);self.assertIn('original scenario retained',out)
        self.assertEqual(s05.verify(cat['scenario_id'])['params'],cat['params'])

    def test_duration_change_cancel_preserves_original(self):
        cat=self.cat(dict(N=2,M=1,P=2,SEED=9,FREQ=90,DURATION=3,CONST_VALUE=10))
        plan=self.plan(cat,{'S_1':'force'},{'S_1':'2'})
        with patch.object(flow,'select_signals',return_value=(plan,'concise')),patch.object(general,'launch') as launch:
            self.capture(flow.run_scenario,['1','n'],s05,cat['scenario_id'],self.runs)
        launch.assert_not_called();self.assertEqual(len(s05.saved_scenarios()),1)

    def test_historical_case64_fast_selection_no_force_reentry(self):
        c=self.history[64];cat=self.cat(c['params']);scope=general.eligibility(s05,c['plan'],cat)
        with patch.object(flow,'select_signals',side_effect=AssertionError('manual selection forbidden')),patch.object(general,'launch') as launch:
            _,out=self.capture(flow.run_scenario,['1','1','p'],s05,cat['scenario_id'],self.runs)
        launch.assert_called_once_with(s05,self.runs,c['plan'],cat,scope,prepare_only=True,display_mode='concise')
        self.assertIn('TRACE=22, MONITOR=18, FORCE=36',out)

    def test_three_same_scenario_historical_choices(self):
        c=self.history[62];cat=self.cat(c['params']);self.assertEqual([x['case_id'] for x in general.historical_settings(cat)],[61,62,63])
        with patch.object(general,'launch') as launch:
            self.capture(flow.run_scenario,['1','2','p'],s05,cat['scenario_id'],self.runs)
        self.assertEqual(launch.call_args.args[2],c['plan'])

    def test_all_selection_one_operation(self):
        cat=self.cat(self.history[64]['params'])
        with patch.object(flow.guided,'select_unique_names',side_effect=AssertionError('one-by-one not needed')):
            (names,ops),_=self.capture(flow._select_operations,['45','y','y','5','y'],cat,quick=True)
        self.assertEqual(len(names),45);self.assertEqual(set(ops.values()),{'combined'})

    def test_early_review_manual_remains_available(self):
        cat=self.cat(self.history[64]['params']);ops={n:'combined' for n in cat['signals']}
        choice,out=self.capture(flow._general_before_force_values,['3'],cat,ops,500,self.history[64])
        self.assertEqual(choice,'3');self.assertIn('without a historical match',out)

    def test_cancel_does_not_launch(self):
        c=self.history[64];cat=self.cat(c['params'])
        with patch.object(general,'launch') as launch:
            self.capture(flow.run_scenario,['1','1','n'],s05,cat['scenario_id'],self.runs)
        launch.assert_not_called();self.assertEqual(list(self.runs.iterdir()),[])

    def test_value_only_no_udp_claim(self):
        cat=self.cat(dict(N=2,M=1,P=2,SEED=9,FREQ=90,DURATION=3,CONST_VALUE=10))
        plan=self.plan(cat,{'S_1':'value'});scope=general.eligibility(s05,plan,cat)
        self.assertEqual(scope['mode'],'SEQUENTIAL_PHASES')
        ctrl=dict(errors=[],force_ack_count=0,force_observed_count=0,unforce_ack_count=0,restored_count=0,
                  trace_status='UDP_NOT_FULLY_OBSERVED',monitor_status='UDP_NOT_FULLY_OBSERVED',baseline_observed={'S_1':11},events=[{'event':'FINAL_TCP_OWNERSHIP_VERIFIED'}])
        self.assertTrue(general.requested_observations_ok(ctrl,general._features(plan)))
        ctrl['errors']=['ownership'];self.assertFalse(general.requested_observations_ok(ctrl,general._features(plan)))

    def test_requested_trace_missing_not_success(self):
        cat=self.cat(dict(N=2,M=1,P=2,SEED=9,FREQ=90,DURATION=3,CONST_VALUE=10))
        plan=self.plan(cat,{'S_1':'trace'});ctrl=dict(errors=[],force_ack_count=0,force_observed_count=0,unforce_ack_count=0,restored_count=0,trace_status='UDP_NOT_FULLY_OBSERVED',baseline_observed={'S_1':11})
        self.assertFalse(general.requested_observations_ok(ctrl,general._features(plan)))

    def test_low_frequency_and_high_load_budget(self):
        cat=self.cat(dict(N=2,M=117,P=3,SEED=9,FREQ=1,DURATION=20,CONST_VALUE=10))
        ops={n:('trace_value_monitor_force' if n.startswith(('R_','S_')) else 'combined') for n in cat['signals']}
        plan=self.plan(cat,ops,{n:'2' for n in ops if ops[n]=='trace_value_monitor_force'})
        scope=general.eligibility(s05,plan,cat);self.assertEqual(scope['readback_s'],2.0)
        self.assertTrue(scope['budget']['feasible']);self.assertGreater(scope['active_s'],100)

    def test_native_local_terminal_gate_before_materialization(self):
        c=self.history[64];cat=self.cat(c['params']);scope=general.eligibility(s05,c['plan'],cat)
        with patch('s05_student_runtime._require_local_terminal',side_effect=ValueError('not local')):
            with self.assertRaisesRegex(ValueError,'not local'):
                general.launch(s05,self.runs,c['plan'],cat,scope,prepare_only=False)
        self.assertEqual(list(self.runs.iterdir()),[])

    def test_worker_command_prepare_flag_and_no_retry(self):
        c=self.history[64];cat=self.cat(c['params']);scope=general.eligibility(s05,c['plan'],cat)
        fake=unittest.mock.Mock();fake.wait.return_value=4
        with patch.object(general,'_registered_root',return_value=self.runs),patch.object(general.subprocess,'Popen',return_value=fake) as popen:
            result=general.launch(s05,self.runs,c['plan'],cat,scope,prepare_only=True)
        self.assertEqual(result,4);popen.assert_called_once();self.assertEqual(popen.call_args.args[0][-1],'--prepare-only')
        self.assertNotIn('MARTE_APP',popen.call_args.kwargs['env']);self.assertEqual(len(list(self.runs.iterdir())),1)

    def test_reused_controller_overlapping_manual_operations(self):
        import time
        import s05_exact33_native as native
        from test_s05_r0739_exact33_experiment import FakeWire
        cat=self.cat(self.history[64]['params'])
        ops={'Counter':'combined','S_11':'trace_value_monitor_force','S_12':'trace_value_monitor_force'}
        plan=self.plan(cat,ops,{'S_11':'2','S_12':'2'},250)
        ids={(r['source'],r['signal']):(r['canonical_candidate'],i) for i,r in enumerate(plan['selected'])}
        wire=FakeWire(plan,cat)
        control=native.experiment_protocol(plan,cat,wire,ids,lambda:True,lambda a,b:True,lambda:None,time.monotonic()+20,matrix_mode=True)
        self.assertTrue(general.requested_observations_ok(control,general._features(plan)))
        self.assertEqual(set(wire.unforced),{'S_11','S_12'});self.assertFalse(wire.current)
        self.assertEqual(len(wire.commands)+1+4*len(plan['force_values']),general.eligibility(s05,plan,cat)['budget']['tcp_command_count'])

    def test_reused_controller_ownership_loss_stops_mutation(self):
        import time
        import s05_exact33_native as native
        from test_s05_r0739_exact33_experiment import FakeWire
        cat=self.cat(self.history[64]['params']);plan=self.plan(cat,{'S_11':'trace_value_monitor_force'},{'S_11':'2'},250)
        ids={(r['source'],r['signal']):(r['canonical_candidate'],i) for i,r in enumerate(plan['selected'])}
        wire=FakeWire(plan,cat)
        control=native.experiment_protocol(plan,cat,wire,ids,lambda:False,lambda a,b:True,lambda:None,time.monotonic()+20,matrix_mode=True)
        self.assertFalse(general.requested_observations_ok(control,general._features(plan)));self.assertFalse(wire.touch)

    def _fake_orchestration(self, failure=None, functional='PASS', sequential=False, dynamic_status='PASS_BOUNDED_TRANSITIONS'):
        # Exercise the new orchestration itself with no real sockets/processes.
        import hashlib,json,socket
        from types import SimpleNamespace
        from unittest.mock import Mock
        import h4_i12_reuse as h4
        import s05_exact33_native as native
        import s05_active_runtime as rt
        cat=self.cat(self.history[64]['params'])
        plan=self.plan(cat,{'Counter':'combined','S_11':'trace_value_monitor_force' if sequential else 'value_monitor_force'},{'S_11':'2'})
        scope=general.eligibility(s05,plan,cat);work=self.root/'trial';work.mkdir();evidence=work/'evidence';evidence.mkdir();(work/'native_runs').mkdir()
        derived=work/'derived.marte';derived.write_bytes(b'fixture')
        (work/'results.sha256').write_text('0'*64+'  s05_output.bin\n')
        order=[];state={'alive':True};proc=Mock();proc.pid=123;proc.returncode=0
        proc.poll.side_effect=lambda:None if state['alive'] else 0
        proc.wait.side_effect=lambda **kw:state.update(alive=False) or 0
        tcp,udp=Mock(),Mock();sampler=Mock();sampler.write.return_value={}
        proof={'listener_inode':'1','accepted_inode':'2','leader_starttime':5}
        def discover(*a,**kw):
            order.append('discover');return SimpleNamespace(result={'complete':True},raw=b'fixture',chunks=['fixture'])
        def owner(*a,**kw):
            order.append('owner')
            if failure=='owner':raise h4.ProtocolError('owner denied')
            return proof
        ids={(r['source'],r['signal']):(r['canonical_candidate'],i) for i,r in enumerate(plan['selected'])}
        def mapping(*a,**kw):
            order.append('mapping');return ({} ,['missing']) if failure=='mapping' else (ids,[])
        def controller(*a,**kw):
            order.append('controller');self.assertTrue(kw['matrix_mode']);state['alive']=False
            self.assertIsInstance(kw['cycle_journal'],general.ForceCycleJournal)
            if sequential:
                self.assertIsNone(kw['simultaneous']);self.assertIsInstance(kw['continuous'],rt.ContinuousSequentialUDP)
            else:
                self.assertIsNotNone(kw['simultaneous']);self.assertIsNone(kw['continuous'])
            return dict(errors=[],force_ack_count=1,force_observed_count=1,unforce_ack_count=1,restored_count=1,
                        trace_status='TYPED_UDP_OBSERVED_ONLY',monitor_status='TYPED_UDP_OBSERVED_ONLY',
                        baseline_observed={'Counter':1,'S_11':222},events=[{'event':'FINAL_TCP_OWNERSHIP_VERIFIED'}])
        def closeout(*a,**kw):
            order.append('closeout');state['alive']=False;return {'status':'CLEAN' if not failure else 'RESIDUAL_SESSION_TERMINATED'}
        original=SimpleNamespace(preflight=Mock(),native_outputs=Mock(return_value=(work,{'FUNCTIONAL_BINARY_STATUS':functional,'SEMANTIC_BINARY_STATUS':'FAIL'})),
            physical=lambda p:p,sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest())
        api=dict(h4=h4,rt=rt,native=native,scenario=cat['scenario_id'],_other_marte_processes=lambda:[])
        modules={'s05_diag65_discovery':SimpleNamespace(run_discovery=discover),'s05_diag65_metrics':SimpleNamespace(ResourceSampler=Mock(return_value=sampler))}
        with patch.dict(sys.modules,modules),patch.object(socket,'socket',return_value=udp),patch.object(socket,'create_connection',return_value=tcp), \
             patch.object(general.subprocess,'Popen',return_value=proc),patch.object(h4,'i12_record_private_session',return_value={'pid':123}), \
             patch.object(h4,'i12_attest_force_tcp_owner',side_effect=owner),patch.object(h4,'i12_shutdown_and_audit_owned_session',side_effect=closeout), \
             patch.object(h4,'i12_tcp_and_udp_ports_clear',return_value=True),patch.object(native,'map_exact_forcing_and_passive',side_effect=mapping), \
             patch.object(native,'experiment_protocol',side_effect=controller),patch.object(rt,'ObservedProcess'),patch.object(rt,'H4Transport'), \
             patch.object(rt,'SimultaneousUDP'),patch.object(general,'validate_dynamic',return_value={'DYNAMIC_SEMANTIC_BINARY_STATUS':dynamic_status}),contextlib.redirect_stdout(io.StringIO()):
            rc=general._run(work,work,api,original,derived,evidence,plan,cat,scope,{},'concise')
        result=json.loads((evidence/'result.json').read_text());self.assertFalse(result['official_active_pass']);self.assertFalse(result['real_time_qualified'])
        self.assertIn('closeout',order);self.assertEqual(order[:2],['discover','owner']);self.assertTrue((evidence/'evidence.sha256').is_file())
        return rc,result,order

    def test_orchestration_owner_denied_no_controller(self):
        rc,result,order=self._fake_orchestration('owner');self.assertEqual(rc,4);self.assertFalse(result['discovery_trusted']);self.assertNotIn('controller',order);self.assertNotIn('mapping',order)

    def test_orchestration_mapping_denied_no_controller(self):
        rc,result,order=self._fake_orchestration('mapping');self.assertEqual(rc,4);self.assertIn('mapping',order);self.assertNotIn('controller',order)

    def test_orchestration_scientific_fail_not_success(self):
        rc,result,order=self._fake_orchestration(functional='FAIL');self.assertEqual(rc,4);self.assertIn('controller',order);self.assertEqual(result['scientific_validation']['FUNCTIONAL_BINARY_STATUS'],'FAIL')

    def test_orchestration_sequential_uses_continuous_receiver(self):
        rc,result,order=self._fake_orchestration(sequential=True);self.assertEqual(rc,0);self.assertIn('controller',order)

    def test_orchestration_semantic_fail_stays_visible(self):
        rc,result,order=self._fake_orchestration();self.assertEqual(rc,0);self.assertEqual(result['scientific_validation']['SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(result['status'],'EXPLORATORY_COMPLETE');self.assertEqual(result['dynamic_semantic_status'],'PASS_BOUNDED_TRANSITIONS')

    def test_dynamic_semantic_failure_is_nonzero_without_relabeling_original(self):
        rc,result,order=self._fake_orchestration(dynamic_status='FAIL');self.assertEqual(rc,4);self.assertEqual(result['dynamic_semantic_status'],'FAIL');self.assertEqual(result['scientific_validation']['SEMANTIC_BINARY_STATUS'],'FAIL')

    def test_missing_dynamic_semantics_is_nonzero(self):
        rc,result,order=self._fake_orchestration(dynamic_status='NOT_DEMONSTRATED');self.assertEqual(rc,4);self.assertEqual(result['dynamic_semantic_status'],'NOT_DEMONSTRATED')

if __name__=='__main__':unittest.main()
