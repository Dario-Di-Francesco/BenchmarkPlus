"""Offline synthetic FileWriter and journal tests; no sockets or MARTe2."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import time
import unittest
from unittest.mock import patch

import s05
import s05_binary_dag as bd
import s05_general_run as general
import s05_exact33_native as native
from s05_h4_selection import scenario_catalog, make_s05_plan
from s05_debug_active_session import ActiveError
from validate_s05_binary import validate, TYPE
from test_s05_r0739_exact33_experiment import FakeWire

PARAMS = dict(N=6,M=6,P=6,SEED=222,FREQ=120,DURATION=20,CONST_VALUE=222)


class CounterWire(FakeWire):
    def __init__(self, plan, catalog, bad_probe=None, fail_at=None):
        super().__init__(plan,catalog,fail_at)
        self.counter=100; self.probes=0; self.bad_probe=bad_probe
    def sendall(self, command):
        if command == ('VALUE '+bd.COUNTER_NAME+'\n').encode('ascii'):
            self.commands.append(command.decode().strip());self.probes+=1;self.counter+=4
            value='0' if self.probes==self.bad_probe else str(self.counter)
            self.out.extend([json.dumps(dict(Name=bd.COUNTER_NAME,Value=value,Elements=1,Truncated=False)),'OK VALUE'])
        else:
            super().sendall(command)


class BinaryDagTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        p=patch.object(s05,'SCENARIOS',self.root/'scenarios');p.start();self.addCleanup(p.stop)
        _,folder,self.info=s05.generate(PARAMS)
        self.cat=scenario_catalog(s05,folder.name,'MINIMAL')
        self.signals=self.info['writer_signals']; self.header=struct.pack('<I',len(self.signals))+b''.join(struct.pack('<H32sI',TYPE[r['type']][0],r['name'].encode('ascii'),1) for r in self.signals)
        self.record=struct.Struct('<'+''.join(TYPE[r['type']][1] for r in self.signals))
        self.path=self.root/'binary.bin'

    def plan(self, forces, include_all=True):
        ops={n:('trace_value_monitor_force' if n in forces else 'combined') for n in self.cat['signals'] if include_all or n in forces}
        return make_s05_plan(self.cat,{n:(self.cat['signals'][n]['data_source'],) for n in ops},ops,forces,250)

    def fixture(self, plan, *, corrupt=None, overlap=False, missing_restored=False):
        names=[r['signal'] for r in plan['selected'] if r['signal'] in plan['force_values']]
        sequence=[('FORCE',n) for n in names]+[('UNFORCE',n) for n in reversed(names)]
        journal=bd.ForceCycleJournal(plan,(bd.COUNTER_NAME,6)).evidence()
        actual={}; starts={}; stops={}
        for i,(kind,n) in enumerate(sequence):
            # Independent fixture: actual mutations are one cycle inside measured bracket.
            c=(259+(0 if overlap else 4*i)) if kind=='FORCE' else (600+(0 if overlap else 4*(i-len(names))))
            journal['events'].append(dict(kind=kind,signal=n,before_counter=c,after_counter=c+2,ack=True))
            actual.setdefault(c+1,[]).append((kind,n))
            (starts if kind=='FORCE' else stops)[n]=c+1
        # For overlapping same-cycle commands both probes may see exactly the same Counter.
        if overlap:
            for e in journal['events']:e['after_counter']=e['before_counter']
            actual={259:[('FORCE',n) for n in names],600:[('UNFORCE',n) for n in reversed(names)]}
        targets={n:dict(source=self.cat['signals'][n]['data_source'],baseline=self.cat['signals'][n]['expected'],requested=plan['force_values'][n],force_ack=True,unforce_ack=True,force_value_matches=True,restored_value_matches=True,observed_after_force=int(plan['force_values'][n]),observed_after_unforce=self.cat['signals'][n]['expected']) for n in names}
        control=dict(scenario=plan['scenario'],plan_sha256=plan['plan_sha256'],complete_observation=True,errors=[],force_targets=targets,events=[dict(event=k+'_ACK',signal=n) for k,n in sequence])
        count=journal['events'][-1]['after_counter'] if missing_restored else 850
        active={}
        with self.path.open('wb') as fp:
            fp.write(self.header)
            for c in range(1,count+1):
                for kind,n in actual.get(c,[]):
                    if kind=='FORCE':active[n]=int(plan['force_values'][n])
                    else:active.pop(n)
                # Independent construction from the original generator: propagate
                # each copy's actual input, with direct force precedence.
                values={r['name']:active.get(r['name'],r['value']) for r in self.info['roots']}
                for gam in self.info['copies']:
                    for target in gam['outputs']:
                        n=target['name']; values[n]=active.get(n,values[target['from_signal']])
                if corrupt and c==corrupt[0]: values[corrupt[1]]=corrupt[2]
                fp.write(self.record.pack(c,c*8333,8333,*(values[r['name']] for r in self.signals[3:])))
        original=validate(plan['scenario'],self.path)
        digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
        return original,journal,control,digest

    def dynamic(self,plan,fixture):
        o,j,c,h=fixture
        return bd.validate_dynamic(s05,plan,self.cat,self.path,o,j,c,h)

    def test_exact_42_force_first_original_mismatch_reproduced(self):
        plan=self.plan({r['name']:'2' for r in self.signals[3:]})
        f=self.fixture(plan);o=f[0]
        self.assertEqual((o['FUNCTIONAL_BINARY_STATUS'],o['SEMANTIC_BINARY_STATUS'],o['SIGNAL_NAME'],o['RECORD_INDEX'],o['BYTE_OFFSET'],o['EXPECTED'],o['OBSERVED']),('PASS','FAIL','R_1','259','91858','223','2.0'))
        before=copy.deepcopy(o);r=self.dynamic(plan,f)
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'PASS_BOUNDED_TRANSITIONS',r)
        self.assertEqual(r['checked_records'],850);self.assertEqual(r['checked_float_values'],850*42);self.assertGreater(r['stable_all_forced_records'],0);self.assertEqual(o,before)

    def test_29_force_downstream_s36_not_directly_forced(self):
        plan=self.plan({f'S_{i}':'222' if i==7 else '2' for i in range(7,36)})
        r=self.dynamic(plan,self.fixture(plan));self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'PASS_BOUNDED_TRANSITIONS',r)
        self.assertNotIn('S_36',r['mutation_windows'])

    def test_29_force_wrong_downstream_stable_rejected(self):
        plan=self.plan({f'S_{i}':'222' if i==7 else '2' for i in range(7,36)})
        r=self.dynamic(plan,self.fixture(plan,corrupt=(500,'S_36',224)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['signal'],'S_36');self.assertEqual(r['first_error']['expected'],[2])

    def test_unselected_downstream_still_validated_in_writer(self):
        plan=self.plan({'S_27':'2'},False)
        self.assertNotIn('S_36',{r['signal'] for r in plan['selected']})
        r=self.dynamic(plan,self.fixture(plan,corrupt=(500,'S_36',224)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['signal'],'S_36')

    def test_static_pass_does_not_excuse_missing_forced_effect_in_binary(self):
        plan=self.plan({'S_36':'2'});o,j,c,h=self.fixture(plan)
        # Replace every record with its baseline: the static validator passes,
        # but the independently measured FORCE interval must not.
        with self.path.open('wb') as fp:
            fp.write(self.header)
            for i in range(1,851):
                fp.write(self.record.pack(i,i*8333,8333,*(r['value'] for r in self.signals[3:])))
        o=validate(plan['scenario'],self.path);self.assertEqual(o['SEMANTIC_BINARY_STATUS'],'PASS')
        r=self.dynamic(plan,(o,j,c,hashlib.sha256(self.path.read_bytes()).hexdigest()))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['signal'],'S_36')

    def test_missing_stable_all_forced_record_never_pass(self):
        plan=self.plan({'S_36':'2'});o,j,c,h=self.fixture(plan)
        j['events'][0]['after_counter']=599
        j['events'][1]['before_counter']=600
        r=self.dynamic(plan,(o,j,c,h));self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED');self.assertEqual(r['stable_all_forced_records'],0)

    def test_pre_force_value_not_accepted_early(self):
        plan=self.plan({'R_1':'2'});r=self.dynamic(plan,self.fixture(plan,corrupt=(100,'R_1',2)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['expected'],[223])

    def test_post_restore_stale_force_rejected(self):
        plan=self.plan({'R_1':'2'});r=self.dynamic(plan,self.fixture(plan,corrupt=(700,'R_1',2)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['counter'],700)

    def test_wrong_transition_value_not_accepted(self):
        plan=self.plan({'R_1':'2'});r=self.dynamic(plan,self.fixture(plan,corrupt=(260,'R_1',999)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['expected'],[2,223])

    def test_different_direct_force_precedence_and_overlap(self):
        plan=self.plan({'S_27':'2','S_36':'5'});r=self.dynamic(plan,self.fixture(plan,overlap=True))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'PASS_BOUNDED_TRANSITIONS',r)
        r=self.dynamic(plan,self.fixture(plan,corrupt=(500,'S_36',2)))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['expected'],[5])

    def test_nonfinite_rejected(self):
        plan=self.plan({'R_1':'2'});r=self.dynamic(plan,self.fixture(plan,corrupt=(500,'R_1',float('nan'))))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'FAIL');self.assertEqual(r['first_error']['observed'],'nan')

    def test_missing_or_bad_journal_never_pass(self):
        plan=self.plan({'R_1':'2'});o,j,c,h=self.fixture(plan)
        for broken in (None,dict(j,events=[]),dict(j,plan_sha256='wrong'),dict(j,errors=['probe failed'])):
            self.assertEqual(self.dynamic(plan,(o,broken,c,h))['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')
        for key,value in (('before_counter',999),('after_counter',2),('ack',False)):
            broken=copy.deepcopy(j);broken['events'][0][key]=value
            self.assertEqual(self.dynamic(plan,(o,broken,c,h))['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')

    def test_missing_restore_evidence_or_record_coverage(self):
        plan=self.plan({'R_1':'2'});f=self.fixture(plan,missing_restored=True)
        self.assertEqual(self.dynamic(plan,f)['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')
        o,j,c,h=self.fixture(plan);c['force_targets']['R_1']['restored_value_matches']=False
        self.assertEqual(self.dynamic(plan,(o,j,c,h))['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')

    def test_original_functional_failure_and_digest_mismatch_block(self):
        plan=self.plan({'R_1':'2'});o,j,c,h=self.fixture(plan)
        self.assertEqual(self.dynamic(plan,(dict(o,FUNCTIONAL_BINARY_STATUS='FAIL'),j,c,h))['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')
        self.assertEqual(self.dynamic(plan,(o,j,c,'0'*64))['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_DEMONSTRATED')

    def test_no_force_original_remains_authoritative(self):
        plan=self.plan({});r=self.dynamic(plan,({},None,None,None))
        self.assertEqual(r['DYNAMIC_SEMANTIC_BINARY_STATUS'],'NOT_APPLICABLE_NO_FORCE');self.assertEqual(general.timing(plan,PARAMS)['counter_probe_count'],0)

    def protocol(self, bad_probe=None, fail_at=None):
        plan=self.plan({'S_27':'2','S_36':'5'},False)
        ids={(r['source'],r['signal']):(r['canonical_candidate'],i) for i,r in enumerate(plan['selected'])}
        wire=CounterWire(plan,self.cat,bad_probe,fail_at); journal=bd.ForceCycleJournal(plan,(bd.COUNTER_NAME,6))
        result=native.experiment_protocol(plan,self.cat,wire,ids,lambda:True,lambda a,b:True,lambda:None,time.monotonic()+20,matrix_mode=True,phase_reporting=True,cycle_journal=journal)
        return plan,wire,journal.evidence(),result

    def test_real_protocol_records_four_probes_per_force_and_budget(self):
        plan,wire,j,r=self.protocol()
        self.assertTrue(r['complete_observation']);self.assertEqual(wire.probes,8);self.assertFalse(wire.current);self.assertEqual(len(j['events']),4)
        self.assertEqual([(e['kind'],e['signal']) for e in j['events']], [('FORCE','S_27'),('FORCE','S_36'),('UNFORCE','S_36'),('UNFORCE','S_27')])
        scope=general.timing(plan,PARAMS);self.assertEqual(scope['counter_probe_count'],8);self.assertEqual(scope['budget']['tcp_command_count'],len(wire.commands)+1)
        for e in j['events']: self.assertTrue(e['ack']);self.assertLess(e['before_counter'],e['after_counter'])

    def test_probe_failure_before_force_prevents_mutation(self):
        _,w,j,r=self.protocol(bad_probe=1);self.assertFalse(w.touch);self.assertFalse(r['complete_observation']);self.assertTrue(j['errors'])

    def test_probe_failure_after_force_still_unforces(self):
        _,w,j,r=self.protocol(bad_probe=2);self.assertEqual(w.touch,['S_27']);self.assertEqual(w.unforced,['S_27']);self.assertFalse(w.current);self.assertTrue(j['errors']);self.assertFalse(r['complete_observation'])

    def test_probe_failure_before_unforce_does_not_skip_cleanup(self):
        _,w,j,r=self.protocol(bad_probe=5);self.assertEqual(w.unforced,['S_36','S_27']);self.assertFalse(w.current);self.assertEqual(r['restored_count'],2);self.assertTrue(j['errors'])

    def test_probe_failure_after_unforce_does_not_skip_other_cleanup(self):
        _,w,j,r=self.protocol(bad_probe=6);self.assertEqual(w.unforced,['S_36','S_27']);self.assertFalse(w.current);self.assertEqual(r['restored_count'],2);self.assertTrue(j['errors'])

    def test_force_ack_failure_keeps_recovery_and_no_new_force(self):
        _,w,j,r=self.protocol(fail_at='S_27');self.assertEqual(w.touch,['S_27']);self.assertEqual(w.unforced,['S_27']);self.assertFalse(r['complete_observation']);self.assertFalse(j['events'][0]['ack'])

    def test_counter_binding_does_not_modify_selection_or_guess_alias(self):
        self.assertEqual(bd.counter_binding([], {bd.COUNTER_KEY:(bd.COUNTER_NAME,6)}),(bd.COUNTER_NAME,6))
        with patch.object(bd,'resolve_discovery',return_value={bd.COUNTER_KEY:(bd.COUNTER_NAME,6)}) as resolver:
            ids={('DDB_2','S_27'):('fixture',18)}
            self.assertEqual(bd.counter_binding(['fixture'],ids),(bd.COUNTER_NAME,6));self.assertEqual(len(ids),1)
            self.assertEqual(resolver.call_args.args[1]['selected'][0]['type'],'uint32')
            with self.assertRaises(ActiveError):bd.counter_binding(['fixture'],{('DDB_2','S_27'):('fixture',6)})
        with self.assertRaises(ActiveError):bd.counter_binding([],{bd.COUNTER_KEY:('wrong',6)})

    def test_test_profile_display_alias_and_auxiliary_counter(self):
        import json
        from s05_active_bridge import resolve_discovery
        from s05_exact33_native import map_exact_forcing_and_passive
        item = dict(signal='R_1', source='DDB_0', type='float64', elements=1,
                    canonical_candidate='HelloWorldApp.Data.DDB_0.R_1')
        def row(name, id, dtype='float64'):
            return dict(name=name, id=id, type=dtype, elements=1, dimensions=0)
        rows = [row(item['canonical_candidate'], 1),
                row('HelloWorldApp.Functions.GAMDisplay.In.R_1', 1),
                row('HelloWorldApp.Data.Display.R_1', 2),
                row('HelloWorldApp.Functions.GAMDisplay.Out.R_1', 2),
                row(bd.COUNTER_NAME, 3, 'uint32'),
                row('HelloWorldApp.Functions.GAMDisplay.In.Counter', 3, 'uint32')]
        chunks = [json.dumps({'Signals': rows})]
        plan = dict(profile='TEST', selected=[item], force_values={'R_1':'2'})
        ids, missing = map_exact_forcing_and_passive(chunks, plan, matrix_mode=True)
        self.assertEqual(ids, {('DDB_0','R_1'):(item['canonical_candidate'],1)})
        self.assertEqual(missing, [])
        self.assertEqual(bd.counter_binding(chunks, ids, 'TEST'), (bd.COUNTER_NAME,3))
        with self.assertRaises(ActiveError): resolve_discovery(chunks, dict(plan, profile='MINIMAL'))
        with self.assertRaises(ActiveError): bd.counter_binding(chunks, ids, 'MINIMAL')
        for change in (dict(name='HelloWorldApp.Functions.GAMDisplay.Out.R_1'),
                       dict(name='HelloWorldApp.Functions.GAMDisplay.In.R_2'),
                       dict(type='uint32'), dict(elements=2), dict(dimensions=1)):
            bad = [dict(r) for r in rows]; bad[1].update(change)
            with self.assertRaises(ActiveError):
                resolve_discovery([json.dumps({'Signals':bad})], plan)
        display = dict(item,source='Display',canonical_candidate='HelloWorldApp.Data.Display.R_1')
        self.assertEqual(resolve_discovery(chunks,dict(plan,selected=[display])),
                         {('Display','R_1'):(display['canonical_candidate'],2)})
