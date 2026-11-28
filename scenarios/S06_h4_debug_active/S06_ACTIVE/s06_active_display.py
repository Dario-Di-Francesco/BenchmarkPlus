#!/usr/bin/env python3
"""Read-only presentation of captured S05 ACTIVE / S06 campaign evidence.

Display output never changes the official S05 verdict, S06 classification,
source evidence, iteration count, or native approval. Mode changes output only.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

MODES = ('FULL', 'CONCISE', 'VERBOSE')
MAX_DISPLAY_FILE_BYTES = 8 * 1024 * 1024
MAX_HISTORY_FILES = 3000


class DisplayError(ValueError):
    pass


def _require(ok, why):
    if not ok:
        raise DisplayError(why)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checked_file(path, max_bytes=MAX_DISPLAY_FILE_BYTES):
    """Constrain rendering to a physical regular file with a size ceiling."""
    path = Path(path)
    if not path.exists():
        return None
    st = path.lstat()
    _require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
             0 <= st.st_size <= max_bytes, 'UNSAFE_DISPLAY_FILE:' + path.name)
    return path.read_bytes()


def _json(path):
    raw = _checked_file(path)
    if raw is None:
        return None
    value = json.loads(raw.decode('utf-8'))
    _require(isinstance(value, dict), 'DISPLAY_JSON_NOT_OBJECT:' + path.name)
    return value


def _txt(path):
    content = _checked_file(path)
    return None if content is None else content.decode('utf-8', errors='replace')


def _fields(content):
    result = {}
    for line in (content or '').splitlines():
        if '=' in line:
            key, value = line.split('=', 1)
            if re.fullmatch(r'[A-Z][A-Z0-9_]*', key, re.ASCII):
                result[key] = value
    return result


def _block(title, payload, limit=None):
    if payload is None:
        print(f'===== {title} -- NOT AVAILABLE =====', flush=True)
        return
    if limit is not None and len(payload) > limit:
        print(f'===== {title} -- TOO LARGE TO DISPLAY; retained in evidence =====', flush=True)
        return
    print(f'===== {title} -- START =====', flush=True)
    sys.stdout.write(payload)
    if payload and not payload.endswith('\n'):
        sys.stdout.write('\n')
    print(f'===== {title} -- END =====', flush=True)


def _field_line(label, value):
    if value is not None:
        print(f'  {label}: {value}', flush=True)


def render_run(child, index, count, mode='FULL', authenticated=False):
    """Display ONLY previously copied evidence, never launch MARTe2.

    authenticated must come from the engine's sealed S05 check or from a
    successfully SHA-validated historic campaign, not from user-provided JSON.
    """
    _require(mode in MODES, 'INVALID_DISPLAY_MODE')
    child = Path(child)
    _require(child.is_dir() and not child.is_symlink(), 'UNSAFE_DISPLAY_RUN_DIR')
    evidence = child / 'original_s05_evidence'
    _require(not evidence.is_symlink(), 'UNSAFE_DISPLAY_EVIDENCE_DIR')
    if (evidence/'evidence').is_dir():
        return render_semantic_run(child,index,count,mode,authenticated)
    original = _json(child / 'original_launcher_report.json')
    official = _json(evidence / 's05_active_result.json')
    assessment = _json(child / 'authenticated_active_verdict.json')
    functional = _json(child / 's06_functional_classification.json')
    fields = _fields(_txt(evidence / 's05_summary.txt'))
    status = 'AUTHENTICATED' if authenticated and assessment is not None and functional is not None else 'PARTIAL / UNVERIFIED'
    print(f'\n{"="*64}\nS06 MARTe DEBUG ACTIVE — RUN {index}/{count} — {status}\n{"="*64}', flush=True)
    for name, key in (('Scenario', 'SCENARIO_ID'), ('Profile', 'PROFILE'),
                      ('Execution mode', 'EXECUTION_MODE')):
        _field_line(name, fields.get(key))
    if mode != 'CONCISE':
        # The exact S05 student/DEBUG view is the visual reference for S06 ACTIVE.
        # Replay retained bytes only: never generate synthetic ACK / FORCE events.
        _block(f'S06 ACTIVE RUN {index}/{count} -- original S05 student_active.log',
               _txt(child / 'student_active.log'))
        _block(f'S06 ACTIVE RUN {index}/{count} -- run.log', _txt(evidence / 'run.log'))
        _block(f'S06 ACTIVE RUN {index}/{count} -- active_session.txt',
               _txt(evidence / 'active_session.txt'))
        _block(f'S06 ACTIVE RUN {index}/{count} -- original S05 validation.txt',
               _txt(evidence / 'validation.txt'))
    if mode == 'VERBOSE':
        _block(f'S06 ACTIVE RUN {index}/{count} -- original S05 s05_summary.txt',
               _txt(evidence / 's05_summary.txt'))

    print('--- S05 SCIENCE / MARTe2 ---', flush=True)
    for label, key in (
        ('Functional', 'FUNCTIONAL_STATUS'), ('Ordinary semantic', 'SEMANTIC_STATUS'),
        ('Shutdown', 'SHUTDOWN_STATUS'), ('Process reaped', 'RUNNER_REAPED'),
        ('Debug ports clear', 'CLOSEOUT_PORTS_CLEAR'),
        ('Unknown runtime errors', 'UNKNOWN_RUNTIME_ERROR_COUNT'),
        ('Timing', 'TIMING_STATUS'), ('Measurement eligibility', 'MEASUREMENT_ELIGIBILITY'),
    ):
        _field_line(label, fields.get(key))
    if official is not None:
        binary = official.get('components', {}).get('binary', {})
        protocol = official.get('components', {}).get('protocol', {})
        print('--- S05 MARTe DEBUG ACTIVE ---', flush=True)
        _field_line('Binary ACTIVE validation', binary.get('binary_active_status'))
        _field_line('Recorded samples', binary.get('records'))
        _field_line('Signal count', binary.get('signal_count'))
        _field_line('Protocol validation', protocol.get('protocol_components_status'))
        _field_line('FORCE/UNFORCE observed', protocol.get('force_and_unforce_observed'))
        if binary.get('graph_schema'):
            _field_line('Stable graph samples (all FORCE targets)', binary.get('graph_stable_all_force_samples'))
            _field_line('Transition records (not stable samples)', binary.get('graph_transition_records'))
            _field_line('Propagated signals', ', '.join(binary.get('propagated_signals', [])) or '(none)')
        for signal, phase in sorted(binary.get('force_phases', {}).items()):
            if isinstance(phase, dict):
                restored = (authenticated and binary.get('binary_active_status') == 'PASS'
                            and protocol.get('force_and_unforce_observed') is True)
                restore_label = ('UNFORCE/after' if restored else 'EXPECTED_BASELINE')
                print(f'  {signal}: baseline={phase.get("baseline")} -> FORCE={phase.get("forced_value")}'
                      f' -> {restore_label}={phase.get("baseline")} '
                      f'(before={phase.get("before_samples")},'
                      f' forced={phase.get("samples")}, after={phase.get("after_samples")})' +
                      (' [common stable window]' if phase.get('phase_scope') else ''), flush=True)
        operations = protocol.get('observed_operations', {})
        for operation in ('trace', 'value', 'monitor', 'force'):
            value = operations.get(operation)
            if isinstance(value, list):
                _field_line(operation.upper(), ', '.join(map(str, value)) or '(none)')
        if binary.get('binary_active_status') == 'PASS' and fields.get('SEMANTIC_STATUS') == 'FAIL':
            print('  Note: ordinary S05 semantic FAIL can reflect intentional FORCE;',
                  'ACTIVE and official verdicts remain separate.', flush=True)
    print('--- RUN VERDICTS ---', flush=True)
    _field_line('Original S05', official.get('verdict') if official else
                (original or {}).get('official_verdict'))
    _field_line('S06 functional', (functional or {}).get('classification'))
    _field_line('Official S05 (as retained by S06)', (functional or {}).get('official_s05_verdict'))
    if not authenticated:
        print('  Evidence is partial or unverified: NO functional PASS is inferred.', flush=True)
    print(f'===== S06 ACTIVE RUN {index}/{count} END =====', flush=True)


def render_semantic_run(child,index,count,mode,authenticated):
    """Presentation only: original S05 SEMANTIC reports, no inferred verdicts."""
    base=child/'original_s05_evidence';evidence=base/'evidence'
    result=_json(evidence/'result.json') or {}
    scope=_json(evidence/'scope.json') or {}
    assessment=_json(child/'authenticated_active_verdict.json')
    functional=_json(child/'s06_functional_classification.json')
    verified=authenticated and assessment is not None and functional is not None
    print(f'\nS06 MARTe DEBUG ACTIVE — RUN {index}/{count} — '+('AUTHENTICATED' if verified else 'PARTIAL / UNVERIFIED'))
    _field_line('Scenario',scope.get('scenario_name'));_field_line('Profile',scope.get('profile'))
    _field_line('Nominal duration (s)',scope.get('scenario_duration_s'))
    _field_line('Private native window (s)',scope.get('native_s'))
    _field_line('Observation mode',scope.get('mode'))
    if mode!='CONCISE':
        _block(f'S06 ACTIVE RUN {index}/{count} -- original S05 native_launcher.log',_txt(evidence/'native_launcher.log'))
        native=base/'native_runs'
        dirs=list(native.iterdir()) if native.is_dir() else []
        if len(dirs)==1 and dirs[0].is_dir() and not dirs[0].is_symlink():
            _block(f'S06 ACTIVE RUN {index}/{count} -- original run.log',_txt(dirs[0]/'run.log'))
        for name in ('controller_result.json','validation_original.json','validation_dynamic.json','force_counter_journal.json'):
            _block(f'S06 ACTIVE RUN {index}/{count} -- original {name}',_txt(evidence/name))
    science=result.get('scientific_validation',{})
    _field_line('Original functional binary',science.get('FUNCTIONAL_BINARY_STATUS'))
    _field_line('Original semantic binary',science.get('SEMANTIC_BINARY_STATUS'))
    _field_line('Recorded samples',science.get('COMPLETE_SAMPLE_COUNT'))
    _field_line('Dynamic semantic binary',result.get('dynamic_semantic_status'))
    _field_line('TRACE',result.get('trace_requested_status'));_field_line('MONITOR',result.get('monitor_requested_status'))
    control=result.get('control',{})
    for label,key in (('FORCE ACK','force_ack_count'),('FORCE observed','force_observed_count'),('UNFORCE ACK','unforce_ack_count'),('Restored','restored_count')):
        _field_line(label,control.get(key))
    _field_line('S05 general result',result.get('status'))
    if verified:
        _field_line('S06 functional',functional.get('classification'))
        _field_line('Shutdown',assessment.get('shutdown_status'))
    else:print('Evidence is partial or unverified: NO functional PASS is inferred.')
    print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO')
    print(f'===== S06 ACTIVE RUN {index}/{count} END =====',flush=True)


def render_summary(folder, status, count, completed, official_passes,
                   known_shutdown_anomalies, abort_reason, classification):
    print('\n' + '=' * 64, flush=True)
    print('S06 MARTe DEBUG ACTIVE — CAMPAIGN SUMMARY', flush=True)
    print('=' * 64, flush=True)
    for key, value in (
        ('Status', status), ('Requested runs', count), ('Functionally accepted', completed),
        ('Official S05 PASS', official_passes),
        ('Known MARTe2 shutdown anomalies', known_shutdown_anomalies),
        ('S06 functional classification', classification),
        ('Abort reason', abort_reason or 'NONE'),
        ('Native-session qualification', 'NOT_CLAIMED'),
        ('Timing', 'NOT_QUALIFIED'), ('Measurement eligibility', 'NO'),
        ('Campaign evidence', folder),
    ):
        print(f'  {key}: {value}', flush=True)
    print('=' * 64, flush=True)


def verify_history_manifest(folder):
    """Read-only, exhaustive SHA-256 check of one closed S06 campaign."""
    folder = Path(folder)
    _require(folder.is_dir() and not folder.is_symlink(), 'HISTORY_DIR_NOT_PHYSICAL')
    manifesto = folder / 'manifest.sha256'
    raw = _checked_file(manifesto, 2 * 1024 * 1024)
    _require(raw is not None, 'HISTORY_MANIFEST_MISSING')
    seen = set()
    for line in raw.decode('ascii').splitlines():
        m = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._/-]+)', line, re.ASCII)
        _require(m is not None, 'HISTORY_MANIFEST_MALFORMED')
        sha, rel = m.groups()
        p = Path(rel)
        _require(not p.is_absolute() and all(c not in ('', '.', '..') for c in p.parts)
                 and rel != 'manifest.sha256' and rel not in seen,
                 'HISTORY_MANIFEST_UNSAFE_PATH')
        path = folder / p
        _require(path.is_file() and not path.is_symlink() and
                 path.resolve(strict=True).is_relative_to(folder.resolve(strict=True)) and
                 _sha(path) == sha, 'HISTORY_MANIFEST_SHA_MISMATCH:' + rel)
        seen.add(rel)
    actual = set()
    for idx, item in enumerate(folder.rglob('*'), start=1):
        _require(idx <= MAX_HISTORY_FILES, 'HISTORY_TOO_MANY_FILES')
        _require(not item.is_symlink(), 'HISTORY_SYMLINK_FORBIDDEN')
        _require(item.is_file() or item.is_dir(), 'HISTORY_SPECIAL_FILE_FORBIDDEN')
        if item.is_file():
            actual.add(item.relative_to(folder).as_posix())
    _require(actual - {'manifest.sha256'} == seen, 'HISTORY_MANIFEST_INCOMPLETE')
    return len(seen)


def list_history(ns):
    """Only the current package's private S06 namespace; no cross-project scan."""
    ns = Path(ns)
    if not ns.exists():
        return []
    _require(ns.is_dir() and not ns.is_symlink(), 'UNSAFE_HISTORY_NAMESPACE')
    items = sorted((p for p in ns.iterdir() if re.fullmatch(
        r'S06_ACTIVE_[0-9]{8}T[0-9]{6}Z_[0-9a-f]{8}', p.name, re.ASCII)),
        reverse=True)
    for item in items:
        _require(item.is_dir() and not item.is_symlink(), 'UNSAFE_HISTORY_CAMPAIGN')
    return items


def render_history_campaign(folder, mode='FULL'):
    count = verify_history_manifest(folder)
    metadata = _json(folder / 'campaign.json') or {}
    summary = _json(folder / 'final_summary.json') or {}
    requested = metadata.get('requested', 0)
    print(f'\nS06_ACTIVE_HISTORY_INTEGRITY=PASS ({count} sealed files)', flush=True)
    print(f'Campaign: {folder.name} | {metadata.get("purpose")} | requested={requested}', flush=True)
    print(f'Status: {summary.get("status")} | accepted={summary.get("functional_accepted_runs")}', flush=True)
    for run in sorted(folder.glob('run_[0-9][0-9][0-9]')):
        index = int(run.name.split('_')[1])
        verified = (run / 'authenticated_active_verdict.json').is_file() and (
            run / 's06_functional_classification.json').is_file()
        render_run(run, index, requested, mode, authenticated=verified)
    render_summary(folder, summary.get('status', 'UNKNOWN'), requested,
                   summary.get('functional_accepted_runs', 0),
                   summary.get('official_s05_passes', 0),
                   summary.get('known_shutdown_anomalies', 0),
                   summary.get('abort_reason'),
                   summary.get('scientific_campaign_status', 'UNKNOWN'))
