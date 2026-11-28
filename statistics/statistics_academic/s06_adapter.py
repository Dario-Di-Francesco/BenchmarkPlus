"""Read-only S06/S05 campaign admission and UINT32 CycleTime extraction.

DEV_ONLY, source-specific. The already existing S04 analyzer and S05 scenario
verifier are the scientific authorities; this module is not a new validator.
Never execute a captured campaign script or run MARTe2.
"""
from dataclasses import dataclass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from .s06_diagram import simulation_context
from .s04_adapter import (SourceError, _details, _expect_digest, _keys, _manifest,
                          _read_regular, _sha)

S04_ANALYZER_SHA = 'e6daab17574f0ddbe45e1e6cabf0c40624f0a61eaee0d53ec5604d404e72b6a5'
S05_MODULE_SHA = '13b9c97b19b87f4a3a824c94efb7e563dff388fcaa32c5a12ef089bff75c76b3'
S05_VALIDATOR_SHA = '7d5be3481f7c00991833f3102d87b7389cf104f1267e02b13fdcba04e131d4b8'
CORE_SHA = '4a8780267ac6afae255ad0a9fb2e9d1e57236bc70a29f0d8f522b24a70ceb64f'
S06_RUN_NAME = re.compile(r'S06_CORE_[A-Za-z0-9_]+\Z', re.ASCII)
SCENARIO_ID = re.compile(
    r'(?:S05_[0-9a-f]{12}|'
    r'S05_CORE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+'
    r'_F[0-9]+_D[0-9]+_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)\Z',
    re.ASCII)

SHA_PATTERN = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
TYPE_LAYOUT = {'uint32': (0x0804, 'I', 4), 'float64': (0x1008, 'd', 8)}
CYCLE_NAME = 'State1_Thread1_CycleTime'
ANALYZER_REL = 'scenarios/S04_academic/analyze_s04_repeatability.py'
S05_REL = 'scenarios/S05_academic/s05.py'
S05_VALIDATOR_REL = 'scenarios/S05_academic/validate_s05_binary.py'


class S06EvidenceError(Exception):
    """Fail closed: no valid scientific sample pool can be established."""


class S06VersionError(S06EvidenceError):
    """Installed producers do not match this DEV-only integration contract."""


@dataclass(frozen=True)
class S06Run:
    index: int
    run_verdict: str
    shutdown_status: str
    scientific_verdict: str
    timing_status: str
    bin_sha256: str
    validation_sha256: str
    samples: tuple


@dataclass(frozen=True)
class S06Campaign:
    directory: str
    campaign_id: str
    runs_root: str
    suite_root: str
    profile: str
    purpose: str
    scenario: str
    duration: int
    manifest_sha256: str
    analyzer_sha256: str
    scenario_config_sha256: str
    verification: dict
    run_entries: tuple
    eligible_runs: tuple
    # Optional for compatibility with the standalone ACTIVE campaign wrapper.
    simulation_context: dict | None = None


def _suite_root():
    # Installed module: <suite>/statistics/statistics_academic/s06_adapter.py
    path = Path(__file__).absolute()
    if path.is_symlink() or path.resolve(strict=True) != path:
        raise S06VersionError('STATISTICS_MODULE_NOT_PHYSICAL')
    return path.parents[2]


def _pin(path, expected, description):
    try:
        raw = _read_regular(path)
    except (OSError, ValueError, SourceError) as exc:
        raise S06VersionError(description + '_UNAVAILABLE') from exc
    if _sha(raw) != expected:
        raise S06VersionError(description + '_SHA_MISMATCH')
    return raw


def _campaign_location(campaign_dir):
    if not isinstance(campaign_dir, str) or not os.path.isabs(campaign_dir):
        raise S06EvidenceError('ABSOLUTE_CAMPAIGN_PATH_REQUIRED')
    if os.path.realpath(campaign_dir) != campaign_dir:
        raise S06EvidenceError('PHYSICAL_CAMPAIGN_PATH_REQUIRED')
    root = Path(campaign_dir)
    if not root.is_dir() or root.parent.name != '.s04_academic_campaigns':
        raise S06EvidenceError('S06_CAMPAIGN_DIRECTORY_INVALID')
    if not S06_RUN_NAME.fullmatch(root.name):
        raise S06EvidenceError('S06_CAMPAIGN_ID_INVALID')
    return root


def _context(root, suite):
    try:
        context = json.loads(_read_regular(root / 'campaign.json'))
    except (OSError, ValueError, UnicodeError) as exc:
        raise S06EvidenceError('CAMPAIGN_METADATA_UNREADABLE') from exc
    if not isinstance(context, dict):
        raise S06EvidenceError('CAMPAIGN_METADATA_INVALID')
    if context.get('campaign_id') != root.name or context.get('source_kind') != 'S05':
        raise S06EvidenceError('S06_S05_IDENTITY_MISMATCH')
    if context.get('scope') != 'LOCAL_ACADEMIC':
        raise S06EvidenceError('S06_SCOPE_UNSUPPORTED')
    if context.get('profile') not in ('MINIMAL', 'TEST', 'DIAGNOSTIC'):
        raise S06EvidenceError('S06_PROFILE_INVALID')
    if context.get('purpose') not in ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST'):
        raise S06EvidenceError('S06_PURPOSE_INVALID')
    if not isinstance(context.get('scenario'), str) or not SCENARIO_ID.fullmatch(context['scenario']):
        raise S06EvidenceError('S06_SCENARIO_ID_INVALID')
    if type(context.get('runs')) is not int or context['runs'] <= 0:
        raise S06EvidenceError('S06_RUN_COUNT_INVALID')
    if type(context.get('duration')) is not int or context['duration'] <= 0:
        raise S06EvidenceError('S06_DURATION_INVALID')
    if context.get('runs_root') != str(root.parent.parent) or context.get('suite') != str(suite):
        raise S06EvidenceError('S06_REGISTERED_ROOT_OR_SUITE_MISMATCH')
    return context


def _trusted_sources(root, suite, context):
    _pin(Path(__file__).with_name('statistics_core.py'), CORE_SHA, 'STATISTICS_CORE')
    pins = ((ANALYZER_REL, S04_ANALYZER_SHA, 'S04_ANALYZER'),
            (S05_REL, S05_MODULE_SHA, 'S05_MODULE'),
            (S05_VALIDATOR_REL, S05_VALIDATOR_SHA, 'S05_VALIDATOR'))
    productive = context.get('productive_sha256')
    if not isinstance(productive, dict):
        raise S06EvidenceError('PRODUCTIVE_PINS_MISSING')
    for rel, expected, label in pins:
        if productive.get(rel) != expected:
            raise S06VersionError(label + '_CAMPAIGN_PIN_UNSUPPORTED')
        _pin(suite / rel, expected, label)
        captured = root / 's04_productive_source' / Path(rel).name
        _pin(captured, expected, label + '_CAPTURE')
    return suite / ANALYZER_REL


def _scenario_model(suite, context, *, include_context=False):
    # Do not derive a binary schema from the captured BIN alone. Trust the
    # source-pinned S05 verifier and its fully checked scenario archive.
    module_path = suite / S05_REL
    previous_flag = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location('_statistics_trusted_s05', module_path)
        if spec is None or spec.loader is None:
            raise S06VersionError('TRUSTED_S05_IMPORT_UNAVAILABLE')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        info = module.verify(context['scenario'])
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise S06EvidenceError('ARCHIVED_S05_SCENARIO_UNVERIFIED: ' + str(exc)) from exc
    finally:
        sys.dont_write_bytecode = previous_flag
    profile = info.get('profiles', {}).get(context['profile'])
    if not isinstance(profile, dict) or profile.get('sha256') != context.get('source_config_sha256'):
        raise S06EvidenceError('S06_CONFIG_SCENARIO_SHA_MISMATCH')
    selected = str(suite / 'scenarios/S05_academic/scenarios' / context['scenario'] / profile['filename'])
    if context.get('selected_config') != selected:
        raise S06EvidenceError('S06_SELECTED_CONFIG_PATH_MISMATCH')
    writer = info.get('writer_signals')
    if not isinstance(writer, list) or len(writer) < 3:
        raise S06EvidenceError('S05_WRITER_SCHEMA_MISSING')
    schema = tuple((record['name'], record['type']) for record in writer)
    return (schema, simulation_context(info)) if include_context else schema


def extract_cycletime(raw, writer):
    """Minimal S05 structural decode AFTER native evidence admission.

    This checks only the layout needed to extract the third UINT32; S05 owns
    the scientific counter, time, signal-value and functional checks.
    """
    if len(writer) < 3 or [name for name, _ in writer[:3]] != [
            'Counter', 'Time', CYCLE_NAME]:
        raise S06EvidenceError('WRITER_CLOCK_COLUMNS_INVALID')
    if [kind for _, kind in writer[:3]] != ['uint32'] * 3:
        raise S06EvidenceError('WRITER_CLOCK_TYPES_INVALID')
    if any(kind not in TYPE_LAYOUT for _, kind in writer):
        raise S06EvidenceError('S05_UNSUPPORTED_SIGNAL_TYPE')
    if len({name for name, _ in writer}) != len(writer):
        raise S06EvidenceError('DUPLICATE_SIGNAL_NAMES')
    header_size = 4 + len(writer) * 38
    if len(raw) < header_size or struct.unpack_from('<I', raw)[0] != len(writer):
        raise S06EvidenceError('S05_BINARY_HEADER_INVALID')
    format_string = '<' + ''.join(TYPE_LAYOUT[kind][1] for _, kind in writer)
    record = struct.Struct(format_string)
    for index, (name, kind) in enumerate(writer):
        offset = 4 + 38 * index
        entry = raw[offset:offset + 38]
        want_type = TYPE_LAYOUT[kind][0]
        if struct.unpack_from('<H', entry)[0] != want_type:
            raise S06EvidenceError('S05_HEADER_TYPE_MISMATCH')
        if len(name.encode('ascii')) > 31 or entry[2:34] != name.encode('ascii').ljust(32, b'\x00'):
            raise S06EvidenceError('S05_HEADER_NAME_MISMATCH')
        if struct.unpack_from('<I', entry, 34)[0] != 1:
            raise S06EvidenceError('S05_HEADER_ELEMENTS_MISMATCH')
    payload = raw[header_size:]
    if not payload or len(payload) % record.size:
        raise S06EvidenceError('S05_BINARY_RECORDS_TRUNCATED_OR_EMPTY')
    return tuple(values[2] for values in record.iter_unpack(payload))


def _native_verify(root, analyzer):
    # Installed, digest-pinned executable: NOT campaign-controlled code.
    completed = subprocess.run((sys.executable, '-I', str(analyzer),
                                'verify-campaign', str(root)),
                               capture_output=True, text=True, check=False,
                               env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    try:
        details = _details(completed.stdout, completed.returncode)
    except Exception as exc:
        raise S06EvidenceError('NATIVE_CAMPAIGN_VERIFIER_OUTPUT_INVALID') from exc
    for key, expected in (('VERIFICATION_STATUS', 'PASS'),
                          ('CAMPAIGN_LIFECYCLE_STATUS', 'COMPLETED'),
                          ('EVIDENCE_INTEGRITY_STATUS', 'PASS')):
        if details.get(key) != expected:
            raise S06EvidenceError('NATIVE_S04_GATE_REJECTED: ' + key + '=' + str(details.get(key)))
    if details.get('MEASUREMENT_ELIGIBILITY') != 'NO':
        raise S06EvidenceError('S06_MEASUREMENT_ELIGIBILITY_UNSUPPORTED')
    return details


def _admission(details, context):
    requested = details.get('RUNS_REQUESTED')
    if type(requested) is not int or requested != context['runs']:
        raise S06EvidenceError('NATIVE_RUN_COUNT_MISMATCH')
    entries = details.get('RUNS')
    if not isinstance(entries, list) or len(entries) != requested:
        raise S06EvidenceError('NATIVE_RUN_LIST_INCOMPLETE')
    indices = [entry.get('INDEX') if isinstance(entry, dict) else None for entry in entries]
    if (any(type(index) is not int for index in indices) or
            sorted(indices) != list(range(1, requested + 1))):
        raise S06EvidenceError('NATIVE_RUN_INDICES_INVALID')
    return tuple(sorted(entries, key=lambda entry: entry['INDEX']))


def load_campaign(campaign_dir):
    """Verify full campaign, then acquire all individually accepted S05 BINs."""
    root = _campaign_location(campaign_dir)
    suite = _suite_root()
    context = _context(root, suite)
    analyzer = _trusted_sources(root, suite, context)
    writer, diagram = _scenario_model(suite, context, include_context=True)
    details = _native_verify(root, analyzer)
    run_entries = _admission(details, context)
    manifest_bytes = _read_regular(root / 'manifest.sha256')
    manifest = _manifest(manifest_bytes)
    terminal = _keys(_read_regular(root / 'campaign_status.txt'), 'campaign_status.txt')
    if terminal.get('MANIFEST_SHA256') != _sha(manifest_bytes):
        raise S06EvidenceError('S06_TERMINAL_MANIFEST_MISMATCH')
    admitted = []
    for entry in run_entries:
        index = entry['INDEX']
        if entry.get('RUN_VERDICT') != 'PASS':
            continue
        if (entry.get('S05_SCIENTIFIC_VERDICT') != 'PASS' or
                entry.get('S05_PROVENANCE') != 'YES' or
                entry.get('S05_EVIDENCE_INTEGRITY_STATUS') != 'PASS'):
            raise S06EvidenceError('S05_PASS_RUN_PROVENANCE_INVALID: ' + str(index))
        prefix = f'runs/run_{index:03d}'
        binrel = prefix + '/s05_output.bin'
        valrel = prefix + '/validation.txt'
        raw_bin = _expect_digest(root, binrel, manifest.get(binrel))
        validation_raw = _expect_digest(root, valrel, manifest.get(valrel))
        validation = _keys(validation_raw, 'validation.txt')
        if not (validation.get('BINARY_STATUS') == 'PASS' and
                validation.get('FUNCTIONAL_BINARY_STATUS') == 'PASS' and
                validation.get('SEMANTIC_BINARY_STATUS') == 'PASS' and
                validation.get('SCENARIO') == context['scenario'] and
                validation.get('MEASUREMENT_STATUS') == 'NOT_QUALIFIED'):
            raise S06EvidenceError('S05_VALIDATION_WITNESS_UNSUITABLE: ' + str(index))
        samples = extract_cycletime(raw_bin, writer)
        if not validation.get('COMPLETE_SAMPLE_COUNT', '').isdecimal() or int(
                validation['COMPLETE_SAMPLE_COUNT']) != len(samples):
            raise S06EvidenceError('S05_SAMPLE_COUNT_MISMATCH: ' + str(index))
        admitted.append(S06Run(index=index, run_verdict='PASS',
                               shutdown_status=entry.get('S05_SHUTDOWN_STATUS', 'UNKNOWN'),
                               scientific_verdict='PASS', timing_status='NOT_QUALIFIED',
                               bin_sha256=_sha(raw_bin), validation_sha256=_sha(validation_raw),
                               samples=samples))
    campaign = S06Campaign(str(root), root.name, str(root.parent.parent), str(suite),
                           context['profile'], context['purpose'], context['scenario'],
                           context['duration'], _sha(manifest_bytes), S04_ANALYZER_SHA,
                           context['source_config_sha256'], details, run_entries,
                           tuple(admitted), simulation_context=diagram)
    return campaign


def recheck_before_publish(campaign):
    """Repeat native integrity checks before publication; fail on any change."""
    root = _campaign_location(campaign.directory)
    if str(_suite_root()) != campaign.suite_root:
        raise S06EvidenceError('SUITE_CHANGED_BEFORE_PUBLICATION')
    context = _context(root, Path(campaign.suite_root))
    analyzer = _trusted_sources(root, Path(campaign.suite_root), context)
    _, diagram = _scenario_model(Path(campaign.suite_root), context, include_context=True)
    if diagram != campaign.simulation_context:
        raise S06EvidenceError('SIMULATION_CONTEXT_CHANGED_BEFORE_PUBLICATION')
    if _native_verify(root, analyzer) != campaign.verification:
        raise S06EvidenceError('CAMPAIGN_CHANGED_BEFORE_PUBLICATION')
    if _sha(_read_regular(root / 'manifest.sha256')) != campaign.manifest_sha256:
        raise S06EvidenceError('MANIFEST_CHANGED_BEFORE_PUBLICATION')
