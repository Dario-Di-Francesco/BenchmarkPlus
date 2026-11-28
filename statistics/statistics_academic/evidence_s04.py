"""PRE-R1 L2+L3: readonly integrity and semantic analysis, no public report.

Use `with Evidence(path) as evidence:` and consume iter_bytes inside that
context. Only accept the result after successful context exit: it revalidates
the held objects. No extraction, execution, statistics calculation or writes.
Linux descriptor-relative/no-follow primitives are required; fail closed.
"""
import codecs
import io
import hashlib
import os
import re
import stat
import tarfile
import struct
from array import array
from dataclasses import dataclass
from itertools import chain, zip_longest
from contextlib import contextmanager
from types import MappingProxyType

_MAX_BYTES = 2 * 1024**3
_MAX_ENTRIES = 10_000
_CHUNK = 65536
_OPEN_DIR_FD = os.open in os.supports_dir_fd
_MAX_RECORDS = 5_000_000
_GOLDEN_CAMPAIGN = 'S04_20260928T114013Z_DIAGNOSTIC_1967d96c'
_GOLDEN_MANIFEST = '1eef905e0300f5d26cf396125dec723f419116c43a83a5f9ff8e0b22e9baa1bc'
_GOLDEN_TAR = '9242dc43dbc69402c9b2657d655f418f382b6f98c37a633557d23feab9753e55'
_CSV_HEADER = ('Counter,Time,CycleTime,SentinelScalarA,SentinelScalarB,'
               'SentinelVector0,SentinelVector1,SentinelVector2')
_BANNER = ('=' * 60, 'RIEPILOGO LAUNCHER S03-H3', '=' * 60)
_SIGNALS = (('Counter', 1), ('Time', 1), ('State1_Thread1_CycleTime', 1),
            ('SentinelScalarA', 1), ('SentinelScalarB', 1), ('SentinelVector', 3))
_STATUSES = {
    'FUNCTIONAL_STATUS': ('PASS', 'FAIL', 'UNKNOWN'),
    'SEMANTIC_STATUS': ('PASS', 'FAIL', 'UNKNOWN'),
    'TIMING_STATUS': ('QUALIFIED_VALID', 'NOT_VALID_PRIORITY_NOT_APPLIED', 'UNQUALIFIED', 'UNKNOWN'),
    'MEASUREMENT_ELIGIBILITY': ('YES', 'NO', 'UNKNOWN'),
    'PERFORMANCE_MEASUREMENT_AUTHORIZED': ('YES', 'NO', 'UNKNOWN'),
}


@dataclass(frozen=True)
class SourceData:
    """Internal L3 data, not a public report or performance certification.

    samples owns a compact native unsigned array (raw integers, no unit).
    It is consumer-owned mutable data; mutating it never changes evidence.
    Only use the result after successful exit from the Evidence context.
    """
    kind: str
    supplied_path: str
    source_identity_sha256: str
    checksum_manifest_sha256: str
    acceptance: str
    campaign_id: str
    run_id: str
    profile_or_mode: str
    scenario_id: str
    requested_duration_seconds: int
    source_status: object
    samples: object
    missing_witnesses: tuple
    witness_checks: tuple


@dataclass(frozen=True, eq=False)
class _ValueSlice:
    """Private, context-bound witness; compare exact text without storing it."""
    evidence: object
    name: str
    begin: int
    length: int

    def __eq__(self, other):
        if (not isinstance(other, _ValueSlice) or self.length != other.length
                or self.evidence is not other.evidence):
            return False
        return self.evidence._same_ranges(self.name, self.begin,
                                          other.name, other.begin, self.length)


def _canonical_unsigned(value):
    """Exact decimal equality domain; no bigint for validation/comparison."""
    if not value or any(char not in '0123456789' for char in value):
        _fail(5, 'invalid nonnegative integer')
    return value.lstrip('0') or '0'


def _decimal_to_int(value):
    """One final exact conversion, balanced rather than digitwise bigint work.

    Leaves are at most nine digits, independent of the interpreter's global
    int/string digit limit. No claim about L4 JSON representability is made.
    """
    def convert(begin, end):
        size = end - begin
        if size <= 9:
            return int(value[begin:end])
        middle = begin + size // 2
        return convert(begin, middle) * 10 ** (end - middle) + convert(middle, end)
    return convert(0, len(value))

SHA = 'SHA256SUMS.txt'
TSV = 'COLLECTION_MANIFEST.tsv'
CORE_ROLES = MappingProxyType(dict(zip((
    'accepted_campaign/campaign_contract.txt',
    'accepted_campaign/campaign_status.txt',
    'selected_run/binding/s04_run_metadata.txt',
    'selected_run/binding/run_instance_binding.txt',
    'selected_run/fixture/launcher_summary.txt',
    'selected_run/fixture/s03_output.bin',
    'selected_run/fixture/s03_output.csv'), (
    'ACCEPTED_CAMPAIGN_CONTRACT', 'ACCEPTED_CAMPAIGN_STATUS',
    'SELECTED_RUN_CAMPAIGN_METADATA', 'SELECTED_RUN_INSTANCE_BINDING',
    'LAUNCHER_SUMMARY', 'PRIMARY_BINARY_FIXTURE', 'DERIVED_CSV_FIXTURE'))))
WITNESS_ROLES = MappingProxyType({
    'accepted_campaign/campaign_report.txt': 'ACCEPTED_CAMPAIGN_REPORT',
    'selected_run/binding/validator_launcher_relay.txt': 'VALIDATOR_LAUNCHER_BINDING',
    'selected_run/binding/run_dir_authority.txt': 'SELECTED_RUN_DIRECTORY_AUTHORITY'})
HEADER = ('PACKAGE_RELATIVE_PATH\tSOURCE_REFERENCE\tSOURCE_ROLE\tSOURCE_SHA256\t'
          'COPIED_SHA256\tBYTE_IDENTITY_MATCH\tACCEPTANCE_BINDING_STATUS\t'
          'CHECKPOINT_BINDING')
_HEX = re.compile('[0-9a-f]{64}\\Z')
_TOKEN = re.compile('[A-Z][A-Z0-9_]*\\Z')
_CHECKPOINT = re.compile('[A-Z][A-Za-z0-9_]*\\Z')


class EvidenceError(Exception):
    """Internal failure with future CLI category 3, 4 or 5; no CLI is run."""
    def __init__(self, category, message):
        self.category = category
        super().__init__(message)


def _fail(category, message):
    raise EvidenceError(category, message)


def _path(name, category=4):
    try:
        name.encode('utf-8', 'strict')
    except (UnicodeError, AttributeError):
        _fail(category, 'invalid UTF-8 path')
    if (not name or any(c in name for c in '\x00\r\n\t') or name.startswith('/')
            or any(p in ('', '.', '..') for p in name.split('/'))):
        _fail(category, 'noncanonical path: ' + repr(name))
    return name


def _signature(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns)


class Evidence:
    """Single-use context. Members/digests/witnesses become available on enter.

    `iter_bytes` reads bounded chunks from the very same held input handles.
    No persistent success object is published; all consumers must honor exit.
    File size and entry limits are fixed production constants (tests patch
    them only to exercise boundaries using small synthetic fixtures).
    """
    def __init__(self, path):
        self.path = os.fspath(path)
        self._fds = []
        self._ancestors = []
        self._objects = {}
        self._dirs = []
        self._files = {}
        self._entries = {}
        self._count = self._bytes = 0
        self._active = self._used = False

    def _hold(self, fd):
        self._fds.append(fd)
        return fd

    def _open(self, parent, name, directory=False, *, ancestor=False):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        if directory:
            flags |= os.O_DIRECTORY
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISLNK(before.st_mode):
            _fail(4, 'symlink rejected: ' + name)
        if not (stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode)):
            _fail(4, 'special member rejected: ' + name)
        fd = os.open(name, flags, dir_fd=parent)
        try:
            before_signature = _signature(before)
            opened_signature = _signature(os.fstat(fd))
            # Only strict input ancestors may change unrelated entries.
            # Object identity/type/mode remain mandatory even during open.
            if ancestor:
                before_signature = before_signature[:3]
                opened_signature = opened_signature[:3]
            if before_signature != opened_signature:
                _fail(4, 'object changed while opening: ' + name)
            return fd
        except BaseException:
            os.close(fd)
            raise

    def _input(self):
        if not hasattr(os, 'O_NOFOLLOW') or not _OPEN_DIR_FD:
            _fail(4, 'descriptor-relative no-follow operations unavailable')
        os.getcwd().encode('utf-8', 'strict')
        raw = self.path if isinstance(self.path, str) else self.path.decode('utf-8', 'strict')
        raw.encode('utf-8', 'strict')
        if not raw:
            _fail(4, 'empty input operand')
        absolute = raw if raw.startswith('/') else os.getcwd() + '/' + raw
        parts = [p for p in absolute.split('/')[1:] if p]
        if not parts:
            _fail(3, 'filesystem root is not a package')
        parent = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
        observed = []
        try:
            for i, name in enumerate(parts):
                ancestor = i < len(parts) - 1
                child = self._open(parent, name, ancestor, ancestor=ancestor)
                os.close(parent); parent = child
                signature = _signature(os.fstat(parent))
                # The evidence object retains its FULL signature. Descendant
                # acquisition/enumeration also retain their full signatures.
                observed.append(signature[:3] if ancestor else signature)
            if self._ancestors and observed != self._ancestors:
                _fail(4, 'input path identity changed')
            self._ancestors = observed
            return parent
        except BaseException:
            os.close(parent)
            raise

    def _acquire(self, relative):
        # At most root + current parent + next child, regardless of depth/count.
        parent = os.dup(self._root)
        parts = relative.split('/')
        try:
            for i, name in enumerate(parts):
                key = '/'.join(parts[:i + 1])
                expected = self._objects[key]
                if _signature(os.stat(name, dir_fd=parent, follow_symlinks=False)) != expected:
                    _fail(4, 'enumerated object replaced before acquisition: ' + key)
                child = self._open(parent, name, i < len(parts) - 1)
                os.close(parent); parent = child
                if _signature(os.fstat(parent)) != expected:
                    _fail(4, 'enumerated object changed during acquisition: ' + key)
            return parent
        except BaseException:
            os.close(parent)
            raise

    def _entry(self, name, kind):
        _path(name)
        if name in self._entries:
            _fail(4, 'duplicate archive member: ' + name)
        self._entries[name] = kind
        self._count += 1
        if self._count > _MAX_ENTRIES:
            _fail(3, 'entry capacity exceeded')

    def _size(self, size):
        self._bytes += size
        if size < 0 or self._bytes > _MAX_BYTES:
            _fail(3, 'byte capacity exceeded')

    def _directory(self, fd, prefix=''):
        queue = ['']
        while queue:
            relative = queue.pop()
            current = os.dup(fd) if not relative else self._acquire(relative)
            try:
                names = []
                with os.scandir(current) as scan:
                    for entry in scan:
                        key = relative + '/' + entry.name if relative else entry.name
                        enumerated_inode = entry.inode()
                        snapshot = entry.stat(follow_symlinks=False)
                        if enumerated_inode != snapshot.st_ino:
                            _fail(4, 'entry changed between enumeration and stat')
                        kind = 'DIRECTORY' if stat.S_ISDIR(snapshot.st_mode) else 'REGULAR'
                        self._entry(key, kind)
                        self._objects[key] = _signature(snapshot)
                        names.append(entry.name)
                self._dirs.append((relative, tuple(sorted(names))))
                # All identities are the enumeration snapshots, never replaced
                # by a fresh stat baseline in the acquisition phase.
                for name in names:
                    key = relative + '/' + name if relative else name
                    child = self._acquire(key)
                    try:
                        snapshot = os.fstat(child)
                        if stat.S_ISDIR(snapshot.st_mode):
                            queue.append(key)
                        else:
                            self._size(snapshot.st_size)
                            self._files[key] = (None, 0, snapshot.st_size)
                    finally:
                        os.close(child)
            finally:
                os.close(current)

    def _extension(self, fd, offset, size, kind):
        # Decode only fields used for regular-member identity/layout. Unknown
        # PAX values are consumed/validated, never accumulated. No tarfile
        # extension-body decoder is invoked.
        source = iter(byte for chunk in self._chunks(fd, offset, size) for byte in chunk)
        result = {}
        def value(count, key, nul=False):
            decoder = codecs.getincrementaldecoder('utf-8')('strict')
            # Only a real member name has a stored representation. linkpath
            # is validated by the same finite state, then discarded.
            parts = io.StringIO() if key == 'path' else None
            number = 0; terminated = False
            component = ''; started = False
            for _ in range(count):
                byte = next(source)
                if nul and byte == 0:
                    terminated = True; continue
                if terminated:
                    _fail(4, 'data after GNU name terminator')
                if key == 'size':
                    if not 48 <= byte <= 57:
                        _fail(4, 'invalid PAX size')
                    number = number * 10 + byte - 48
                    if number > _MAX_BYTES:
                        _fail(3, 'PAX size exceeds capacity')
                elif key in ('path', 'linkpath'):
                    char = decoder.decode(bytes((byte,)))
                    if char:
                        for c in char:
                            if c in '\x00\r\n\t' or (c == '/' and (not started or component in ('', '.', '..'))):
                                _fail(4, 'unsafe extended member path')
                            if c == '/': component = ''
                            elif len(component) < 3: component += c
                            started = True
                        if parts is not None:
                            parts.write(char)
                # Unknown values need no stored representation.
            if key in ('path', 'linkpath'):
                decoder.decode(b'', final=True)
                if not started or component in ('.', '..'):
                    _fail(4, 'empty or unsafe extended member path')
                if parts is None:
                    return None  # Never retain linkpath in pending/global_fields.
                # One trailing slash is a TAR directory spelling convention;
                # trim it in the builder before materializing the name. All
                # path components were already validated incrementally.
                if component == '':
                    parts.seek(parts.tell() - 1)
                    parts.truncate()
                return parts.getvalue()
            if key == 'size':
                if not count: _fail(4, 'empty PAX size')
                return number
            return None
        try:
            if kind in (tarfile.GNUTYPE_LONGNAME, tarfile.GNUTYPE_LONGLINK):
                key = 'path' if kind == tarfile.GNUTYPE_LONGNAME else 'linkpath'
                parsed = value(size, key, True)
                if parsed is not None:
                    result[key] = parsed
                return result
            consumed = 0
            while consumed < size:
                length = 0; digits = 0
                while True:
                    byte = next(source); consumed += 1
                    if byte == 32: break
                    if not 48 <= byte <= 57 or digits >= len(str(size)):
                        _fail(4, 'invalid PAX record length')
                    digits += 1; length = length * 10 + byte - 48
                remaining = length - digits - 1
                if not digits or remaining < 3 or length > size - consumed + digits + 1:
                    _fail(4, 'PAX record exceeds extension')
                keychars = []; keylength = 0
                while remaining:
                    byte = next(source); consumed += 1; remaining -= 1
                    if byte == 61: break
                    if byte in (0, 10, 13): _fail(4, 'invalid PAX key')
                    keylength += 1
                    if keylength <= 16: keychars.append(chr(byte))
                    if ''.join(keychars).startswith('GNU.sparse'):
                        _fail(4, 'sparse PAX metadata rejected')
                else:
                    _fail(4, 'PAX key delimiter missing')
                if not keylength or remaining < 1: _fail(4, 'invalid PAX field')
                key = ''.join(keychars) if keylength <= 8 else ''
                parsed = value(remaining - 1, key)
                consumed += remaining
                if next(source) != 10: _fail(4, 'PAX final LF missing')
                if parsed is not None: result[key] = parsed
            return result
        except (StopIteration, UnicodeError) as error:
            raise EvidenceError(4, 'malformed extended TAR metadata') from error

    def _tar(self, fd):
        size = os.fstat(fd).st_size
        if size > _MAX_BYTES: _fail(3, 'TAR byte capacity exceeded')
        if size < 512: _fail(3, 'input has no TAR header')
        self.container_sha256 = self._digest(fd, 0, size)
        roots = set(); pending = {}; global_fields = {}; offset = physical = 0
        extensions = (tarfile.XHDTYPE, tarfile.XGLTYPE,
                      tarfile.GNUTYPE_LONGNAME, tarfile.GNUTYPE_LONGLINK)
        while offset + 512 <= size:
            block = os.pread(fd, 512, offset)
            if block == bytes(512):
                if pending: _fail(4, 'orphan TAR extension')
                for tail in self._chunks(fd, offset, size - offset):
                    if any(tail): _fail(4, 'nonzero data after TAR terminator')
                break
            member = tarfile.TarInfo.frombuf(block, tarfile.ENCODING, 'surrogateescape')
            physical += 1
            if physical > _MAX_ENTRIES: _fail(3, 'physical TAR entry capacity exceeded')
            dataoffset = offset + 512
            fields = dict(global_fields); fields.update(pending)
            length = member.size if member.type in extensions else fields.get('size', member.size)
            if length < 0 or length > _MAX_BYTES: _fail(3, 'declared TAR capacity exceeded')
            end = dataoffset + ((length + 511) // 512) * 512
            if end > size: _fail(4, 'declared TAR member exceeds container')
            if member.type in extensions:
                decoded = self._extension(fd, dataoffset, length, member.type)
                if member.type == tarfile.XGLTYPE: global_fields.update(decoded)
                else: pending.update(decoded)
                offset = end; continue
            if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE):
                _fail(4, 'link/special/sparse TAR member')
            name = fields.get('path', member.name); pending = {}
            if 'path' not in fields:
                _path(name)
            root, _, relative = name.partition('/')
            roots.add(root)
            if len(roots) != 1: _fail(3, 'multiple package roots')
            if name in self._tar_names: _fail(4, 'duplicate TAR name')
            self._tar_names.add(name); self._count += 1
            if self._count > _MAX_ENTRIES: _fail(3, 'entry capacity exceeded')
            if not relative:
                if not member.isdir(): _fail(3, 'TAR requires enclosing root')
            else:
                self._entries[relative] = 'DIRECTORY' if member.isdir() else 'REGULAR'
                if member.isfile():
                    self._size(length)
                    self._files[relative] = (fd, dataoffset, length)
            offset = end
        else:
            if offset != size: _fail(4, 'truncated TAR header')
        if not roots: _fail(3, 'empty TAR')
        for name in self._entries:
            parents = name.split('/')[:-1]
            for i in range(1, len(parents) + 1):
                if self._entries.get('/'.join(parents[:i])) == 'REGULAR':
                    _fail(4, 'regular member used as directory')

    @staticmethod
    def _chunks(fd, offset, size):
        consumed = 0
        while consumed < size:
            chunk = os.pread(fd, min(_CHUNK, size - consumed), offset + consumed)
            if not chunk:
                _fail(4, 'source truncated during reading')
            consumed += len(chunk)
            yield chunk

    @classmethod
    def _digest(cls, fd, offset, size):
        h = hashlib.sha256()
        for chunk in cls._chunks(fd, offset, size):
            h.update(chunk)
        return h.hexdigest()

    def iter_bytes(self, name):
        if not self._active:
            _fail(4, 'evidence context is not active')
        if name not in self._files:
            _fail(5, 'regular member missing: ' + repr(name))
        fd, offset, size = self._files[name]
        owned = fd is None
        try:
            if owned:
                fd = self._acquire(name)
            yield from self._chunks(fd, offset, size)
            if owned and _signature(os.fstat(fd)) != self._objects[name]:
                _fail(4, 'member changed while reading: ' + name)
        except OSError as error:
            raise EvidenceError(4, str(error)) from error
        finally:
            if owned and fd is not None:
                os.close(fd)

    def _member_digest(self, name):
        h = hashlib.sha256()
        for chunk in self.iter_bytes(name):
            h.update(chunk)
        return h.hexdigest()

    def _characters(self, name, encoding):
        decoder = codecs.getincrementaldecoder(encoding)('strict')
        try:
            for chunk in self.iter_bytes(name):
                yield from decoder.decode(chunk)
            yield from decoder.decode(b'', final=True)
        except UnicodeError as error:
            raise EvidenceError(5, 'manifest encoding invalid') from error

    def _lines(self, name, encoding):
        # SHA row bound is DERIVED from the actual inventory and syntax:
        # 64 hex + two spaces + optional ./ + an existing member path.
        limit = 68 + max(map(len, self._files))
        pending = []
        for char in self._characters(name, encoding):
            if char == '\n':
                yield ''.join(pending); pending.clear()
            else:
                if len(pending) >= limit:
                    _fail(5, 'checksum line cannot bind an inventoried member')
                pending.append(char)
        if pending:
            yield ''.join(pending)

    def _tsv_rows(self):
        chars = iter(self._characters(TSV, 'utf-8'))
        for expected in HEADER + '\n':
            if next(chars, None) != expected:
                _fail(5, 'invalid collection header')
        maxpath = max(map(len, self._files))
        knownroles = set(CORE_ROLES.values()) | set(WITNESS_ROLES.values())
        rolebound = max(map(len, knownroles))
        field = 0; length = 0; kept = []; row = []
        for char in chars:
            if char in ('\t', '\n'):
                if not length or (char == '\n') != (field == 7):
                    _fail(5, 'invalid collection field count or empty field')
                value = ''.join(kept)
                if field == 2 and length > rolebound:
                    value = 'INERT'
                row.append(value if field not in (1, 6, 7) else 'VALID')
                field += 1; length = 0; kept = []
                if char == '\n':
                    yield row; row = []; field = 0
                continue
            if char in ('\r', '\x00'):
                _fail(5, 'invalid collection character')
            length += 1
            if field == 0:
                if length > maxpath:
                    _fail(5, 'collection path cannot bind an inventoried member')
                kept.append(char)
            elif field in (3, 4):
                if length > 64 or char not in '0123456789abcdef':
                    _fail(5, 'invalid collection digest')
                kept.append(char)
            elif field == 5:
                if length > 3 or char != 'YES'[length - 1]:
                    _fail(5, 'invalid identity match')
                kept.append(char)
            elif field in (2, 6, 7):
                allowed = ('ABCDEFGHIJKLMNOPQRSTUVWXYZ' if length == 1 else
                           'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' +
                           ('abcdefghijklmnopqrstuvwxyz' if field == 7 else ''))
                if char not in allowed:
                    _fail(5, 'invalid collection token')
                if field == 2 and length <= rolebound:
                    kept.append(char)
            # SOURCE_REFERENCE and unconsumed legal tokens are validated
            # incrementally and discarded, with no field-size restriction.
        if length or field:
            _fail(5, 'TSV final LF missing')

    def _integrity(self):
        for name in (SHA, TSV, *CORE_ROLES):
            if name not in self._files:
                _fail(5, 'required regular file missing: ' + name)
        for name in WITNESS_ROLES:
            if name in self._entries and name not in self._files:
                _fail(5, 'conditional path is not a regular file: ' + name)
        self.digests = MappingProxyType({
            n: self._member_digest(n) for n in self._files})
        seen = set()
        for line in self._lines(SHA, 'ascii'):
            if len(line) < 67 or not _HEX.fullmatch(line[:64]) or line[64:66] != '  ':
                _fail(5, 'invalid checksum line')
            raw = line[66:]
            name = _path(raw[2:] if raw.startswith('./') else raw, 5)
            if name == SHA or name in seen or name not in self._files:
                _fail(5, 'checksum duplicate/self/missing member')
            seen.add(name)
            if line[:64] != self.digests[name]:
                _fail(5, 'checksum mismatch: ' + name)
        if seen != set(self._files) - {SHA}:
            _fail(5, 'checksum coverage mismatch')
        roles = {}
        for fields in self._tsv_rows():
            name, reference, role, source, copied, identity, binding, checkpoint = fields
            _path(name, 5)
            if name in roles or name in (SHA, TSV) or name not in self._files:
                _fail(5, 'collection duplicate/excluded/missing member')
            if (not _HEX.fullmatch(source) or not _HEX.fullmatch(copied)
                    or source != self.digests[name] or copied != source
                    or identity != 'YES' or not _TOKEN.fullmatch(role)
                    or not _TOKEN.fullmatch(binding) or not _CHECKPOINT.fullmatch(checkpoint)):
                _fail(5, 'collection value invalid: ' + name)
            expected = CORE_ROLES.get(name, WITNESS_ROLES.get(name))
            if expected is not None and role != expected:
                _fail(5, 'source role mismatch: ' + name)
            roles[name] = role
        if set(roles) != set(self._files) - {SHA, TSV}:
            _fail(5, 'collection coverage mismatch')
        self.roles = MappingProxyType(roles)
        self.members = MappingProxyType(dict(self._entries))
        self.witnesses = MappingProxyType({n: n in self._files for n in WITNESS_ROLES})
        self.checksum_manifest_sha256 = self.digests[SHA]

    def _semantic_chars(self, name, category):
        source = self.iter_bytes(name)
        decoder = codecs.getincrementaldecoder('utf-8')('strict')
        cr = False
        try:
            for block in source:
                for char in decoder.decode(block):
                    if cr:
                        if char != '\n': _fail(category, 'lone CR: ' + name)
                        cr = False
                        yield '\n'
                    elif char == '\r': cr = True
                    else: yield char
            decoder.decode(b'', final=True)
            if cr: _fail(category, 'trailing lone CR: ' + name)
        except UnicodeError as error:
            raise EvidenceError(category, 'invalid UTF-8: ' + name) from error
        finally:
            source.close()

    def _csv_records(self):
        name = 'selected_run/fixture/s03_output.csv'
        chars = self._semantic_chars(name, 6)
        line = []; first = True
        try:
            for char in chars:
                if char == '\n':
                    yield ''.join(line); line.clear(); first = False
                else:
                    if len(line) >= (len(_CSV_HEADER) if first else 87):
                        _fail(6, 'CSV record too long')
                    line.append(char)
            if line: yield ''.join(line)
        finally:
            chars.close()

    @contextmanager
    def _semantic_member(self, name):
        """Scoped, protected L3 handle; cache only while an operation is active."""
        if not self._active: _fail(4, 'evidence context is not active')
        if name not in self._files: _fail(5, 'semantic member missing')
        cache = getattr(self, '_semantic_handles', None)
        if cache is None:
            cache = {}; self._semantic_handles = cache
        try:
            if name in cache:
                yield cache[name]
                return
            fd, base, size = self._files[name]
            owned = fd is None
            if owned: fd = self._acquire(name)
            try:
                # Ownership starts at acquisition, before the first fstat.
                before = _signature(os.fstat(fd))
                cache[name] = (fd, base, size)
                try:
                    yield cache[name]
                finally:
                    cache.pop(name)
                    if _signature(os.fstat(fd)) != before:
                        _fail(4, 'semantic member changed during scoped read')
            finally:
                if owned: os.close(fd)
        except OSError as error:
            raise EvidenceError(4, str(error)) from error

    def _member_range(self, name, begin, length):
        # Domain is RAW MEMBER BYTES, excluding TAR container/header offsets.
        if (type(begin) is not int or type(length) is not int or begin < 0
                or length < 0 or name not in self._files
                or begin > self._files[name][2]
                or length > self._files[name][2] - begin):
            _fail(5, 'invalid semantic byte range')
        try:
            with self._semantic_member(name) as (fd, base, size):
                yield from self._chunks(fd, base + begin, length)
        except OSError as error:
            raise EvidenceError(4, str(error)) from error

    def _same_ranges(self, left_name, left, right_name, right, length):
        # Same-sized bounded chunks: exact bytes, no digest-only equality.
        a = self._member_range(left_name, left, length)
        b = self._member_range(right_name, right, length)
        sentinel = object()
        try:
            return all(x == y for x, y in zip_longest(a, b, fillvalue=sentinel))
        finally:
            a.close(); b.close()

    def _kv_units(self, name):
        """Yield (Unicode character, raw begin, raw end); normalize only CRLF."""
        source = self._member_range(name, 0, self._files[name][2])
        decoder = codecs.getincrementaldecoder('utf-8')('strict')
        position = begin = 0; pending_cr = None
        try:
            for block in source:
                for byte in block:
                    position += 1
                    text = decoder.decode(bytes((byte,)))
                    if not text: continue
                    char = text; char_begin = begin; begin = position
                    if pending_cr is not None:
                        if char != '\n': _fail(5, 'lone CR: ' + name)
                        yield ('\n', pending_cr, position); pending_cr = None
                    elif char == '\r': pending_cr = char_begin
                    else: yield (char, char_begin, position)
            decoder.decode(b'', final=True)
            if pending_cr is not None: _fail(5, 'trailing lone CR: ' + name)
        except UnicodeError as error:
            raise EvidenceError(5, 'invalid UTF-8: ' + name) from error
        finally:
            source.close()

    def _kv(self, name, launcher=False):
        # Duplicate range reads reuse the SAME protected member descriptor as
        # the scan, so duplicate count does not cause repeated path acquisition.
        with self._semantic_member(name):
            return self._kv_parse(name, launcher)

    def _kv_parse(self, name, launcher=False):
        # Retain only values actually consumed for this exact source role.
        # All other keys still receive grammar/duplicate-hash validation.
        by_source = {
            'accepted_campaign/campaign_contract.txt': {'CAMPAIGN_ID', 'CAMPAIGN_DURATION', 'PERFORMANCE_MEASUREMENT_AUTHORIZED'},
            'accepted_campaign/campaign_status.txt': {'CAMPAIGN_ID', 'PERFORMANCE_MEASUREMENT_AUTHORIZED'},
            'selected_run/binding/s04_run_metadata.txt': {'RUN_INDEX', 'CAMPAIGN_PROFILE', 'CAMPAIGN_DURATION'},
            'selected_run/binding/run_instance_binding.txt': {'CAMPAIGN_PROFILE', 'CAMPAIGN_DURATION'},
            'selected_run/fixture/launcher_summary.txt': {'MODE', 'DURATION', 'SCENARIO', *_STATUSES},
            'accepted_campaign/campaign_report.txt': {'PERFORMANCE_MEASUREMENT_AUTHORIZED'},
            'selected_run/binding/validator_launcher_relay.txt': {
                prefix + key for prefix in ('LAUNCHER_', 'VALIDATION_')
                for key in ('FUNCTIONAL_STATUS', 'SEMANTIC_STATUS', 'TIMING_STATUS', 'MEASUREMENT_ELIGIBILITY')},
            'selected_run/binding/run_dir_authority.txt': {'AUTHORITATIVE_RUN_DIR'},
        }
        known = set(by_source.get(name, ()))
        if (name == 'selected_run/binding/run_instance_binding.txt'
                and self.witnesses['selected_run/binding/run_dir_authority.txt']):
            known.add('AUTHORITATIVE_RUN_DIR')
        bound = max(map(len, known), default=0)
        source = self._kv_units(name)
        values = {}; identities = {}
        keychars = []; keylen = valuelen = 0; invalue = False
        keyhash = hashlib.sha256(); valuehash = hashlib.sha256(); builder = None
        key = None; start = value_begin = raw_value_length = 0; candidates = None
        def complete():
            if not invalue or not valuelen:
                _fail(5, 'blank or malformed K/V record: ' + name)
            identity = keyhash.digest(); observed = valuehash.digest()
            bucket = identities.setdefault(identity, [])
            for oldstart, oldkeylen, oldvalue, oldlength, oldhash in bucket:
                if oldkeylen != keylen or not self._same_ranges(name, oldstart, name, start, keylen):
                    continue
                if oldlength != raw_value_length or oldhash != observed or not self._same_ranges(
                        name, oldvalue, name, value_begin, raw_value_length):
                    _fail(5, 'contradictory duplicate key: ' + name)
                break
            else:
                bucket.append((start, keylen, value_begin, raw_value_length, observed))
            if key in known:
                values[key] = (_ValueSlice(self, name, value_begin, raw_value_length)
                               if key == 'AUTHORITATIVE_RUN_DIR' else builder.getvalue())
        try:
            first = next(source, None)
            if first is None: _fail(5, 'empty K/V source: ' + name)
            if launcher and first[0] == '=':
                for expected in '\n'.join(_BANNER) + '\n':
                    actual = first if first is not None else next(source, None)
                    first = None
                    if actual is None or actual[0] != expected: _fail(5, 'unsupported launcher banner')
                    start = actual[2]
                chars = source
            else:
                chars = chain((first,), source)
            for char, raw_begin, raw_end in chars:
                if char == '\n':
                    complete()
                    keychars = []; keylen = valuelen = 0; invalue = False
                    keyhash = hashlib.sha256(); valuehash = hashlib.sha256()
                    key = builder = candidates = None
                    start = raw_end
                    raw_value_length = 0
                elif char == '\x00': _fail(5, 'NUL in K/V source: ' + name)
                elif not invalue:
                    if char == '=':
                        if not keylen: _fail(5, 'empty K/V key: ' + name)
                        key = ''.join(keychars) if keylen <= bound else None
                        builder = (io.StringIO() if key in known
                                   and key != 'AUTHORITATIVE_RUN_DIR' else None)
                        status_key = key
                        for prefix in ('LAUNCHER_', 'VALIDATION_'):
                            if status_key and status_key.startswith(prefix):
                                status_key = status_key[len(prefix):]
                                break
                        candidates = (list(_STATUSES[status_key])
                                      if key in known and status_key in _STATUSES else None)
                        invalue = True
                        value_begin = raw_end
                        raw_value_length = 0
                    else:
                        allowed = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' + ('0123456789_' if keylen else '')
                        if char not in allowed: _fail(5, 'invalid K/V key: ' + name)
                        keyhash.update(char.encode('ascii')); keylen += 1
                        if keylen <= bound: keychars.append(char)
                else:
                    if candidates is not None:
                        candidates = [token for token in candidates
                                      if len(token) > valuelen and token[valuelen] == char]
                        if not candidates: _fail(5, 'invalid status token prefix: ' + name)
                    valuelen += 1; raw_value_length += raw_end - raw_begin
                    valuehash.update(char.encode('utf-8'))
                    if builder is not None: builder.write(char)
            if keylen or invalue: complete()
        finally:
            source.close()
        return values

    def _binary_tuples(self):
        name = 'selected_run/fixture/s03_output.bin'
        size = self._files[name][2]
        if size < 232 or (size - 232) % 32:
            _fail(6, 'invalid binary header/payload size')
        count = (size - 232) // 32
        if not 50 <= count <= _MAX_RECORDS:
            _fail(6, 'binary record count outside 50..5000000')
        chunks = self.iter_bytes(name); pending = bytearray(); header = False
        try:
            for chunk in chunks:
                pending.extend(chunk); offset = 0
                if not header:
                    if len(pending) < 232: continue
                    if struct.unpack_from('<I', pending)[0] != 6:
                        _fail(6, 'binary signal count is not six')
                    for index, (expected, elements) in enumerate(_SIGNALS):
                        code, rawname, number = struct.unpack_from('<2s32sI', pending, 4 + index * 38)
                        exact = expected.encode('ascii').ljust(32, b'\0')
                        if code != b'\x04\x08' or rawname != exact or number != elements:
                            _fail(6, 'binary descriptor mismatch: ' + expected)
                    header = True; offset = 232
                while offset + 32 <= len(pending):
                    yield struct.unpack_from('<8I', pending, offset)
                    offset += 32
                pending = bytearray(pending[offset:])
            if pending or not header: _fail(6, 'truncated binary stream')
        finally:
            chunks.close()

    def _samples(self):
        csv = self._csv_records(); binary = self._binary_tuples()
        samples = array('I'); previous_time = None; nonzero = False
        try:
            if next(csv, None) != _CSV_HEADER: _fail(6, 'CSV header mismatch')
            for index, record in enumerate(binary, 1):
                if record[0] != index: _fail(6, 'Counter mismatch')
                if previous_time is not None and record[1] < previous_time:
                    _fail(6, 'Time decreases')
                previous_time = record[1]
                if record[3:] != (324508639, 610839776, 16909060, 286397204, 555885348):
                    _fail(6, 'sentinel mismatch')
                line = next(csv, None)
                if line is None: _fail(6, 'CSV records missing')
                cells = line.split(',')
                if len(cells) != 8: _fail(6, 'CSV field count mismatch')
                parsed = []
                for cell in cells:
                    if not re.fullmatch(r'0|[1-9][0-9]{0,9}', cell):
                        _fail(6, 'noncanonical CSV UINT32')
                    number = int(cell)
                    if number > 4294967295: _fail(6, 'CSV UINT32 overflow')
                    parsed.append(number)
                if tuple(parsed) != record: _fail(6, 'CSV tuple mismatch')
                samples.append(record[2]); nonzero |= record[2] != 0
            if next(csv, None) is not None: _fail(6, 'extra CSV record')
            if not nonzero: _fail(6, 'CycleTime is entirely zero')
        finally:
            csv.close(); binary.close()
        return samples

    def read_semantics(self):
        """Validate L3 and return raw SourceData; no math/report/producer calls.

        Use inside the Evidence context, and accept only after its clean exit.
        No trust-anchor override is exposed to applications or the environment.
        """
        if not self._active: _fail(4, 'evidence context is not active')
        samples = self._samples()
        contract = self._kv('accepted_campaign/campaign_contract.txt')
        status = self._kv('accepted_campaign/campaign_status.txt')
        metadata = self._kv('selected_run/binding/s04_run_metadata.txt')
        binding = self._kv('selected_run/binding/run_instance_binding.txt')
        launcher = self._kv('selected_run/fixture/launcher_summary.txt', launcher=True)
        def required(data, key):
            if key not in data: _fail(5, 'required key missing: ' + key)
            return data[key]
        campaign = required(contract, 'CAMPAIGN_ID')
        if campaign != required(status, 'CAMPAIGN_ID'): _fail(5, 'campaign mismatch')
        index = required(metadata, 'RUN_INDEX')
        index = _canonical_unsigned(index)
        if index == '0': _fail(5, 'RUN_INDEX must be positive')
        run_id = 'run_' + index.zfill(3)
        profile = required(metadata, 'CAMPAIGN_PROFILE')
        if profile != required(binding, 'CAMPAIGN_PROFILE') or profile != required(launcher, 'MODE'):
            _fail(5, 'profile mismatch')
        duration_text = _canonical_unsigned(required(contract, 'CAMPAIGN_DURATION'))
        for data, key in ((metadata, 'CAMPAIGN_DURATION'), (binding, 'CAMPAIGN_DURATION'), (launcher, 'DURATION')):
            if duration_text != _canonical_unsigned(required(data, key)): _fail(5, 'duration mismatch')
        scenario = required(launcher, 'SCENARIO')
        source_status = {}
        for key, allowed in _STATUSES.items():
            token = required(launcher, key)
            if token not in allowed: _fail(5, 'invalid status token: ' + key)
            source_status[key] = token
        pma = source_status['PERFORMANCE_MEASUREMENT_AUTHORIZED']
        if required(contract, 'PERFORMANCE_MEASUREMENT_AUTHORIZED') != pma or required(status, 'PERFORMANCE_MEASUREMENT_AUTHORIZED') != pma:
            _fail(5, 'campaign/launcher PMA mismatch')
        checks = []; missing = []
        for path in WITNESS_ROLES:
            if not self.witnesses[path]: missing.append(path); continue
            witness = self._kv(path)
            if path.endswith('/campaign_report.txt'):
                key = 'PERFORMANCE_MEASUREMENT_AUTHORIZED'
                if key in witness:
                    if witness[key] != pma: _fail(5, 'campaign report contradiction')
                    checks.append(path + '#' + key)
            elif path.endswith('/validator_launcher_relay.txt'):
                for key in ('FUNCTIONAL_STATUS', 'SEMANTIC_STATUS', 'TIMING_STATUS', 'MEASUREMENT_ELIGIBILITY'):
                    for prefix in ('LAUNCHER_', 'VALIDATION_'):
                        name = prefix + key
                        if name in witness:
                            if witness[name] != source_status[key]: _fail(5, 'relay contradiction: ' + name)
                            checks.append(path + '#' + name)
            else:
                key = 'AUTHORITATIVE_RUN_DIR'
                if required(witness, key) != required(binding, key): _fail(5, 'run-directory contradiction')
                checks.append(path + '#' + key)
        # Convert the agreed duration once; no bigint work for RUN_INDEX or
        # four separate equality checks. L4 JSON digit limits remain open.
        duration = _decimal_to_int(duration_text)
        # All generic checks and revalidation precede trust classification.
        self.verify_unchanged()
        container = self.container_sha256 if self.kind == 'TAR' else None
        digest = self.checksum_manifest_sha256
        facts_match = (campaign == _GOLDEN_CAMPAIGN and run_id == 'run_001'
                       and profile == 'DIAGNOSTIC' and duration == 8 and scenario == 'S03H3'
                       and tuple(source_status.values()) == ('PASS', 'PASS', 'NOT_VALID_PRIORITY_NOT_APPLIED', 'NO', 'NO'))
        if digest == _GOLDEN_MANIFEST and facts_match:
            acceptance = 'ACCEPTED'
        elif campaign == _GOLDEN_CAMPAIGN or digest == _GOLDEN_MANIFEST or container == _GOLDEN_TAR:
            _fail(5, 'CONFLICT: claimed Golden content or facts differ')
        else: acceptance = 'UNVERIFIED'
        return SourceData(self.kind, os.fsdecode(self.path), container if container is not None else digest,
                          digest, acceptance, campaign, run_id, profile, scenario, duration,
                          MappingProxyType(source_status), samples, tuple(missing), tuple(checks))

    def verify_unchanged(self):
        try:
            reopened = self._input()
            try:
                if _signature(os.fstat(reopened)) != _signature(os.fstat(self._root)):
                    _fail(4, 'input root replaced')
            finally:
                os.close(reopened)
            if self.kind == 'TAR':
                if self._digest(self._root, 0, os.fstat(self._root).st_size) != self.container_sha256:
                    _fail(4, 'TAR changed')
            else:
                for relative, names in self._dirs:
                    current = self._acquire(relative) if relative else os.dup(self._root)
                    try:
                        observed = []
                        with os.scandir(current) as scan:
                            for entry in scan:
                                observed.append(entry.name)
                                if len(observed) > len(names):
                                    _fail(4, 'directory inventory grew')
                                key = relative + '/' + entry.name if relative else entry.name
                                if _signature(entry.stat(follow_symlinks=False)) != self._objects.get(key):
                                    _fail(4, 'directory entry changed')
                        if tuple(sorted(observed)) != names:
                            _fail(4, 'directory inventory changed')
                    finally:
                        os.close(current)
                for name in self._files:
                    if self._member_digest(name) != self.digests[name]:
                        _fail(4, 'directory member changed: ' + name)
            # Repeat path identity after the digest pass.
            reopened = self._input(); os.close(reopened)
        except (OSError, UnicodeError) as error:
            raise EvidenceError(4, str(error)) from error

    def __enter__(self):
        if self._used:
            _fail(4, 'evidence context cannot be reused')
        self._used = True
        try:
            self._root = self._hold(self._input())
            mode = os.fstat(self._root).st_mode
            self._active = True
            if stat.S_ISDIR(mode):
                self.kind = 'DIRECTORY'
                self._directory(self._root)
            elif stat.S_ISREG(mode):
                self.kind = 'TAR'; self._tar_names = set()
                self._tar(self._root)
            else:
                _fail(4, 'input is not regular file or directory')
            self._integrity()
            self.verify_unchanged()
            return self
        except BaseException as error:
            self._close()
            if isinstance(error, (OSError, UnicodeError, RecursionError)):
                raise EvidenceError(4, str(error)) from error
            if isinstance(error, tarfile.TarError):
                raise EvidenceError(3, 'unsupported or malformed TAR') from error
            raise

    def _close(self):
        self._active = False
        for fd in reversed(self._fds):
            os.close(fd)
        self._fds.clear()

    def __exit__(self, exc_type, exc, traceback):
        try:
            if exc_type is None:
                self.verify_unchanged()
        finally:
            self._close()
        return False
