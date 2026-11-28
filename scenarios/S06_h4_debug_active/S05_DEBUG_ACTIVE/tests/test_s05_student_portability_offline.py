"""English student packaging and relocation checks; no native execution."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'suite/scenarios/S05_academic')]
import start
import s05_student_runtime as runtime


class PortabilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='s05_student_')
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_original_runtime_pins_and_permissions(self):
        _, rows = runtime.runtime_entries()
        self.assertEqual(len(rows), 59)
        for digest, name in rows:
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)
            if name in runtime.EXECUTABLES:
                self.assertTrue(os.access(ROOT / name, os.X_OK), name)

    def test_runtime_copy_without_campaign_archives(self):
        copy = runtime.materialize_runtime(self.work)
        self.assertEqual(runtime.verify_runtime(copy), copy)
        self.assertFalse((copy / 'campaign_evidence').exists())
        self.assertFalse((copy / 'domain_cases').exists())
        self.assertFalse((copy / 'runs').exists())
        self.assertEqual(len(list(p for p in copy.rglob('*') if p.is_file())), 60)

    def test_private_runtime_tamper_rejected(self):
        copy = runtime.materialize_runtime(self.work)
        (copy / 'suite/common/paths.sh').write_text('tampered')
        with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
            runtime.verify_runtime(copy)

    def test_private_runtime_extra_file_rejected(self):
        copy = runtime.materialize_runtime(self.work)
        (copy / 'injected.py').write_text('not a pinned dependency')
        with self.assertRaisesRegex(ValueError, 'file set'):
            runtime.verify_runtime(copy)

    def test_private_runtime_symlink_rejected(self):
        copy = runtime.materialize_runtime(self.work)
        p = copy / 'suite/common/paths.sh'
        p.unlink()
        p.symlink_to(ROOT / 'suite/common/paths.sh')
        with self.assertRaises(ValueError):
            runtime.verify_runtime(copy)

    def test_original_diagnostics_and_tamper(self):
        copy = runtime.materialize_diagnostics(self.work)
        self.assertEqual(runtime.verify_diagnostics(copy), copy)
        self.assertEqual(len(runtime.DIAGNOSTIC_PINS), 3)
        (copy / 's05_extreme.py').write_text('tampered')
        with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
            runtime.verify_diagnostics(copy)

    def registration(self, label='Student Laboratory'):
        prefix = self.work / label
        root = prefix / 'scenarios/S06_h4_debug_active/S05_DEBUG_ACTIVE'
        suite = root / 'suite'
        (suite / 'common').mkdir(parents=True)
        (prefix / 'common').mkdir()
        results = self.work / (label + ' Results')
        results.mkdir(mode=0o700)
        parent_record = prefix / 'common/runs_root.path'
        parent_record.write_text(str(results)+'\n'); parent_record.chmod(0o600)
        return root, suite, results / 'S06_DEBUG_ACTIVE', suite / 'common/runs_root.path'

    def test_fresh_registration_and_reopen(self):
        root, suite, runs, record = self.registration()
        with patch.multiple(start, ROOT=root, SUITE=suite, RUNS=None):
            start.register_results()
            start.register_results()
            self.assertEqual(start.registered_results_root(), runs)
        self.assertEqual(record.read_bytes(), (str(runs)+'\n').encode('ascii'))
        self.assertEqual(runs.stat().st_mode & 0o777, 0o700)

    def test_moved_registration_refused_preserves_evidence(self):
        root, suite, runs, record = self.registration()
        with patch.multiple(start, ROOT=root, SUITE=suite, RUNS=None):
            start.register_results()
            (runs / 'preserved.txt').write_bytes(b'original evidence')
            replacement = self.work / 'replacement results'
            replacement.mkdir(mode=0o700); (replacement/'S06_DEBUG_ACTIVE').mkdir(mode=0o700)
            parent_record = root.parents[2] / 'common/runs_root.path'
            parent_record.write_text(str(replacement)+'\n')
            with self.assertRaisesRegex(ValueError, 'registration differs'):
                start.register_results()
        self.assertEqual(record.read_text(), str(runs)+'\n')
        self.assertEqual((runs / 'preserved.txt').read_bytes(), b'original evidence')

    def test_copied_installation_refused(self):
        root, suite, runs, record = self.registration()
        with patch.multiple(start, ROOT=root, SUITE=suite, RUNS=None):
            start.register_results()
        copied = self.work / 'Copy' / 'S05_DEBUG_ACTIVE'
        copied.parent.mkdir(); shutil.copytree(root, copied)
        old = (copied/'suite/common/runs_root.path').read_bytes()
        with patch.multiple(start, ROOT=copied, SUITE=copied/'suite', RUNS=None):
            with self.assertRaisesRegex(ValueError, 'integrated Benchmark'):
                start.register_results()
        self.assertEqual((copied/'suite/common/runs_root.path').read_bytes(), old)

    def test_registration_symlink_and_unsafe_permissions_refused(self):
        root, suite, runs, record = self.registration()
        with patch.multiple(start, ROOT=root, SUITE=suite, RUNS=None):
            start.register_results()
            runs.chmod(0o755)
            with self.assertRaisesRegex(ValueError, 'owner-private|Unsafe S06 ACTIVE results namespace'):
                start.register_results()
            runs.chmod(0o700)
            record.unlink()
            other = self.work/'other'; other.write_text(str(runs)+'\n')
            record.symlink_to(other)
            with self.assertRaises(ValueError):
                start.register_results()
            self.assertEqual(other.read_text(), str(runs)+'\n')

    def test_non_ascii_and_symlink_policy_remains(self):
        bad = self.work/'Student_\u00e9'; bad.mkdir()
        with self.assertRaises(ValueError): runtime.physical(bad)
        link = self.work/'link'; link.symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(ValueError): runtime.physical(link)

    def test_no_research_archives_in_student_package(self):
        self.assertFalse((ROOT/'campaign_evidence').exists())
        self.assertFalse((ROOT/'domain_cases').exists())
        self.assertFalse((ROOT/'case71_original').exists())
        self.assertFalse((ROOT/'s05_domain_explorer.py').exists())
        self.assertTrue((ROOT/'docs/STUDENT_QUICK_START_EN.md').is_file())
        self.assertTrue((ROOT/'docs/UPSTREAM_CANDIDATE_NOTICES.md').is_file())


if __name__ == '__main__':
    unittest.main()
