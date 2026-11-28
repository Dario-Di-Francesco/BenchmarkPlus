#!/usr/bin/env python3
"""S06 ACTIVE read-only presentation tests: strictly synthetic fixtures."""
from __future__ import annotations
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).absolute().parents[1]))
import s06_active_display as view
import s06_active_engine as engine
import s06_active_standalone as menu


def record(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        if isinstance(payload, dict):
            json.dump(payload, stream)
            stream.write('\n')
        else:
            stream.write(payload)


def fixture_campaign(root, completed=True):
    ns = root / '.s06_active_r1'
    folder = ns / 'S06_ACTIVE_20261123T211720Z_11223344'
    child = folder / 'run_001'
    evidence = child / 'original_s05_evidence'
    evidence.mkdir(parents=True)
    record(folder / 'campaign.json', {'purpose': 'AD_HOC_TEST', 'requested': 1})
    record(child / 'original_launcher_report.json', {'official_verdict': 'S05_ACTIVE_FAIL'})
    record(evidence / 'run.log', 'MARTe2 original log\nEventSem shutdown known anomaly\n')
    record(evidence / 'active_session.txt', 'FORCE S_1 2001\nUNFORCE S_1\n')
    record(evidence / 's05_summary.txt',
           'SCENARIO_ID=S05_1e72ed7d3419\nPROFILE=MINIMAL\n'
           'EXECUTION_MODE=--active-private-once\nFUNCTIONAL_STATUS=PASS\n'
           'SEMANTIC_STATUS=FAIL\nSHUTDOWN_STATUS=KNOWN_ANOMALY\n'
           'RUNNER_REAPED=YES\nCLOSEOUT_PORTS_CLEAR=PASS\n'
           'UNKNOWN_RUNTIME_ERROR_COUNT=0\nTIMING_STATUS=NOT_QUALIFIED\n'
           'MEASUREMENT_ELIGIBILITY=NO\n')
    record(evidence / 's05_active_result.json', {
        'verdict': 'S05_ACTIVE_FAIL',
        'components': {
            'binary': {'binary_active_status': 'PASS', 'records': 1999,
                       'signal_count': 7,
                       'force_phases': {'S_1': {
                           'baseline': 1001, 'forced_value': 2001,
                           'before_samples': 60, 'samples': 52,
                           'after_samples': 1887}}},
            'protocol': {'protocol_components_status': 'PASS',
                         'force_and_unforce_observed': True,
                         'observed_operations': {
                             'trace': ['DDB_0/R_1', 'DDB_1/S_1'],
                             'value': ['DDB_0/R_1', 'DDB_1/S_1'],
                             'monitor': ['DDB_0/R_1', 'DDB_1/S_1'],
                             'force': ['DDB_1/S_1']}}}})
    record(child / 'student_active.log', '[S05-H4][DEBUG] FORCE EFFECT VERIFIED S_1=2001\nStudent original launcher DEBUG TRACE\n')
    if completed:
        record(child / 'authenticated_active_verdict.json', {'verdict': 'S05_ACTIVE_FAIL'})
        record(child / 's06_functional_classification.json', {
            'classification': 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY',
            'official_s05_verdict': 'S05_ACTIVE_FAIL'})
    else:
        record(child / 'abort.json', {'reason': 'RUN_1:PROTOCOL_FAILED'})
    record(folder / 'final_summary.json', {
        'status': 'COMPLETED' if completed else 'ABORTED',
        'functional_accepted_runs': 1 if completed else 0,
        'official_s05_passes': 0, 'known_shutdown_anomalies': 1 if completed else 0,
        'abort_reason': None if completed else 'RUN_1:PROTOCOL_FAILED',
        'scientific_campaign_status': 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY'
        if completed else 'INCOMPLETE'})
    rows = []
    for p in sorted(folder.rglob('*')):
        if p.is_file():
            rows.append(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' +
                        p.relative_to(folder).as_posix() + '\n')
    (folder / 'manifest.sha256').write_text(''.join(rows), encoding='ascii')
    return folder, child


class DisplayFixtures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='S06_ACTIVE_DISPLAY_', dir='/tmp')
        self.root = Path(self.tmp.name)
        self.folder, self.child = fixture_campaign(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def view(self, mode):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            view.render_run(self.child, 1, 1, mode, authenticated=True)
        return out.getvalue()

    def test_full_mode_includes_s06_idle_style_delimiters(self):
        text = self.view('FULL')
        self.assertIn('run.log -- START', text)
        self.assertIn('MARTe2 original log', text)
        self.assertIn('run.log -- END', text)
        self.assertIn('active_session.txt -- START', text)
        self.assertIn('FORCE S_1 2001', text)
        self.assertIn('UNFORCE S_1', text)
        self.assertIn('S06 functional: FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY', text)
        self.assertIn('Original S05: S05_ACTIVE_FAIL', text)
        self.assertIn('UNFORCE/after=1001', text)
        self.assertIn('Recorded samples: 1999', text)

    def test_concise_omits_original_log_but_keeps_result(self):
        text = self.view('CONCISE')
        self.assertNotIn('MARTe2 original log', text)
        self.assertNotIn('FORCE S_1 2001\nUNFORCE', text)
        self.assertIn('FORCE=2001', text)
        self.assertIn('Original S05: S05_ACTIVE_FAIL', text)

    def test_full_keeps_s05_student_live_event_vocabulary(self):
        self.assertIn('[S05-H4][DEBUG] FORCE EFFECT VERIFIED S_1=2001', self.view('FULL'))
        self.assertIn('Student original launcher DEBUG TRACE', self.view('FULL'))
        self.assertNotIn('Student original launcher DEBUG TRACE', self.view('CONCISE'))

    def test_verbose_adds_original_s05_summary(self):
        self.assertIn('s05_summary.txt -- START', self.view('VERBOSE'))
        self.assertNotIn('s05_summary.txt -- START', self.view('FULL'))

    def test_invalid_display_mode_blocks(self):
        with self.assertRaisesRegex(view.DisplayError, 'INVALID_DISPLAY_MODE'):
            view.render_run(self.child, 1, 1, 'UNKNOWN')

    def test_historic_campaign_exhaustive_manifest_passes(self):
        self.assertGreater(view.verify_history_manifest(self.folder), 5)
        self.assertEqual(view.list_history(self.folder.parent), [self.folder])

    def test_history_read_only_untouched_hashes(self):
        before = {p.relative_to(self.folder): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in self.folder.rglob('*') if p.is_file()}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            view.render_history_campaign(self.folder, 'CONCISE')
        self.assertIn('S06_ACTIVE_HISTORY_INTEGRITY=PASS', out.getvalue())
        self.assertIn('S06 MARTe DEBUG ACTIVE — CAMPAIGN SUMMARY', out.getvalue())
        after = {p.relative_to(self.folder): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.folder.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_history_tampering_refused(self):
        (self.child / 'student_active.log').write_text('TAMPER\n')
        with self.assertRaisesRegex(view.DisplayError, 'HISTORY_MANIFEST_SHA_MISMATCH'):
            view.render_history_campaign(self.folder)

    def test_history_unlisted_file_refused(self):
        (self.child / 'unlisted.txt').write_text('FAKE')
        with self.assertRaisesRegex(view.DisplayError, 'HISTORY_MANIFEST_INCOMPLETE'):
            view.render_history_campaign(self.folder)

    def test_history_symlink_refused(self):
        (self.child / 'external').symlink_to('/etc/passwd')
        with self.assertRaisesRegex(view.DisplayError, 'HISTORY_SYMLINK_FORBIDDEN'):
            view.render_history_campaign(self.folder)

    def test_history_parent_escape_refused(self):
        outside = self.root / 'outside'
        outside.write_text('contents')
        manifest = self.folder / 'manifest.sha256'
        manifest.write_text('a'*64 + '  ../outside\n')
        with self.assertRaisesRegex(view.DisplayError, 'HISTORY_MANIFEST_UNSAFE_PATH'):
            view.render_history_campaign(self.folder)

    def test_partial_results_never_claim_pass(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            view.render_run(self.child, 1, 3, 'CONCISE', authenticated=False)
        self.assertIn('PARTIAL / UNVERIFIED', out.getvalue())
        self.assertIn('NO functional PASS is inferred', out.getvalue())

    def test_display_cannot_change_classification(self):
        bad = self.child / 'original_s05_evidence' / 'run.log'
        bad.unlink()
        bad.symlink_to('/etc/passwd')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            engine.show_captured_run(self.child, 1, 3, 'FULL', authenticated=True)
        # Presentation failure is reported and cannot change native outcome.
        self.assertNotIn('MARTe2 original log', out.getvalue())

    def test_history_menu_cancels_without_native_execution(self):
        root = self.root
        with mock.patch.object(engine, 'registered_root', return_value=root), \
             mock.patch('builtins.input', return_value='0'):
            menu.show_previous_campaigns({}, 'FULL')



