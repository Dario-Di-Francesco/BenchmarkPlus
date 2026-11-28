"""Student runtime integrity and private preparation helpers.

The original research archive remains separate. Runtime members are pinned to the reviewed student edition; the DAG, continuous sequential UDP and binary semantics updates
repin only the changed Python controller/budget modules. Native binaries and
diagnostic payload hashes remain original.
This module changes packaging only, not native commands or scientific rules.
"""
import hashlib
import os
from pathlib import Path
import platform
import re
import sys

ROOT = Path(__file__).absolute().parent
RUNTIME_MANIFEST = 'STUDENT_RUNTIME_SHA256SUMS.txt'
RUNTIME_MANIFEST_SHA = 'd5db9b74ed323a795422e70646d590bbd3430e139d9f191323c61ffb2203162d'
RUNTIME_COUNT = 59
EXECUTABLES = ('suite/common/environment.sh', 'suite/common/marte_runner.sh', 'suite/common/paths.sh', 'suite/launcher/h4_marte_app_wrapper.sh', 'suite/launcher/s05_h4_debug_active_entry.sh', 'suite/launcher/s05_h4_experimental_d30p100_entry.sh', 'suite/launcher/s05_h4_experimental_exact33_entry.sh', 'suite/runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex')
DIAGNOSTIC_PINS = {'s05_diag65_discovery.py': 'ddcbf9e3db6f1729598b76cd4b78546a0ae216fdb5a70dafe07370df43806802', 's05_diag65_metrics.py': '6713bb7ddec17ae50c136269d1e74f9748e3a6f65f2fa8dd63f97d7f9b810412', 's05_extreme.py': '0159fa8f81b978c7e272b4cbbd258284754a2f3c6e4d166786d547b9a811c797'}

BLOCKED_ENV = ('LD_PRELOAD', 'LD_AUDIT', 'LD_LIBRARY_PATH', 'MARTE2_ROOT',
               'MARTE2_COMPONENTS_ROOT', 'MARTE_APP', 'MARTE_ACADEMIC_RUNS_ROOT',
               'MARTE_BENCHMARK_SUITE_ROOT', 'BENCHMARK_SUITE_ROOT', 'S00_CONFIG',
               'MARTE_TARGET', 'PYTHONPATH', 'PYTHONHOME', 'SUDO_UID', 'BASH_ENV',
               'ENV', 'H4_REAL_MARTE_APP', 'H4_DEBUGSERVICE_SO', 'H4_TCPLOGGER_SO')

def physical(path):
    path = Path(path).absolute()
    if path.resolve(strict=True) != path or any(
            re.fullmatch(r'[A-Za-z0-9._ -]+', part, re.ASCII) is None
            for part in path.parts[1:]):
        raise ValueError('S05 requires a physical ASCII path without symlinks')
    return path

def checked_bytes(path, digest):
    path = physical(path)
    if not path.is_file():
        raise ValueError('S05 source must be a regular file: ' + str(path))
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('S05 source integrity mismatch: ' + str(path))
    return data

def _require_local_terminal():
    if (sys.platform != 'linux' or platform.machine() != 'x86_64' or os.geteuid() == 0 or
            not sys.stdin.isatty() or not sys.stdout.isatty()):
        raise ValueError('S05 private experiment requires a local Ubuntu 22.04 x86-64 terminal, normal user')
    release = platform.freedesktop_os_release()
    if release.get('ID') != 'ubuntu' or release.get('VERSION_ID') != '22.04':
        raise ValueError('S05 private experiment requires Ubuntu 22.04')
    extra = [key for key in BLOCKED_ENV if os.environ.get(key)]
    if extra:
        raise ValueError('Unexpected inherited runtime environment: ' + ','.join(extra))

def _offline_guard(work):
    """Defense in depth for trusted preparation code; not an OS sandbox."""
    denied = {'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.fork',
              'os.forkpty', 'os.kill', 'os.killpg', 'pty.spawn', 'os.startfile'}
    def audit(event, args):
        if event.startswith('socket.') or event in denied:
            raise RuntimeError('Offline preparation guard blocked ' + event)
        if event == 'open':
            name, _, flags = args
            if (isinstance(name, (str, bytes, os.PathLike)) and
                    flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
                path = Path(os.fsdecode(name)).resolve()
                if work != path and work not in path.parents:
                    raise RuntimeError('Offline preparation guard blocked external write: ' + str(path))
    sys.addaudithook(audit)

def runtime_entries():
    data = checked_bytes(ROOT / RUNTIME_MANIFEST, RUNTIME_MANIFEST_SHA)
    rows = [line.split('  ', 1) for line in data.decode('ascii').splitlines()]
    seen = set()
    for digest, name in rows:
        if (not re.fullmatch(r'[0-9a-f]{64}', digest) or name in seen or
                Path(name).is_absolute() or any(p in ('', '.', '..') for p in name.split('/'))):
            raise ValueError('Invalid student runtime manifest entry')
        seen.add(name)
    if len(rows) != RUNTIME_COUNT:
        raise ValueError('Unexpected student runtime manifest count')
    return data, rows


def _verify_executable(path, name):
    if name in EXECUTABLES and not os.access(path, os.X_OK):
        raise ValueError('Required executable permission missing: ' + name)


def verify_runtime(root):
    root = physical(root)
    data, rows = runtime_entries()
    if checked_bytes(root / 'SHA256SUMS.txt', RUNTIME_MANIFEST_SHA) != data:
        raise ValueError('Private runtime manifest mismatch')
    for digest, name in rows:
        path = root / name
        checked_bytes(path, digest)
        _verify_executable(path, name)
    expected = {name for _, name in rows} | {'SHA256SUMS.txt'}
    actual = set()
    for item in root.rglob('*'):
        if item.is_symlink():
            raise ValueError('Unexpected symlink in private runtime')
        if item.is_file():
            actual.add(item.relative_to(root).as_posix())
        elif not item.is_dir():
            raise ValueError('Unexpected private runtime member')
    if actual != expected:
        raise ValueError('Unexpected private runtime file set')
    # A private runtime must never inherit a registered results directory.
    for name in ('runs', 'suite/common/runs_root.path'):
        if os.path.lexists(root / name):
            raise ValueError('Unexpected native results in private runtime')
    return root


def materialize_runtime(work):
    data, rows = runtime_entries()
    source = work / 'runtime_source'
    source.mkdir(mode=0o700)
    for digest, name in rows:
        original = ROOT / name
        content = checked_bytes(original, digest)
        _verify_executable(original, name)
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(content)
        target.chmod(0o755 if name in EXECUTABLES else 0o644)
    with (source / 'SHA256SUMS.txt').open('xb') as stream:
        stream.write(data)
    return verify_runtime(source)


def materialize_diagnostics(work):
    dest = work / 'diagnostic'
    dest.mkdir(mode=0o700)
    for name, digest in DIAGNOSTIC_PINS.items():
        content = checked_bytes(ROOT / 'diagnostic_sources' / name, digest)
        with (dest / name).open('xb') as stream:
            stream.write(content)
    return verify_diagnostics(dest)


def verify_diagnostics(root):
    root = physical(root)
    if {p.name for p in root.iterdir()} != set(DIAGNOSTIC_PINS):
        raise ValueError('Unexpected private diagnostic members')
    for name, digest in DIAGNOSTIC_PINS.items():
        checked_bytes(root / name, digest)
    return root
