"""Stage 3.8: all authentic R/S FORCE choices, strict native boundaries.

ONLY in-memory / temporary S05 model generation and mock menu input. Never
starts MARTe2, connects to DebugService or sends any real FORCE command.
"""
import contextlib
import copy
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'suite/scenarios/S05_academic'))
import s05
import h4_i12_reuse as h4
import s05_active_bridge as bridge
import s05_active_runtime as runtime
import s05_active_validation as validation
import s05_h4_selection as selection
import s05_student_flow as flow
from s05_debug_active_session import ActiveError


class R38AllRootAndCopyForce(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir=Path(td.name)
        patch=mock.patch.object(s05,'SCENARIOS', self.dir/'scenarios')
        patch.start()
        self.addCleanup(patch.stop)
        params=dict(N=5,M=5,P=5,SEED=222,FREQ=22,DURATION=20,CONST_VALUE=1000)
        _,_,info=s05.generate(params)
        self.identifier='S05_'+info['scenario_id']

    def cat(self, profile='MINIMAL'):
        return selection.scenario_catalog(s05,self.identifier,profile)

    def test_33_signal_catalog_has_30_rs_force_candidates_in_minimal(self):
        c=self.cat()
        rows=c['signals']
        self.assertEqual(len(rows),33)
        rs={k for k in rows if k.startswith(('R_','S_'))}
        self.assertEqual(len(rs),30)
        self.assertEqual({k for k,v in rows.items() if v['force_preview_eligible']},rs)
        self.assertEqual(len([k for k in rs if k.startswith('R_')]),5)
        self.assertEqual(len([k for k in rs if k.startswith('S_')]),25)
        for name in rs:
            self.assertEqual(rows[name]['type'],'float64')
            self.assertEqual(rows[name]['elements'],1)
            self.assertTrue(rows[name]['data_source'].startswith('DDB_'))

    def test_test_profile_retains_same_force_eligible_rs_signals(self):
        a=self.cat('MINIMAL')
        b=self.cat('TEST')
        self.assertEqual({n for n,r in a['signals'].items() if r['force_preview_eligible']},
                         {n for n,r in b['signals'].items() if r['force_preview_eligible']})
        self.assertTrue(b['signals']['R_1']['force_preview_eligible'])
        self.assertTrue(b['signals']['S_25']['force_preview_eligible'])
        with self.assertRaises(ActiveError):
            self.cat('DIAGNOSTIC')

    def test_all_30_rs_can_have_force_in_one_offline_plan(self):
        for profile in ('MINIMAL','TEST'):
            with self.subTest(profile=profile):
                c=self.cat(profile)
                names=[n for n,r in c['signals'].items() if r['force_preview_eligible']]
                pts={n:(c['signals'][n]['data_source'],) for n in names}
                operations={n:'trace_value_monitor_force' for n in names}
                values={n:str(c['signals'][n]['expected']+1000) for n in names}
                plan=selection.make_s05_plan(c,pts,operations,values,monitor_period_ms=100)
                self.assertEqual(len(plan['selected']),30)
                self.assertEqual(len(plan['force_values']),30)
                self.assertEqual(bridge.revalidate_plan(s05,plan),c)
                self.assertFalse(plan['native_execution_authorized'])
                self.assertFalse(plan['force_authorized'])
                self.assertFalse(flow.native_eligibility(plan,c)[0])

    def test_root_intermediate_terminal_all_force_options(self):
        c=self.cat()
        intermediate=next((n for n,r in c['signals'].items() if n.startswith('S_') and not r['leaf']),None)
        leaf=next((n for n,r in c['signals'].items() if n.startswith('S_') and r['leaf']),None)
        self.assertIsNotNone(intermediate)
        self.assertIsNotNone(leaf)
        names=('R_1',intermediate,leaf)
        choices={n:(c['signals'][n]['data_source'],) for n in names}
        ops={n:'force' for n in names}
        force={n:str(c['signals'][n]['expected']+1000) for n in names}
        p=selection.make_s05_plan(c,choices,ops,force)
        self.assertEqual(set(p['force_values']),set(names))

    def test_menu_r_and_s_force_without_global_one_target_cap(self):
        c=self.cat()
        # R_1 is entry 4, S_1 is entry 9; after choosing R_1,
        # the remaining S_1 entry becomes 8.
        answers=['2','4','8','y','15','4','y','2001','2001','1','3']
        out=io.StringIO()
        with mock.patch('builtins.input',side_effect=answers),contextlib.redirect_stdout(out):
            result=flow.select_signals(c)
        self.assertIsNotNone(result)
        plan, view=result
        self.assertEqual(set(plan['force_values']),{'R_1','S_1'})
        self.assertEqual(view,'concise')
        self.assertEqual(plan['monitor_period_ms'],500)
        self.assertNotIn('FORCE is not permitted',out.getvalue())
        self.assertNotIn('Where should',out.getvalue())
        self.assertNotIn('FileWriter',out.getvalue())

    def test_non_rs_uint32_and_wrong_points_rejected(self):
        for profile in ('MINIMAL','TEST'):
            c=self.cat(profile)
            for name in ('Counter','Time','State1_Thread1_CycleTime'):
                self.assertFalse(c['signals'][name]['force_preview_eligible'])
                with self.assertRaises(ActiveError):
                    selection.make_s05_plan(c,
                        {name:(c['signals'][name]['data_source'],)},
                        {name:'force'}, {name:'2001'})
            for name in ('R_1','S_1','S_25'):
                with self.assertRaises(ActiveError):
                    selection.make_s05_plan(c,
                        {name:('FileWriter',)}, {'%s'%name:'force'}, {name:'2001'})

    def test_missing_or_extra_force_values_rejected(self):
        c=self.cat()
        with self.assertRaises(ActiveError):
            selection.make_s05_plan(c,{'R_1':('DDB_0',)}, {'R_1':'force'}, {})
        with self.assertRaises(ActiveError):
            selection.make_s05_plan(c,{'R_1':('DDB_0',)}, {'R_1':'value'}, {'R_1':'2001'})
        with self.assertRaises(ActiveError):
            selection.make_s05_plan(c,{'R_1':('DDB_0',)}, {'R_1':'force'}, {'R_1':'1001'})

    def test_unqualified_rs_native_still_rejected(self):
        c=self.cat()
        p=selection.make_s05_plan(c, {'R_1':('DDB_0',)}, {'R_1':'force'}, {'R_1':'2001'})
        with self.assertRaises(ActiveError):
            runtime.require_private_smoke(p,c)
        self.assertFalse(flow.native_eligibility(p,c)[0])
        self.assertFalse(bridge.NATIVE_EXECUTION_ENABLED)
        tampered=copy.deepcopy(p)
        tampered['force_authorized']=True
        with self.assertRaises(ActiveError):
            bridge.revalidate_plan(s05,tampered)

    def test_binary_validator_refuses_unqualified_dependency_aware_root_force(self):
        c=self.cat()
        p=selection.make_s05_plan(c,{'R_1':('DDB_0',)}, {'R_1':'force'}, {'R_1':'2001'})
        with self.assertRaisesRegex(validation.ValidationError,'DEPENDENCY_AWARE_FORCE_VALIDATION_NOT_YET_QUALIFIED'):
            validation._force_targets(p,c)

    def test_full_fifteen_choices_on_rs_in_both_profiles(self):
        for profile in ('MINIMAL','TEST'):
            c=self.cat(profile)
            for name in ('R_1','R_5','S_1','S_25'):
                eligible=c['signals'][name]['force_preview_eligible']
                self.assertTrue(eligible)
                for number,op,features in h4.I11_MENU:
                    values={name:str(c['signals'][name]['expected']+1000)} if 'force' in features else {}
                    plan=selection.make_s05_plan(c,
                        {name:(c['signals'][name]['data_source'],)}, {name:op},values)
                    self.assertEqual(plan['operations'][name],op)
                    self.assertFalse(plan['force_authorized'])


if __name__=='__main__':
    unittest.main()
