#!/usr/bin/env python3
"""Read-only S04 wrapper around R4.2-B's ONE authoritative ACTIVE validator.

This module does not parse binary samples, invent FORCE semantics, or start MARTe2.
It re-executes the R4.2-B scientific validator on original-format evidence,
compares the result to h4_active_result.json, then checks campaign-plan binding.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

import s04h4_validator_v2 as idle  # Reuse exact S04 DEBUG_IDLE read-only helpers.

VALIDATOR_FILE = (Path(__file__).parent.parent / 'S03H4_R42' / 'validator' /
                  'validate_h4_active_primary.py')
CONTROLLER_FILE = (Path(__file__).parent.parent / 'S03H4_R42' / 'tools' /
                   'h4_active_student_one_run_R1_7_INTERACTIVE.py')
VALIDATOR_SHA = 'cf6d7a390ab37a17e83d1ae8849a4bb24093d6d6a84efb4052c41ab0c3d23028'
CONTROLLER_SHA = 'c294f6b855055415f605a6f4a739bd7006eb813ad9b6f91809c6cb1c0f299fbc'
SCHEMA = 'H4_ACTIVE_SINGLE_VERDICT_V2'


class Refused(idle.Invalid):
    pass


def insist(condition, message):
    if not condition:
        raise Refused(message)


def json_strict(path: Path):
    def unique(pairs):
        data = {}
        for key, value in pairs:
            insist(key not in data, 'DUPLICATE_JSON_KEY:' + str(key))
            data[key] = value
        return data
    try:
        result = json.loads(idle.regular(path, limit=2_000_000), object_pairs_hook=unique)
    except (UnicodeError, ValueError) as exc:
        raise Refused('INVALID_JSON:' + path.name) from exc
    insist(type(result) is dict, 'EXPECTED_JSON_OBJECT')
    return result


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def ensure_private_directory(directory):
    directory = Path(directory)
    insist(directory.is_absolute(), 'ABSOLUTE_PATH_REQUIRED')
    for parent in (directory, *directory.parents):
        insist(not parent.is_symlink(), 'SYMLINKED_PATH')
    idle.directory(directory)
    st = directory.stat()
    insist(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700,
           'NON_PRIVATE_OR_FOREIGN_EVIDENCE_DIRECTORY')
    return directory


def validator_r42():
    # Authentication is independent from any official report being validated.
    for path, digest in ((VALIDATOR_FILE, VALIDATOR_SHA),
                         (CONTROLLER_FILE, CONTROLLER_SHA)):
        insist(not path.is_symlink() and path.is_file(), 'R42_SOURCE_MISSING_OR_LINKED')
        insist(hashlib.sha256(idle.regular(path, limit=512_000)).hexdigest() == digest,
               'R42_SOURCE_HASH_MISMATCH:' + path.name)
    spec = importlib.util.spec_from_file_location('h4_active_primary_r42_s04', VALIDATOR_FILE)
    insist(spec is not None and spec.loader is not None, 'R42_VALIDATOR_NOT_LOADABLE')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def approved_config(prepared_document):
    insist(type(prepared_document) is dict and
           prepared_document.get('schema') == 'S04_R42_PREPARED_PLAN_V1',
           'PREPARED_PLAN_SCHEMA_INVALID')
    config = prepared_document.get('configuration')
    insist(type(config) is dict and
           set(config) == {'trace_plan', 'operation', 'per_signal_operations',
                           'force_values', 'monitor_period_ms'},
           'PREPARED_PLAN_SHAPE_INVALID')
    insist(type(config['trace_plan']) is dict and type(config['operation']) is str and
           type(config['force_values']) is dict and
           type(config['monitor_period_ms']) is int,
           'PREPARED_PLAN_TYPES_INVALID')
    return config


def run_config(run_controller):
    insist(type(run_controller) is dict, 'RUN_CONTROLLER_MISSING')
    # R4.2 does NOT repeat input FORCE values or MONITOR period at top level.
    # They occur in its authenticated operational evidence.
    force_result = run_controller.get('force_result') or {}
    monitor_result = run_controller.get('monitor_result') or {}
    return {'trace_plan': run_controller.get('trace_plan'),
            'operation': run_controller.get('operation'),
            'per_signal_operations': run_controller.get('per_signal_operations'),
            'force_values': force_result.get('values_requested', {}) if force_result else {},
            'monitor_period_ms': monitor_result.get('period_ms') if monitor_result else None}


def validate_run(evidence_dir: Path, runs_root: Path, approved_plan: Path, *,
                 scientific_evaluator=None, synthetic_fixture=False):
    """One ACTIVE V2 run; `scientific_evaluator` is test-only injection, never CLI.

    Only the pinned R4.2-B validator decides scientific correctness. S04 checks
    authentication, provenance, bytes, plan correspondence and closeout.
    """
    insist(scientific_evaluator is None or synthetic_fixture is True,
           'TEST_EVALUATOR_NOT_AUTHORIZED_FOR_REAL_RUN')
    runs_root = ensure_private_directory(runs_root)
    evidence_root = (runs_root.parent / (runs_root.name + '-h4-active-evidence'))
    ensure_private_directory(evidence_root)
    evidence = ensure_private_directory(evidence_dir)
    insist(evidence.parent == evidence_root and evidence.name.startswith('h4_i10_'),
           'EVIDENCE_OUTSIDE_REGISTERED_H4_ROOT')
    insist(not approved_plan.is_symlink(), 'PREPARED_PLAN_IS_LINKED')
    prepared = json_strict(approved_plan)
    expected = dict(approved_config(prepared))
    operations = (expected['per_signal_operations'] or {}).values() if expected['operation'] == 'per_signal' else [expected['operation']]
    needs_monitor = any('monitor' in str(op) for op in operations)
    if not needs_monitor:
        # This setting is irrelevant when the approved plan uses no MONITOR.
        expected['monitor_period_ms'] = None
    official = json_strict(evidence / 'h4_active_result.json')
    insist(official.get('schema') == SCHEMA, 'ACTIVE_V2_SCHEMA_MISSING')
    insist(official.get('verdict') in {'H4_ACTIVE_PASS', 'H4_ACTIVE_FAIL'},
           'UNKNOWN_ACTIVE_VERDICT')
    insist(official.get('rt_qualification') == 'OUT_OF_SCOPE_NOT_VALIDATED',
           'FALSE_REAL_TIME_QUALIFICATION')
    recorded = json_strict(evidence / 'h4_i10_result.json')
    insist(canonical(run_config(recorded)) == canonical(expected), 'EXECUTED_PLAN_DIFFERS_FROM_APPROVED')
    scientific = scientific_evaluator or validator_r42().evaluate
    recomputed, rc = scientific(evidence, runs_root)
    insist(type(recomputed) is dict and canonical(recomputed) == canonical(official),
           'AUTHORITATIVE_ACTIVE_RESULT_CHANGED_OR_DISAGREES')
    insist(rc == 0 and recomputed.get('verdict') == 'H4_ACTIVE_PASS',
           'ACTIVE_SINGLE_RUN_NOT_PASS')
    insist(recomputed.get('scope') == 'S03H4_DDB1_ONLY', 'ACTIVE_WRONG_SCOPE')
    insist(recomputed.get('validation') == {
        'functional': 'PASS', 'semantic': 'PASS', 'data_integrity': 'PASS', 'closeout': 'PASS'
    }, 'ACTIVE_VALIDATION_INCOMPLETE')
    insist(recomputed.get('history_excluded_from_authoritative_verdict') is True,
           'HISTORICAL_H4_VERDICT_USED')
    return {'status': 'ACTIVE_R42_V2_VERIFIED', 'verdict': 'H4_ACTIVE_PASS',
            'schema': SCHEMA, 'rt_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED',
            'official_sha256': hashlib.sha256(idle.regular(
                evidence / 'h4_active_result.json', limit=2_000_000)).hexdigest(),
            'controller_sha256': hashlib.sha256(idle.regular(
                evidence / 'h4_i10_result.json', limit=2_000_000)).hexdigest()}
