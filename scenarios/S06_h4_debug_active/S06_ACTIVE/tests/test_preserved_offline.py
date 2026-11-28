"""Strictly offline tests; no MARTe2, socket operations or FORCE commands."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import contextlib
import io
import unittest
from unittest import mock

APP = Path(__file__).resolve().parents[1]
PACKAGE = APP.parent
sys.path.insert(0, str(APP))
import s06_active_engine as engine
import s06_active_standalone as menu


class CountTests(unittest.TestCase):
    def test_preset_development(self):
        self.assertEqual(engine.run_count('DEVELOPMENT', None), 3)

    def test_preset_acceptance(self):
        self.assertEqual(engine.run_count('ACCEPTANCE', None), 10)

    def test_ad_hoc_one(self):
        self.assertEqual(engine.run_count('AD_HOC_TEST', 1), 1)

    def test_ad_hoc_ten(self):
        self.assertEqual(engine.run_count('AD_HOC_TEST', 10), 10)

    def test_no_override_development(self):
        with self.assertRaises(engine.Stop): engine.run_count('DEVELOPMENT', 5)

    def test_no_override_acceptance(self):
        with self.assertRaises(engine.Stop): engine.run_count('ACCEPTANCE', 3)

    def test_ad_hoc_zero_blocks(self):
        with self.assertRaises(engine.Stop): engine.run_count('AD_HOC_TEST', 0)

    def test_ad_hoc_over_max_blocks(self):
        with self.assertRaises(engine.Stop): engine.run_count('AD_HOC_TEST', 11)

    def test_boolean_not_a_run_count(self):
        with self.assertRaises(engine.Stop): engine.run_count('AD_HOC_TEST', True)

    def test_unknown_purpose_blocks(self):
        with self.assertRaises(engine.Stop): engine.run_count('EXPERIMENTAL_FORCE', 1)


