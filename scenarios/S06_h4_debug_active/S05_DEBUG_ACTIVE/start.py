#!/usr/bin/env python3
"""Independent S05 private candidate. No Benchmark+ installer or other S05 edition required."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sys
import stat
import fcntl

sys.dont_write_bytecode = True
ROOT = Path(__file__).absolute().parent
SUITE = ROOT / 'suite'
RUNS = None  # resolved from the central Benchmark+ registration


def check_payload():
    if ROOT.resolve(strict=True) != ROOT or not all(re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII) and p not in ('.','..') for p in ROOT.parts[1:]):
        raise ValueError('Use a physical ASCII-safe package path (no symlinks).')
    manifest = ROOT / 'SHA256SUMS.txt'
    if manifest.is_symlink():
        raise ValueError('Manifest must not be a symlink')
    seen = set()
    for row in manifest.read_text(encoding='ascii').splitlines():
        h, name = row.split('  ',1)
        if not re.fullmatch(r'[0-9a-f]{64}', h) or name in seen or any(p in ('','.','..') for p in name.split('/')):
            raise ValueError('Malformed manifest')
        seen.add(name)
        f = ROOT / name
        if f.resolve(strict=True) != f or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != h:
            raise ValueError('Static payload mismatch: ' + name)
    if not seen:
        raise ValueError('Empty manifest')
    print('S05_STATIC_INTEGRITY=PASS')


def _physical_ascii(path):
    return (path.is_absolute() and path != Path('/') and
            all(re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII) and p not in ('.', '..')
                for p in path.parts[1:]))


def expected_results_root():
    """Resolve the dedicated namespace from the physical central registration."""
    suite = ROOT.parents[2]
    if ROOT != suite / "scenarios/S06_h4_debug_active/S05_DEBUG_ACTIVE":
        raise ValueError("Expected the integrated Benchmark+ S06 ACTIVE location")
    if suite.resolve(strict=True) != suite or suite.stat().st_uid != os.getuid() or suite.stat().st_mode & 0o022:
        raise ValueError('Unsafe central suite identity')
    record = suite / 'common/runs_root.path'
    if record.resolve(strict=True) != record or record.is_symlink():
        raise ValueError('Unsafe central results registration path')
    with os.fdopen(os.open(record, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
                info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
            raise ValueError('Unsafe central results registration identity')
        raw = stream.read(1025)
        after = os.fstat(stream.fileno())
        named = os.lstat(record)
        fingerprint = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if fingerprint(info) != fingerprint(after) or fingerprint(after) != fingerprint(named):
            raise ValueError('Central results registration changed during read')
    if len(raw) > 1024 or not raw.endswith(b'\n') or raw.count(b'\n') != 1:
        raise ValueError('Malformed central results registration')
    value = raw[:-1].decode('ascii')
    if not value.startswith('/') or not _physical_ascii(Path(value)) or str(Path(value)) != value:
        raise ValueError('Unsafe central results path')
    base = Path(value)
    if (base.resolve(strict=True) != base or not base.is_dir() or
            base == suite or base in suite.parents or suite in base.parents or
            base.stat().st_uid != os.getuid() or base.stat().st_mode & 0o022):
        raise ValueError('Unsafe central results root')
    result = base / 'S06_DEBUG_ACTIVE'
    if result.is_symlink() or (result.exists() and (not result.is_dir() or
            result.resolve(strict=True) != result or result.stat().st_uid != os.getuid() or
            stat.S_IMODE(result.stat().st_mode) != 0o700)):
        raise ValueError('Unsafe S06 ACTIVE results namespace')
    return result


def _private_results(runs):
    if (runs.is_symlink() or not runs.is_dir() or runs.resolve(strict=True) != runs or
            runs.stat().st_uid != os.getuid() or stat.S_IMODE(runs.stat().st_mode) != 0o700):
        raise ValueError('Results directory must be physical and owner-private (0700).')


def registered_results_root():
    """Read-only validation for the isolated generalized worker."""
    runs = expected_results_root()
    _private_results(runs)
    record = SUITE / 'common/runs_root.path'
    info = record.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600 or
            info.st_size > 1024 or record.resolve(strict=True) != record or
            record.read_bytes() != (str(runs)+'\n').encode('ascii')):
        raise ValueError('Existing results registration differs or is unsafe; no changes made')
    return runs


def register_results():
    """Register only a new dedicated external namespace under the central lock."""
    global RUNS
    runs = expected_results_root()
    common = ROOT.parents[2] / 'common'
    if common.resolve(strict=True) != common:
        raise ValueError('Unsafe central common directory')
    fd = os.open(common, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError('Unsafe central common directory identity')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if runs != expected_results_root():
            raise ValueError('Central results registration changed')
        record = SUITE / 'common/runs_root.path'
        if os.path.lexists(record):
            RUNS = registered_results_root()
            return
        # No adoption of an existing unregistered directory, even if empty.
        runs.mkdir(mode=0o700, exist_ok=False)
        _private_results(runs)
        if any(runs.iterdir()):
            raise ValueError('Unregistered results directory is not empty or safe')
        descriptor = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'w', encoding='ascii') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(str(runs)+'\n')
        RUNS = registered_results_root()
    finally:
        os.close(fd)


def relocate_results():
    raise ValueError('Integrated Benchmark+ results cannot be re-registered; use a fresh installation. Original evidence is preserved.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--check', action='store_true', help='Verify bundled files without writing or starting MARTe2')
    action.add_argument('--relocate-results', action='store_true', help='Unavailable in integrated Benchmark+; use a fresh installation')
    args = parser.parse_args()
    try:
        check_payload()
        if args.check:
            return 0
        if sys.platform != 'linux' or os.uname().machine != 'x86_64':
            raise ValueError('Target: Ubuntu 22.04 x86-64')
        for key in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','MARTE2_ROOT','MARTE2_COMPONENTS_ROOT','MARTE_APP','MARTE_ACADEMIC_RUNS_ROOT','MARTE_BENCHMARK_SUITE_ROOT','BENCHMARK_SUITE_ROOT','S00_CONFIG','MARTE_TARGET'):
            if os.environ.get(key):
                raise ValueError('Start in a fresh terminal without inherited runtime override: '+key)
        os.environ['PYTHONDONTWRITEBYTECODE']='1'
        if args.relocate_results:
            relocate_results()
            return 0
        os.umask(0o077)
        register_results()
        sys.path.insert(0,str(SUITE/'scenarios/S05_academic'))
        import s05
        if s05.suite_root() != SUITE:
            raise ValueError('Unexpected S05 suite root')
        from s05_student_flow import main_menu
        main_menu(s05, RUNS)
        return 0
    except (OSError, ValueError, RuntimeError) as ex:
        print('S05_START_BLOCKED='+str(ex),file=sys.stderr)
        return 3

if __name__ == "__main__":
    sys.exit(main())
