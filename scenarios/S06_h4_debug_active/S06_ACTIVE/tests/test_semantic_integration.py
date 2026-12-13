"""Synthetic integration regression: no native runtime, network or measurements."""
import contextlib
import copy
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

APP=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(APP))
import s06_active_engine as engine
import s06_active_standalone as menu

PARAMS=dict(N=5,M=5,P=5,SEED=222,CONST_VALUE=222,FREQ=22,DURATION=20)
APPROVAL=dict(confirmation=engine.APPROVAL,campaign='S06_ACTIVE_20261126T120000Z_12345678',index=1,count=3)

def write(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n',encoding='ascii')

def seal(root,manifest,files):
    manifest.write_text(''.join(engine.digest(p)+'  '+p.relative_to(root).as_posix()+'\n' for p in sorted(files)),encoding='ascii')

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=engine.load_source()
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(prefix='S06_SEMANTIC_TEST_');self.addCleanup(self.t.cleanup)
        self.tmp=Path(self.t.name);self.runs=self.tmp/'runs';self.runs.mkdir(mode=0o700)
        self.s05=self.source['s05'];self.general=self.source['general'];self.names=self.source['names']
        p=patch.object(self.s05,'SCENARIOS',self.tmp/'scenarios');p.start();self.addCleanup(p.stop)
        p=patch.object(engine,'registered_root',return_value=self.runs);p.start();self.addCleanup(p.stop)
        self.label,self.identifier,self.info=self.names.create(self.s05,PARAMS,datetime.datetime(2026,11,26,12,0,0))
        self.label=self.label.name
    def make_plan(self,forces=None,ops=None,profile='MINIMAL'):
        from s05_h4_selection import scenario_catalog,make_s05_plan
        cat=scenario_catalog(self.s05,self.identifier,profile)
        forces={} if forces is None else forces
        ops=ops or {n:'trace_value_monitor_force' if n in forces else 'combined' for n in cat['signals']}
        return make_s05_plan(cat,{n:(cat['signals'][n]['data_source'],) for n in ops},ops,forces,500),cat
    def save(self,plan):
        from debug_active_menu import save_offline_plan
        return save_offline_plan(plan,self.runs)
    def plan_and_preflight(self,forces=None,ops=None):
        plan,cat=self.make_plan(forces,ops);path=self.save(plan)
        return plan,cat,path,engine.preflight(self.source,path,self.label)
    def test_s05_binding_and_named_plan(self):
        plan,cat,path,review=self.plan_and_preflight({'S_1':'2'})
        self.assertEqual(review['scenario_name'],self.label)
        self.assertEqual(review['scope']['budget']['command_gap_ms'],30)
        self.assertEqual(review['scope']['counter_probe_count'],4)
        self.assertGreater(review['scope']['native_s'],20)
        self.assertFalse(review['native_executed']);self.assertFalse(review['official_active_pass'])
        self.assertEqual(engine.checked_plan(self.source,path),(plan,cat))
    def test_plan_tampering(self):
        plan,cat,path,review=self.plan_and_preflight({'S_1':'2'});plan['force_values']['S_1']='3';write(path,plan)
        with self.assertRaises((ValueError,RuntimeError)):engine.preflight(self.source,path,self.label)
    def test_wrong_name(self):
        plan,cat,path,review=self.plan_and_preflight()
        with self.assertRaises((ValueError,engine.Stop)):engine.preflight(self.source,path,self.label.replace('_F22_','_F23_'))
    def test_no_force_and_disjoint_udp(self):
        _,_,_,review=self.plan_and_preflight(ops={'Counter':'trace','S_1':'monitor_value'})
        self.assertEqual(review['scope']['mode'],'SIMULTANEOUS_DISJOINT');self.assertEqual(review['scope']['counter_probe_count'],0)
    def test_selection_33_individual_preserved(self):
        _,cat=self.make_plan()
        answers=['33']+['']*33+['y']+['5']*3+['15']*30+['y']+['2']*30+['3']
        with patch('builtins.input',side_effect=answers),contextlib.redirect_stdout(io.StringIO()) as out:
            p=menu.select_signals(cat)
        self.assertEqual(len(p['selected']),33);self.assertEqual(len(p['force_values']),30)
        self.assertNotIn('same operation for every',out.getvalue());self.assertIn('Select signal 33 of 33',out.getvalue())
    def test_selection_test_profile_mixed(self):
        _,cat=self.make_plan(profile='TEST');names=list(cat['signals']); index=names.index('R_1')+1
        with patch('builtins.input',side_effect=['1',str(index),'y','15','y','2','3']),contextlib.redirect_stdout(io.StringIO()):
            p=menu.select_signals(cat)
        self.assertEqual(p['profile'],'TEST');self.assertEqual(p['force_values'],{'R_1':'2'})
    def test_menu_one_confirmation(self):
        p,c=self.make_plan({'S_1':'2'});answers=['y']
        with patch.object(menu,'select_scenario',return_value=(self.identifier,self.label,self.info)),patch.object(menu,'choose_purpose',return_value=('DEVELOPMENT',None)),patch.object(menu,'choose_profile',return_value='MINIMAL'),patch.object(menu,'select_signals',return_value=p),patch('builtins.input',side_effect=answers) as ask,patch.object(engine,'execute',return_value=0) as execute,contextlib.redirect_stdout(io.StringIO()):
            menu.run_simulation(self.source)
        self.assertEqual(ask.call_count,1);self.assertEqual(execute.call_args.args[4],3);self.assertEqual(execute.call_args.args[5],engine.APPROVAL)
    def test_menu_cancel_before_native(self):
        p,c=self.make_plan()
        with patch.object(menu,'select_scenario',return_value=(self.identifier,self.label,self.info)),patch.object(menu,'choose_purpose',return_value=('DEVELOPMENT',None)),patch.object(menu,'choose_profile',return_value='MINIMAL'),patch.object(menu,'select_signals',return_value=p),patch('builtins.input',return_value=''),patch.object(engine,'execute') as execute,contextlib.redirect_stdout(io.StringIO()):
            menu.run_simulation(self.source)
        execute.assert_not_called();self.assertEqual(list(self.runs.iterdir()),[])
    def test_grant_one_use(self):
        plan,_=self.make_plan();approval=dict(APPROVAL,plan_sha256=plan['plan_sha256']);raw=b'private request';g=self.general._s06_grant(approval,raw,plan)
        r,w=os.pipe();os.write(w,json.dumps(g).encode('ascii'));os.close(w)
        self.assertEqual(self.general._consume_s06_grant(r,raw,plan),g)
        with self.assertRaises(OSError):os.fstat(r)
    def test_grant_tampered_request(self):
        plan,_=self.make_plan();approval=dict(APPROVAL,plan_sha256=plan['plan_sha256']);g=self.general._s06_grant(approval,b'original',plan)
        r,w=os.pipe();os.write(w,json.dumps(g).encode('ascii'));os.close(w)
        with self.assertRaises(ValueError):self.general._consume_s06_grant(r,b'changed',plan)
    def test_grant_invalid_count(self):
        p,c=self.make_plan()
        for v in (0,11,True):
            with self.assertRaises(ValueError):self.general._s06_grant(dict(APPROVAL,count=v,plan_sha256=p['plan_sha256']),b'x',p)
    def test_grant_does_not_authorize_prepare(self):
        p,c=self.make_plan()
        with self.assertRaises(ValueError):self.general.launch(self.s05,self.runs,p,c,self.general.eligibility(self.s05,p,c),prepare_only=True,campaign_approval=dict(APPROVAL,plan_sha256=p['plan_sha256']))
    def test_inherited_pipe_missing_writer_fails_closed(self):
        p,c=self.make_plan();r,w=os.pipe()
        try:
            with self.assertRaises(OSError):self.general._consume_s06_grant(r,b'anything',p)
        finally:os.close(w)
    def test_six_exact_s05_stability_plans(self):
        from s05_h4_selection import scenario_catalog
        from s05_active_bridge import revalidate_plan
        for req in json.loads((APP/'fixtures/S05_STABILITY_REQUESTS.json').read_text()):
            _,folder,info=self.s05.generate(req['params']);plan=req['plan'];cat=revalidate_plan(self.s05,plan)
            self.assertEqual(folder.name,plan['scenario']);self.assertEqual(self.general.eligibility(self.s05,plan,cat),req['scope'])
    def test_prior_113_plan_reconstruction(self):
        from s05_h4_selection import scenario_catalog,make_s05_plan
        old=json.loads((APP/'fixtures/R1_1_12_113_SIGNAL_PLAN_ORIGINAL.json').read_text());params=dict(N=10,M=10,P=10,SEED=222,CONST_VALUE=222,FREQ=20,DURATION=20)
        _,folder,info=self.s05.generate(params);cat=scenario_catalog(self.s05,folder.name,old['profile'])
        plan=make_s05_plan(cat,{r['signal']:(r['source'],) for r in old['selected']},old['operations'],old['force_values'],old['monitor_period_ms'])
        self.assertEqual(plan['archived_config_sha256'],old['archived_config_sha256']);self.assertEqual(plan['selected'],old['selected']);self.assertEqual(plan['force_values'],old['force_values']);self.assertEqual(self.general.eligibility(self.s05,plan,cat)['counter_probe_count'],192)
    def fixture(self, forced=True, corrupt_counter=False, corrupt_value=False, known=False, bad_rc=False, campaign_approval=None):
        # Independent synthetic FileWriter data. This is never native evidence.
        from s05_debug_idle_adapter import prepare
        from s05_dag_oracle import build_phase_catalog
        from s05_binary_dag import ForceCycleJournal,COUNTER_NAME,validate_dynamic
        from validate_s05_binary import validate,TYPE
        plan,cat,path,request=self.plan_and_preflight({'S_1':'2'} if forced else {})
        approval=campaign_approval or dict(APPROVAL,plan_sha256=plan['plan_sha256'])
        work=self.names.allocate(self.runs,PARAMS,identifier=self.identifier);ev=work/'evidence';ev.mkdir();setup=ev/'setup';setup.mkdir();native=work/'native_runs';native.mkdir();run=native/('20261126_120000_'+self.identifier+'_MINIMAL_GENERAL');run.mkdir()
        prepare(self.identifier,'MINIMAL',str(setup));derived=setup/'configuration_debug_idle.marte'
        write(work/'request.json',dict(plan=plan,params=PARAMS,scope=request['scope'],display_mode='verbose',scenario_name=self.label))
        write(ev/'s06_campaign_grant.json',self.general._s06_grant(approval,(work/'request.json').read_bytes(),plan));write(ev/'plan.json',plan)
        scope=dict(schema='S05_GENERAL_PRIVATE_EXPLORATORY_1',**request['scope'],scenario=self.identifier,scenario_name=self.label,run_name=work.name,params=PARAMS,profile='MINIMAL',plan_sha256=plan['plan_sha256'],original_config_sha256=plan['archived_config_sha256'],derived_config_sha256=engine.digest(derived),official_active_pass=False,real_time_qualified=False)
        write(ev/'scope.json',scope);write(ev/'generated_scenario_info.json',self.info);_,oracle=build_phase_catalog(self.s05,plan,cat);write(ev/'dag_observation_oracle.json',oracle)
        signals=self.info['writer_signals'];binary=run/'s05_output.bin';rec=struct.Struct('<'+''.join(TYPE[r['type']][1] for r in signals));header=struct.pack('<I',len(signals))+b''.join(struct.pack('<H32sI',TYPE[r['type']][0],r['name'].encode('ascii'),1) for r in signals)
        with binary.open('xb') as f:
            f.write(header)
            for c in range(1,21):
                active={'S_1':2} if forced and 5<=c<15 else {}; values={r['name']:active.get(r['name'],r['value']) for r in self.info['roots']}
                for gam in self.info['copies']:
                    for target in gam['outputs']:
                        n=target['name'];values[n]=active.get(n,values[target['from_signal']])
                if corrupt_value and c==10:values['S_1']=999
                f.write(rec.pack(c+6 if corrupt_counter and c==10 else c,c*45454,45454,*(values[r['name']] for r in signals[3:])))
        journal=ForceCycleJournal(plan,(COUNTER_NAME,6)).evidence();n=int(forced);events=[];targets={}
        if forced:
            journal['events']=[dict(kind='FORCE',signal='S_1',before_counter=4,after_counter=6,ack=True),dict(kind='UNFORCE',signal='S_1',before_counter=14,after_counter=16,ack=True)]
            targets={'S_1':dict(source=cat['signals']['S_1']['data_source'],baseline=cat['signals']['S_1']['expected'],requested='2',force_ack=True,unforce_ack=True,force_value_matches=True,restored_value_matches=True,observed_after_force=2,observed_after_unforce=cat['signals']['S_1']['expected'])};events=[dict(event='FORCE_ACK',signal='S_1'),dict(event='UNFORCE_ACK',signal='S_1')]
            write(ev/'force_counter_journal.json',journal)
        control=dict(scenario=self.identifier,plan_sha256=plan['plan_sha256'],errors=[],complete_observation=True,force_targets=targets,events=events+[dict(event='FINAL_TCP_OWNERSHIP_VERIFIED')],force_ack_count=n,force_observed_count=n,unforce_ack_count=n,restored_count=n,trace_status='TYPED_UDP_OBSERVED_ONLY',monitor_status='TYPED_UDP_OBSERVED_ONLY' if forced else 'NOT_REQUESTED',baseline_observed={r['signal']:cat['signals'][r['signal']]['expected'] for r in plan['selected']})
        write(ev/'controller_result.json',control)
        (run/'configuration.marte').write_bytes(derived.read_bytes().replace(b'__MARTE_RUN_DIR__',str(run).encode('ascii')))
        lines=['[Information - RealTimeLoader.cpp:1]: Started application in state State1','[Information - MARTeApp.cpp:1]: Application starting','[Information - FileWriter.cpp:1]: Going to open file with name synthetic.bin','[Information - Bootstrap.cpp:1]: Application recieved SIGINT.','[Information - Bootstrap.cpp:1]: Application successfully stopped.','[NoError - MARTeApp.cpp:1]: Application terminated']
        if known:lines+=['[FatalError - RealTimeApplication.cpp:1]: Could not stop the RealTimeApplication. Was it ever started?','[FatalError - MemoryMapAsyncOutputBroker.cpp:1]: Could not Close the EventSem.','[OSError - EventSem.cpp:1]: Error: pthread_mutex_destroy()']
        (run/'run.log').write_text('\n'.join(lines)+'\n');(run/'command.txt').write_text('SYNTHETIC NO NATIVE EXECUTION\n');(run/'runner_summary.txt').write_text(f'Scenario: {self.identifier}_MINIMAL_GENERAL\nRequested duration: {scope["native_s"]} seconds\nRuntime configuration: {run}/configuration.marte\nExit code tee: 0\nExit code MARTe: 124\n')
        seal(run,run/'results.sha256',list(run.iterdir()))
        static=validate(self.identifier,binary);write(ev/'validation_original.json',static)
        dynamic=validate_dynamic(self.s05,plan,cat,binary,static,journal,control,engine.digest(binary)) if forced else None
        if forced:write(ev/'validation_dynamic.json',dynamic)
        report=dict(schema='S05_GENERAL_RESULT_1',status='EXPLORATORY_COMPLETE',errors=[],scenario=self.identifier,scenario_name=self.label,run_name=work.name,plan_sha256=plan['plan_sha256'],observation_mode=scope['mode'],native_started=True,discovery_trusted=True,native_evidence_closed=True,postrun_ports_clear=True,requested_observations_complete=True,official_active_pass=False,real_time_qualified=False,runner_returncode=0,postrun_foreign_processes=[],tcp_owner={'status':'OWNED_LOOPBACK_TCP_ESTABLISHED'},closeout=dict(status='CLEAN',ports_clear=True,remaining_pids=[],residual_pids_before_closeout=[]),control=control,native_run=str(run),scientific_validation=static,dynamic_semantic_status=dynamic['DYNAMIC_SEMANTIC_BINARY_STATUS'] if forced else 'NOT_APPLICABLE_NO_FORCE')
        if forced:report['dynamic_scientific_validation']=dynamic
        write(ev/'result.json',report);self.reseal(work)
        result=dict(launcher_rc=4 if bad_rc else 0,run_dir=str(work),interrupted=False,plan_sha256=plan['plan_sha256'],campaign=approval['campaign'],index=approval['index'],count=approval['count'])
        return work,result,request,plan,cat,approval
    def reseal(self,work):
        ev=work/'evidence';manifest=ev/'evidence.sha256';seal(work,manifest,[p for d in (ev,work/'native_runs') for p in d.rglob('*') if p.is_file() and p!=manifest])
    def test_full_sealed_semantic_reassessment(self):
        f=self.fixture();r=engine.evaluate_closeout(self.source,*f);self.assertEqual(r['assessed']['dynamic_semantic_status'],'PASS_BOUNDED_TRANSITIONS');self.assertFalse(r['assessed']['official_active_pass']);self.assertEqual(r['assessed']['original']['SEMANTIC_BINARY_STATUS'],'FAIL')
        out=self.tmp/'capture';out.mkdir();rows=engine.capture_run(f[0],out);self.assertIn('evidence/validation_dynamic.json',rows)
        self.assertEqual(engine.digest(out/'original_s05_evidence/evidence/force_counter_journal.json'),engine.digest(f[0]/'evidence/force_counter_journal.json'))
    def test_cross_python_generator_provenance(self):
        f=self.fixture(); ev=f[0]/'evidence/generated_scenario_info.json'
        info=json.loads(ev.read_text()); info['python_version']='3.10.12' if info['python_version']!='3.10.12' else '3.13.5'
        write(ev,info);self.reseal(f[0]);r=engine.evaluate_closeout(self.source,*f)
        self.assertEqual(r['generator_python_versions']['generated'],info['python_version'])
        self.assertEqual(r['generator_python_versions']['archived'],self.info['python_version'])
        self.assertFalse(r['assessed']['official_active_pass'])
        for key,value in [('config_sha256','0'*64),('python_version',None),('nominal_period_us',True)]:
            bad=dict(info);bad[key]=value;write(ev,bad);self.reseal(f[0])
            with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*f)
    def test_unforced_static_pass(self):
        r=engine.evaluate_closeout(self.source,*self.fixture(forced=False));self.assertEqual(r['assessed']['dynamic_semantic_status'],'NOT_APPLICABLE_NO_FORCE')
    def test_known_shutdown_is_not_official_pass(self):
        r=engine.evaluate_closeout(self.source,*self.fixture(known=True));self.assertTrue(r['known_shutdown_anomaly']);self.assertEqual(r['official_s05_verdict'],'NOT_ISSUED_EXPLORATORY')
    def test_counter_failure_blocks_even_if_controller_complete(self):
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*self.fixture(corrupt_counter=True))
    def test_semantic_value_failure_blocks(self):
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*self.fixture(corrupt_value=True))
    def test_nonzero_producer_cannot_be_promoted(self):
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*self.fixture(bad_rc=True))
    def test_evidence_mutation_blocks(self):
        f=self.fixture();(f[0]/'evidence/validation_dynamic.json').write_text('{}')
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*f)
    def test_resealed_wrong_grant_blocks(self):
        f=self.fixture();path=f[0]/'evidence/s06_campaign_grant.json';obj=json.loads(path.read_text());obj['index']=2;write(path,obj);self.reseal(f[0])
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*f)
    def test_resealed_missing_restore_blocks(self):
        f=self.fixture();ev=f[0]/'evidence';obj=json.loads((ev/'result.json').read_text());obj['control']['restored_count']=0;write(ev/'result.json',obj);write(ev/'controller_result.json',obj['control']);self.reseal(f[0])
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*f)
    def test_unlisted_file_blocks(self):
        f=self.fixture();(f[0]/'evidence/unlisted.txt').write_text('synthetic')
        with self.assertRaises(engine.Stop):engine.sealed_members(f[0])
    def test_unknown_shutdown_error_blocks(self):
        f=self.fixture();run=next((f[0]/'native_runs').iterdir());(run/'run.log').write_text((run/'run.log').read_text()+'[FatalError - Unknown.cpp:1]: unexpected\n');seal(run,run/'results.sha256',[p for p in run.iterdir() if p.name!='results.sha256']);self.reseal(f[0])
        with self.assertRaises(engine.Stop):engine.evaluate_closeout(self.source,*f)
    def test_campaign_stops_first_nonzero(self):
        plan,cat,path,pre=self.plan_and_preflight()
        source=dict(self.source);called=[]
        def fake(*args,**kwargs):
            approval=kwargs['campaign_approval'];called.append(approval);work=self.names.allocate(self.runs,PARAMS,identifier=self.identifier)
            return dict(launcher_rc=4,run_dir=str(work),interrupted=False,plan_sha256=plan['plan_sha256'],campaign=approval['campaign'],index=approval['index'],count=approval['count'])
        source['launch']=fake
        with patch.dict(os.environ,{'S06_ACTIVE_NATIVE_GO':'YES'}),patch.object(engine,'verify_native_host_environment'),patch.object(source['assets'],'_require_local_terminal'),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            rc=engine.execute(source,path,pre,'DEVELOPMENT',3,engine.APPROVAL,'CONCISE')
        self.assertEqual(rc,20);self.assertEqual(len(called),1)
        folder=next(p for p in (self.runs/engine.NAMESPACE).iterdir() if p.is_dir());result=json.loads((folder/'final_summary.json').read_text());self.assertEqual(result['functional_accepted_runs'],0);self.assertEqual(result['official_s05_passes'],0);self.assertEqual(result['status'],'ABORTED')
    def test_campaign_no_go(self):
        with patch.dict(os.environ,{'S06_ACTIVE_NATIVE_GO':'NO'}):
            with self.assertRaises(engine.Stop):engine.execute(self.source,None,{},'DEVELOPMENT',3,engine.APPROVAL)
    def test_unexpected_results_delta(self):
        p,c,path,pre=self.plan_and_preflight();before=engine.snapshot(self.runs);work=self.names.allocate(self.runs,PARAMS,identifier=self.identifier);(self.runs/'extra').mkdir();
        with self.assertRaises(engine.Stop):engine.verify_delta(self.runs,before,engine.snapshot(self.runs),{'run_dir':str(work)},self.source,pre)

    def test_real_parent_handoff_with_injected_child(self):
        plan,cat=self.make_plan({'S_1':'2'});scope=self.general.eligibility(self.s05,plan,cat)
        approval=dict(APPROVAL,plan_sha256=plan['plan_sha256']);seen=[]
        def child(command,*,cwd,env,pass_fds):
            self.assertEqual(command[-2],'--s06-campaign-fd');self.assertEqual(pass_fds,(int(command[-1]),))
            grant=self.general._consume_s06_grant(os.dup(pass_fds[0]),(cwd/'request.json').read_bytes(),plan)
            self.assertEqual(grant['plan_sha256'],plan['plan_sha256']);self.assertNotIn('S06_ACTIVE_NATIVE_GO',env);seen.append(grant)
            return Mock(wait=Mock(return_value=0))
        with patch.object(self.general,'_registered_root',return_value=self.runs),patch.object(self.source['assets'],'_require_local_terminal'),patch.object(self.general.subprocess,'Popen',side_effect=child),contextlib.redirect_stdout(io.StringIO()):
            result=self.general.launch(self.s05,self.runs,plan,cat,scope,prepare_only=False,scenario_name=self.label,campaign_approval=approval)
        self.assertEqual(result['launcher_rc'],0);self.assertEqual(len(seen),1);self.assertEqual(result['index'],1)
    def run_synthetic_campaign(self,purpose,count,fail_at=None):
        from s06_active_display import verify_history_manifest
        plan,cat,path,pre=self.plan_and_preflight({'S_1':'2'})
        source=dict(self.source);calls=[]
        def fake(*args,**kwargs):
            approval=kwargs['campaign_approval'];calls.append(approval['index'])
            f=self.fixture(known=True,bad_rc=approval['index']==fail_at,campaign_approval=approval)
            return f[1]
        source['launch']=fake
        with patch.dict(os.environ,{'S06_ACTIVE_NATIVE_GO':'YES'}),patch.object(engine,'verify_native_host_environment'),patch.object(source['assets'],'_require_local_terminal'),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            rc=engine.execute(source,path,pre,purpose,count,engine.APPROVAL,'CONCISE')
        folder=next(p for p in (self.runs/engine.NAMESPACE).iterdir() if p.is_dir());report=json.loads((folder/'final_summary.json').read_text());verify_history_manifest(folder)
        self.assertEqual(report['official_s05_passes'],0);self.assertFalse(report['rt_qualified'])
        if fail_at:
            self.assertEqual(rc,20);self.assertEqual(report['status'],'ABORTED');self.assertEqual(report['functional_accepted_runs'],fail_at-1);self.assertEqual(calls,list(range(1,fail_at+1)))
        else:
            self.assertEqual(rc,0);self.assertEqual(report['status'],'COMPLETED');self.assertEqual(report['functional_accepted_runs'],count);self.assertEqual(calls,list(range(1,count+1)))
    def test_synthetic_development_three_runs(self):self.run_synthetic_campaign('DEVELOPMENT',3)
    def test_synthetic_acceptance_ten_runs(self):self.run_synthetic_campaign('ACCEPTANCE',10)
    def test_synthetic_second_run_failure_stops(self):self.run_synthetic_campaign('DEVELOPMENT',3,2)

if __name__=='__main__':unittest.main()
