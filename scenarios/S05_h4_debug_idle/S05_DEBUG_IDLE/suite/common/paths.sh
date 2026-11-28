#!/usr/bin/env bash
# L1 reads configuration only; it never prepares runtime or creates directories.
# Underscore-prefixed functions/state are private, not new public interfaces.
_marte_paths_f02() {
    python3 - "$1" <<'PY_F02'
import re
import sys
path = sys.argv[1]
valid = (path.startswith('/') and path != '/' and
         all(c not in ('', '.', '..') and
             re.fullmatch(r'[A-Za-z0-9._ -]+', c, re.ASCII)
             for c in path[1:].split('/')))
if not valid:
    print('Expected an absolute F02 path: ' + repr(path), file=sys.stderr)
sys.exit(0 if valid else 1)
PY_F02
}

_marte_paths_resolve() {
    python3 - "$1" <<'PY_PATH'
import os
import re
import sys

def valid(path):
    return (path.startswith('/') and path != '/' and
            all(part not in ('', '.', '..') and
                re.fullmatch(r'[A-Za-z0-9._ -]+', part, re.ASCII)
                for part in path[1:].split('/')))

try:
    path = sys.argv[1]
    if not valid(path):
        raise ValueError('expected an absolute F02 path')
    physical = os.path.realpath(path, strict=True)
    if not valid(physical):
        raise ValueError('physical path is outside F02')
    print(physical)
except (OSError, ValueError) as error:
    print('Path unavailable or invalid: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_PATH
}

_marte_paths_check_runs() {
    if [ -n "${_marte_paths_runs_error-}" ] || [ -z "${RUNS_ROOT-}" ]; then
        printf 'Results directory unavailable: %s\n' "${_marte_paths_runs_error:-not configured}" >&2
        return 1
    fi
    local physical
    physical="$(_marte_paths_resolve "$RUNS_ROOT")" || return 1
    [ "$physical" = "$RUNS_ROOT" ] && [ -d "$physical" ] &&
        [ -r "$physical" ] && [ -w "$physical" ] && [ -x "$physical" ] || {
        printf 'Results directory is no longer usable. Reconfigure it explicitly.\n' >&2
        return 1
    }
}

_marte_paths_check_s00() {
    local physical directory
    directory="$(_marte_paths_resolve "$BENCHMARK_SUITE_ROOT/configurations/generated/S00")" || return 1
    physical="$(_marte_paths_resolve "$S00_CONFIG")" || return 1
    case "$directory/" in "$BENCHMARK_SUITE_ROOT/"*) ;; *) return 1 ;; esac
    [ -f "$physical" ] && [ "${physical%/*}" = "$directory" ] || {
        printf 'S00 configuration does not belong to the active suite.\n' >&2
        return 1
    }
}

_marte_paths_load() {
    local own_file own_root caller physical record line explicit
    own_file="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1], strict=True))' "${BASH_SOURCE[0]}")" || return 1
    own_file="$(_marte_paths_resolve "$own_file")" || return 1
    own_root="${own_file%/common/paths.sh}"
    [ "$own_root" != "$own_file" ] || return 1
    for caller in "${BENCHMARK_SUITE_ROOT-}" "${MARTE_BENCHMARK_SUITE_ROOT-}"; do
        if [ -n "$caller" ]; then
            physical="$(_marte_paths_resolve "$caller")" || return 1
            [ "$physical" = "$own_root" ] || {
                printf 'Caller and paths.sh identify different physical suites.\n' >&2
                return 1
            }
        fi
    done
    # Do not silently shadow a caller's configuration from a different tree.
    caller="${S00_CONFIG-}"
    if [ -n "$caller" ] && [ "$caller" != "$own_root/configurations/generated/S00/smoke_s0_core.marte" ]; then
        physical="$(_marte_paths_resolve "$caller")" || return 1
        record="$(_marte_paths_resolve "$own_root/configurations/generated/S00/smoke_s0_core.marte")" || return 1
        [ "$physical" = "$record" ] || {
            printf 'Caller S00 configuration differs from the active suite.\n' >&2
            return 1
        }
    fi
    BENCHMARK_SUITE_ROOT="$own_root"
    MARTE_ROOT="$own_root"
    MARTE_DEBUG_ROOT=""
    # Runtime stays explicitly unresolved unless supplied; no global fallback.
    MARTE2_ROOT="${MARTE2_ROOT-}"
    MARTE2_COMPONENTS_ROOT="${MARTE2_COMPONENTS_ROOT-}"
    MARTE_TARGET="${MARTE_TARGET-x86-linux}"
    MARTE_APP="${MARTE_APP-${MARTE2_ROOT:+$MARTE2_ROOT/Build/$MARTE_TARGET/App/MARTeApp.ex}}"
    for caller in "$MARTE2_ROOT" "$MARTE2_COMPONENTS_ROOT" "$MARTE_APP"; do
        [ -z "$caller" ] || _marte_paths_f02 "$caller" || return 1
    done
    # A build target is one F02 component, not a path or shell expression.
    _marte_paths_f02 "/$MARTE_TARGET" || return 1
    case "$MARTE_TARGET" in */*) printf 'MARTe target must be a single F02 component.\n' >&2; return 1 ;; esac
    CONFIGURATIONS_ROOT="$own_root/configurations"
    BASELINES_ROOT="$CONFIGURATIONS_ROOT/baselines"
    GENERATED_CONFIGURATIONS_ROOT="$CONFIGURATIONS_ROOT/generated"
    OFFICIAL_HELLOWORLD_CONFIG="$BASELINES_ROOT/RTApp-HelloWorld-2-solution.cfg"
    S00_CONFIG="$GENERATED_CONFIGURATIONS_ROOT/S00/smoke_s0_core.marte"
    S01_CONFIG="$GENERATED_CONFIGURATIONS_ROOT/S01/smoke_s1_timing.marte"
    SCENARIOS_ROOT="$own_root/scenarios"
    PATCHERS_ROOT="$own_root/patchers"
    ANALYSIS_ROOT="$own_root/analysis"
    LOGGING_ROOT="$own_root/logging"
    ARCHIVE_ROOT="$own_root/archive"
    RUNS_ROOT=""
    _marte_paths_runs_error=""
    record="$own_root/common/runs_root.path"
    explicit="${MARTE_ACADEMIC_RUNS_ROOT-}"
    if [ -e "$record" ] || [ -L "$record" ]; then
        # The private registration is data; never evaluate or source it.
        if [ -L "$record" ] || [ ! -f "$record" ] || [ ! -r "$record" ]; then
            _marte_paths_runs_error='registration is not a readable regular data file'
        else
            line="$(python3 - "$record" <<'PY_RECORD'
import pathlib
import sys
try:
    data = pathlib.Path(sys.argv[1]).read_bytes()
    if not data.endswith(b'\n') or data.count(b'\n') != 1 or b'\0' in data:
        raise ValueError('registration must contain exactly one path line')
    print(data[:-1].decode('ascii'))
except (OSError, ValueError) as error:
    print('Invalid results registration: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_RECORD
)" || _marte_paths_runs_error='invalid registration data'
        fi
    else
        # Existing interface for an uninstalled, isolated test copy.
        line="$explicit"
    fi
    if [ -z "$_marte_paths_runs_error" ]; then
        physical="$(_marte_paths_resolve "${line-}")" || physical=""
        if [ -z "$physical" ] || [ ! -d "$physical" ]; then
            _marte_paths_runs_error='registered results directory is missing or invalid'
        elif [ -n "$explicit" ] && ! [ "$(_marte_paths_resolve "$explicit")" = "$physical" ]; then
            _marte_paths_runs_error='environment conflicts with registration; reconfigure explicitly'
        else
            case "$physical/" in "$own_root/"*) _marte_paths_runs_error='results overlap the suite' ;; esac
            case "$own_root/" in "$physical/"*) _marte_paths_runs_error='results contain the suite' ;; esac
            if [ -z "$_marte_paths_runs_error" ]; then
                RUNS_ROOT="$physical"
                if ! [ -r "$physical" ] || ! [ -w "$physical" ] || ! [ -x "$physical" ]; then
                    RUNS_ROOT=""
                    _marte_paths_runs_error='results directory is not usable'
                fi
            fi
        fi
    fi
    # Invalid results are private state, not a failure to load paths.sh.
    if [ -n "$_marte_paths_runs_error" ]; then
        printf 'Results unavailable: %s\n' "$_marte_paths_runs_error" >&2
    fi
    return 0
}

_marte_paths_load
