"""Advisory geometry, historical identity and menu integration; no native IO."""
import contextlib
import copy
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'suite/scenarios/S05_academic')]
import s05
import s05_prudential as p
import s05_student_flow as flow
from s05_h4_selection import scenario_catalog, make_s05_plan


class PrudentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = p.load_catalog()

    def case(self, number, attempt='original'):
        return next(c for c in self.cases if c['case_id'] == number and c['attempt'] == attempt)

    def request(self, number, attempt='original', protocol=None, **kw):
        c = self.case(number, attempt)
        return p.make_request(c['params'], c['plan'], protocol or c['protocol_id'],
                              readback_ms=kw.get('readback_ms', c['readback_ms']))

    def test_exact_geometry_and_boundary(self):
        self.assertEqual(p.geometry(21,200)['limit_hz'], Fraction(32201,180))
        self.assertTrue(p.geometry(7,186)['inside'])
        self.assertFalse(p.geometry(7,187)['inside'])
        self.assertTrue(p.geometry(358,1)['inside'])
        self.assertFalse(p.geometry(359,1)['inside'])
        self.assertEqual(Fraction(3799,20)-Fraction(199,378)*Fraction(3591,10), Fraction(9,10))
        # No integral exact boundary equality: lhs is divisible by 10, rhs is not.
        for s in range(7, 401):
            for f in (1, 22, 77, 120, 200, 1000):
                self.assertEqual(p.geometry(s,f)['inside'], 3780*f+1990*s<=718011)

    def test_invalid_coordinates_and_generator_constraints(self):
        for s, f in ((1,1),(5,100),(7,0),(7,1.0),(True,1),(7,True),(7,1000001)):
            with self.assertRaises(ValueError): p.geometry(s,f)
        for update in ({'N':1},{'M':0},{'P':1},{'N':1000},{'CONST_VALUE':-1}):
            with self.assertRaises(ValueError): p.scenario_geometry({**self.case(72)['params'],**update})
        self.assertEqual(p.scenario_geometry(self.case(72)['params'])['signals'],7)

    def test_catalog_census_and_original_classifications(self):
        self.assertEqual(len(self.cases),25)
        self.assertEqual(len({c['case_id'] for c in self.cases}),24)
        self.assertEqual(sum(c['classification']=='EXPLORATORY_FUNCTIONAL_PASS' for c in self.cases),13)
        self.assertEqual(sum(c['classification']=='FUNCTIONAL_FAIL_DEBUG_COMPLETE' for c in self.cases),7)
        self.assertEqual(sum(c['classification'].startswith('STOP') for c in self.cases),5)
        self.assertEqual({c['attempt'] for c in self.cases if c['case_id']==68},{'T1','T2'})
        for c in self.cases:
            self.assertEqual(p.scenario_geometry(c['params'])['inside'],c['inside_proposed_region'])
            self.assertEqual(p.scenario_geometry(c['params'])['signals'],c['signals'])
            self.assertEqual(c['plan']['plan_sha256'],c['plan_sha256'])
            self.assertFalse(c['rt_qualified']);self.assertFalse(c['official_active_pass'])
        self.assertEqual([c['case_id'] for c in self.cases if p._positive_candidate(c)], [61,62,63,64,71])
        for n in (66,67):
            self.assertEqual(self.case(n)['evidence_level'],'EXTRACT_ONLY_RAW_EXTERNAL')
            self.assertFalse(self.case(n)['raw_evidence_verified'])
        self.assertEqual(sum(c['first_error']=='COUNTER_SEQUENCE_MISMATCH' for c in self.cases if 73<=c['case_id']<=79),5)
        self.assertEqual(self.case(76)['first_error'],'COUNTER_INITIAL_MISMATCH')

    def test_case78_recommends_case71_with_complete_identity(self):
        request=self.request(78)
        result=p.assess(request,self.cases)
        self.assertEqual(result['geometry_status'],'OUTSIDE_PRUDENTIAL_MODEL')
        self.assertEqual(result['evidence_status'],'OBSERVED_FAIL_OR_STOP')
        c=result['recommendation']
        self.assertEqual(c['case_id'],71)
        self.assertAlmostEqual(float(p.distance_squared(request,c))**.5,0.632852,places=6)
        self.assertEqual(c['semantic_status'],'FAIL')
        self.assertEqual(c['params']['FREQ'],77)
        self.assertFalse(result['native_execution_authorized'])
        self.assertNotEqual(c['plan_sha256'],request['plan']['plan_sha256'])

    def test_hard_requirements_and_no_projection(self):
        request=self.request(78)
        for kw in ({'required_params':{'signals':201}}, {'required_params':{'P':9}},
                   {'minimum_load':{'trace':34}},
                   {'required_selections':{('DDB_0','R_999'):('value',None)}}):
            self.assertIsNone(p.recommend(request,self.cases,**kw))
        with self.assertRaises(ValueError):p.recommend(request,self.cases,minimum_load={'trace':-1})
        with self.assertRaises(ValueError):p.recommend(request,self.cases,required_params={'unknown':1})

    def test_inside_stop_is_not_positive(self):
        request=self.request(68,'T1')
        r=p.assess(request,self.cases)
        self.assertEqual(r['geometry_status'],'INSIDE_PRUDENTIAL_MODEL')
        self.assertEqual(r['evidence_status'],'OBSERVED_FAIL_OR_STOP')
        self.assertEqual({c['attempt'] for c in r['exact']},{'T1','T2'})
        self.assertIsNone(r['recommendation']) # different ownership order/protocol
        self.assertEqual(p.recommend(self.request(68,'T1',p.HISTORICAL_PROTOCOLS[1]),self.cases)['case_id'],71)

    def test_case71_positive_only_in_original_protocol(self):
        r=p.assess(self.request(71),self.cases)
        self.assertEqual(r['evidence_status'],'OBSERVED_FUNCTIONAL_PASS_NOT_RT')
        self.assertIsNone(r['recommendation'])
        r=p.assess(self.request(71,protocol='STUDENT_PRIVATE_SMOKE_SEQUENTIAL'),self.cases)
        self.assertEqual(r['evidence_status'],'NON_VERIFIED')
        self.assertEqual([c['case_id'] for c in r['same_plan_other_protocol']],[71])
        self.assertFalse(r['native_execution_authorized'])
        r=p.assess(self.request(71,readback_ms=250),self.cases)
        self.assertEqual(r['evidence_status'],'NON_VERIFIED')

    def test_inside_different_force_value_is_nonverified(self):
        c=self.case(71);plan=copy.deepcopy(c['plan'])
        name=next(iter(plan['force_values']));plan['force_values'][name]='98765'
        plan.pop('plan_sha256');plan['plan_sha256']=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')).hexdigest()
        request=p.make_request(c['params'],plan,c['protocol_id'])
        r=p.assess(request,self.cases)
        self.assertEqual(r['evidence_status'],'NON_VERIFIED')
        self.assertEqual([x['case_id'] for x in r['same_coordinates_other_plan']],[71])
        self.assertIsNone(r['recommendation'])

    def test_positive_outside_remains_positive_but_not_candidate(self):
        for n in (69,70,77):
            request=self.request(n);r=p.assess(request,self.cases)
            self.assertEqual(r['geometry_status'],'OUTSIDE_PRUDENTIAL_MODEL')
            self.assertEqual(r['evidence_status'],'OBSERVED_FUNCTIONAL_PASS_NOT_RT')
            self.assertFalse(p._positive_candidate(self.case(n)))
            self.assertFalse(r['native_execution_authorized'])

    def test_same_coordinates_distinct_failures_and_no_seven_signal_alternative(self):
        for n,other in ((72,75),(75,72)):
            request=self.request(n);r=p.assess(request,self.cases,required_params={'signals':7})
            self.assertEqual(r['evidence_status'],'OBSERVED_FAIL_OR_STOP')
            self.assertEqual([c['case_id'] for c in r['same_coordinates_other_plan']],[other])
            self.assertIsNone(r['recommendation'])
        self.assertNotEqual(self.case(72)['plan_sha256'],self.case(75)['plan_sha256'])
        self.assertIsNone(p.assess(self.request(79),self.cases)['recommendation'])

    def test_report_only_and_protocol_load_filters(self):
        r=p.assess(self.request(60),self.cases)
        self.assertEqual(r['evidence_status'],'REPORT_ONLY_OR_PARTIAL')
        self.assertFalse(p._positive_candidate(self.case(60)))
        self.assertIsNone(p.recommend(self.request(64,protocol=p.HISTORICAL_PROTOCOLS[1]),self.cases))
        self.assertFalse(self.request(64,protocol=p.HISTORICAL_PROTOCOLS[1])['shape_compatible'])
        self.assertEqual(p.recommend(self.request(64),self.cases)['case_id'],64)
        self.assertIsNone(p.recommend(self.request(78),[self.case(68,'T1'),self.case(60),self.case(78)]))

    def test_deterministic_tie_break(self):
        request=self.request(61)
        # 61/62/63 share geometry; with explicitly relaxed minima, prefer closest load.
        minima={k:request['load'][k] for k in p.LOAD}
        self.assertEqual(p.recommend(request,list(reversed(self.cases)),minimum_load=minima)['case_id'],61)
        a=self.case(61);b={**a,'case_id':161}
        self.assertEqual(p.recommend(request,[b,a])['case_id'],61)
        self.assertLess(p.ranking_key(request,a),p.ranking_key(request,self.case(62)))

    def test_catalog_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'catalog.json';f.write_bytes(p.CATALOG.read_bytes()+b' ')
            with patch.object(p,'CATALOG',f):
                with self.assertRaisesRegex(ValueError,'integrity mismatch'):p.load_catalog()

    def test_integration_review_case78_and_no_native_handoff(self):
        c=self.case(78);plan=copy.deepcopy(c['plan']);original=copy.deepcopy(plan)
        with tempfile.TemporaryDirectory() as tmp, patch.object(s05,'SCENARIOS',Path(tmp)/'scenarios'):
            s05.generate(c['params']);cat=scenario_catalog(s05,c['scenario_id'],c['profile'])
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertFalse(flow.show_review(plan,cat,'concise'))
            text=out.getvalue()
            self.assertIn('GEOMETRY=OUTSIDE_PRUDENTIAL_MODEL',text)
            self.assertIn('NATIVE_EXECUTION=BLOCKED',text)
            self.assertIn('NO_COMPATIBLE_OBSERVED_ALTERNATIVE_FOR_CURRENT_STUDENT_PROTOCOL',text)
            self.assertIn('HISTORICAL_ALTERNATIVE_REQUIRES_EXPLICIT_ACCEPTANCE: case 71',text)
            self.assertIn('Tested settings may be reused, or edited, through the general private route for inside-region scenarios.',text)
            self.assertIn('SAME_PLAN_DIFFERENT_PROTOCOL_NOT_EQUIVALENT: case 78',text)
            self.assertIn('FREQ=200 -> 77',text)
            self.assertIn('semantic=FAIL',text)
            self.assertEqual(plan,original)
            with patch.object(flow,'select_profile',return_value='MINIMAL'), \
                 patch.object(flow,'select_signals',return_value=(plan,'concise')), \
                 patch.object(flow,'save_offline_plan',side_effect=AssertionError('no save')), \
                 patch.object(flow,'execute_saved_private_trial',side_effect=AssertionError('no native')), \
                 patch('builtins.input',side_effect=AssertionError('no extra input')), \
                 contextlib.redirect_stdout(io.StringIO()) as buf:
                flow.run_scenario(s05,c['scenario_id'],Path(tmp)/'runs')
            self.assertIn('OFFLINE_PREVIEW_ONLY',buf.getvalue());self.assertEqual(plan,original)

    def test_creation_cancel_is_advisory_and_read_only(self):
        c=self.case(78);replies=[str(c['params'][k]) for k in s05.PARAMETERS]+['n']
        with patch('builtins.input',side_effect=replies), \
             patch.object(s05,'generate',side_effect=AssertionError('no creation')), \
             contextlib.redirect_stdout(io.StringIO()) as buf:
            flow.create_scenario(s05,ROOT/'unused')
        text=buf.getvalue();self.assertIn('WARNING: Configuration outside the prudential region.',text)
        self.assertIn('Debug choices and execution compatibility will be checked when you run.',text)
        self.assertIn('CANCELLED: no scenario created',text)

    def test_advisory_failure_does_not_change_original_gate(self):
        cat=scenario_catalog(s05,'S05_1e72ed7d3419','MINIMAL')
        plan=make_s05_plan(cat,{'R_1':('DDB_0',),'S_1':('DDB_1',)},
                         {'R_1':'trace_monitor_value','S_1':'trace_value_monitor_force'},
                         {'S_1':'2001'},monitor_period_ms=500)
        with patch.object(p,'load_catalog',side_effect=ValueError('catalog integrity mismatch')), \
             contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertTrue(flow.show_review(plan,cat))
        self.assertIn('PRIVATE_TRIAL_ELIGIBLE',buf.getvalue())
        self.assertIn('PRUDENTIAL_ADVICE_UNAVAILABLE',buf.getvalue())


if __name__ == '__main__':
    unittest.main()
