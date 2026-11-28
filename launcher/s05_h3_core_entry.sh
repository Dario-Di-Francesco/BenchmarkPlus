#!/usr/bin/env bash
# S05 public one-run intake for a DISPOSABLE/ISOLATED copy of the S03-H3 Core suite.
# Install only as <isolated-suite>/launcher/s05_h3_core_entry.sh.
# Uses the original common/marte_runner.sh byte-for-byte, exactly as H3 launchers do.
# This is an experimental intake; MARTe2 runtime has NOT been qualified for S05.
set -u
if [ "$#" -ne 5 ]; then
    printf 'Usage: s05_h3_core_entry.sh <scenario-id> <profile> <archived-config> <duration> <S05-validator>\n' >&2
    exit 2
fi
id="$1"; profile="$2"; config="$3"; duration="$4"; validator="$5"
if [[ ! "$id" =~ ^S05_[0-9a-f]{12}$ ]] &&
   [[ ! "$id" =~ ^S05_CORE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(_(0[1-9]|[1-9][0-9]{1,3}))?$ ]]; then
    printf 'Invalid S05 scenario ID.\n' >&2
    exit 2
fi
case "$profile" in MINIMAL|TEST|DIAGNOSTIC) ;; *) printf 'Invalid S05 profile.\n' >&2; exit 2 ;; esac
case "$duration" in ''|*[!0-9]*) printf 'Invalid duration.\n' >&2; exit 2 ;; esac
[ "$duration" -gt 0 ] 2>/dev/null || { printf 'Invalid positive duration.\n' >&2; exit 2; }
[ -f "$validator" ] && [ -f "$config" ] || { printf 'Missing S05 validator/configuration.\n' >&2; exit 3; }
suite="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)" || exit 3
runner="$suite/common/marte_runner.sh"
[ -f "$runner" ] || { printf 'Original H3 common runner missing.\n' >&2; exit 3; }
# The public boundary is this launcher file; runner's underscore helpers remain
# internal to the isolated launcher, not exposed as callable S05 interfaces.
# shellcheck source=/dev/null
source "$runner" || exit 3
# Exact S03-H3 launcher reuse: environment.sh exposes Core/Timer/File/IOGAM,
# while ConstantGAM needs the explicit extra library path used by H3.
# Precheck before runner allocation to avoid an unnecessary empty RUN_DIR.
# shellcheck source=/dev/null
source "$suite/common/paths.sh" || exit 3
constant_dir="$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM"
[ -f "$constant_dir/ConstantGAM.so" ] || { printf 'ConstantGAM library not available.\n' >&2; exit 3; }
_marte_runner_prepare "${id}_${profile}" "$config" State1 "$duration" || exit $?
case ":${LD_LIBRARY_PATH-}:" in
    *":$constant_dir:"*) ;;
    *) LD_LIBRARY_PATH="$constant_dir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ;;
esac
export LD_LIBRARY_PATH
run_dir="$RUN_DIR"
runner_rc=0
( _marte_runner_execute ) || runner_rc=$?
marte_rc="NOT_AVAILABLE"
if [ -f "$run_dir/runner_summary.txt" ]; then
    marte_rc="$(sed -n 's/^Exit code MARTe:[[:space:]]*//p' "$run_dir/runner_summary.txt" | head -n 1)"
    case "$marte_rc" in ''|*[!0-9]*) marte_rc="NOT_AVAILABLE" ;; esac
fi
# Even if the runner reported an abnormal ending, preserve an actual binary's
# scientific assessment separately. Do not turn process RC=0 into semantic PASS.
validation_rc=2
python3 "$validator" "$id" "$run_dir/s05_output.bin" 2>&1 | _marte_run_tee validation.txt >/dev/null
codes=("${PIPESTATUS[@]}")
validation_rc="${codes[0]}"
tee_rc="${codes[1]}"
[ "$tee_rc" -eq 0 ] || validation_rc=3
functional="NOT_DEMONSTRATED"; semantic="NOT_DEMONSTRATED"; binary="NOT_DEMONSTRATED"
if [ -f "$run_dir/validation.txt" ]; then
    functional="$(sed -n 's/^FUNCTIONAL_BINARY_STATUS=//p' "$run_dir/validation.txt" | head -n 1)"
    semantic="$(sed -n 's/^SEMANTIC_BINARY_STATUS=//p' "$run_dir/validation.txt" | head -n 1)"
    binary="$(sed -n 's/^BINARY_STATUS=//p' "$run_dir/validation.txt" | head -n 1)"
    [ -n "$functional" ] || functional="NOT_DEMONSTRATED"
    [ -n "$semantic" ] || semantic="NOT_DEMONSTRATED"
    [ -n "$binary" ] || binary="NOT_DEMONSTRATED"
fi
source_sha="$(sha256sum -- "$config")"; source_sha="${source_sha%% *}"
# V0.5D: reuse the exact S03-H3 shutdown signatures, without modifying the
# frozen H3 runner. A known anomaly is NOT a clean shutdown nor RT evidence.
# The signal/stop/termination markers and byte-valid data must all be present;
# unknown runtime errors or a different process exit cannot be accepted.
shutdown_status="NOT_DEMONSTRATED"
known_shutdown_count=0
unknown_runtime_count=0
runtime_log_error=0
if [ -f "$run_dir/run.log" ]; then
    run_log="$run_dir/run.log"
    # grep -c prints 0 on no match; || : prevents its no-match exit from
    # stopping these assignments if a caller has enabled errexit.
    count_log() { grep -Ec -- "$1" "$run_log" || :; }
    started_lines="$(count_log '^\[Information - RealTimeLoader\.cpp:[0-9]+\]: Started application in state State1[[:space:]]*$')"
    application_lines="$(count_log '^\[Information - MARTeApp\.cpp:[0-9]+\]: Application starting[[:space:]]*$')"
    file_open_lines="$(count_log '^\[Information - FileWriter\.cpp:[0-9]+\]: Going to open file with name ' )"
    sigint_lines="$(count_log '^\[Information - Bootstrap\.cpp:[0-9]+\]: Application recieved SIGINT\.[[:space:]]*$')"
    stop_ok_lines="$(count_log '^\[Information - Bootstrap\.cpp:[0-9]+\]: Application successfully stopped\.[[:space:]]*$')"
    terminated_lines="$(count_log '^\[NoError - MARTeApp\.cpp:[0-9]+\]: Application terminated[[:space:]]*$')"
    double_stop_lines="$(count_log '^\[FatalError - RealTimeApplication\.cpp:[0-9]+\]: Could not stop the RealTimeApplication\. Was it ever started\?[[:space:]]*$')"
    async_close_lines="$(count_log '^\[FatalError - MemoryMapAsyncOutputBroker\.cpp:[0-9]+\]: Could not Close the EventSem\.[[:space:]]*$')"
    mutex_destroy_lines="$(count_log '^\[OSError - EventSem\.cpp:[0-9]+\]: Error: pthread_mutex_destroy\(\)[[:space:]]*$')"
    fatal_lines="$(count_log '^\[FatalError ')"
    os_error_lines="$(count_log '^\[OSError ')"
    error_lines="$(count_log '^\[Error ' )"
    init_error_lines="$(count_log '^\[InitialisationEr ' )"
    startup_error_lines="$(count_log 'Failed dlopen|Failed CreateByName|Failed to Initialise object|Failed to initialise the ObjectRegistryDatabase|Could not Initialise the loader')"
    known_shutdown_count=$((double_stop_lines + async_close_lines + mutex_destroy_lines))
    unknown_runtime_count=$((fatal_lines + os_error_lines - known_shutdown_count + error_lines + init_error_lines + startup_error_lines))
    # If the log is unexpectedly inconsistent, fail closed.
    if [ "$unknown_runtime_count" -lt 0 ]; then
        unknown_runtime_count=1
    fi
    if [ "$fatal_lines" -gt 0 ] || [ "$os_error_lines" -gt 0 ] || [ "$error_lines" -gt 0 ] || [ "$init_error_lines" -gt 0 ]; then
        runtime_log_error=1
    fi
    if [ "$started_lines" -ge 1 ] && [ "$application_lines" -ge 1 ] &&
       [ "$file_open_lines" -ge 1 ] && [ "$sigint_lines" -ge 1 ] &&
       [ "$stop_ok_lines" -ge 1 ] && [ "$terminated_lines" -ge 1 ] &&
       [ "$unknown_runtime_count" -eq 0 ]; then
        if [ "$marte_rc" = "124" ] && [ "$known_shutdown_count" -ge 1 ]; then
            shutdown_status="KNOWN_ANOMALY"
        elif [ "$marte_rc" = "0" ] && [ "$known_shutdown_count" -eq 0 ]; then
            shutdown_status="CLEAN"
        fi
    fi
    # Preserve the V0.5C no-error RC=0 path used by offline fake-runner tests.
    # NO_ERRORS_REPORTED does not claim that a graceful stop was proven.
    if [ "$marte_rc" = "0" ] && [ "$known_shutdown_count" -eq 0 ] &&
       [ "$unknown_runtime_count" -eq 0 ] && [ "$shutdown_status" = "NOT_DEMONSTRATED" ]; then
        shutdown_status="NO_ERRORS_REPORTED"
    fi
fi
final="INCONCLUSIVE"; reason="NOT_FULLY_DEMONSTRATED"; final_rc=2
if [ "$semantic" = "FAIL" ] || [ "$functional" = "FAIL" ]; then
    final="FAIL"; reason="SCIENTIFIC_VALIDATION_FAIL"
elif [ "$runner_rc" -ne 0 ]; then
    reason="RUNNER_FAILURE"; final_rc=3
elif [ "$binary" = "PASS" ] && [ "$functional" = "PASS" ] &&
     [ "$semantic" = "PASS" ] && [ "$validation_rc" -eq 0 ] &&
     [ "$shutdown_status" = "KNOWN_ANOMALY" ]; then
    final="FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY"
    reason="KNOWN_SHUTDOWN_PATTERNS_ONLY"; final_rc=10
elif [ "$binary" = "PASS" ] && [ "$functional" = "PASS" ] &&
     [ "$semantic" = "PASS" ] && [ "$validation_rc" -eq 0 ] &&
     { [ "$shutdown_status" = "CLEAN" ] || [ "$shutdown_status" = "NO_ERRORS_REPORTED" ]; }; then
    final="PASS"; reason="NONE"; final_rc=0
elif [ "$runtime_log_error" -eq 1 ] || [ "$unknown_runtime_count" -gt 0 ]; then
    reason="MARTE_RUNTIME_LOG_ERRORS"
elif [ "$marte_rc" = "124" ]; then
    reason="DURATION_TIMEOUT_NOT_YET_QUALIFIED"
elif [ "$marte_rc" != "0" ]; then
    reason="MARTE_PROCESS_NONZERO_OR_UNKNOWN"
else
    reason="VALIDATION_OR_SHUTDOWN_NOT_DEMONSTRATED"
fi
{
    printf 'SCENARIO_ID=%s\n' "$id"
    printf 'PROFILE=%s\n' "$profile"
    printf 'SOURCE_CONFIG_SHA256=%s\n' "$source_sha"
    printf 'RUN_DIR=%s\n' "$run_dir"
    printf 'RUNNER_RC=%s\n' "$runner_rc"
    printf 'MARTE_EXIT_CODE=%s\n' "$marte_rc"
    printf 'VALIDATOR_RC=%s\n' "$validation_rc"
    printf 'FUNCTIONAL_STATUS=%s\n' "$functional"
    printf 'SEMANTIC_STATUS=%s\n' "$semantic"
    printf 'SHUTDOWN_STATUS=%s\n' "$shutdown_status"
    printf 'KNOWN_SHUTDOWN_PATTERN_COUNT=%s\n' "$known_shutdown_count"
    printf 'UNKNOWN_RUNTIME_ERROR_COUNT=%s\n' "$unknown_runtime_count"
    printf 'TIMING_STATUS=NOT_QUALIFIED\n'
    printf 'MEASUREMENT_ELIGIBILITY=NO\n'
    printf 'FINAL_RESULT=%s\n' "$final"
    printf 'BLOCK_REASON=%s\n' "$reason"
} | _marte_run_tee s05_summary.txt >/dev/null
summary_codes=("${PIPESTATUS[@]}")
if [ "${summary_codes[1]}" -ne 0 ]; then
    printf 'S05 summary write failed: %s\n' "$run_dir" >&2
    _marte_runner_close
    exit 3
fi
# The exact H3 runner's result manifest is finalized only AFTER validation.
if ! _marte_run_operation finalize; then
    printf 'Finalization failed, partial results preserved: %s\n' "$run_dir" >&2
    _marte_runner_close
    exit 3
fi
_marte_runner_close
printf 'RUN_DIR=%s\n' "$run_dir"
printf 'FINAL_RESULT=%s\n' "$final"
exit "$final_rc"
