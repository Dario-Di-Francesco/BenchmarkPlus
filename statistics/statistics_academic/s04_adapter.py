"""D3.1 candidate: one offline S04 H3 run -> verified raw UINT32 samples.

Does not launch MARTe or write into S04. The captured S04 analyzer is executable
code: accept ONLY campaigns from the user's locally controlled S04 suite.
"""
import hashlib
import json
import os
import re
import stat
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ANALYZER_REL = 's04_productive_source/analyze_s04_repeatability.py'
ANALYZER_KEY = 'scenarios/S04_academic/analyze_s04_repeatability.py'
SIGNALS = (('Counter', 1), ('Time', 1), ('State1_Thread1_CycleTime', 1),
           ('SentinelScalarA', 1), ('SentinelScalarB', 1), ('SentinelVector', 3))
CORE_SHA256 = '4a8780267ac6afae255ad0a9fb2e9d1e57236bc70a29f0d8f522b24a70ceb64f'
_SHA = re.compile(r'[0-9a-f]{64}\Z')
_MANIFEST_LINE = re.compile(r'([0-9a-f]{64}) [ *]([A-Za-z0-9._ /-]+)\Z')


class SourceError(Exception):
    """The selected run cannot be used for descriptive statistics."""


class AnalyzerVersionMismatch(SourceError):
    """Captured analyzer does not match the campaign's recorded identity."""


@dataclass(frozen=True)
class VerifiedRun:
    campaign_dir: str
    campaign_id: str
    run_index: int
    profile: str
    duration: int
    runs_root: str
    analyzer_sha256: str
    manifest_sha256: str
    bin_sha256: str
    validation_sha256: str
    verifier_rc: int
    verification: dict
    validation: dict
    samples: tuple


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read_regular(path):
    """Read one regular file once; reject a final symlink or changed inode."""
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise SourceError('NOT_A_REGULAR_FILE: ' + str(path))
        with os.fdopen(fd, 'rb', closefd=False) as f:
            data = f.read()
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        def sig(s):
            return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if sig(before) != sig(after) or sig(after) != sig(named):
            raise SourceError('FILE_CHANGED_DURING_READ: ' + str(path))
        return data
    finally:
        os.close(fd)


def _keys(text, name):
    result = {}
    for line in text.decode('utf-8', 'strict').splitlines():
        match = re.fullmatch(r'([A-Z][A-Z0-9_]*)=(.*)', line)
        if match:
            key, value = match.groups()
            if key in result or not value:
                raise SourceError('DUPLICATE_OR_EMPTY_FIELD: ' + name + ':' + key)
            result[key] = value
    return result


def _manifest(raw):
    entries = {}
    for line in raw.decode('ascii').splitlines():
        found = _MANIFEST_LINE.fullmatch(line)
        if not found:
            raise SourceError('INVALID_MANIFEST_LINE')
        digest, path = found.groups()
        if (path.startswith('/') or any(p in ('', '.', '..') for p in path.split('/'))
                or path in entries):
            raise SourceError('INVALID_MANIFEST_PATH')
        entries[path] = digest
    if not entries:
        raise SourceError('EMPTY_MANIFEST')
    return entries


def _expect_digest(root, rel, expected):
    if not expected or not _SHA.fullmatch(expected):
        raise SourceError('MISSING_OR_INVALID_MANIFEST_ENTRY: ' + rel)
    data = _read_regular(root / rel)
    if _sha(data) != expected:
        raise SourceError('FILE_SHA256_MISMATCH: ' + rel)
    return data


def _samples_from_bin(data):
    if len(data) < 232:
        raise SourceError('BIN_HEADER_TOO_SHORT')
    if struct.unpack_from('<I', data)[0] != len(SIGNALS):
        raise SourceError('BIN_SIGNAL_COUNT_MISMATCH')
    offset = 4
    for expected_name, expected_elements in SIGNALS:
        if data[offset:offset+2] != bytes.fromhex('0408'):
            raise SourceError('BIN_SIGNAL_TYPE_MISMATCH')
        offset += 2
        name_bytes = data[offset:offset+32]
        offset += 32
        try:
            name = name_bytes.split(b'\x00', 1)[0].decode('ascii')
        except UnicodeDecodeError as exc:
            raise SourceError('BIN_INVALID_SIGNAL_NAME') from exc
        elements = struct.unpack_from('<I', data, offset)[0]
        offset += 4
        if (name, elements) != (expected_name, expected_elements):
            raise SourceError('BIN_SIGNAL_LAYOUT_MISMATCH')
    if offset != 232 or (len(data) - offset) % 32 or len(data) == offset:
        raise SourceError('BIN_PAYLOAD_SIZE_INVALID')
    return tuple(record[2] for record in struct.iter_unpack('<8I', data[232:]))


def _details(stdout, returncode):
    if returncode not in (0, 10, 20):
        raise SourceError('S04_ANALYZER_ABNORMAL_EXIT: ' + str(returncode))
    matches = [line[len('DETAILS_JSON='):] for line in stdout.splitlines()
               if line.startswith('DETAILS_JSON=')]
    if len(matches) != 1:
        raise SourceError('DETAILS_JSON_MISSING_OR_MULTIPLE')
    try:
        result = json.loads(matches[0])
    except (ValueError, TypeError) as exc:
        raise SourceError('DETAILS_JSON_INVALID') from exc
    if not isinstance(result, dict) or not isinstance(result.get('RUNS'), list):
        raise SourceError('DETAILS_JSON_MISSING_REQUIRED_KEYS')
    return result


def _apply_gates(details, index):
    for field, wanted in (('VERIFICATION_STATUS', 'PASS'),
                          ('CAMPAIGN_LIFECYCLE_STATUS', 'COMPLETED'),
                          ('EVIDENCE_INTEGRITY_STATUS', 'PASS')):
        if details.get(field) != wanted:
            raise SourceError('S04_GATE_REJECTED: ' + field)
    selected = [run for run in details['RUNS']
                if isinstance(run, dict) and type(run.get('INDEX')) is int
                and run['INDEX'] == index]
    if len(selected) != 1 or selected[0].get('RUN_VERDICT') != 'PASS':
        raise SourceError('S04_RUN_NOT_UNIQUELY_PASS')
    # Do not gate on global REPEATABILITY_STATUS (Human R-03 decision).


def load_verified_run(campaign_dir, run_index):
    if type(run_index) is not int or run_index <= 0:
        raise SourceError('POSITIVE_RUN_INDEX_REQUIRED')
    if not isinstance(campaign_dir, str) or not os.path.isabs(campaign_dir):
        raise SourceError('ABSOLUTE_CAMPAIGN_PATH_REQUIRED')
    if os.path.realpath(campaign_dir) != campaign_dir:
        raise SourceError('PHYSICAL_CAMPAIGN_PATH_REQUIRED')
    root = Path(campaign_dir)
    if not root.is_dir() or root.parent.name != '.s04_academic_campaigns':
        raise SourceError('INVALID_CAMPAIGN_DIRECTORY')
    try:
        context = json.loads(_read_regular(root / 'campaign.json'))
        if not isinstance(context, dict):
            raise SourceError('INVALID_CAMPAIGN_JSON')
        expected = context['productive_sha256'][ANALYZER_KEY]
        if not isinstance(expected, str) or not _SHA.fullmatch(expected):
            raise SourceError('INVALID_ANALYZER_PIN')
        analyzer = root / ANALYZER_REL
        analyzer_data = _read_regular(analyzer)
        if _sha(analyzer_data) != expected:
            raise AnalyzerVersionMismatch('ANALYZER_VERSION_MISMATCH')
        # This invokes the campaign-captured executable, never a replacement.
        # No user-supplied shell arguments, no new interpreter dependencies.
        completed = subprocess.run([sys.executable, '-I', str(analyzer),
                                    'verify-campaign', campaign_dir],
                                   capture_output=True, text=True, check=False)
        details = _details(completed.stdout, completed.returncode)
        _apply_gates(details, run_index)
        terminal = _keys(_read_regular(root / 'campaign_status.txt'), 'campaign_status')
        manifest_bytes = _read_regular(root / 'manifest.sha256')
        manifest_sha = _sha(manifest_bytes)
        if terminal.get('MANIFEST_SHA256') != manifest_sha:
            raise SourceError('TERMINAL_MANIFEST_MISMATCH')
        entries = _manifest(manifest_bytes)
        prefix = 'runs/run_' + str(run_index).zfill(3)
        bin_rel, val_rel = prefix + '/s03_output.bin', prefix + '/validation.txt'
        # The very same BIN byte buffer is hashed and decoded, no second read.
        raw_bin = _expect_digest(root, bin_rel, entries.get(bin_rel))
        samples = _samples_from_bin(raw_bin)
        validation_bytes = _expect_digest(root, val_rel, entries.get(val_rel))
        validation = _keys(validation_bytes, 'validation.txt')
        try:
            count_str = validation['COMPLETE_SAMPLE_COUNT']
            if not re.fullmatch('[0-9]+', count_str):
                raise ValueError('nondecimal count')
            count = int(count_str)
        except (KeyError, ValueError, OverflowError) as exc:
            raise SourceError('INVALID_VALIDATION_SAMPLE_COUNT') from exc
        if count != len(samples) or not samples:
            raise SourceError('SAMPLE_COUNT_MISMATCH')
        if not validation.get('TIMING_STATUS'):
            raise SourceError('MISSING_TIMING_STATUS')
        runs_root = context['runs_root']
        if not isinstance(runs_root, str) or not os.path.isabs(runs_root):
            raise SourceError('INVALID_RUNS_ROOT')
        if not isinstance(context.get('campaign_id'), str) or context['campaign_id'] != root.name:
            raise SourceError('CAMPAIGN_ID_MISMATCH')
        return VerifiedRun(campaign_dir=campaign_dir, campaign_id=context['campaign_id'],
                           run_index=run_index, profile=context['profile'],
                           duration=context['duration'], runs_root=runs_root,
                           analyzer_sha256=expected, manifest_sha256=manifest_sha,
                           bin_sha256=_sha(raw_bin), validation_sha256=_sha(validation_bytes),
                           verifier_rc=completed.returncode, verification=details,
                           validation=validation, samples=samples)
    except (OSError, UnicodeError, KeyError, TypeError, ValueError,
            subprocess.SubprocessError) as exc:
        raise SourceError('S04_SOURCE_READ_OR_VERIFY_FAILED: ' + str(exc)) from exc


@dataclass(frozen=True)
class VerifiedCampaign:
    """A single analyzer verification with complete admission and verified PASS samples."""
    campaign_dir: str
    campaign_id: str
    runs_root: str
    profile: str
    duration: int
    analyzer_sha256: str
    manifest_sha256: str
    verifier_rc: int
    verification: dict
    run_entries: tuple
    eligible_runs: tuple


def load_verified_campaign(campaign_dir):
    """One pinned S04 verify-campaign call; single-read each eligible BIN.

    Non-PASS runs are recorded, not read for statistics. A PASS run whose
    evidence is corrupted fails the *whole* analysis rather than being hidden.
    The captured analyzer is executable code: local trusted S04 campaigns only.
    """
    if not isinstance(campaign_dir, str) or not os.path.isabs(campaign_dir):
        raise SourceError('ABSOLUTE_CAMPAIGN_PATH_REQUIRED')
    if os.path.realpath(campaign_dir) != campaign_dir:
        raise SourceError('PHYSICAL_CAMPAIGN_PATH_REQUIRED')
    root = Path(campaign_dir)
    if not root.is_dir() or root.parent.name != '.s04_academic_campaigns':
        raise SourceError('INVALID_CAMPAIGN_DIRECTORY')
    try:
        context = json.loads(_read_regular(root / 'campaign.json'))
        if not isinstance(context, dict):
            raise SourceError('INVALID_CAMPAIGN_JSON')
        if context.get('campaign_id') != root.name:
            raise SourceError('CAMPAIGN_ID_MISMATCH')
        runs_root = context.get('runs_root')
        if not isinstance(runs_root, str) or not os.path.isabs(runs_root):
            raise SourceError('INVALID_RUNS_ROOT')
        expected = context['productive_sha256'][ANALYZER_KEY]
        if not isinstance(expected, str) or not _SHA.fullmatch(expected):
            raise SourceError('INVALID_ANALYZER_PIN')
        analyzer_data = _read_regular(root / ANALYZER_REL)
        if _sha(analyzer_data) != expected:
            raise AnalyzerVersionMismatch('ANALYZER_VERSION_MISMATCH')
        completed = subprocess.run([sys.executable, '-I', str(root / ANALYZER_REL),
                                    'verify-campaign', campaign_dir],
                                   capture_output=True, text=True, check=False)
        details = _details(completed.stdout, completed.returncode)
        for key, value in (('VERIFICATION_STATUS', 'PASS'),
                           ('CAMPAIGN_LIFECYCLE_STATUS', 'COMPLETED'),
                           ('EVIDENCE_INTEGRITY_STATUS', 'PASS')):
            if details.get(key) != value:
                reason = details.get('VERIFICATION_REASON', 'UNKNOWN')
                raise SourceError('S04_GATE_REJECTED: ' + key + ' (' + str(reason) + ')')
        requested = details.get('RUNS_REQUESTED')
        if type(requested) is not int or requested <= 0:
            raise SourceError('INVALID_RUNS_REQUESTED')
        if 'runs' in context and context['runs'] != requested:
            raise SourceError('RUNS_REQUESTED_CONTEXT_MISMATCH')
        raw_entries = details['RUNS']
        indices = [record.get('INDEX') if isinstance(record, dict) else None
                   for record in raw_entries]
        if (len(raw_entries) != requested or any(type(index) is not int for index in indices)
                or sorted(indices) != list(range(1, requested + 1))):
            raise SourceError('INCOMPLETE_OR_NON_UNIQUE_RUN_INDEX_SET')
        sorted_entries = sorted(raw_entries, key=lambda record: record['INDEX'])
        for record in sorted_entries:
            if not isinstance(record.get('RUN_VERDICT'), str) or not record['RUN_VERDICT']:
                raise SourceError('RUN_VERDICT_MISSING')
        terminal = _keys(_read_regular(root / 'campaign_status.txt'), 'campaign_status')
        manifest_bytes = _read_regular(root / 'manifest.sha256')
        manifest_sha = _sha(manifest_bytes)
        if terminal.get('MANIFEST_SHA256') != manifest_sha:
            raise SourceError('TERMINAL_MANIFEST_MISMATCH')
        entries = _manifest(manifest_bytes)
        eligible = []
        for record in sorted_entries:
            index = record['INDEX']
            if record['RUN_VERDICT'] != 'PASS':
                continue
            prefix = 'runs/run_' + str(index).zfill(3)
            bin_rel, val_rel = prefix + '/s03_output.bin', prefix + '/validation.txt'
            raw_bin = _expect_digest(root, bin_rel, entries.get(bin_rel))
            samples = _samples_from_bin(raw_bin)
            validation_bytes = _expect_digest(root, val_rel, entries.get(val_rel))
            validation = _keys(validation_bytes, 'validation.txt')
            count_str = validation.get('COMPLETE_SAMPLE_COUNT', '')
            if not re.fullmatch('[0-9]+', count_str):
                raise SourceError('INVALID_VALIDATION_SAMPLE_COUNT: ' + str(index))
            if int(count_str) != len(samples) or not samples:
                raise SourceError('SAMPLE_COUNT_MISMATCH: ' + str(index))
            if not validation.get('TIMING_STATUS'):
                raise SourceError('MISSING_TIMING_STATUS: ' + str(index))
            eligible.append(VerifiedRun(
                campaign_dir=campaign_dir, campaign_id=root.name,
                run_index=index, profile=context['profile'], duration=context['duration'],
                runs_root=runs_root, analyzer_sha256=expected, manifest_sha256=manifest_sha,
                bin_sha256=_sha(raw_bin), validation_sha256=_sha(validation_bytes),
                verifier_rc=completed.returncode, verification=details,
                validation=validation, samples=samples))
        return VerifiedCampaign(campaign_dir, root.name, runs_root, context['profile'],
                                context['duration'], expected, manifest_sha,
                                completed.returncode, details,
                                tuple(sorted_entries), tuple(eligible))
    except (OSError, UnicodeError, KeyError, TypeError, ValueError,
            subprocess.SubprocessError) as exc:
        raise SourceError('S04_SOURCE_READ_OR_VERIFY_FAILED: ' + str(exc)) from exc
