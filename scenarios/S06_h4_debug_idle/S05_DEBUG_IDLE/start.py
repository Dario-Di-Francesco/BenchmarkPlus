#!/usr/bin/env python3
"""Independent S05 private candidate. No Benchmark+ installer or other S05 edition required."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).absolute().parent
SUITE = ROOT / 'suite'
def expected_results_root():
    """Resolve only the authenticated Benchmark+ installer-owned external namespace.

    No environment overrides, symlinks, relative paths, or fallback to bundled runs.
    """
    import stat
    module = ROOT.parent.name
    names = {'S05_h4_debug_idle': 'S05_DEBUG_IDLE',
             'S06_h4_debug_idle': 'S06_DEBUG_IDLE'}
    if module not in names:
        raise ValueError('Expected a Benchmark+ S05/S06 Debug IDLE module')
    installed = ROOT.parents[2]
    expected = installed / 'scenarios' / module / 'S05_DEBUG_IDLE'
    if ROOT != expected or installed.resolve(strict=True) != installed:
        raise ValueError('Standalone source is not in its authenticated Benchmark+ location')
    record = installed / 'common/runs_root.path'
    if record.is_symlink() or not record.is_file():
        raise ValueError('Missing physical Benchmark+ results registration')
    raw = record.read_bytes()
    if len(raw) > 1024 or raw.count(b'\n') != 1 or not raw.endswith(b'\n'):
        raise ValueError('Malformed Benchmark+ results registration')
    base_str = raw[:-1].decode('ascii')
    if (not re.fullmatch(r'/[A-Za-z0-9._ -]+(?:/[A-Za-z0-9._ -]+)*', base_str, re.ASCII)
            or any(part in ('.', '..') for part in base_str.split('/')[1:])):
        raise ValueError('Unsafe registered external results path')
    base = Path(base_str)
    if base.resolve(strict=True) != base or not base.is_dir():
        raise ValueError('External results root is not physical')
    meta = base.stat()
    if meta.st_uid != os.getuid() or meta.st_mode & 0o022:
        raise ValueError('External results root is not privately owned')
    if not os.access(base, os.R_OK | os.W_OK | os.X_OK):
        raise ValueError('External results root cannot be used')
    if base == installed or base in installed.parents or installed in base.parents:
        raise ValueError('External results root overlaps protected suite')
    result = base / names[module]
    if result.is_symlink():
        raise ValueError('Unsafe symlinked module results root')
    if result.exists():
        if not result.is_dir() or result.resolve(strict=True) != result:
            raise ValueError('Module results root must be physical')
        meta = result.stat()
        if meta.st_uid != os.getuid() or stat.S_IMODE(meta.st_mode) != 0o700:
            raise ValueError('Module results root must be private 0700')
    return result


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


def register_results():
    RUNS = expected_results_root()
    record = SUITE / 'common/runs_root.path'
    if RUNS.is_symlink() or record.is_symlink():
        raise ValueError('Unsafe results location')
    if record.exists():
        if not RUNS.is_dir() or RUNS.resolve(strict=True) != RUNS or record.read_bytes() != (str(RUNS)+'\n').encode('ascii'):
            raise ValueError('Existing results registration differs; no changes made')
        return
    RUNS.mkdir(mode=0o700, exist_ok=False)
    # A setgid HOME may propagate 02000: explicitly enforce 0700 on our new dir.
    fd = os.open(RUNS, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.fchmod(fd, 0o700)
    finally:
        os.close(fd)
    if (not RUNS.is_dir() or RUNS.resolve(strict=True) != RUNS or
            any(RUNS.iterdir()) or (RUNS.stat().st_mode & 0o7777) != 0o700):
        raise ValueError('Unregistered results directory is not empty or safe')
    # Enforce 0600 independently of umask and inherited shell configuration.
    fd = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, 'w', encoding='ascii') as f:
        f.write(str(RUNS)+'\n')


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
        register_results()
        sys.path.insert(0,str(SUITE/'scenarios/S05_academic'))
        import s05
        if s05.suite_root() != SUITE:
            raise ValueError('Unexpected S05 suite root')
        run_menu(s05)
        return 0
    except (OSError, ValueError, RuntimeError) as ex:
        print('S05_START_BLOCKED='+str(ex),file=sys.stderr)
        return 3

def run_menu(s05):
    ScenarioError = s05.ScenarioError
    PARAMETERS = s05.PARAMETERS
    DEFAULTS = s05.DEFAULTS
    normalized_params = s05.normalized_params
    show_result = s05.show_result
    generate = s05.generate
    from debug_idle_menu import menu_run, MenuError
    def run_selected():
        try:
            menu_run(s05)
        except MenuError as ex:
            print('S05_RUN_BLOCKED='+str(ex))

    def menu():
        """S03-H3-style selection, profile and confirmation; no suite-wide options."""
        while True:
            print("\n============================================================")
            print("S05 Academic — MARTe Debug IDLE")
            print("============================================================")
            print("1) Create S05 scenario")
            print("2) Run S05 scenario")
            print("3) S05 help")
            print("0) Exit")
            try:
                choice = input("Selection: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nExit S05")
                return
            if choice == "0":
                return
            try:
                if choice == "2":
                    run_selected()
                elif choice == "3":
                    print("S05 creates reproducible copy-workload scenarios with MARTe Debug IDLE.")
                    print("Create: enter N, M, P, SEED, FREQ, DURATION and CONST_VALUE.")
                    print("Run: choose an archived scenario and MINIMAL, TEST or DIAGNOSTIC.")
                    print("The duration is frozen with the scenario. No active Debug commands are sent by this launcher.")
                    print("This standalone package uses its own bundled runtime and results directory.")
                    print("Results and logs are saved in a unique run directory; no automatic retries.")
                    print("Known shutdown anomalies remain visible; real-time timing is not qualified.")
                elif choice == "1":
                    request = {}
                    print("Enter c to cancel without saving.")
                    for key in PARAMETERS:
                        raw = input(f"{key} [{DEFAULTS[key]}]: ").strip()
                        if raw.lower() == "c":
                            print("CANCELLED: no scenario written")
                            break
                        request[key] = raw if raw else DEFAULTS[key]
                    else:
                        params = normalized_params(request)
                        print("Request:", ", ".join(f"{key}={params[key]}" for key in PARAMETERS))
                        if input("Create? [y/N]: ").strip().lower() != "y":
                            print("CANCELLED: no scenario written")
                        else:
                            show_result(*generate(params))
                else:
                    print("Invalid menu selection. No execution attempted.")
            except (EOFError, KeyboardInterrupt):
                print("\nCANCELLED: no execution attempted")
            except ScenarioError as exc:
                print(f"ERROR: {exc}")
    menu()

if __name__ == "__main__":
    sys.exit(main())
