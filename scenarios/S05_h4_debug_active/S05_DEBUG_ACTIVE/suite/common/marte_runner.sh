#!/usr/bin/env bash
# Private helpers shared only with this installation's standard launcher.
_marte_run_io() {
    python3 -c "$(cat <<'PY_L3_IO'
import hashlib, itertools, os, re, stat, subprocess, sys, tempfile
from pathlib import Path

def f02(value):
    if not value.startswith('/') or value == '/' or any(
        part in ('', '.', '..') or re.fullmatch(r'[A-Za-z0-9._ -]+', part, re.ASCII) is None
        for part in value[1:].split('/')
    ):
        raise ValueError('Invalid absolute F02 path: ' + value)

def identity(info):
    return str(info.st_dev) + ':' + str(info.st_ino)

def bound(path, fd, expected):
    f02(path)
    actual = Path(path).resolve(strict=True)
    info = actual.stat()
    pinned = os.fstat(fd)
    if str(actual) != path or identity(info) != expected or identity(pinned) != expected:
        raise ValueError('Directory identity changed: ' + path)
    if not stat.S_ISDIR(pinned.st_mode):
        raise ValueError('Expected a physical directory')

try:
    op = sys.argv[1]
    if op == 'root':
        path = sys.argv[2]; f02(path)
        actual = Path(path).resolve(strict=True)
        if str(actual) != path or not actual.is_dir() or not os.access(path, os.R_OK | os.W_OK | os.X_OK):
            raise ValueError('Results directory is not usable')
        print(identity(actual.stat()))
        sys.exit(0)
    root, root_fd, root_id = sys.argv[2:5]; root_fd = int(root_fd)
    bound(root, root_fd, root_id)
    if op == 'allocate':
        stamp, scenario = sys.argv[5:7]
        for index in itertools.count():
            name = stamp + ('_' + str(index) if index else '') + '_' + scenario
            try:
                os.mkdir(name, 0o755, dir_fd=root_fd)
            except FileExistsError:
                continue
            fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
            try:
                bound(root, root_fd, root_id)
                print(name); print(identity(os.fstat(fd)))
            finally:
                os.close(fd)
            break
        sys.exit(0)
    run, run_fd, run_id = sys.argv[5:8]; run_fd = int(run_fd)
    if str(Path(run).parent) != root:
        raise ValueError('Run is not a direct child of results')
    bound(run, run_fd, run_id)
    if os.path.lexists('/proc/self/fd/' + str(run_fd) + '/results.sha256'):
        raise ValueError('Run is already finalized or finalization name occupied')
    if op == 'check':
        sys.exit(0)
    if op == 'fileid':
        name = sys.argv[8]
        if name != '.launcher_capture':
            raise ValueError('Not a private capture')
        item = os.stat(name, dir_fd=run_fd, follow_symlinks=False)
        if not stat.S_ISREG(item.st_mode):
            raise ValueError('Capture is not regular')
        print(identity(item))
    elif op == 'discard':
        name, expected = sys.argv[8:10]
        if name != '.launcher_capture' or identity(os.stat(name, dir_fd=run_fd, follow_symlinks=False)) != expected:
            raise ValueError('Private capture changed; preserved')
        os.unlink(name, dir_fd=run_fd)
    elif op == 'configuration':
        source = sys.argv[8]; f02(source)
        original = Path(source).read_bytes(); text = original.decode('utf-8')
        count = text.count('__MARTE_RUN_DIR__'); data = text.replace('__MARTE_RUN_DIR__', run).encode('utf-8')
        if b'__MARTE_RUN_DIR__' in data:
            raise ValueError('Unreplaced run placeholder')
        info = Path(source).stat()
        fd = os.open('configuration.marte', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     stat.S_IMODE(info.st_mode), dir_fd=run_fd)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data); stream.flush()
            os.fchmod(stream.fileno(), stat.S_IMODE(info.st_mode))
            if not count:
                os.utime(stream.fileno(), ns=(info.st_atime_ns, info.st_mtime_ns))
        bound(root, root_fd, root_id); bound(run, run_fd, run_id)
        print(count)
    elif op == 'tee':
        name = sys.argv[8]
        if not re.fullmatch(r'[A-Za-z0-9._ -]+', name) or name in ('.', '..', 'results.sha256'):
            raise ValueError('Invalid output name')
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=run_fd)
        try:
            code = subprocess.call(['tee', '/proc/self/fd/' + str(fd)], pass_fds=(fd,))
            if identity(os.fstat(fd)) != identity(os.stat(name, dir_fd=run_fd, follow_symlinks=False)):
                raise ValueError('Output name changed during writing')
        finally:
            os.close(fd)
        bound(root, root_fd, root_id); bound(run, run_fd, run_id)
        sys.exit(code)
    elif op == 'finalize':
        lines = []
        for name in sorted(os.listdir(run_fd)):
            if name in ('configuration.marte', 'results.sha256') or name.startswith('.results_'):
                continue
            if not re.fullmatch(r'[A-Za-z0-9._ -]+', name) or name in ('.', '..'):
                raise ValueError('Invalid output entry')
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=run_fd)
            with os.fdopen(fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise ValueError('Final output is not regular')
                hasher = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1048576), b''):
                    hasher.update(chunk)
                digest = hasher.hexdigest()
                after = os.fstat(stream.fileno())
                if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                    raise ValueError('Output still changing')
            lines.append(digest + '  ' + name + '\n')
        if not lines:
            raise ValueError('No closed outputs to finalize')
        fd, temporary = tempfile.mkstemp(prefix='.results_', dir='/proc/self/fd/' + str(run_fd))
        temporary = Path(temporary).name
        try:
            with os.fdopen(fd, 'w', encoding='ascii', newline='\n') as stream:
                stream.write(''.join(lines)); stream.flush(); os.fsync(stream.fileno()); os.fchmod(stream.fileno(), 0o644)
            bound(root, root_fd, root_id); bound(run, run_fd, run_id)
            os.link(temporary, 'results.sha256', src_dir_fd=run_fd, dst_dir_fd=run_fd, follow_symlinks=False)
            bound(root, root_fd, root_id); bound(run, run_fd, run_id)
        finally:
            os.unlink(temporary, dir_fd=run_fd)
    else:
        raise ValueError('Unknown private operation')
except (OSError, ValueError, RuntimeError) as error:
    print('ERROR: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_L3_IO
)" "$@"
}

_marte_run_operation() {
    _marte_run_io "$1" "$RUNS_ROOT" "$_marte_root_fd" "$_marte_root_id" \
        "$RUN_DIR" "$_marte_run_fd" "$_marte_run_id" "${@:2}"
}
_marte_run_tee() { _marte_run_operation tee "$1"; }
_marte_runner_close() {
    [ -z "${_marte_run_fd-}" ] || { exec {_marte_run_fd}<&-; unset _marte_run_fd; }
    [ -z "${_marte_root_fd-}" ] || { exec {_marte_root_fd}<&-; unset _marte_root_fd; }
}
_marte_runner_prepare() {
    [ "$#" -eq 4 ] || { printf 'Usage: runner <scenario-id> <config> <state> <duration>\n' >&2; return 2; }
    SCENARIO_ID="$1"; CONFIG_FILE="$2"; REQUESTED_STATE="$3"; DURATION_SECONDS="$4"
    COMMON_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)" || { printf 'Unable to resolve the runner common directory.\n' >&2; return 3; }
    ENV_FILE="$COMMON_DIR/environment.sh"; PATHS_FILE="$COMMON_DIR/paths.sh"
    [ -f "$ENV_FILE" ] && [ -f "$PATHS_FILE" ] || { printf 'Runner support file missing or not regular; expected environment: %s; paths: %s\n' "$ENV_FILE" "$PATHS_FILE" >&2; return 3; }
    source "$PATHS_FILE" || { printf 'Failed to load the runner paths configuration: %s\n' "$PATHS_FILE" >&2; return 3; }
    _marte_paths_check_runs || return 10
    _marte_root_id="$(_marte_run_io root "$RUNS_ROOT")" || return 10
    [ -x "$MARTE_APP" ] || { printf 'MARTeApp missing or not executable: %s\n' "$MARTE_APP" >&2; return 4; }
    [ -f "$CONFIG_FILE" ] || { printf 'Configuration file missing or not regular: %s\n' "$CONFIG_FILE" >&2; return 5; }
    _marte_paths_f02 "$CONFIG_FILE" || { printf 'Configuration path is not permitted by F02: %s\n' "$CONFIG_FILE" >&2; return 5; }
    case "$SCENARIO_ID" in *[!A-Za-z0-9_-]*|'') printf 'Invalid scenario identifier: %s\n' "$SCENARIO_ID" >&2; return 6 ;; esac
    case "$REQUESTED_STATE" in *[!A-Za-z0-9_-]*|'') printf 'Invalid requested state: %s\n' "$REQUESTED_STATE" >&2; return 7 ;; esac
    case "$DURATION_SECONDS" in *[!0-9]*|'') printf 'Duration must be a supported positive integer in seconds: %s\n' "$DURATION_SECONDS" >&2; return 8 ;; esac
    [ "$DURATION_SECONDS" -gt 0 ] || { printf 'Duration must be a supported positive integer greater than zero: %s\n' "$DURATION_SECONDS" >&2; return 8; }
    # Historical N-04: environment returns are not reassigned by the caller.
    source "$ENV_FILE"
    exec {_marte_root_fd}< "$RUNS_ROOT" || return 10
    local allocation name
    allocation="$(_marte_run_io allocate "$RUNS_ROOT" "$_marte_root_fd" "$_marte_root_id" "$(date +%Y%m%d_%H%M%S)" "$SCENARIO_ID")" || { _marte_runner_close; return 10; }
    name="${allocation%$'\n'*}"; _marte_run_id="${allocation##*$'\n'}"
    RUN_DIR="$RUNS_ROOT/$name"
    exec {_marte_run_fd}< "/proc/self/fd/$_marte_root_fd/$name" || { _marte_runner_close; return 10; }
    _marte_run_operation check || { _marte_runner_close; return 10; }
    RUN_CONFIG="$RUN_DIR/configuration.marte"; RUN_LOG="$RUN_DIR/run.log"
    RUN_SUMMARY="$RUN_DIR/runner_summary.txt"; RUN_HASHES="$RUN_DIR/hashes.sha256"; RUN_COMMAND="$RUN_DIR/command.txt"
    return 0
}
_marte_runner_execute() {
    PLACEHOLDER_COUNT="$(_marte_run_operation configuration "$CONFIG_FILE")" || return 9
{
    printf "%q " \
        timeout \
        --foreground \
        --signal=INT \
        --kill-after=2s \
        "${DURATION_SECONDS}s" \
        "$MARTE_APP" \
        -l RealTimeLoader \
        -f "$RUN_CONFIG" \
        -s "$REQUESTED_STATE"
    printf "\n"
} | _marte_run_tee command.txt >/dev/null
[ "${PIPESTATUS[1]}" -eq 0 ] || return 9

{
    sha256sum -- "$CONFIG_FILE"
    sha256sum -- "$RUN_CONFIG"
    sha256sum -- "$PATHS_FILE"
    sha256sum -- "$ENV_FILE"
    sha256sum -- "$COMMON_DIR/marte_runner.sh"
} | _marte_run_tee hashes.sha256 >/dev/null
[ "${PIPESTATUS[1]}" -eq 0 ] || return 9

printf "============================================================\n"
printf "MARTe2 COMMON RUNNER\n"
printf "============================================================\n"
printf "Scenario:       %s\n" "$SCENARIO_ID"
printf "Configuration: %s\n" "$RUN_CONFIG"
printf "State:          %s\n" "$REQUESTED_STATE"
printf "Duration:       %s seconds\n" "$DURATION_SECONDS"
printf "Run directory:  %s\n" "$RUN_DIR"
printf "Placeholder:    %s replacements\n" "$PLACEHOLDER_COUNT"
printf "\n"

set +e

timeout \
    --foreground \
    --signal=INT \
    --kill-after=2s \
    "${DURATION_SECONDS}s" \
    "$MARTE_APP" \
        -l RealTimeLoader \
        -f "$RUN_CONFIG" \
        -s "$REQUESTED_STATE" \
    2>&1 |
_marte_run_tee run.log

PIPE_CODES=("${PIPESTATUS[@]}")

set -e

MARTE_EXIT_CODE="${PIPE_CODES[0]}"
TEE_EXIT_CODE="${PIPE_CODES[1]}"

{
    printf "============================================================\n"
    printf "COMMON RUNNER SUMMARY\n"
    printf "============================================================\n"
    printf "Date:                 %s\n" "$(date --iso-8601=seconds)"
    printf "Scenario:             %s\n" "$SCENARIO_ID"
    printf "Source configuration: %s\n" "$CONFIG_FILE"
    printf "Runtime configuration: %s\n" "$RUN_CONFIG"
    printf "Requested state:      %s\n" "$REQUESTED_STATE"
    printf "Requested duration:   %s seconds\n" "$DURATION_SECONDS"
    printf "Placeholders replaced: %s\n" "$PLACEHOLDER_COUNT"
    printf "Exit code MARTe:      %s\n" "$MARTE_EXIT_CODE"
    printf "Exit code tee:        %s\n" "$TEE_EXIT_CODE"
    printf "Run log:              %s\n" "$RUN_LOG"
    printf "Hash:                 %s\n" "$RUN_HASHES"
    printf "Command:              %s\n" "$RUN_COMMAND"
} | _marte_run_tee runner_summary.txt
SUMMARY_CODES=("${PIPESTATUS[@]}")
[ "${SUMMARY_CODES[1]}" -eq 0 ] || return 30

printf "\nRUN_DIR=%s\n" "$RUN_DIR"

if [ "$TEE_EXIT_CODE" -ne 0 ]; then
    printf "ERROR WRITING THE LOG.\n" >&2
    return 30
fi

return 0

}

_marte_runner_main() {
    _marte_runner_prepare "$@" || return $?
    local rc
    ( _marte_runner_execute ); rc=$?
    if [ "$rc" -eq 0 ]; then
        if ! _marte_run_operation finalize; then
            printf 'ERROR: Run not finalized. Partial outputs preserved.\n' >&2
            rc=31
        fi
    fi
    _marte_runner_close
    return "$rc"
}
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    set -u
    _marte_runner_main "$@"
    exit $?
fi
