#!/usr/bin/env bash

set -u
set -o pipefail

if [ "${1-}" = "--help" ] || [ "${1-}" = "-h" ]; then
    printf '%s\n' 'MARTe2 Benchmark Suite — H3 / H4 / S04 Core / S05 / S06' \
        'S05 Core is available from the main menu with its existing student submenu.' \
        '5) S03-H4 MARTe Debug IDLE. 6) ACTIVE R4.2-B isolated interactive DDB1 session. 7) S04 Core. 8) S04 Debug Idle.' \
        '9) S04 MARTe Debug ACTIVE — R4.2-B isolated campaign menu.' \
        '10) S05 Core. 11) S05 Debug IDLE R1.2.1. 12) S05 Debug ACTIVE (private exploratory student route). 13) S06 Core. 14) S06 Debug IDLE.' \
        '15) S06 MARTe Debug ACTIVE (DEV). 16) Statistics (S04 Core/IDLE/ACTIVE and S06 Core/IDLE/ACTIVE). 17) Change results directory. 0) Exit.' \
        'Old run verification is optional; no runs are migrated or modified.'
    exit 0
fi

readonly DEFAULT_DURATION_SECONDS="8"
readonly TEST_OVERRIDE_ACK_VALUE="YES"

CAPTURE=""
STATUS_DIR=""
LAUNCH_ACTIVE="NO"
INTERRUPT_PENDING="NO"

SELECTED_SCENARIO=""
DISPLAY_SCENARIO=""
SELECTED_PROFILE="N/A"
SELECTED_DURATION=""
S04_PURPOSE=""
S04_RUNS=""
S04H4_RUNS=""

LAST_LAUNCHER_RC="NOT_AVAILABLE"
LAST_RUN_DIR="NOT_AVAILABLE"
LAST_RUN_DIR_STATUS="NOT_AVAILABLE"

# All temporary leaves belong to one exclusive directory. The shell retains
# only its directory handle; Python opens leaves relative to that handle with
# no-follow and checks their creation identities before use and removal.
_menu_temp_fd=""
_menu_temp_id=""
_menu_temp_ids=()

_menu_temp_io() {
    python3 -c "$(cat <<'PY_MENU_TEMP'
import os
import re
import secrets
import signal
import stat
import subprocess
import sys

DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
NAMES = ('capture', 'launcher_rc', 'tee_rc')

def identity(info):
    return str(info.st_dev) + ':' + str(info.st_ino)

def open_chain(path):
    fd = os.open('/', DIRECTORY)
    try:
        for part in path.strip('/').split('/'):
            if not part:
                continue
            child = os.open(part, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise

def bound(path, fd, expected):
    other = open_chain(path)
    try:
        if identity(os.fstat(fd)) != expected or identity(os.fstat(other)) != expected:
            raise ValueError('Temporary directory identity changed')
    finally:
        os.close(other)

def owned(fd, name, expected):
    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or identity(info) != expected:
        raise ValueError('Temporary file identity changed: ' + name)

def cleanup(path, fd, expected, leaves):
    if identity(os.fstat(fd)) != expected:
        raise ValueError('Temporary directory handle changed')
    # Never unlink a replacement object, including a replacement symlink.
    for name, expected_leaf in leaves.items():
        try:
            owned(fd, name, expected_leaf)
            os.unlink(name, dir_fd=fd)
        except (FileNotFoundError, ValueError):
            pass
    parent = os.path.dirname(path)
    parent_fd = open_chain(parent)
    try:
        info = os.stat(os.path.basename(path), dir_fd=parent_fd, follow_symlinks=False)
        if stat.S_ISDIR(info.st_mode) and identity(info) == expected:
            # A replacement or extra leaf makes rmdir fail; preserve it.
            os.rmdir(os.path.basename(path), dir_fd=parent_fd)
    except (FileNotFoundError, OSError):
        pass
    finally:
        os.close(parent_fd)

def create(proposal):
    physical = os.path.realpath(proposal, strict=True)
    parent_fd = open_chain(physical)
    fd = None
    path = None
    leaves = {}
    expected = None
    try:
        bound(physical, parent_fd, identity(os.fstat(parent_fd)))
        name = 'marte_benchmark_menu.status.' + secrets.token_hex(12)
        os.mkdir(name, 0o700, dir_fd=parent_fd)
        path = os.path.join(physical, name)
        fd = os.open(name, DIRECTORY, dir_fd=parent_fd)
        expected = identity(os.fstat(fd))
        bound(path, fd, expected)
        for leaf in NAMES:
            file_fd = os.open(leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL |
                              os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=fd)
            try:
                leaves[leaf] = identity(os.fstat(file_fd))
            finally:
                os.close(file_fd)
        bound(path, fd, expected)
        print(path)
        print(expected)
        for leaf in NAMES:
            print(leaves[leaf])
    except BaseException:
        if fd is not None and expected is not None:
            cleanup(path, fd, expected, leaves)
        raise
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent_fd)

def operate():
    op = sys.argv[1]
    if op == 'create':
        create(sys.argv[2])
        return 0
    path, directory_fd, expected = sys.argv[2:5]
    directory_fd = int(directory_fd)
    leaves = dict(zip(NAMES, sys.argv[5:8]))
    if op == 'cleanup':
        cleanup(path, directory_fd, expected, leaves)
        return 0
    bound(path, directory_fd, expected)
    if op == 'check':
        for name in NAMES:
            owned(directory_fd, name, leaves[name])
        return 0
    name = 'capture' if op in ('tee', 'capture') else sys.argv[8]
    if name not in leaves:
        raise ValueError('Unknown temporary leaf')
    owned(directory_fd, name, leaves[name])
    flags = os.O_RDONLY if op in ('read', 'capture') else os.O_WRONLY
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                 dir_fd=directory_fd)
    try:
        if identity(os.fstat(fd)) != leaves[name]:
            raise ValueError('Temporary handle identity changed: ' + name)
        owned(directory_fd, name, leaves[name])
        if op == 'tee':
            # Preserve the real tee exit code. Caught signals are reset to their
            # defaults by exec in tee; the supervisor waits for its child.
            for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
                signal.signal(sig, lambda *_: None)
            code = subprocess.call(['tee', '/proc/self/fd/' + str(fd)], pass_fds=(fd,))
            bound(path, directory_fd, expected)
            owned(directory_fd, name, leaves[name])
            return code if code >= 0 else 128 - code
        if op == 'write':
            value = sys.argv[9]
            if not re.fullmatch(r'[0-9]+', value):
                raise ValueError('Invalid temporary process status')
            data = (value + '\n').encode('ascii')
            os.ftruncate(fd, 0)
            while data:
                count = os.write(fd, data)
                if count <= 0:
                    raise OSError('Incomplete temporary status write')
                data = data[count:]
        elif op in ('read', 'capture'):
            data = bytearray()
            while True:
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                data.extend(chunk)
            # Validate again before exposing data to the classifier/caller.
            bound(path, directory_fd, expected)
            owned(directory_fd, name, leaves[name])
            if op == 'read':
                value = bytes(data).decode('ascii').splitlines()
                if not value or not re.fullmatch(r'[0-9]+', value[0]):
                    raise ValueError('Temporary process status unavailable: ' + name)
                print(value[0])
            else:
                sys.stdout.buffer.write(data)
        else:
            raise ValueError('Unknown temporary operation')
        bound(path, directory_fd, expected)
        owned(directory_fd, name, leaves[name])
        return 0
    finally:
        os.close(fd)

try:
    sys.exit(operate())
except (OSError, ValueError, UnicodeError) as error:
    print('ERROR: Menu temporary I/O: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_MENU_TEMP
)" "$@"
}

_menu_owned_io() {
    _menu_temp_io "$1" "$STATUS_DIR" "$_menu_temp_fd" "$_menu_temp_id" \
        "${_menu_temp_ids[@]}" "${@:2}"
}

cleanup_temporary_files() {
    if [ -n "$_menu_temp_fd" ]; then
        _menu_owned_io cleanup || true
        exec {_menu_temp_fd}<&-
    fi
    _menu_temp_fd=""
    _menu_temp_id=""
    _menu_temp_ids=()
    CAPTURE=""
    STATUS_DIR=""
}

_menu_create_temporaries() {
    local setup
    local -a fields
    setup="$(_menu_temp_io create "${TMPDIR:-/tmp}")" || return 1
    mapfile -t fields <<< "$setup"
    [ "${#fields[@]}" -eq 5 ] || return 1
    STATUS_DIR="${fields[0]}"
    CAPTURE="$STATUS_DIR/capture"
    _menu_temp_id="${fields[1]}"
    _menu_temp_ids=("${fields[@]:2}")
    # The trailing /. requires a directory even if its pathname was replaced.
    exec {_menu_temp_fd}< "$STATUS_DIR/." || return 1
    _menu_owned_io check
}

fatal_wrapper_error() {
    local exit_code="$1"
    local status="$2"
    local message="$3"

    printf 'ERROR S03-H3: %s\n' "$message" >&2
    if [ "$exit_code" -eq 70 ]; then
        printf 'S03_H3_STARTUP_STATUS=%s\n' "$status" >&2
    else
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=%s\n' "$status" >&2
    fi
    exit "$exit_code"
}

handle_int() {
    if [ "$LAUNCH_ACTIVE" = "YES" ]; then
        INTERRUPT_PENDING="YES"
        return 0
    fi

    printf '\nInterrupt requested: no new benchmark will start.\n' >&2
    printf 'LAUNCHER_EXECUTED=NO\n' >&2
    exit 130
}

handle_hup() {
    printf '\nS03-H3 terminated by SIGHUP.\n' >&2
    exit 129
}

handle_term() {
    printf '\nS03-H3 terminated by SIGTERM.\n' >&2
    exit 143
}

trap cleanup_temporary_files EXIT
trap handle_hup HUP
trap handle_int INT
trap handle_term TERM

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [ -z "$SCRIPT_DIR" ]; then
    fatal_wrapper_error 70 "FAIL_SUITE_ROOT" \
        "Could not determine the menu directory"
fi

INSTALLED_SUITE="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
if [ -z "$INSTALLED_SUITE" ]; then
    fatal_wrapper_error 70 "FAIL_SUITE_ROOT" \
        "Could not determine the suite root"
fi

readonly -a COMPLETE_OVERRIDE_PATHS=(
    "launcher/marte_benchmark_launcher.sh"
    "configurations/generated/S00/smoke_s0_core.marte"
    "configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte"
    "configurations/generated/S02/from_patcher/smoke_s2_binary_recording_from_s01.marte"
    "configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte"
    "patchers/configuration/build_s01_from_s00.sh"
    "patchers/configuration/build_s02_from_s01.sh"
    "patchers/configuration/build_s03_from_s02.sh"
    "scenarios/S02_binary_recording/validate.sh"
    "scenarios/S03_semantic_sentinels/validate.sh"
    "scenarios/S03_semantic_sentinels/parse_s03_binary.py"
    "common/marte_runner.sh"
    "common/paths.sh"
    "common/environment.sh"
    "launcher/marte_benchmark_launcher_s03h1.sh"
    "patchers/configuration/build_s03h1_from_s02.sh"
    "scenarios/S03H1_execution_profiles/validate.sh"
    "scenarios/S03H1_execution_profiles/verify_s03h1_config.py"
    "scenarios/S03H1_execution_profiles/export_s03_csv.py"
    "configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte"
    "configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_diagnostic_from_s02.marte"
    "launcher/marte_benchmark_launcher_s03h3.sh"
    "patchers/configuration/build_s03h3_minimal_from_s03h1_test.sh"
    "scenarios/S03H3_execution_profiles/validate.sh"
    "scenarios/S03H3_execution_profiles/verify_s03h3_minimal_structure.py"
    "configurations/generated/S03H3/from_patcher/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte"
    "launcher/marte_benchmark_menu.sh"
)

verify_complete_override_root() {
    local relative_path
    local missing_count=0

    for relative_path in "${COMPLETE_OVERRIDE_PATHS[@]}"; do
        if [ ! -f "$SUITE/$relative_path" ] || ! python3 - "$SUITE" "$relative_path" <<'PY_ENTRY'
import os, sys
try:
    root, item = sys.argv[1:]
    physical = os.path.realpath(root + '/' + item, strict=True)
    sys.exit(0 if physical.startswith(root + '/') else 1)
except OSError:
    sys.exit(1)
PY_ENTRY
        then
            printf 'ERROR S03-H3: Incomplete fixture, missing %s\n' \
                "$relative_path" >&2
            missing_count=$((missing_count + 1))
        fi
    done

    [ "$missing_count" -eq 0 ]
}

OVERRIDE_ACTIVE="NO"
SUITE="$INSTALLED_SUITE"
if [ -n "${MARTE_BENCHMARK_SUITE_ROOT:-}" ]; then
    if [[ "$MARTE_BENCHMARK_SUITE_ROOT" != /* ]]; then
        fatal_wrapper_error 70 "FAIL_TEST_OVERRIDE_NOT_ABSOLUTE" \
            "The override root must be an absolute path"
    fi
    if [ ! -d "$MARTE_BENCHMARK_SUITE_ROOT" ]; then
        fatal_wrapper_error 70 "FAIL_TEST_OVERRIDE_ROOT" "The override root does not exist"
    fi
    SUITE="$(cd -- "$MARTE_BENCHMARK_SUITE_ROOT" && pwd -P)"
    if [ -z "$SUITE" ] || [ "$SUITE" = "/" ]; then
        fatal_wrapper_error 70 "FAIL_TEST_OVERRIDE_ROOT" "The override root is unsafe"
    fi
    if [ "$SUITE" != "$INSTALLED_SUITE" ]; then
        [ "${S03H3_TEST_ONLY_OVERRIDE:-NO}" = "$TEST_OVERRIDE_ACK_VALUE" ] ||
            fatal_wrapper_error 70 "FAIL_TEST_OVERRIDE_NOT_ACKNOWLEDGED" \
                "MARTE_BENCHMARK_SUITE_ROOT requires S03H3_TEST_ONLY_OVERRIDE=YES"
        if ! verify_complete_override_root; then
            fatal_wrapper_error 70 "FAIL_INCOMPLETE_TEST_SUITE" \
                "An alternate suite requires all 27 entries"
        fi
        OVERRIDE_ACTIVE="YES"
    fi
elif [ "${S03H3_TEST_ONLY_OVERRIDE:-NO}" = "$TEST_OVERRIDE_ACK_VALUE" ]; then
    fatal_wrapper_error 70 "FAIL_TEST_OVERRIDE_ROOT_MISSING" \
        "S03H3_TEST_ONLY_OVERRIDE=YES requires MARTE_BENCHMARK_SUITE_ROOT"
fi

readonly SUITE
readonly OVERRIDE_ACTIVE

# R4 admission precedes loading any operational shell source.
python3 -B "$INSTALLED_SUITE/benchmark.py" --verify-only || exit 70

STANDARD_LAUNCHER="$SUITE/launcher/marte_benchmark_launcher.sh"
S03H3_LAUNCHER="$SUITE/launcher/marte_benchmark_launcher_s03h3.sh"
S03H4_LAUNCHER="$SUITE/launcher/marte_benchmark_launcher_s03h4.sh"
readonly STANDARD_LAUNCHER
readonly S03H3_LAUNCHER
readonly S03H4_LAUNCHER

if [ ! -x "$STANDARD_LAUNCHER" ]; then
    fatal_wrapper_error 70 "FAIL_REQUIRED_LAUNCHER" \
        "Standard launcher missing or not executable: $STANDARD_LAUNCHER"
fi
if [ ! -x "$S03H3_LAUNCHER" ]; then
    fatal_wrapper_error 70 "FAIL_REQUIRED_LAUNCHER" \
        "S03-H3 launcher missing or not executable: $S03H3_LAUNCHER"
fi
if [ ! -x "$S03H4_LAUNCHER" ]; then
    fatal_wrapper_error 70 "FAIL_REQUIRED_LAUNCHER" \
        "S03-H4 launcher missing or not executable: $S03H4_LAUNCHER"
fi

export MARTE_BENCHMARK_SUITE_ROOT="$SUITE"

load_results_paths() {
    source "$SUITE/common/paths.sh" ||
        fatal_wrapper_error 70 "FAIL_SUITE_ROOT" "Could not load the selected suite paths"
}
load_results_paths


change_results_directory() {
    # A single local operation owns validation, prompts, anchored handles and
    # atomic publication. The existing directory itself is the advisory lock;
    # no extra persistent file or alternate registration is introduced.
    python3 - "$SUITE" 3<&0 <<'PY_RECONFIGURE'
import fcntl
import hashlib
import os
import re
import secrets
import stat
import sys

FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC

def f02(path):
    if not (path.startswith('/') and path != '/' and
            all(part not in ('', '.', '..') and
                re.fullmatch(r'[A-Za-z0-9._ -]+', part, re.ASCII)
                for part in path[1:].split('/'))):
        raise ValueError('Expected an absolute F02 path: ' + repr(path))
    return path

def open_chain(path):
    fd = os.open('/', FLAGS)
    try:
        for part in path[1:].split('/'):
            child = os.open(part, FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise

def identity(fd):
    s = os.fstat(fd)
    return s.st_dev, s.st_ino

def check_binding(path, fd):
    other = open_chain(path)
    try:
        if identity(other) != identity(fd):
            raise ValueError('Directory identity changed: ' + path)
    finally:
        os.close(other)

def regular_bytes(parent, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('Expected a regular file: ' + name)
        data = stream.read()
        after = os.fstat(stream.fileno())
        named = os.stat(name, dir_fd=parent, follow_symlinks=False)
        fingerprint = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if fingerprint(before) != fingerprint(after) or fingerprint(after) != fingerprint(named):
            raise ValueError('File changed while reading: ' + name)
        return data, fingerprint(after)

def registration(fd):
    try:
        return regular_bytes(fd, 'runs_root.path')
    except FileNotFoundError:
        return None

def inspect_run(root_fd, name):
    fd = None
    try:
        fd = os.open(name, FLAGS, dir_fd=root_fd)
        try:
            content, _ = regular_bytes(fd, 'results.sha256')
        except FileNotFoundError:
            return 'missing'
        lines = content.decode('ascii').splitlines()
        if not lines:
            return 'incomplete'
        records = {}
        for line in lines:
            match = re.fullmatch(r'([0-9a-fA-F]{64}) [ *](.+)', line)
            if not match:
                return 'incomplete'
            digest, relative = match.groups()
            if (relative.startswith('/') or any(p in ('', '.', '..') for p in relative.split('/'))
                    or relative == 'results.sha256' or relative in records):
                return 'incomplete'
            records[relative] = digest.lower()
        # Finalizers in this distribution publish only regular, direct run
        # outputs. Missing manifest entries must never be reported matching.
        present = set(os.listdir(fd)) - {'results.sha256', 'configuration.marte'}
        if not present.issubset(records):
            return 'incomplete'
        different = False
        for relative, digest in records.items():
            parent = os.dup(fd)
            try:
                parts = relative.split('/')
                for part in parts[:-1]:
                    child = os.open(part, FLAGS, dir_fd=parent)
                    os.close(parent)
                    parent = child
                data, _ = regular_bytes(parent, parts[-1])
                different |= hashlib.sha256(data).hexdigest() != digest
            except FileNotFoundError:
                return 'incomplete'
            finally:
                os.close(parent)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (named.st_dev, named.st_ino) != identity(fd):
            return 'unverifiable'
        return 'different' if different else 'matching'
    except (OSError, ValueError, UnicodeError):
        return 'unverifiable'
    finally:
        if fd is not None:
            os.close(fd)

def main():
    suite = f02(sys.argv[1])
    common = suite + '/common'
    suite_fd = common_fd = root_fd = temp_fd = None
    temp_name = None
    try:
        suite_fd = open_chain(suite)
        common_fd = open_chain(common)
        fcntl.flock(common_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old = registration(common_fd)
        with os.fdopen(os.dup(3), 'rb', buffering=0) as input_stream:
            class Answers:
                def readline(self):
                    data = bytearray()
                    while True:
                        byte = input_stream.read(1)
                        if not byte:
                            break
                        data.extend(byte)
                        if byte == b'\n':
                            break
                    return bytes(data).decode('utf-8')
            answers = Answers()
            print('New results directory (existing absolute path): ', end='', flush=True)
            answer = answers.readline()
            if not answer:
                print('Results directory change cancelled.')
                return
            selected = f02(answer.rstrip('\n'))
            physical = f02(os.path.realpath(selected, strict=True))
            if physical == suite or physical.startswith(suite + '/') or suite.startswith(physical + '/'):
                raise ValueError('Results directory must be physically separate from the suite')
            root_fd = open_chain(physical)
            if (os.fstat(root_fd).st_uid != os.getuid() or
                    os.fstat(root_fd).st_mode & 0o022 or
                    not os.access(physical, os.R_OK | os.W_OK | os.X_OK)):
                raise ValueError('Results directory is not readable, writable and searchable')
            entries = [name for name in sorted(os.listdir(root_fd))
                       if stat.S_ISDIR(os.stat(name, dir_fd=root_fd, follow_symlinks=False).st_mode)
                       or stat.S_ISLNK(os.stat(name, dir_fd=root_fd, follow_symlinks=False).st_mode)]
            if entries:
                print('Verify old run results.sha256 files without modifying them? [y/N]: ', end='', flush=True)
                if answers.readline().rstrip('\n') in ('y', 'Y'):
                    for name in entries:
                        print('Old run ' + repr(name) + ': ' + inspect_run(root_fd, name))
                    print('Only matching verifies recorded bytes; other states do not attest integrity.')
            print('Use results directory ' + physical + '? Type yes: ', end='', flush=True)
            if answers.readline().rstrip('\n') != 'yes':
                print('Results directory change cancelled.')
                return
            # R2 DEV: preserve external S05/S06 IDLE evidence bindings. A global
            # results-root switch after a module registration would invalidate
            # its separately authenticated source record and brick suite startup.
            # Refuse BEFORE publication. No partial mutation or implicit migration.
            for private_record in (
                    'scenarios/S05_h4_debug_idle/S05_DEBUG_IDLE/suite/common/runs_root.path',
                    'scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE/suite/common/runs_root.path',
                    'scenarios/S05_h4_debug_active/S05_DEBUG_ACTIVE/suite/common/runs_root.path',
                    'scenarios/S06_h4_debug_active/S05_DEBUG_ACTIVE/suite/common/runs_root.path'):
                if os.path.lexists(suite + '/' + private_record):
                    raise ValueError('S05/S06 Debug IDLE or ACTIVE results already registered. '
                                     'Results change refused without altering any files. '
                                     'Use a fresh isolated installation for a new results root.')
            # Resolve the user's alias again and compare every retained binding.
            if os.path.realpath(selected, strict=True) != physical:
                raise ValueError('Selected directory changed after validation')
            check_binding(suite, suite_fd)
            check_binding(common, common_fd)
            check_binding(physical, root_fd)
            if registration(common_fd) != old:
                raise ValueError('Results registration changed after validation')
            temp_name = '.runs_root.' + secrets.token_hex(12)
            temp_fd = os.open(temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                              os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=common_fd)
            data = (physical + '\n').encode('ascii')
            while data:
                count = os.write(temp_fd, data)
                if count <= 0:
                    raise OSError('Could not write the complete registration')
                data = data[count:]
            os.fchmod(temp_fd, 0o600)
            os.fsync(temp_fd)
            check_binding(suite, suite_fd)
            check_binding(common, common_fd)
            check_binding(physical, root_fd)
            if os.path.realpath(selected, strict=True) != physical or registration(common_fd) != old:
                raise ValueError('Results destination or registration changed before publication')
            if old is None:
                os.link(temp_name, 'runs_root.path', src_dir_fd=common_fd,
                        dst_dir_fd=common_fd, follow_symlinks=False)
            else:
                os.replace(temp_name, 'runs_root.path', src_dir_fd=common_fd, dst_dir_fd=common_fd)
                temp_name = None
            print('Results directory updated. Previous runs were preserved.')
    finally:
        if temp_name is not None and common_fd is not None and temp_fd is not None:
            try:
                s = os.stat(temp_name, dir_fd=common_fd, follow_symlinks=False)
                if (s.st_dev, s.st_ino) == identity(temp_fd):
                    os.unlink(temp_name, dir_fd=common_fd)
            except FileNotFoundError:
                pass
        for fd in (temp_fd, root_fd, common_fd, suite_fd):
            if fd is not None:
                os.close(fd)

try:
    main()
except (OSError, ValueError, UnicodeError) as error:
    print('Results directory change stopped: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_RECONFIGURE
}


is_positive_decimal() {
    local value="$1"

    [[ "$value" =~ ^[0-9]+$ ]] && [[ "$value" =~ [1-9] ]]
}

normalize_decimal() {
    local value="$1"

    while [ "${#value}" -gt 1 ] && [ "${value:0:1}" = "0" ]; do
        value="${value#0}"
    done
    printf '%s' "$value"
}

print_main_menu() {
    printf '\n============================================================\n'
    printf 'MARTe2 Benchmark Suite — H3 / H4 / S04 Core / S05 / S06\n'
    printf '============================================================\n'
    printf '1) S01\n'
    printf '2) S02\n'
    printf '3) S03\n'
    printf '4) S03-H3\n'
    printf '5) S03-H4 — MARTe Debug IDLE\n'
    printf '6) S03-H4 — MARTe Debug ACTIVE\n'
    printf '7) S04 Core\n'
    printf '8) S04 MARTe Debug Idle\n'
    printf '9) S04 — MARTe Debug ACTIVE\n'
    printf '10) S05 Core\n'
    printf '11) S05 — MARTe Debug IDLE\n'
    printf '12) S05 — MARTe Debug ACTIVE\n'
    printf '13) S06 Core\n'
    printf '14) S06 — MARTe Debug IDLE\n'
    printf '15) S06 MARTe Debug ACTIVE\n'
    printf '16) Statistics — S04 Core / Debug IDLE / Debug ACTIVE; S06 Core / Debug IDLE / Debug ACTIVE\n'
    printf '17) Change results directory\n'
    printf '0) Exit\n'
    printf 'Selection: '
}

read_duration() {
    local value

    printf 'Simulation duration [seconds] (default: %s): ' \
        "$DEFAULT_DURATION_SECONDS"
    if ! IFS= read -r value; then
        return 1
    fi
    if [ -z "$value" ]; then
        SELECTED_DURATION="$DEFAULT_DURATION_SECONDS"
        return 0
    fi
    if ! is_positive_decimal "$value"; then
        printf 'Invalid duration: enter a positive decimal integer.\n' >&2
        printf 'LAUNCHER_EXECUTED=NO\n'
        return 2
    fi

    SELECTED_DURATION="$(normalize_decimal "$value")"
    return 0
}

read_s03h3_profile() {
    local value

    printf '1) MINIMAL\n'
    printf '2) TEST\n'
    printf '3) DIAGNOSTIC\n'
    printf 'Profile: '
    if ! IFS= read -r value; then
        return 1
    fi

    case "$value" in
        1)
            SELECTED_PROFILE="MINIMAL"
            ;;
        2)
            SELECTED_PROFILE="TEST"
            ;;
        3)
            SELECTED_PROFILE="DIAGNOSTIC"
            ;;
        *)
            printf 'Invalid profile. No launcher executed.\n' >&2
            printf 'LAUNCHER_EXECUTED=NO\n'
            return 2
            ;;
    esac
    return 0
}

confirm_execution() {
    local answer

    printf '\nScenario: %s\n' "$DISPLAY_SCENARIO"
    printf 'Profile: %s\n' "$SELECTED_PROFILE"
    printf 'Duration: %s s\n\n' "$SELECTED_DURATION"
    printf 'Start execution? [y/N]: '
    if ! IFS= read -r answer; then
        return 1
    fi

    case "$answer" in
        y|Y)
            return 0
            ;;
        *)
            printf 'Execution cancelled.\n'
            printf 'LAUNCHER_EXECUTED=NO\n'
            return 2
            ;;
    esac
}

delegate_launcher() {
    case "$SELECTED_SCENARIO" in
        S04)
            local -a s04_args=(--purpose "$S04_PURPOSE" --profile "$SELECTED_PROFILE")
            if [ "$S04_PURPOSE" = AD_HOC_TEST ]; then
                s04_args+=(--runs "$S04_RUNS" --duration "$SELECTED_DURATION")
            fi
            # A child process owns the flock; never source this orchestrator.
            bash "$SUITE/scenarios/S04_academic/orchestrate_s04.sh" "${s04_args[@]}"
            ;;
        S05)
            # S05 owns Create/Run/Help/Back and its frozen scientific validation.
            # Inherit the real terminal; the non-interactive tee wrapper cannot
            # safely handle the student's interactive input.
            local s05_app="$SUITE/scenarios/S05_academic/s05.py"
            local s05_validator="$SUITE/scenarios/S05_academic/validate_s05_binary.py"
            local s05_entry="$SUITE/launcher/s05_h3_core_entry.sh"
            if [ ! -f "$s05_app" ] || [ -L "$s05_app" ] ||
               [ ! -f "$s05_validator" ] || [ -L "$s05_validator" ] ||
               [ ! -f "$s05_entry" ] || [ -L "$s05_entry" ] ||
               [ ! -x "$s05_entry" ]; then
                printf 'S05_STARTUP_STATUS=STOP_MISSING_MODULE\n' >&2
                return 73
            fi
            # The suite bootstrap authenticates each static S05 file by hash.
            ( umask 077; python3 -B "$s05_app" )
            ;;
        S04H4)
            # Portable candidate: standalone H4 owns all prompts and executes ONLY S03-H4.
            # Engine admission is bound to this installed suite, never a developer PC.
            local app="$SUITE/scenarios/S04_h4_debug_idle/s04h4_standalone.py"
            local eng="$SUITE/scenarios/S04_h4_debug_idle/s04h4_engine_v2.py"
            local val="$SUITE/scenarios/S04_h4_debug_idle/s04h4_validator_v2.py"
            local real_app_hash real_eng_hash real_val_hash
            if [ ! -f "$app" ] || [ -L "$app" ] ||
               [ ! -f "$eng" ] || [ -L "$eng" ] ||
               [ ! -f "$val" ] || [ -L "$val" ]; then
                printf 'S04_H4_MENU_STARTUP_STATUS=STOP_MISSING_V2_1_1\n' >&2
                return 73
            fi
            real_app_hash="$(sha256sum -- "$app" | cut -d ' ' -f1)" || return 73
            real_eng_hash="$(sha256sum -- "$eng" | cut -d ' ' -f1)" || return 73
            real_val_hash="$(sha256sum -- "$val" | cut -d ' ' -f1)" || return 73
            if [ "$real_app_hash" != '48f12edcb563c53db8f1bf8105c5acf5a210e7c95b4a5dbece8b1947dfa3ea95' ] ||
               [ "$real_eng_hash" != '8789b102eb01901f1097bdcd7bf83f5dbebb766f68f325c2c87373f0f3288e8c' ] ||
               [ "$real_val_hash" != '9f3180c09ddb09bb09df961705eb1275d2d27d4e829938995479eabb2c7fc007' ]; then
                printf 'S04_H4_MENU_STARTUP_STATUS=STOP_V2_1_1_DIGEST\n' >&2
                return 73
            fi
            python3 -B "$app"
            ;;
        S01)
            "$STANDARD_LAUNCHER"  S01 "$SELECTED_DURATION"
            ;;
        S02)
            "$STANDARD_LAUNCHER" S02 "$SELECTED_DURATION"
            ;;
        S03)
            "$STANDARD_LAUNCHER" S03 "$SELECTED_DURATION"
            ;;
        S03H3)
            "$S03H3_LAUNCHER" S03H3 "$SELECTED_DURATION" "$SELECTED_PROFILE"
            ;;
        S03H4)
            # DebugService is active only in this H4 child; never in H3 or S04 Core.
            local h4_lib_root="$SUITE/runtime/marte-debug/Build/x86-linux/Components/Interfaces"
            local debug_so="$h4_lib_root/DebugService/libDebugService.so"
            local tcp_so="$h4_lib_root/TCPLogger/libTcpLogger.so"
            if [ ! -f "$debug_so" ] || [ -L "$debug_so" ] ||
               [ ! -f "$tcp_so" ] || [ -L "$tcp_so" ]; then
                printf 'S03_H4_STARTUP_STATUS=FAIL_DEBUG_LIBRARIES_MISSING\n' >&2
                return 73
            fi
            if [ -n "${LD_PRELOAD:-}" ]; then
                printf 'S03_H4_STARTUP_STATUS=FAIL_PRELOAD_ALREADY_SET\n' >&2
                return 73
            fi
            H4_DEBUGSERVICE_SO="$debug_so" H4_TCPLOGGER_SO="$tcp_so" \
                "$S03H4_LAUNCHER" S03H4 "$SELECTED_DURATION" "$SELECTED_PROFILE"
            ;;
        *)
            return 125
            ;;
    esac
}

read_recorded_status() {
    local status_file="$1"
    local fallback="$2"
    local value=""

    value="$(_menu_owned_io read "${status_file##*/}")" || value=""
    if [[ "$value" =~ ^[0-9]+$ ]]; then
        printf '%s' "$value"
    else
        printf '%s' "$fallback"
    fi
}

observe_run_dir() {
    local observed=""
    local observed_resolved=""
    local observed_parent=""
    local observed_name=""

    observed="$(_menu_owned_io capture | sed -n 's/^RUN_DIR=//p' | tail -n 1)"
    if [ -z "$observed" ]; then
        LAST_RUN_DIR="NOT_AVAILABLE"
        LAST_RUN_DIR_STATUS="NOT_AVAILABLE"
    elif [[ "$observed" != /* ]]; then
        LAST_RUN_DIR="$observed"
        LAST_RUN_DIR_STATUS="REPORTED_BUT_INVALID"
    elif [ ! -d "$observed" ]; then
        LAST_RUN_DIR="$observed"
        LAST_RUN_DIR_STATUS="REPORTED_BUT_NOT_FOUND"
    elif [ "$SELECTED_SCENARIO" = "S03H3" ] || [ "$SELECTED_SCENARIO" = "S03H4" ]; then
        observed_resolved="$(cd -- "$observed" && pwd -P)" || observed_resolved=""
        observed_parent="$(dirname -- "$observed_resolved")"
        observed_name="$(basename -- "$observed_resolved")"
        if [ -n "${RUNS_ROOT-}" ] && _marte_paths_check_runs &&
           [ "$observed_parent" = "$RUNS_ROOT" ] &&
           [[ "$observed_name" =~ ^[0-9]{8}_[0-9]{6}(_[0-9]+)?_${SELECTED_SCENARIO}_${SELECTED_PROFILE}_launcher$ ]]; then
            LAST_RUN_DIR="$observed_resolved"
            LAST_RUN_DIR_STATUS="FOUND"
        else
            LAST_RUN_DIR="$observed"
            LAST_RUN_DIR_STATUS="REPORTED_BUT_INVALID"
        fi
    else
        LAST_RUN_DIR="$observed"
        LAST_RUN_DIR_STATUS="FOUND"
    fi
}

print_execution_summary() {
    if [ "$SELECTED_SCENARIO" = S04H4 ]; then
        # A cancelled/invalid standalone invocation must not look like a run.
        local requested
        requested="$(_menu_owned_io capture | sed -n 's/^LAUNCHER_EXECUTED=//p' | tail -n 1)"
        if [ "$requested" != YES ]; then
            printf '\nS04 MARTe Debug Idle returned to main menu (no campaign executed).\n'
            printf 'STANDALONE_RC=%s\n' "$LAST_LAUNCHER_RC"
            printf 'MENU_RECLASSIFIES_LAUNCHER_RESULT=NO\n'
            return
        fi
        printf '\nS04 MARTe Debug Idle campaign summary (standalone V2.1.1)\n'
        printf 'STANDALONE_RC=%s\n' "$LAST_LAUNCHER_RC"
        local key value
        for key in CAMPAIGN_DIR PURPOSE PROFILE RUNS DURATION ORCHESTRATOR_STATUS \
            RUNS_COMPLETED S04_H4_VALIDATOR VALIDATOR_REASON RUNS_VALIDATED \
            CAMPAIGN_VALIDATION REPEATABILITY_STATUS CAMPAIGN_LIFECYCLE_STATUS \
            EVIDENCE_INTEGRITY_STATUS RUNS_REQUESTED RUNS_OBSERVED VERIFICATION_STATUS \
            ACADEMIC_QUALIFICATION_ELIGIBILITY MEASUREMENT_ELIGIBILITY HUMAN_ACCEPTANCE; do
            value="$(_menu_owned_io capture | sed -n "s/^${key}=//p" | tail -n 1)"
            printf '%s=%s\n' "$key" "${value:-NOT_AVAILABLE}"
        done
        printf 'MENU_RECLASSIFIES_LAUNCHER_RESULT=NO\n'
        return
    fi
    if [ "$SELECTED_SCENARIO" = S04 ]; then
        printf '\nS04 Academic campaign summary\n'
        printf 'ORCHESTRATOR_RC=%s\n' "$LAST_LAUNCHER_RC"
        local key value
        for key in CAMPAIGN_DIR REPEATABILITY_STATUS CAMPAIGN_LIFECYCLE_STATUS \
            EVIDENCE_INTEGRITY_STATUS ACADEMIC_QUALIFICATION_ELIGIBILITY MEASUREMENT_ELIGIBILITY; do
            value="$(_menu_owned_io capture | sed -n "s/^${key}=//p" | tail -n 1)"
            printf '%s=%s\n' "$key" "${value:-NOT_AVAILABLE}"
        done
        printf 'MENU_RECLASSIFIES_LAUNCHER_RESULT=NO\n'
        return
    fi
    printf '\n============================================================\n'
    printf 'MARTe2 Benchmark execution summary\n'
    printf '============================================================\n'
    printf 'Scenario:       %s\n' "$DISPLAY_SCENARIO"
    printf 'Profile:        %s\n' "$SELECTED_PROFILE"
    printf 'Duration:       %s s\n' "$SELECTED_DURATION"
    printf 'Launcher RC:    %s\n' "$LAST_LAUNCHER_RC"
    printf 'RUN_DIR:        %s\n' "$LAST_RUN_DIR"
    printf 'RUN_DIR status: %s\n' "$LAST_RUN_DIR_STATUS"
    printf 'LAST_LAUNCHER_RC=%s\n' "$LAST_LAUNCHER_RC"
    printf 'RUN_DIR_STATUS=%s\n' "$LAST_RUN_DIR_STATUS"
    printf 'RUN_DIR=%s\n' "$LAST_RUN_DIR"
    printf 'MENU_RECLASSIFIES_LAUNCHER_RESULT=NO\n'
}

invoke_selected_launcher() {
    local -a pipeline_status
    local launcher_rc
    local tee_rc

    load_results_paths
    cleanup_temporary_files
    if ! _menu_create_temporaries; then
        cleanup_temporary_files
        fatal_wrapper_error 71 "FAIL_CAPTURE_CREATION" \
            "Could not create the temporary capture file or status"
    fi

    INTERRUPT_PENDING="NO"
    LAUNCH_ACTIVE="YES"
    (
        delegate_launcher
        launcher_rc=$?
        _menu_owned_io write launcher_rc "$launcher_rc" || true
        exit "$launcher_rc"
    ) 2>&1 | (
        _menu_owned_io tee
        tee_rc=$?
        _menu_owned_io write tee_rc "$tee_rc" || true
        exit "$tee_rc"
    )
    pipeline_status=("${PIPESTATUS[@]}")
    LAUNCH_ACTIVE="NO"

    launcher_rc="$(read_recorded_status \
        "$STATUS_DIR/launcher_rc" "${pipeline_status[0]:-125}")"
    tee_rc="$(read_recorded_status \
        "$STATUS_DIR/tee_rc" "${pipeline_status[1]:-125}")"
    LAST_LAUNCHER_RC="$launcher_rc"
    if [ "$SELECTED_SCENARIO" != S04 ] && [ "$SELECTED_SCENARIO" != S04H4 ]; then observe_run_dir; fi
    print_execution_summary

    if [ "$INTERRUPT_PENDING" = "YES" ]; then
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=INTERRUPTED\n' >&2
        printf 'LAUNCHER_RC_RECLASSIFIED=NO\n' >&2
        cleanup_temporary_files
        exit 130
    fi

    if [ "$tee_rc" -ne 0 ]; then
        printf 'CAPTURE_TEE_STATUS=FAIL\n' >&2
        printf 'CAPTURE_TEE_RC=%s\n' "$tee_rc" >&2
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=FAIL_CAPTURE_TEE\n' >&2
        cleanup_temporary_files
        exit 72
    fi

    printf 'CAPTURE_TEE_STATUS=PASS\n'
    printf 'S03_H3_MENU_LIFECYCLE_STATUS=CONTINUE\n'
    cleanup_temporary_files
}

read_and_run_s04() {
    local choice value
    SELECTED_SCENARIO=S04
    printf '1) DEVELOPMENT (3 x 8 seconds)\n2) ACCEPTANCE (10 x 8 seconds; no official acceptance)\n3) AD_HOC_TEST\nPurpose: '
    IFS= read -r choice || return 1
    case "$choice" in
        1) S04_PURPOSE=DEVELOPMENT; S04_RUNS=3; SELECTED_DURATION=8 ;;
        2) S04_PURPOSE=ACCEPTANCE; S04_RUNS=10; SELECTED_DURATION=8 ;;
        3) S04_PURPOSE=AD_HOC_TEST ;;
        *) printf 'Invalid purpose. No launcher executed.\n'; return 2 ;;
    esac
    read_s03h3_profile || return $?
    if [ "$S04_PURPOSE" = AD_HOC_TEST ]; then
        printf 'Number of serial runs (positive integer): '
        IFS= read -r value || return 1
        is_positive_decimal "$value" || { printf 'Invalid run count.\n' >&2; return 2; }
        S04_RUNS="$(normalize_decimal "$value")"
        read_duration || return $?
    fi
    DISPLAY_SCENARIO="S04 Core / $S04_PURPOSE / $S04_RUNS serial runs"
    confirm_execution || return $?
    printf 'LAUNCHER_EXECUTED=YES\n'
    invoke_selected_launcher
}

read_and_run_s05() {
    SELECTED_SCENARIO=S05
    SELECTED_PROFILE=INTERACTIVE
    SELECTED_DURATION=ARCHIVED
    DISPLAY_SCENARIO="S05 Core"
    # Exactly one interactive S05 submenu; no second suite-level settings.
    # Create and Run remain S05-owned. No automatic repeat or retry.
    delegate_launcher
    local rc=$?
    printf '\nS05 returned to the Benchmark+ main menu.\n'
    printf 'S05_SUBMENU_RC=%s\n' "$rc"
    printf 'MENU_RECLASSIFIES_S05_RESULT=NO\n'
    printf 'S03_H3_MENU_LIFECYCLE_STATUS=CONTINUE\n'
    return 0
}

read_and_run_s04h4() {
    # One campaign per standalone invocation. The parent loop remains in charge
    # of menu navigation; no pre-prompts or second confirmation are introduced.
    SELECTED_SCENARIO=S04H4
    SELECTED_PROFILE=INTERACTIVE
    SELECTED_DURATION=INTERACTIVE
    DISPLAY_SCENARIO="S04 MARTe Debug Idle / standalone V2.1.1"
    # Python reads choices directly from the terminal. Never wrap this invocation
    # in the Bash tee pipeline: that wrapper is intended for non-interactive
    # launchers and could consume or delay interactive input.
    delegate_launcher
    local rc=$?
    printf '\nS04 MARTe Debug Idle returned to the main menu.\n'
    printf 'S04_H4_STANDALONE_RC=%s\n' "$rc"
    printf 'MENU_RECLASSIFIES_LAUNCHER_RESULT=NO\n'
    printf 'S03_H3_MENU_LIFECYCLE_STATUS=CONTINUE\n'
    return 0
}

printf 'S03_H3_STARTUP_STATUS=PASS\n'
printf 'S03_H3_SUITE_ROOT=%s\n' "$SUITE"
printf 'S03_H3_TEST_OVERRIDE_ACTIVE=%s\n' "$OVERRIDE_ACTIVE"

while true; do
    print_main_menu
    if ! IFS= read -r menu_choice; then
        printf '\nEOF: clean menu exit.\n'
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=EXIT_EOF\n'
        exit 0
    fi

    SELECTED_PROFILE="N/A"
    case "$menu_choice" in
        0)
            printf 'Exiting the S03-H3 menu.\n'
            printf 'S03_H3_MENU_LIFECYCLE_STATUS=EXIT_USER\n'
            exit 0
            ;;
        5)
            SELECTED_SCENARIO="S03H4"
            DISPLAY_SCENARIO="S03-H4 (DEBUG_IDLE)"
            ;;
        6)
            # S03-H4 ACTIVE: reuse S04's authenticated R4.2-B controller AND
            # adjacent validator, without importing its campaign orchestration.
            # The wildcard listener is admitted ONLY inside a fresh namespace.
            # Foreground terminal I/O, explicit confirmation, no retries/fallback.
            if [ "$OVERRIDE_ACTIVE" != "NO" ]; then
                printf 'S03H4_ACTIVE_STATUS=STOP_TEST_OVERRIDE_NOT_SUPPORTED\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            if ! python3 -B "$INSTALLED_SUITE/benchmark.py" --verify-only; then
                printf 'S03H4_ACTIVE_STATUS=STOP_INTEGRITY\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            active_entry="$SUITE/scenarios/S04_h4_debug_active/S04_R42B_TCP_WILDCARD_ISOLATED_CANDIDATE_20261122/S03H4_R42/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py"
            if [ ! -f "$active_entry" ] || [ -L "$active_entry" ]; then
                printf 'S03H4_ACTIVE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            if ! command -v unshare >/dev/null || ! command -v ip >/dev/null || ! command -v sh >/dev/null; then
                printf 'S03H4_ACTIVE_STATUS=STOP_NETWORK_ISOLATION_UTILITY_MISSING\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            printf '\nS03-H4 MARTe Debug ACTIVE R4.2-B — isolated interactive DDB1 session.\n'
            printf 'A fresh loopback-only network namespace is required; no host-network fallback.\n'
            printf 'Explicit confirmation is required. Direct FORCE applies only to supported DDB1 scalar signals.\n'
            ( umask 077; unshare -Urn -- sh -c 'ip link set lo up && exec "$@"' sh \
                python3 -B "$active_entry" --runtime-profile r52 --suite-root "$SUITE" )
            active_rc=$?
            printf 'S03H4_ACTIVE_PROCESS_RC=%s\n' "$active_rc"
            if [ "$active_rc" -ne 0 ]; then
                printf 'S03H4_ACTIVE_STATUS=NOT_PASS\n'
            fi
            printf 'S03-H4 ACTIVE returned to Benchmark+ menu. Use the controller official JSON verdict for evaluated sessions.\n'
            continue
            ;;
        7)
            if ! read_and_run_s04; then printf 'LAUNCHER_EXECUTED=NO\n'; fi
            continue
            ;;
        8)
            read_and_run_s04h4
            continue
            ;;
        10)
            read_and_run_s05
            continue
            ;;
        12)
            # Authenticated independent S05 MARTe Debug ACTIVE student module.
            # Its original FORCE/UNFORCE policy and native confirmations remain
            # in charge. No automatic MARTe2/Debug execution at menu entry.
            s05_active_entry="$SUITE/scenarios/S05_h4_debug_active/S05_DEBUG_ACTIVE/start.py"
            if [ ! -f "$s05_active_entry" ] || [ -L "$s05_active_entry" ]; then
                printf 'S05_ACTIVE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            ( umask 077
              unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH MARTE2_ROOT MARTE2_COMPONENTS_ROOT \
                    MARTE_APP MARTE_ACADEMIC_RUNS_ROOT MARTE_BENCHMARK_SUITE_ROOT \
                    BENCHMARK_SUITE_ROOT S00_CONFIG MARTE_TARGET
              PYTHONDONTWRITEBYTECODE=1 python3 -B "$s05_active_entry" )
            s05_active_rc=$?
            printf 'S05_ACTIVE_CHILD_RC=%s\n' "$s05_active_rc"
            printf 'S05_ACTIVE_SCIENTIFIC_RESULT=NOT_INFERRED_FROM_CHILD_RC\n'
            if [ "$s05_active_rc" -ne 0 ]; then
                printf 'S05_ACTIVE_STATUS=NOT_PASS_OR_REFUSED\n'
            fi
            printf 'S05 Debug ACTIVE returned to Benchmark+ menu.\n'
            continue
            ;;
        13)
            # S06 is a separate interactive student module. Its own code delegates
            # to the existing S05 generator and S04 serial orchestrator.
            # Run in foreground with the real terminal, not the tee launcher.
            local_s06="$SUITE/scenarios/S06_core/s06.py"
            if [ ! -f "$local_s06" ] || [ -L "$local_s06" ]; then
                printf 'S06_STARTUP_STATUS=STOP_MISSING_MODULE\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            ( umask 077; python3 -B "$local_s06" )
            s06_rc=$?
            printf 'S06 Core returned to Benchmark+ menu.\n'
            printf 'S06_SUBMENU_RC=%s\n' "$s06_rc"
            printf 'MENU_RECLASSIFIES_S06_RESULT=NO\n'
            continue
            ;;
        14)
            # Independent S06 Debug IDLE producer R0.4.1: its own authenticated
            # S05 bundle and runtime, never the S06 Core or S03-H4 ACTIVE path.
            s06_idle_entry="$SUITE/scenarios/S06_h4_debug_idle/s06_idle_entry.py"
            if [ ! -f "$s06_idle_entry" ] || [ -L "$s06_idle_entry" ]; then
                printf 'S06_IDLE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            ( umask 077; PYTHONDONTWRITEBYTECODE=1 python3 -B "$s06_idle_entry" )
            s06_idle_rc=$?
            printf 'S06_IDLE_CHILD_RC=%s\n' "$s06_idle_rc"
            printf 'S06_IDLE_SCIENTIFIC_RESULT=NOT_INFERRED_FROM_CHILD_RC\n'
            printf 'S06 Debug IDLE returned to Benchmark+ menu.\n'
            continue
            ;;
        11)
            # Independent S05 Debug IDLE R1.2.1 is not the Core S05 entry and
            # does not reuse the separately pinned S05 embedded in S06 IDLE.
            s05_idle_entry="$SUITE/scenarios/S05_h4_debug_idle/S05_DEBUG_IDLE/start.py"
            if [ ! -f "$s05_idle_entry" ] || [ -L "$s05_idle_entry" ]; then
                printf 'S05_IDLE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            # benchmark.py sets Core runtime roots for other scenarios.
            # R1.2.1 rejects inherited overrides; remove only for this child.
            ( umask 077
              unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH MARTE2_ROOT MARTE2_COMPONENTS_ROOT \
                    MARTE_APP MARTE_ACADEMIC_RUNS_ROOT MARTE_BENCHMARK_SUITE_ROOT \
                    BENCHMARK_SUITE_ROOT S00_CONFIG MARTE_TARGET
              PYTHONDONTWRITEBYTECODE=1 python3 -B "$s05_idle_entry" )
            s05_idle_rc=$?
            printf 'S05_IDLE_CHILD_RC=%s\n' "$s05_idle_rc"
            printf 'S05_IDLE_SCIENTIFIC_RESULT=NOT_INFERRED_FROM_CHILD_RC\n'
            if [ "$s05_idle_rc" -ne 0 ]; then
                printf 'S05_IDLE_STATUS=NOT_PASS_OR_REFUSED\n'
            fi
            printf 'S05 Debug IDLE returned to Benchmark+ menu.\n'
            continue
            ;;
        15)
            # Separate foreground process; no inherited execution authority.
            s06_active_entry="$SUITE/launcher/s06_active_entry.py"
            if [ ! -f "$s06_active_entry" ] || [ -L "$s06_active_entry" ]; then
                printf 'S06_ACTIVE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                continue
            fi
            ( umask 077; /usr/bin/env -i PATH=/usr/bin:/bin HOME="$HOME" TERM="${TERM:-dumb}" LANG="${LANG:-C.UTF-8}" LC_ALL="${LC_ALL:-}" PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 /usr/bin/python3 -B "$s06_active_entry" )
            s06_active_rc=$?
            printf 'S06_ACTIVE_CHILD_RC=%s\n' "$s06_active_rc"
            printf 'S06_ACTIVE_SCIENTIFIC_RESULT=NOT_INFERRED_FROM_CHILD_RC\n'
            printf 'S06 Debug ACTIVE returned to Benchmark+ menu.\n'
            continue
            ;;
        16)
            # Single Statistics selector; six sources (S04 Core/IDLE/ACTIVE, S06 Core/IDLE/ACTIVE).
            MARTE_P4_RUNS_ROOT="${RUNS_ROOT:-}" python3 -B "$SUITE/launcher/statistics_scenarios_menu.py"
            statistics_rc=$?
            printf 'STATISTICS_PARENT_CHILD_RC=%s\n' "$statistics_rc"
            if [ "$statistics_rc" -ne 0 ]; then
                printf 'STATISTICS_PARENT_STATUS=CHILD_ERROR\n'
            else
                printf 'STATISTICS_PARENT_STATUS=RETURNED_NOT_SCIENTIFIC_PASS\n'
            fi
            printf 'Statistics returned to the Benchmark+ menu.\n'
            continue
            ;;
        17)
            change_results_directory
            load_results_paths
            continue
            ;;
        9)
            # S04 ACTIVE R4.2-B / R1: isolated *separate* campaign launcher.
            # Foreground terminal, explicit consent; no host-network fallback.
            s04_active_entry="$SUITE/scenarios/S04_h4_debug_active/s04_student_menu.py"
            if [ ! -f "$s04_active_entry" ] || [ -L "$s04_active_entry" ]; then
                printf 'S04_ACTIVE_STATUS=STOP_MISSING_AUTHENTICATED_ENTRYPOINT\n' >&2
                printf 'LAUNCHER_EXECUTED=NO\n'
                continue
            fi
            printf '\nS04 MARTe Debug ACTIVE R4.2-B — network-isolated campaign menu.\n'
            printf 'Requires unprivileged user/network namespaces; no host fallback.\n'
            ( umask 077; python3 -B "$s04_active_entry" --suite-root "$SUITE" )
            s04_active_rc=$?
            printf 'S04_ACTIVE_PROCESS_RC=%s\n' "$s04_active_rc"
            if [ "$s04_active_rc" -ne 0 ]; then
                printf 'S04_ACTIVE_STATUS=NOT_PASS_OR_REFUSED\n'
            else
                printf 'S04_ACTIVE_STATUS=NOT_INFERRED_FROM_EXIT_CODE_CHECK_FRESH_CAMPAIGN_RECEIPTS\n'
            fi
            printf 'S04 ACTIVE returned to Benchmark+ menu.\n'
            continue
            ;;
        1)
            SELECTED_SCENARIO="S01"
            DISPLAY_SCENARIO="S01"
            ;;
        2)
            SELECTED_SCENARIO="S02"
            DISPLAY_SCENARIO="S02"
            ;;
        3)
            SELECTED_SCENARIO="S03"
            DISPLAY_SCENARIO="S03"
            ;;
        4)
            SELECTED_SCENARIO="S03H3"
            DISPLAY_SCENARIO="S03-H3"
            ;;
        *)
            printf 'Invalid selection. No launcher executed.\n' >&2
            printf 'LAUNCHER_EXECUTED=NO\n'
            continue
            ;;
    esac

    read_duration
    duration_status=$?
    if [ "$duration_status" -eq 1 ]; then
        printf '\nEOF before execution: action cancelled.\n'
        printf 'LAUNCHER_EXECUTED=NO\n'
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=EXIT_EOF\n'
        exit 0
    elif [ "$duration_status" -ne 0 ]; then
        continue
    fi

    if [ "$SELECTED_SCENARIO" = "S03H3" ] || [ "$SELECTED_SCENARIO" = "S03H4" ]; then
        read_s03h3_profile
        profile_status=$?
        if [ "$profile_status" -eq 1 ]; then
            printf '\nEOF before execution: action cancelled.\n'
            printf 'LAUNCHER_EXECUTED=NO\n'
            printf 'S03_H3_MENU_LIFECYCLE_STATUS=EXIT_EOF\n'
            exit 0
        elif [ "$profile_status" -ne 0 ]; then
            continue
        fi
    fi

    confirm_execution
    confirmation_status=$?
    if [ "$confirmation_status" -eq 1 ]; then
        printf '\nEOF before confirmation: action cancelled.\n'
        printf 'LAUNCHER_EXECUTED=NO\n'
        printf 'S03_H3_MENU_LIFECYCLE_STATUS=EXIT_EOF\n'
        exit 0
    elif [ "$confirmation_status" -ne 0 ]; then
        continue
    fi

    printf 'LAUNCHER_EXECUTED=YES\n'
    invoke_selected_launcher
done
