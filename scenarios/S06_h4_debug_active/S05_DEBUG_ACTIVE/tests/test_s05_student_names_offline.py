"""Student naming, original identity, no-overwrite and registration checks."""
import contextlib
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import s05
import s05_student_names as names
import s05_student_flow as flow
import s05_general_run as general
import start
from s05_h4_selection import scenario_catalog, make_s05_plan

PARAMS = dict(N=2,M=2,P=2,SEED=2,CONST_VALUE=2,FREQ=2,DURATION=2)
WHEN = datetime(2026,11,26,16,50,32)
EXPECTED = 'S05_DEBUG_ACTIVE_N2_M2_P2_SEED2_C2_F2_D2_26112026165032'

class StudentNames(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='s05_names_')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        override = patch.object(s05,'SCENARIOS',self.root/'scenarios')
        override.start(); self.addCleanup(override.stop)
        self.runs = self.root/'runs'; self.runs.mkdir(mode=0o700)

    def test_exact_format_roundtrip(self):
        self.assertEqual(names.base_name(PARAMS, WHEN), EXPECTED)
        self.assertEqual(names.params_from_name(s05, EXPECTED), PARAMS)
        params = dict(PARAMS, CONST_VALUE=-3)
        self.assertIn('_C-3_', names.base_name(params, WHEN))
        self.assertEqual(names.params_from_name(s05,names.base_name(params,WHEN)),params)

    def test_new_archive_byte_identical_and_hash_unchanged(self):
        folder, identifier, info = names.create(s05, PARAMS, WHEN)
        self.assertEqual(folder.name,EXPECTED)
        self.assertEqual(identifier,'S05_'+s05.scenario_id(PARAMS))
        self.assertEqual(info,s05.verify(identifier))
        canonical=s05.scenario_folder(identifier)
        self.assertEqual({p.name for p in folder.iterdir()},set(s05.ARCHIVE_FILES))
        for member in s05.ARCHIVE_FILES:
            self.assertEqual((folder/member).read_bytes(),(canonical/member).read_bytes())

    def test_repeat_creation_same_second_preserves_both(self):
        a, aid, _=names.create(s05,PARAMS,WHEN)
        before={p.name:p.read_bytes() for p in a.iterdir()}
        b, bid, _=names.create(s05,PARAMS,WHEN)
        self.assertEqual(b.name,EXPECTED+'_001'); self.assertEqual(aid,bid)
        self.assertEqual({p.name:p.read_bytes() for p in a.iterdir()},before)
        self.assertEqual(names.verify_archive(s05,b)[0],aid)
        self.assertEqual(len(s05.saved_scenarios()),1)

    def test_bad_names_refused(self):
        for bad in ('../'+EXPECTED,EXPECTED.replace('_F2_', '_F3_'),EXPECTED+'_000',EXPECTED+'_0001',EXPECTED[:-14]+'32112026165032'):
            with self.assertRaises(ValueError): names.validate_name(s05,bad,PARAMS)
        self.assertFalse(s05.SCENARIOS.exists())

    def test_long_parameters_keep_scientific_domain(self):
        params=dict(PARAMS,SEED=10**250)
        folder,identifier,info=names.create(s05,params,WHEN)
        self.assertEqual(folder.name,names.PREFIX+'_ID'+identifier[4:]+'_26112026165032')
        self.assertEqual(info['params'],params)
        self.assertEqual(names.params_from_name(s05,folder.name),params)
        names.validate_name(s05,folder.name,params)
        with self.assertRaises(ValueError): names.validate_name(s05,folder.name,dict(params,FREQ=3))

    def test_tampered_archive_and_symlink_rejected(self):
        folder, identifier, _=names.create(s05,PARAMS,WHEN)
        (folder/'wiring.txt').write_text('tampered')
        with self.assertRaisesRegex(ValueError,'differs'):names.verify_archive(s05,folder)
        self.assertEqual(s05.verify(identifier)['params'],PARAMS)
        (folder/'wiring.txt').unlink(); (folder/'wiring.txt').symlink_to(s05.scenario_folder(identifier)/'wiring.txt')
        with self.assertRaises(ValueError):names.verify_archive(s05,folder)

    def test_menu_selects_descriptive_entry_not_duplicate_hash(self):
        folder, identifier, _=names.create(s05,PARAMS,WHEN)
        with patch('builtins.input',return_value='1'),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(flow.select_scenario(s05),(identifier,folder.name))
        self.assertIn('1) '+folder.name,out.getvalue())
        self.assertNotIn('2)',out.getvalue())

    def test_legacy_archive_visible_and_unchanged(self):
        _, folder, info=s05.generate(PARAMS)
        before={p.name:p.read_bytes() for p in folder.iterdir()}
        with patch('builtins.input',return_value='1'),contextlib.redirect_stdout(io.StringIO()) as out:
            identity,label=flow.select_scenario(s05)
        self.assertEqual(identity,folder.name);names.validate_name(s05,label,PARAMS)
        self.assertIn('bundled/legacy archive timestamp',out.getvalue())
        self.assertEqual({p.name:p.read_bytes() for p in folder.iterdir()},before)
        self.assertFalse(names.archive_root(s05).exists())

    def test_run_directories_unique_and_request_identity(self):
        params=dict(PARAMS,FREQ=77,DURATION=20)
        folder, identifier,_=names.create(s05,params,WHEN)
        cat=scenario_catalog(s05,identifier,'MINIMAL')
        plan=make_s05_plan(cat,{'R_1':('DDB_0',)},{'R_1':'value'})
        scope=general.eligibility(s05,plan,cat)
        fake=Mock();fake.wait.return_value=0
        with patch.object(general,'_registered_root',return_value=self.runs),patch.object(general.subprocess,'Popen',return_value=fake),patch.object(names,'base_name',side_effect=lambda p,when=None,**kw: original(p,WHEN if when is None else when,**kw)),contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2): general.launch(s05,self.runs,plan,cat,scope,prepare_only=True,scenario_name=folder.name)
        paths=sorted(self.runs.iterdir());self.assertEqual(len(paths),2)
        self.assertEqual(paths[0].name,folder.name);self.assertEqual(paths[1].name,folder.name+'_001')
        for path in paths:
            request=json.loads((path/'request.json').read_text())
            self.assertEqual(request['scenario_name'],folder.name)
            self.assertEqual(request['plan'],plan);self.assertEqual(request['plan']['scenario'],identifier)
            self.assertEqual(names.params_from_name(s05,path.name),params)

    def test_wrong_display_name_not_launched(self):
        params=dict(PARAMS,FREQ=77,DURATION=20)
        folder,identifier,_=names.create(s05,params,WHEN)
        cat=scenario_catalog(s05,identifier,'MINIMAL');plan=make_s05_plan(cat,{'R_1':('DDB_0',)},{'R_1':'value'})
        with patch.object(general,'_registered_root',return_value=self.runs),patch.object(general.subprocess,'Popen') as proc:
            with self.assertRaisesRegex(ValueError,'differs'):
                general.launch(s05,self.runs,plan,cat,general.eligibility(s05,plan,cat),prepare_only=True,scenario_name=folder.name.replace('_F77_','_F78_'))
            proc.assert_not_called()
        self.assertEqual(list(self.runs.iterdir()),[])

    def test_registration_mode_independent_of_umask(self):
        for mask in (0o002,0o022,0o077):
            prefix=self.root/str(mask)
            root=prefix/'scenarios/S06_h4_debug_active/S05_DEBUG_ACTIVE'
            suite=root/'suite';(suite/'common').mkdir(parents=True)
            (prefix/'common').mkdir()
            results=self.root/(str(mask)+' Results');results.mkdir(mode=0o700)
            record=prefix/'common/runs_root.path'
            record.write_text(str(results)+'\n');record.chmod(0o600)
            runs=results/'S06_DEBUG_ACTIVE'
            previous=os.umask(mask)
            try:
                with patch.multiple(start,ROOT=root,SUITE=suite,RUNS=None):
                    start.register_results();start.register_results()
                self.assertEqual((suite/'common/runs_root.path').stat().st_mode&0o777,0o600)
                self.assertEqual(runs.stat().st_mode&0o777,0o700)
            finally:os.umask(previous)

original=names.base_name

if __name__=='__main__': unittest.main()
