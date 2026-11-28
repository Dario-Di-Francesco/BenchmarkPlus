"""Read-only synthetic checks of the minimal S05 TCP preflight envelope."""
import copy
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'suite/scenarios/S05_academic'))

from s05_tcp_preflight import (TcpBudgetError, evaluate_tcp_budget,
                               require_tcp_budget, EXPERIMENT_CONTROL_WINDOW_S)
from s05_d30p100_prepare import d30p100_plan, EXPECTED_SHA
from s05_exact33_prepare import exact_plan
from s05_active_runtime import require_private_smoke
from s05_h4_selection import scenario_catalog, make_s05_plan
import s05


class TcpBudgetOfflineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.catalog = d30p100_plan()

    def test_d30p100_271_commands_and_safe_margin(self):
        r = require_tcp_budget(self.plan, protocol='exploratory', control_window_s=15)
        self.assertEqual(r['tcp_command_count'], 271)
        self.assertEqual(r['counts'], dict(selected=30,force=30,trace=30,monitor=30,value=30))
        self.assertEqual(r['command_gap_ms'],30)
        self.assertEqual(r['tcp_minimum_s'],8.1)
        self.assertEqual(r['available_command_s'],11.0)
        self.assertEqual(r['margin_s'],2.9)
        self.assertEqual(r['status'],'ESTIMATE_WITH_MARGIN')
        self.assertFalse(r['guaranteed_completion'])
        self.assertFalse(r['native_execution_authorized'])

    def test_exact33_separate_passive_traces_counted(self):
        plan,_ = exact_plan()
        r = require_tcp_budget(plan,protocol='exploratory',control_window_s=15)
        self.assertEqual(r['counts']['selected'],33)
        self.assertEqual(r['counts']['trace'],33)
        self.assertEqual(r['counts']['monitor'],30)
        self.assertEqual(r['counts']['force'],30)
        self.assertEqual(r['tcp_command_count'],280)
        self.assertEqual(r['tcp_minimum_s'],8.37)

    def test_monitor_100ms_is_udp_not_per_cycle_tcp(self):
        p = copy.deepcopy(self.plan)
        p['monitor_period_ms']=500
        r100 = evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=15)
        r500 = evaluate_tcp_budget(p,protocol='exploratory',control_window_s=15)
        self.assertEqual(r100['tcp_command_count'],r500['tcp_command_count'])

    def test_large_pacing_plan_blocked_before_force(self):
        p = {'selected':[{'source':'DDB_0','signal':f'R_{i}',
                          'operation':'trace_value_monitor_force'} for i in range(100)],
             'force_values':{f'R_{i}':str(1000+i) for i in range(100)}}
        r = evaluate_tcp_budget(p,protocol='exploratory',control_window_s=15)
        self.assertEqual(r['tcp_command_count'],901)
        self.assertEqual(r['tcp_minimum_s'],27.0)
        self.assertFalse(r['feasible'])
        self.assertIn('BLOCKED',r['status'])
        with self.assertRaisesRegex(TcpBudgetError,'TCP_PREFLIGHT_BLOCKED'):
            require_tcp_budget(p,protocol='exploratory',control_window_s=15)

    def test_close_deadline_boundaries(self):
        r = evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=12.1)
        self.assertTrue(r['feasible']) # 12.1 - 4 = 8.1 exactly
        r = evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=12.09)
        self.assertFalse(r['feasible'])

    def test_short_student_preview_does_not_raise_or_authorize(self):
        p={'selected':[{'source':'DDB_0','signal':'R_1','operation':'value'}],
           'force_values':{}}
        r=evaluate_tcp_budget(p,protocol='private_smoke',control_window_s=3)
        self.assertFalse(r['feasible'])
        self.assertFalse(r['native_execution_authorized'])

    def test_bridge_private_smoke_probe_envelope_conservative(self):
        p={'selected':[{'source':'DDB_1','signal':'S_1','operation':'trace_value_monitor_force'}],
           'force_values':{'S_1':'2001'}}
        r=evaluate_tcp_budget(p,protocol='private_smoke',control_window_s=12)
        self.assertEqual(r['tcp_command_count'],19) # 1+12 FORCE+2 VALUE+2 TRACE+2 MONITOR
        self.assertTrue(r['feasible'])

    def test_bad_force_values_fail_closed(self):
        p=copy.deepcopy(self.plan)
        p['force_values'].pop('R_1')
        with self.assertRaises(TcpBudgetError):
            evaluate_tcp_budget(p,protocol='exploratory',control_window_s=15)

    def test_duplicate_signal_point_rejected(self):
        p=copy.deepcopy(self.plan)
        p['selected'].append(copy.deepcopy(p['selected'][0]))
        with self.assertRaises(TcpBudgetError):
            evaluate_tcp_budget(p,protocol='exploratory',control_window_s=15)

    def test_malformed_protocol_or_window_rejected(self):
        with self.assertRaises(TcpBudgetError):
            evaluate_tcp_budget(self.plan,protocol='unknown',control_window_s=15)
        with self.assertRaises(TcpBudgetError):
            evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=-1)
        with self.assertRaises(TcpBudgetError):
            evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=0)

    def test_original_plan_identity_unchanged(self):
        before=copy.deepcopy(self.plan)
        evaluate_tcp_budget(self.plan,protocol='exploratory',control_window_s=15)
        self.assertEqual(self.plan,before)
        self.assertEqual(self.plan['plan_sha256'], EXPECTED_SHA)

    def test_generic_unauthorized_plan_remains_unauthorized(self):
        # A positive pacing estimate MUST NOT promote generic FORCE authority.
        c=scenario_catalog(s05,'S05_215d6522377d','MINIMAL')
        plan=make_s05_plan(c,{'R_1':('DDB_0',)},
                           {'R_1':'trace_value_monitor_force'},{'R_1':'3333'},100)
        self.assertTrue(evaluate_tcp_budget(plan,protocol='private_smoke',control_window_s=20)['feasible'])
        with self.assertRaises(Exception):
            require_private_smoke(plan,c)
        self.assertFalse(plan['native_execution_authorized'])

    def test_preflight_is_pure_and_has_no_native_calls(self):
        source=(ROOT/'s05_tcp_preflight.py').read_text()
        for forbidden in ('subprocess.', 'socket.', 'os.system', 'os.popen', 'connect(', '.sendall(', 'time.sleep('):
            self.assertNotIn(forbidden,source)

    def test_private_smoke_transport_is_paced(self):
        import inspect, s05_active_runtime as rt
        src=inspect.getsource(rt.native_session)
        self.assertIn('PacedH4Wire(H4Transport(',src)
        self.assertNotIn('PacedH4Wire(H4Transport(', inspect.getsource(rt.native_discovery))


if __name__=='__main__':
    unittest.main()
