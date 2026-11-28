"""DAG-aware Debug observations: synthetic packets and injected transport only."""
import copy
import json
from pathlib import Path
import random
import struct
import sys
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'suite/scenarios/S05_academic')]
import s05
import s05_active_runtime as rt
import s05_exact33_native as native
import s05_general_run as general
import s05_h4_udp as udp
from s05_dag_oracle import build_phase_catalog
from s05_debug_active_session import ActiveError
from s05_h4_selection import scenario_catalog, make_s05_plan
from test_s05_r0739_exact33_experiment import FakeWire

PARAMS = dict(N=6, M=6, P=6, SEED=222, CONST_VALUE=222, FREQ=120, DURATION=20)


def frame(ids, values):
    entries = []
    for key, sid in ids.items():
        value = values[key[1]]
        data = struct.pack('<I', value) if key[1] in ('Counter','Time','State1_Thread1_CycleTime') else struct.pack('<d', value)
        entries.append(udp.ENTRY.pack(sid, 567, len(data)) + data)
    return udp.HEADER.pack(udp.MAGIC, 321, 456, len(entries)) + b''.join(entries)


class DagOracleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        ctx = patch.object(s05, 'SCENARIOS', self.tmp/'scenarios'); ctx.start(); self.addCleanup(ctx.stop)
        self.cat = self.catalog(PARAMS)

    def catalog(self, params, profile='MINIMAL'):
        _, folder, _ = s05.generate(params)
        return scenario_catalog(s05, folder.name, profile)

    def plan(self, ops, forces=None, cat=None):
        cat = self.cat if cat is None else cat
        return make_s05_plan(cat, {n:(cat['signals'][n]['data_source'],) for n in ops}, ops, forces, 250)

    def user_plan(self):
        ops = {n: ('trace_value_monitor_force' if n.startswith('S_') and 7 <= int(n[2:]) <= 35 else 'combined') for n in self.cat['signals']}
        return self.plan(ops, {n: '222' if n=='S_7' else '2' for n,v in ops.items() if v=='trace_value_monitor_force'})

    def ids(self, plan):
        return {(r['source'],r['signal']):(r['canonical_candidate'],i+1) for i,r in enumerate(plan['selected'])}

    def vals(self, cat):
        return {n: (r['expected'] if r['expected'] is not None else 10) for n,r in cat['signals'].items()}

    def test_exact_reported_plan_s36_propagates_only_indirect_change(self):
        plan = self.user_plan(); old = copy.deepcopy(self.cat); before = copy.deepcopy(plan)
        phase, proof = build_phase_catalog(s05, plan, self.cat)
        self.assertEqual(plan['scenario'], 'S05_996bf5192a13')
        self.assertEqual(plan['plan_sha256'], 'd5a4c24d644615dfa57876c7f35ac971f593ad5c564927bf831d5e2298b3d5f4')
        self.assertEqual(proof['signals']['S_36'], dict(source='DDB_1',parent='S_27',baseline=224,force_origin='S_27',expected_while_forced=2,expected_after_unforce=224,directly_forced=False,selected=True))
        self.assertEqual({n for n,r in proof['signals'].items() if not r['directly_forced'] and r['baseline']!=r['expected_while_forced']}, {'S_36'})
        self.assertEqual(phase['signals']['S_36']['expected'], 2)
        self.assertEqual(self.cat, old); self.assertEqual(plan, before)
        self.assertEqual(phase['signals']['Counter']['expected'], None)

    def test_synthetic_actual_plan_correct_udp_and_old_oracle_rejects(self):
        plan = self.user_plan(); phase, _ = build_phase_catalog(s05, plan, self.cat)
        ids = {k:v[1] for k,v in self.ids(plan).items()}
        forced = {k:plan['force_values'][k[1]] for k in ids if k[1] in plan['force_values']}
        data = frame(ids, self.vals(phase))
        with self.assertRaisesRegex(ActiveError, r'DDB_1/S_36; expected=224; observed=2\.0'):
            udp.decode_s05_udp(data, ids, self.cat, plan, forced)
        out = udp.decode_s05_udp(data, ids, phase, plan, forced)
        self.assertEqual(out['observed_pairs'],45); self.assertEqual(out['values'][('DDB_1','S_36')], (2.0,))
        self.assertFalse(out['scientific_pass_claimed'])

    def test_true_mismatch_rejected_with_identity_and_values(self):
        plan = self.user_plan(); phase, _ = build_phase_catalog(s05, plan, self.cat)
        ids = {k:v[1] for k,v in self.ids(plan).items()}; values = self.vals(phase)
        values['S_36'] = 224
        with self.assertRaisesRegex(ActiveError, r'DDB_1/S_36; expected=2; observed=224\.0; signal_id=\d+; sequence=321; sample_timestamp=567'):
            udp.decode_s05_udp(frame(ids, values), ids, phase, plan)

    def test_unobserved_intermediate_transitive_and_direct_override(self):
        model = s05.make_model(PARAMS)
        parents = {o['name']:o['from_signal'] for o in model['outputs']}
        end = next(n for n,p in parents.items() if p in parents and parents[p] in parents)
        mid = parents[end]; ancestor = parents[mid]
        plan = self.plan({ancestor:'force',end:'trace'}, {ancestor:'0'})
        phase, ev = build_phase_catalog(s05, plan, self.cat)
        self.assertEqual(phase['signals'][end]['expected'],0)
        self.assertEqual(ev['signals'][end]['force_origin'],ancestor)
        self.assertFalse(ev['signals'][mid]['selected'])
        plan = self.plan({ancestor:'force',mid:'force',end:'trace'}, {ancestor:'0',mid:'-7'})
        phase, ev = build_phase_catalog(s05, plan, self.cat)
        self.assertEqual(phase['signals'][end]['expected'],-7);self.assertEqual(ev['signals'][end]['force_origin'],mid)
        self.assertEqual(phase['signals'][ancestor]['expected'],0)

    def test_no_force_and_timer_only(self):
        for names in (list(self.cat['signals']),['Counter']):
            plan=self.plan({n:'trace' for n in names});phase, proof=build_phase_catalog(s05,plan,self.cat)
            self.assertEqual(phase,self.cat);self.assertIsNot(phase['signals'],self.cat['signals'])
            self.assertTrue(all(r['force_origin'] is None for r in proof['signals'].values()))

    def test_wrong_identity_and_catalog_fail_closed(self):
        plan=self.user_plan(); bad=copy.deepcopy(self.cat);bad['signals']['S_36']['expected']=2
        with self.assertRaisesRegex(ActiveError,'baseline/type mismatch'):build_phase_catalog(s05,plan,bad)
        bad=copy.deepcopy(self.cat);bad['archived_config_sha256']='0'*64
        with self.assertRaisesRegex(ActiveError,'identity mismatch'):build_phase_catalog(s05,plan,bad)
        bad=copy.deepcopy(plan);bad['force_values']['Counter']='2'
        with self.assertRaisesRegex(ActiveError,'FORCE targets'):build_phase_catalog(s05,bad,self.cat)
        bad=copy.deepcopy(plan);bad['selected'][0]['source']='FileWriter'
        with self.assertRaisesRegex(ActiveError,'unique authenticated'):build_phase_catalog(s05,bad,self.cat)

    def test_historical_compatible_and_test_profile(self):
        import s05_prudential as prudential
        for c in prudential.load_catalog():
            if c['case_id'] not in (61,62,63,64,71) or c['attempt']!='original':continue
            cat=self.catalog(c['params'],c['profile'])
            phase,ev=build_phase_catalog(s05,c['plan'],cat)
            self.assertEqual(ev['plan_sha256'],c['plan']['plan_sha256'])
            for n,v in c['plan']['force_values'].items():self.assertEqual(phase['signals'][n]['expected'],int(v))
        cat=self.catalog(PARAMS,'TEST');plan=self.plan({'S_27':'force','S_36':'monitor'},{'S_27':'2'},cat)
        phase,_=build_phase_catalog(s05,plan,cat);self.assertEqual(phase['signals']['S_36']['expected'],2)

    def test_randomized_nearest_forced_ancestor_oracle(self):
        rng=random.Random(73829)
        for seed in range(25):
            params=dict(PARAMS,SEED=seed,M=9,P=4,N=5)
            cat=self.catalog(params);model=s05.make_model(params)
            parents={r['name']:r['from_signal'] for r in model['outputs']}
            floats=[n for n,r in cat['signals'].items() if r['type']=='float64']
            targets=rng.sample(floats,rng.randint(1,12));forces={n:str(-i) for i,n in enumerate(targets)}
            plan=self.plan({n:('trace_force' if n in forces else 'trace') for n in floats},forces,cat)
            phase,proof=build_phase_catalog(s05,plan,cat)
            for name in floats:
                cursor=name
                while cursor not in forces and cursor in parents:cursor=parents[cursor]
                expected=int(forces[cursor]) if cursor in forces else cat['signals'][name]['expected']
                self.assertEqual(phase['signals'][name]['expected'],expected,(seed,name))
                self.assertEqual(proof['signals'][name]['force_origin'],cursor if cursor in forces else None)

    def test_sequential_receiver_and_first_rejected_packet(self):
        plan=self.plan({'S_27':'force','S_36':'trace'},{'S_27':'2'});phase,_=build_phase_catalog(s05,plan,self.cat)
        ids={('DDB_1','S_36'):17};forced={('DDB_2','S_27'):'2'}
        sock=Mock();sock.recvfrom.return_value=(frame(ids,{'S_36':2}),('127.0.0.1',8081));rejected=[]
        self.assertTrue(rt.receive_typed_phase(sock,plan,phase,ids,forced,on_rejected=rejected.append));self.assertEqual(rejected,[])
        packet=frame(ids,{'S_36':224});sock.recvfrom.return_value=(packet,('127.0.0.1',8081))
        with self.assertRaisesRegex(ActiveError,'expected=2; observed=224.0'):
            rt.receive_typed_phase(sock,plan,phase,ids,forced,on_rejected=rejected.append)
        self.assertEqual(rejected[0]['packet_hex'],packet.hex());self.assertEqual(len(rejected),1)

    def test_simultaneous_observer_checks_downstream_in_both_groups(self):
        plan=self.plan({'R_1':'force','S_27':'trace','S_36':'monitor','S_7':'force'},{'R_1':'-9','S_7':'0'})
        phase,_=build_phase_catalog(s05,plan,self.cat)
        ids={k:v[1] for k,v in self.ids(plan).items()};sets=general._features(plan)
        forced={k:plan['force_values'][k[1]] for k in sets['force']};sock=Mock()
        both=rt.SimultaneousUDP(sock,plan,phase,ids,forced,sets['trace'],sets['monitor'])
        both.start_time=both.window_start=time.monotonic();both.window_end=both.window_start+5
        def receive(_):
            both.stop.set()
            return frame(both.ids,self.vals(phase)),('127.0.0.1',8081)
        sock.recvfrom.side_effect=receive;both._receive()
        self.assertIsNone(both.error);self.assertEqual(both.frames,1);self.assertEqual(set(both.counts.values()),{1})
        self.assertTrue(all(r['frames']==1 for r in both.evidence()['signals']))

    def test_full_injected_controller_accepts_propagation_and_restores(self):
        plan=self.user_plan();phase,_=build_phase_catalog(s05,plan,self.cat);ids=self.ids(plan);wire=FakeWire(plan,self.cat)
        phases=[]
        def observe(active,forced):
            if not active:return False
            phases.append(set(active));sock=Mock();sock.recvfrom.return_value=(frame(active,self.vals(phase)),('127.0.0.1',8081))
            return rt.receive_typed_phase(sock,plan,phase,active,forced)
        res=native.experiment_protocol(plan,self.cat,wire,ids,lambda:True,observe,lambda:None,time.monotonic()+20,matrix_mode=True,phase_reporting=True)
        self.assertEqual([len(p) for p in phases],[45,29]);self.assertTrue(general.requested_observations_ok(res,general._features(plan)))
        self.assertEqual(res['restored_count'],29);self.assertFalse(wire.current);self.assertTrue(res['complete_observation'])
        self.assertEqual(res['official_active_verdict'],'NOT_ISSUED_EXPLORATORY')

    def test_full_injected_controller_rejects_and_closes_without_retry(self):
        plan=self.user_plan();phase,_=build_phase_catalog(s05,plan,self.cat);ids=self.ids(plan);wire=FakeWire(plan,self.cat)
        calls=[]
        def observe(active,forced):
            calls.append(active);sock=Mock();values=self.vals(phase);values['S_36']=224
            sock.recvfrom.return_value=(frame(active,values),('127.0.0.1',8081))
            return rt.receive_typed_phase(sock,plan,phase,active,forced)
        res=native.experiment_protocol(plan,self.cat,wire,ids,lambda:True,observe,lambda:None,time.monotonic()+20,matrix_mode=True,phase_reporting=True)
        self.assertEqual(len(calls),1);self.assertEqual(res['trace_status'],'UDP_REJECTED');self.assertEqual(res['monitor_status'],'NOT_ATTEMPTED')
        self.assertEqual(sum(e['event']=='TRACE_ACK' for e in res['events']),45);self.assertEqual(sum(e['event']=='TRACE_OFF_ACK' for e in res['events']),45)
        self.assertEqual(res['restored_count'],29);self.assertFalse(wire.current);self.assertFalse(res['complete_observation']);self.assertIn('DDB_1/S_36',res['errors'][0])

    def test_not_requested_distinguished_from_not_attempted(self):
        plan=self.plan({'S_36':'trace'});ids=self.ids(plan);wire=FakeWire(plan,self.cat)
        res=native.experiment_protocol(plan,self.cat,wire,ids,lambda:True,lambda active,_:bool(active),lambda:None,time.monotonic()+20,matrix_mode=True,phase_reporting=True)
        self.assertEqual(res['monitor_status'],'NOT_REQUESTED');self.assertEqual(res['trace_status'],'TYPED_UDP_OBSERVED_ONLY');self.assertTrue(res['complete_observation'])

if __name__=='__main__':unittest.main()
