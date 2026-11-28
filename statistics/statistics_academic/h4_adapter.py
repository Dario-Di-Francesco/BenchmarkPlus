"""Read a completed, locally registered H4 V2 campaign without writing evidence.

The pinned native validator owns the scientific gates. The recorded results root
must equal the analyzed physical root: external/historical copied campaigns are
not admitted by this student flow. Same-UID hostile writers are out of scope.
"""
import json
import os
from pathlib import Path
import re
import types

from .s04_adapter import SourceError, _read_regular, _samples_from_bin, _sha

VALIDATOR_SHA256 = '9f3180c09ddb09bb09df961705eb1275d2d27d4e829938995479eabb2c7fc007'
CAMPAIGN_STATUS = 'PASS_LOCAL_FUNCTIONAL_SEMANTIC_REPEATABILITY'
TIMING = 'NOT_VALID_PRIORITY_NOT_APPLIED'
SHUTDOWNS = ('PASS_CLEAN_SHUTDOWN', 'PASS_KNOWN_SHUTDOWN_ANOMALY')
_ID = re.compile(
    r'(?:S04H4_STANDALONE_V2_\d{8}T\d{6}Z_[0-9a-f]{8}|'
    r'S04_DEBUG_IDLE_\d{8}T\d{6}Z_[1-9][0-9]*X[1-9][0-9]*_'
    r'(?:MINIMAL|TEST|DIAGNOSTIC)_[0-9a-f]{8})')
_NEW_ID = re.compile(
    r'S04_DEBUG_IDLE_\d{8}T\d{6}Z_([1-9][0-9]*)X([1-9][0-9]*)_'
    r'(MINIMAL|TEST|DIAGNOSTIC)_[0-9a-f]{8}')
_SHA = re.compile(r'[0-9a-f]{64}')


def overlaps(first, second):
    """Absolute lexical components only: never stat/resolve recorded originals."""
    first, second = os.path.normpath(first), os.path.normpath(second)
    common = os.path.commonpath((first, second))
    return common == first or common == second


def read_campaign(path):
    """Retain campaign.json once, without asserting native manifest-byte linkage."""
    try:
        if not isinstance(path, str) or not os.path.isabs(path) or os.path.realpath(path) != path:
            raise SourceError('PHYSICAL_CAMPAIGN_PATH_REQUIRED')
        campaign = Path(path)
        if (campaign.parent.name != '.s04h4_standalone_v2' or
                _ID.fullmatch(campaign.name) is None or not campaign.is_dir()):
            raise SourceError('H4_V2_CAMPAIGN_REQUIRED')
        raw = _read_regular(campaign / 'campaign.json')
        meta = json.loads(raw)
        if not isinstance(meta, dict):
            raise SourceError('CAMPAIGN_METADATA_INVALID')
        if meta.get('human_acceptance') != 'NO':
            raise SourceError('HUMAN_ACCEPTANCE_UNSUPPORTED')
        expected = {'campaign_id': campaign.name, 'scenario': 'S03H4',
                    'mode': 'DEBUG_IDLE', 'stage': 'S04_H4_STANDALONE_V2',
                    'measurement_eligibility': 'NO'}
        if any(meta.get(key) != value for key, value in expected.items()):
            raise SourceError('CAMPAIGN_METADATA_INVALID')
        if (meta.get('profile') not in ('MINIMAL', 'TEST', 'DIAGNOSTIC') or
                meta.get('purpose') not in ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST') or
                type(meta.get('count')) is not int or type(meta.get('duration_seconds')) is not int):
            raise SourceError('CAMPAIGN_METADATA_INVALID')
        new_id = _NEW_ID.fullmatch(campaign.name)
        if new_id is not None and (int(new_id.group(1)), int(new_id.group(2)),
                                   new_id.group(3)) != (meta['duration_seconds'], meta['count'],
                                                        meta['profile']):
            raise SourceError('CAMPAIGN_NAME_METADATA_MISMATCH')
        root = campaign.parent.parent
        for key in ('results_root', 'suite_root'):
            value = meta.get(key)
            if not isinstance(value, str) or not os.path.isabs(value) or '\x00' in value or os.path.normpath(value) != value:
                raise SourceError('RECORDED_ROOT_INVALID')
        if meta['results_root'] != str(root):
            raise SourceError('ONLY_REGISTERED_LOCAL_CAMPAIGNS_SUPPORTED')
        if overlaps(str(root), meta['suite_root']):
            raise SourceError('SUITE_RESULTS_ROOT_OVERLAP')
        registered = os.environ.get('MARTE_P4_RUNS_ROOT')
        if registered is not None and registered != str(root):
            raise SourceError('REGISTERED_RESULTS_ROOT_MISMATCH')
        suite = os.environ.get('MARTE_P4_SUITE_ROOT')
        if suite is not None and suite != meta['suite_root']:
            raise SourceError('REGISTERED_SUITE_ROOT_MISMATCH')
        return root, meta, _sha(raw)
    except SourceError:
        raise
    except (OSError, ValueError, TypeError, RecursionError) as error:
        raise SourceError('CAMPAIGN_INPUT_INVALID') from error


def load_validator(path, campaign_dir):
    """Authenticate once, then execute precisely that buffer, never import its name."""
    if (not isinstance(path, str) or not os.path.isabs(path) or
            overlaps(os.path.abspath(path), campaign_dir)):
        raise ValueError('EXTERNAL_ABSOLUTE_VALIDATOR_REQUIRED')
    raw = _read_regular(Path(path))
    if _sha(raw) != VALIDATOR_SHA256:
        raise ValueError('VALIDATOR_SHA256_MISMATCH')
    module = types.ModuleType('_statistics_h4_pinned_validator')
    module.__file__ = path
    exec(compile(raw, '<SHA256:' + VALIDATOR_SHA256 + '>', 'exec'), module.__dict__)
    return module


def check_result(result, meta):
    """Check consumed fields, not a new general schema or duplicate native gate."""
    def require(ok):
        if not ok:
            raise SourceError('VALIDATOR_RESULT_INVALID')

    require(isinstance(result, dict))
    for key, value in {'campaign_id': meta['campaign_id'],
                       'campaign_status': CAMPAIGN_STATUS, 'profile': meta['profile'],
                       'debug_idle': 'PASS', 'timing_valid': 'NO',
                       'measurement_eligibility': 'NO', 'historical_human_acceptance': 'NO',
                       'source_origin_independently_attested': 'NO',
                       'external_suite_hashes_reauthenticated_from_archive': 'NO'}.items():
        require(result.get(key) == value)
    for key, value in (('runs_requested', meta['count']), ('runs_validated', meta['count']),
                       ('duration_seconds', meta['duration_seconds'])):
        require(type(result.get(key)) is int and result[key] == value)
    runs = result.get('runs')
    require(isinstance(runs, list) and len(runs) == meta['count'] and len(runs) > 0)
    names = set()
    total = 0
    for index, run in enumerate(runs, 1):
        require(isinstance(run, dict))
        require(type(run.get('run_index')) is int and run['run_index'] == index)
        name = run.get('run_name')
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9._ -]+', name) is not None
                and name not in ('.', '..') and name not in names)
        names.add(name)
        require(type(run.get('samples')) is int and run['samples'] > 0)
        total += run['samples']
        for key in ('binary_sha256', 'csv_sha256'):
            require(isinstance(run.get(key), str) and _SHA.fullmatch(run[key]) is not None)
        require(run.get('shutdown') in SHUTDOWNS)
        for key, value in {'functional': 'PASS', 'semantic': 'PASS', 'debug_idle': 'PASS',
                           'profile': meta['profile'], 'timing': TIMING}.items():
            require(run.get(key) == value)
    require(type(result.get('total_samples')) is int and result['total_samples'] == total)
    return result


def validate(module, root, meta):
    try:
        result = module.validate_campaign(root, meta['campaign_id'])
    except Exception as error:
        # Preserve native reason separately; never expose a traceback as a PASS.
        raise SourceError('NATIVE_VALIDATION_FAILED', str(error)) from error
    return check_result(result, meta)


def acquire_runs(root, native, selected_index=None):
    """Each used BIN is read once; SHA and decoding consume exactly those bytes."""
    samples = {}
    for run in native['runs']:
        index = run['run_index']
        if selected_index is not None and index != selected_index:
            continue
        directory = root / run['run_name']
        try:
            if os.path.realpath(directory) != str(directory) or not directory.is_dir():
                raise SourceError('RUN_PATH_UNSAFE')
            raw = _read_regular(directory / 's03_output.bin')
            if _sha(raw) != run['binary_sha256']:
                raise SourceError('BIN_SHA256_MISMATCH')
            values = _samples_from_bin(raw)
            if len(values) != run['samples']:
                raise SourceError('BIN_SAMPLE_COUNT_MISMATCH')
            samples[index] = values
        except SourceError:
            raise
        except (OSError, ValueError, TypeError) as error:
            raise SourceError('BIN_READ_OR_DECODE_FAILED') from error
    return samples
