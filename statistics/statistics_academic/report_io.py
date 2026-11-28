"""R1.2 report schema and Linux no-replace publication; standard library only."""
import json
import os
import secrets
import stat

from . import __version__
from .evidence_s04 import EvidenceError
from .statistics_core import format_six


GENERAL_WARNING = 'Descriptive raw numeric data only — no verified real-time performance conclusion.'
UNVERIFIED_WARNING = 'Source provenance UNVERIFIED: descriptive raw statistics only; no external authentication.'
CLAIM_WARNING = 'Source-declared authorization or timing qualification is not independently certified; performance interpretation remains prohibited.'
UNVERIFIED_LIMITATIONS = (
    'Source not externally authenticated; file integrity checks are self-referential.',
    'Source status tokens are source-declared and not independently certified.',
)
MISSING_LIMITATIONS = {
    'accepted_campaign/campaign_report.txt': 'Optional witness absent: accepted_campaign/campaign_report.txt.',
    'selected_run/binding/validator_launcher_relay.txt': 'Optional witness absent: selected_run/binding/validator_launcher_relay.txt.',
    'selected_run/binding/run_dir_authority.txt': 'Run-directory binding not verified: selected_run/binding/run_dir_authority.txt absent.',
}
_STATUS_KEYS = {
    'functional': 'FUNCTIONAL_STATUS', 'semantic': 'SEMANTIC_STATUS',
    'timing': 'TIMING_STATUS', 'measurement_eligibility': 'MEASUREMENT_ELIGIBILITY',
    'performance_authorization': 'PERFORMANCE_MEASUREMENT_AUTHORIZED',
}


class OutputError(Exception):
    """Unsafe, occupied or failed output transaction (CLI category 8)."""


def build_report(data, stats):
    """Only call with SourceData from a successfully exited Evidence context."""
    limitations = list(UNVERIFIED_LIMITATIONS) if data.acceptance == 'UNVERIFIED' else []
    limitations.extend(text for path, text in MISSING_LIMITATIONS.items()
                       if path in data.missing_witnesses)
    warnings = [GENERAL_WARNING]
    if data.acceptance == 'UNVERIFIED': warnings.append(UNVERIFIED_WARNING)
    source_status = {key: data.source_status[source] for key, source in _STATUS_KEYS.items()}
    if (source_status['performance_authorization'] == 'YES'
            or source_status['timing'] == 'QUALIFIED_VALID'):
        warnings.append(CLAIM_WARNING)
    values = {key: getattr(stats, key) for key in (
        'min', 'max', 'population_std', 'sample_std', 'sample_std_availability',
        'range', 'zero_count', 'nonzero_count', 'distinct_count')}
    values.update({key: format_six(getattr(stats, key)) for key in (
        'mean', 'median', 'q1', 'q3', 'iqr', 'mad_from_median')})
    values['percentiles'] = {key: format_six(value) for key, value in stats.percentiles}
    values['histogram'] = [dict(index=b.index, count=b.count,
                              lower=format_six(b.lower), upper=format_six(b.upper),
                              lower_inclusive=b.lower_inclusive, upper_inclusive=b.upper_inclusive)
                           for b in stats.histogram]
    return {
        'schema': 'statistics-academic-single-run-v1', 'tool_version': __version__,
        'source': dict(kind=data.kind, supplied_path=data.supplied_path,
                       source_identity_sha256=data.source_identity_sha256,
                       checksum_manifest_sha256=data.checksum_manifest_sha256,
                       acceptance=data.acceptance, campaign_id=data.campaign_id,
                       run_id=data.run_id, profile_or_mode=data.profile_or_mode,
                       scenario_id=data.scenario_id,
                       requested_duration_seconds=data.requested_duration_seconds,
                       source_status=source_status, provenance_limitations=limitations),
        'series': dict(series_id='S04_STATE1_THREAD1_CYCLE_TIME',
                       sample_selection='COMPLETE_OBSERVED_SERIES_V1', numeric_kind='UINT32',
                       sample_count=stats.count, unit_state='UNKNOWN',
                       measured_interval_state='UNKNOWN', zero_count=stats.zero_count,
                       warmup_policy='NONE_PROVEN'),
        'statistics': values,
        'interpretation': dict(performance_interpretation_allowed=False,
                              timing_semantics_state='UNKNOWN', effective_duration_state='MISSING',
                              warmup_boundary_state='MISSING', warnings=warnings),
    }


def _padded_integer(value, width):
    if width <= 9:
        yield str(value).zfill(width)
    else:
        right = width // 2
        high, low = divmod(value, 10 ** right)
        yield from _padded_integer(high, width - right)
        yield from _padded_integer(low, right)


def _integer_text(value):
    # Convert only small leaves with str(); never change the global digit
    # limit, introduce a numeric cap, use a float, or quote a JSON integer.
    if value < 0:
        yield '-'; value = -value
    if value < 1_000_000_000:
        yield str(value)
    else:
        right = max(1, (value.bit_length() * 30103 // 100000) // 2)
        high, low = divmod(value, 10 ** right)
        yield from _integer_text(high)
        yield from _padded_integer(low, right)


def _json_tokens(value):
    if value is None: yield 'null'
    elif type(value) is bool: yield 'true' if value else 'false'
    elif type(value) is int: yield from _integer_text(value)
    elif type(value) is str: yield json.dumps(value, ensure_ascii=False)
    elif type(value) is list:
        yield '['
        for i, item in enumerate(value):
            if i: yield ','
            yield from _json_tokens(item)
        yield ']'
    elif type(value) is dict:
        if any(type(key) is not str for key in value): raise TypeError('JSON keys must be strings')
        yield '{'
        for i, key in enumerate(sorted(value)):
            if i: yield ','
            yield json.dumps(key, ensure_ascii=False); yield ':'
            yield from _json_tokens(value[key])
        yield '}'
    else: raise TypeError('unsupported report value type')


def iter_json_bytes(report):
    for token in _json_tokens(report): yield token.encode('utf-8', 'strict')
    yield b'\n'


def _identity(s):
    return s.st_dev, s.st_ino, s.st_mode


def _signature(s):
    return _identity(s) + (s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _payload_signature(s):
    # Hard-link creation/removal changes ctime, but must not change payload.
    return _identity(s) + (s.st_size, s.st_mtime_ns)


def _absolute(path):
    path = os.fspath(path)
    if not isinstance(path, str) or not path or '\x00' in path:
        raise ValueError('empty or invalid path')
    path.encode('utf-8', 'strict')
    os.getcwdb().decode('utf-8', 'strict')
    return os.path.abspath(path)


def _open_directory(path):
    """Open a checked no-follow directory chain; return held fd and identities."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open('/', flags); chain = []
    try:
        chain.append(_identity(os.fstat(fd)))
        for component in path.split('/')[1:]:
            if not component: continue
            observed = os.stat(component, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISDIR(observed.st_mode): raise OutputError('path ancestor is not a safe directory')
            child = os.open(component, flags, dir_fd=fd)
            try:
                if _identity(os.fstat(child)) != _identity(observed):
                    raise OutputError('directory changed during acquisition')
            except BaseException:
                os.close(child); raise
            previous = fd; fd = child; os.close(previous)
            chain.append(_identity(os.fstat(fd)))
        return fd, tuple(chain)
    except BaseException:
        os.close(fd); raise


def _check_parent(path, expected, fd):
    current, chain = _open_directory(path)
    try:
        if chain != expected or _identity(os.fstat(current)) != _identity(os.fstat(fd)):
            raise OutputError('output parent identity changed')
    finally: os.close(current)


class InputBoundary:
    """Read-only path/identity guard, captured only after Evidence exits."""
    def __init__(self, path, kind):
        try:
            self.path = _absolute(path); self.kind = kind
            self.parent = os.path.dirname(self.path)
            fd, self.chain = _open_directory(self.parent)
            try:
                observed = os.stat(os.path.basename(self.path), dir_fd=fd, follow_symlinks=False)
                allowed = stat.S_ISDIR(observed.st_mode) if kind == 'DIRECTORY' else stat.S_ISREG(observed.st_mode)
                if not allowed: raise EvidenceError(4, 'evidence path type changed')
                self.signature = _signature(observed)
                self.protected = self.path if kind == 'DIRECTORY' else self.parent
                self.protected_identity = _identity(observed) if kind == 'DIRECTORY' else _identity(os.fstat(fd))
            finally: os.close(fd)
        except (OSError, ValueError, UnicodeError, OutputError) as error:
            raise EvidenceError(4, 'unsafe evidence boundary: ' + str(error)) from error

    def check(self):
        current = InputBoundary(self.path, self.kind)
        if current.chain != self.chain or current.signature != self.signature:
            raise EvidenceError(4, 'evidence path identity changed before publication')


def _remove_private(fd, name, identity):
    observed = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISREG(observed.st_mode) or _identity(observed) != identity:
        raise OutputError('private temporary identity changed; left untouched')
    os.unlink(name, dir_fd=fd)


def publish_report(report, output, boundary, *, publication=None):
    """Publish by same-directory hard link to a new name, never overwrite.

    On post-publication failure a complete final name can remain, but exit is
    nonzero. Never delete that final name or a colliding/foreign object.
    The optional per-invocation state records an observed successful link,
    solely for conservative CLI diagnostics, including errors in finally.
    """
    parent_fd = None; temporary = None; identity = None; write_fd = None
    try:
        if os.fspath(output).endswith('/'):
            raise OutputError('output requires a filename, not a trailing separator')
        target = _absolute(output); parent = os.path.dirname(target); name = os.path.basename(target)
        if not name or name in ('.', '..'): raise OutputError('invalid final filename')
        protected = boundary.protected
        if (os.path.commonpath((target, protected)) == protected
                or os.path.commonpath((target, protected)) == target):
            raise OutputError('output is within or above the protected evidence tree')
        boundary.check()
        parent_fd, chain = _open_directory(parent)
        if boundary.protected_identity in chain:
            raise OutputError('output parent aliases the protected evidence tree')
        try: os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError: pass
        else: raise OutputError('output already exists; choose a new filename')
        _check_parent(parent, chain, parent_fd)
        temporary = '.statistics-' + secrets.token_hex(16) + '.tmp'
        write_fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                           0o600, dir_fd=parent_fd)
        identity = _identity(os.fstat(write_fd))
        for block in iter_json_bytes(report):
            view = memoryview(block)
            while view:
                count = os.write(write_fd, view)
                if count <= 0: raise OSError('short report write')
                view = view[count:]
        # os.write is unbuffered: all bytes have been flushed to the fd.
        os.fsync(write_fd)
        written = _signature(os.fstat(write_fd))
        held = write_fd; write_fd = None; os.close(held)
        _check_parent(parent, chain, parent_fd); boundary.check()
        if _signature(os.stat(temporary, dir_fd=parent_fd, follow_symlinks=False)) != written:
            raise OutputError('temporary report changed before publication')
        os.link(temporary, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd, follow_symlinks=False)
        if publication is not None: publication['final_may_remain'] = True
        if _payload_signature(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != written[:-1]:
            raise OutputError('published report identity or payload changed')
        _check_parent(parent, chain, parent_fd); boundary.check()
        cleaning = temporary; temporary = None
        _remove_private(parent_fd, cleaning, identity)
        os.fsync(parent_fd)
        _check_parent(parent, chain, parent_fd); boundary.check()
        if _payload_signature(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != written[:-1]:
            raise OutputError('published report changed before transaction completion')
    except (OSError, UnicodeError, ValueError) as error:
        raise OutputError('report publication failed: ' + str(error)) from error
    finally:
        try:
            if write_fd is not None:
                held = write_fd; write_fd = None
                try: os.close(held)
                except OSError as error: raise OutputError('temporary close failed: ' + str(error)) from error
        finally:
            try:
                if temporary is not None and identity is not None and parent_fd is not None:
                    try: _remove_private(parent_fd, temporary, identity)
                    except OSError as error: raise OutputError('private cleanup failed: ' + str(error)) from error
            finally:
                if parent_fd is not None:
                    try: os.close(parent_fd)
                    except OSError as error: raise OutputError('output directory close failed: ' + str(error)) from error
