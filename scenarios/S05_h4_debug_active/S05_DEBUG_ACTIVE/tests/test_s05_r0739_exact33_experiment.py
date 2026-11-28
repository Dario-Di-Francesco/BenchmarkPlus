"""Offline-only tests for one transcript-locked exploratory S05 session."""
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'suite/scenarios/S05_academic'))

import s05
from s05_exact33_prepare import ID, EXPECTED_SHA, PARAMS, FORCE_VALUES, exact_plan
from s05_exact33_native import check_exact, experiment_protocol
from s05_debug_active_session import ActiveError


class FakeWire:
    def __init__(self, plan, catalog, fail_at=None):
        self.plan, self.catalog=plan,catalog
        self.current={}
        self.by_canonical={row['canonical_candidate']:row for row in plan['selected']}
        self.out=[]
        self.commands=[]
        self.fail_at=fail_at
        self.touch=[]
        self.unforced=[]
    def sendall(self, command):
        cmd=command.decode('ascii').strip()
        self.commands.append(cmd)
        if cmd.startswith('VALUE '):
            name=cmd[6:]
            row=self.by_canonical[name]
            signal=row['signal']
            value=self.current.get(signal,self.catalog['signals'][signal]['expected'])
            if value is None: value=10
            self.out.append(json.dumps({'Name':name,'Value':str(value),'Elements':1,'Truncated':False}))
            self.out.append('OK VALUE')
        elif cmd.startswith('FORCE '):
            _,name,value=cmd.split(' ')
            target=self.by_canonical[name]['signal']
            self.touch.append(target)
            if self.fail_at==target:
                self.out.append('ERR FORCE')
                return
            self.current[target]=int(value)
            self.out.append('OK FORCE 1')
        elif cmd.startswith('UNFORCE '):
            name=cmd[8:]
            signal=self.by_canonical[name]['signal']
            self.current.pop(signal,None)
            self.unforced.append(signal)
            self.out.append('OK UNFORCE 1')
        elif cmd.startswith('TRACE '):
            self.out.append('OK TRACE 1')
        elif cmd.startswith('MONITOR SIGNAL '):
            self.out.append('OK MONITOR 1')
        elif cmd.startswith('UNMONITOR SIGNAL '):
            self.out.append('OK UNMONITOR 1')
        else:
            raise ValueError('Unexpected synthetic protocol command:'+cmd)
    def line(self):
        return self.out.pop(0)


class Exact33Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan,cls.catalog=exact_plan()
        cls.ids={(row['source'],row['signal']):(row['canonical_candidate'],i)
                 for i,row in enumerate(cls.plan['selected'])}

    def test_transcript_scenario_and_digest(self):
        self.assertEqual(s05.verify(ID)['params'],PARAMS)
        self.assertEqual(self.plan['plan_sha256'],EXPECTED_SHA)
        self.assertEqual(len(self.plan['selected']),33)
        self.assertEqual(len(FORCE_VALUES),30)

    def test_alternative_value_refused(self):
        p=dict(self.plan); p['force_values']=dict(self.plan['force_values']);p['force_values']['R_1']='999'
        with self.assertRaises(ActiveError):check_exact(p,self.catalog)

    def test_different_profile_refused(self):
        p=dict(self.plan);p['profile']='TEST'
        with self.assertRaises(ActiveError):check_exact(p,self.catalog)

    def test_fake_30_force_observation_restoration(self):
        fake=FakeWire(self.plan,self.catalog)
        res=experiment_protocol(self.plan,self.catalog,fake,self.ids,lambda:True,
                                lambda names,forced: True,lambda:None,time.monotonic()+10)
        self.assertTrue(res['complete_observation'])
        self.assertEqual((res['force_ack_count'],res['force_observed_count'],res['unforce_ack_count'],res['restored_count']), (30,30,30,30))
        self.assertEqual(len(fake.touch),30)
        self.assertEqual(len(fake.unforced),30)
        self.assertEqual(res['official_active_verdict'],'NOT_ISSUED_EXPLORATORY')
        self.assertEqual(len([x for x in fake.commands if x.startswith('TRACE ') and ' 1 1' in x]),33)
        self.assertEqual(len([x for x in fake.commands if x.startswith('MONITOR SIGNAL ')]),30)

    def test_failed_force_unforce_attempted(self):
        fake=FakeWire(self.plan,self.catalog,fail_at='S_7')
        res=experiment_protocol(self.plan,self.catalog,fake,self.ids,lambda:True,
                                lambda names,forced: True,lambda:None,time.monotonic()+10)
        self.assertFalse(res['complete_observation'])
        self.assertTrue(res['errors'])
        self.assertIn('S_7',fake.unforced)
        self.assertEqual(set(fake.unforced),set(fake.touch))
        self.assertEqual(res['official_active_verdict'],'NOT_ISSUED_EXPLORATORY')

    def test_no_force_without_ownership(self):
        fake=FakeWire(self.plan,self.catalog)
        res=experiment_protocol(self.plan,self.catalog,fake,self.ids,lambda:False,
                                lambda names,forced: True,lambda:None,time.monotonic()+10)
        self.assertFalse(res['complete_observation'])
        self.assertEqual(len(fake.touch),0)
        self.assertEqual(res['force_ack_count'],0)

    def test_unchanged_default_launcher_and_protected_behavior(self):
        a=ROOT/'suite/launcher/s05_h4_debug_active_entry.sh'
        b=ROOT/'suite/launcher/s05_h4_experimental_exact33_entry.sh'
        self.assertIn('--active-private-once',a.read_text())
        self.assertNotIn('--experimental-exact-33',a.read_text())
        self.assertIn('--experimental-exact-33',b.read_text())
        x=subprocess.run(['bash','-n',str(b)],capture_output=True)
        self.assertEqual(x.returncode,0,x.stderr)


if __name__=='__main__':unittest.main()
