#!/usr/bin/env python3
"""Benchmark+ S05 ACTIVE student entry; external registered results only."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sys
import stat

sys.dont_write_bytecode = True
ROOT = Path(__file__).absolute().parent
SUITE = ROOT / 'suite'
RUNS = None  # resolved exclusively through the central registration


def embedded_results_root():
    """Resolve the separately authenticated Benchmark+ results root.

    No standalone fallback, environment override or relocation is permitted.
    """
    prefix = ROOT.parents[2]
    expected = prefix / 'scenarios/S05_h4_debug_active/S05_DEBUG_ACTIVE'
    if ROOT != expected:
        raise ValueError('Expected the integrated Benchmark+ S05 ACTIVE location')
    record = prefix / 'common/runs_root.path'
    if record.is_symlink() or not record.is_file():
        raise ValueError('Missing or unsafe Benchmark+ results registration')
    info = record.stat()
    if info.st_uid != os.getuid() or info.st_nlink != 1 or (info.st_mode & 0o777) != 0o600:
        raise ValueError('Unsafe Benchmark+ results registration mode')
    raw = record.read_bytes()
    if len(raw) > 1024 or raw.count(b'\n') != 1 or not raw.endswith(b'\n'):
        raise ValueError('Invalid Benchmark+ results registration content')
    base_text = raw[:-1].decode('ascii')
    if not re.fullmatch(r'/[A-Za-z0-9._ -]+(?:/[A-Za-z0-9._ -]+)*', base_text, re.ASCII):
        raise ValueError('Non-F02 Benchmark+ results root')
    base = Path(base_text)
    if str(base) != base_text or any(part in ('.', '..') for part in base.parts[1:]):
        raise ValueError('Noncanonical Benchmark+ results root')
    if (base.is_symlink() or not base.is_dir() or base.resolve(strict=True) != base or
            base.stat().st_uid != os.getuid() or base.stat().st_mode & 0o022 or
            base == prefix or base in prefix.parents or prefix in base.parents):
        raise ValueError('Unsafe or overlapping Benchmark+ results root')
    return base / 'S05_DEBUG_ACTIVE'


# Resolve at registration/validation time, never from an inherited override.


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


def _private_results(runs):
    if (runs.is_symlink() or not runs.is_dir() or runs.resolve(strict=True) != runs or
            runs.stat().st_uid != os.getuid() or runs.stat().st_mode & 0o077):
        raise ValueError('Results directory must be physical and owner-private (0700).')


def registered_results_root():
    """Read-only validation for the isolated generalized worker."""
    runs = embedded_results_root()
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
    global RUNS
    runs = embedded_results_root()
    record = SUITE / 'common/runs_root.path'
    if runs.is_symlink() or record.is_symlink():
        raise ValueError('Unsafe results location')
    if record.exists():
        RUNS = registered_results_root()
        return
    runs.mkdir(mode=0o700, exist_ok=True)
    _private_results(runs)
    if any(runs.iterdir()):
        raise ValueError('Unregistered results directory is not empty or safe')
    descriptor = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w', encoding='ascii') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(str(runs)+'\n')
    RUNS = registered_results_root()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify bundled files without writing or starting MARTe2')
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
        os.umask(0o077)
        register_results()
        print("S05_ACTIVE_RESULTS_ROOT=" + str(RUNS))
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
