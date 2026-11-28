#!/usr/bin/env bash
# S05 Debug IDLE private Ubuntu one-run trial candidate (R1.2.1).
# Adapted from the pinned, unchanged S05 V0.5D Core intake.
# It uses the original H3 common runner and the exact H4 MARTeApp wrapper.
# A real one-run trial requires explicit Human confirmation in a private suite.
set -u
if [ "$#" -ne 5 ]; then
    printf 'Usage: s05_h4_debug_idle_entry.sh <scenario-id> <profile> <archived-config> <duration> <S05-validator>\n' >&2
    exit 2
fi
id="$1"; profile="$2"; config="$3"; duration="$4"; validator="$5"
case "$id" in
    S05_????????????|S05_DEBUG_IDLE_N*) ;;
    *) printf 'Invalid S05 scenario ID.\n' >&2; exit 2 ;;
esac
case "$id" in
    *[!A-Za-z0-9_-]*|'') printf 'Unsafe S05 scenario ID.\n' >&2; exit 2 ;;
esac
# The authoritative parameter/date identity check is s05.verify() below.
case "$profile" in MINIMAL|TEST|DIAGNOSTIC) ;; *) printf 'Invalid S05 profile.\n' >&2; exit 2 ;; esac
case "$duration" in ''|*[!0-9]*) printf 'Invalid duration.\n' >&2; exit 2 ;; esac
[ "$duration" -gt 0 ] 2>/dev/null || { printf 'Invalid positive duration.\n' >&2; exit 2; }
[ -f "$validator" ] && [ -f "$config" ] || { printf 'Missing S05 validator/configuration.\n' >&2; exit 3; }
suite="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)" || exit 3
runner="$suite/common/marte_runner.sh"
paths="$suite/common/paths.sh"
module="$suite/scenarios/S05_academic"
adapter="$module/s05_debug_idle_adapter.py"
debug_evidence="$module/s05_h4_debug_evidence.py"
wrapper="$suite/launcher/h4_marte_app_wrapper.sh"
# All paths are suite-relative. The Core S05 launcher remains unchanged.
for file in "$runner" "$paths" "$adapter" "$debug_evidence" "$wrapper"; do
    [ -f "$file" ] && [ ! -L "$file" ] || { printf 'Missing Debug IDLE prerequisite: %s\n' "$file" >&2; exit 3; }
done
check_pin() {
    [ "$(sha256sum -- "$1" | cut -d' ' -f1)" = "$2" ] || { printf 'Identity mismatch: %s\n' "$1" >&2; exit 3; }
}
check_pin "$runner" e8abcfbc64520721151c656d3fcb88109e913c3361ec1299fb6962445ca47bd1
check_pin "$paths" 1049079ae1a43f3f49ec82dee3088e7bf6a138954bc44ae0b0b362896c1a7157
check_pin "$adapter" 2afdeb7ac026a0dcaf98acc9ce0b1e90fa47d7e7b676944580ef13d3cdb65232
# Reuse the original S05 scientific validator without changes.
check_pin "$validator" 7d5be3481f7c00991833f3102d87b7389cf104f1267e02b13fdcba04e131d4b8
check_pin "$debug_evidence" c4d9d15c53bbbb56cc5c261756845bf2616cb7731fd933302f08956db7f05eb6
check_pin "$wrapper" 5a3e16885e9ece494bbe87748b5583c3289d7ade29f6ec004fb0b7a6657c7246
# A user-controlled config argument may not replace the authenticated archive.
python3 - "$module" "$id" "$profile" "$config" "$validator" <<'PY_SOURCE'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import s05, s05_debug_idle_adapter as a
ident, profile, config, validator = sys.argv[2:]
try:
    a.checked_source(ident, profile)
    source = s05.scenario_folder(ident) / s05.PROFILE_FILES[profile]
    expected_validator = Path(sys.argv[1]) / 'validate_s05_binary.py'
    if (str(source) != config or str(expected_validator) != validator or
            source.is_symlink() or expected_validator.is_symlink()):
        raise a.AdapterError('Unexpected original source / validator path')
except (a.AdapterError, s05.ScenarioError, OSError, ValueError) as exc:
    print('S05 Debug source refused: ' + str(exc), file=sys.stderr)
    sys.exit(2)
PY_SOURCE
[ "$?" -eq 0 ] || exit 2
# Private-trial gate: a default invocation must never execute MARTe2.
if [ "${S05_H4_REAL_RUN_APPROVED:-NO}" != 'YES' ]; then
    printf 'S05_H4_STATUS=OFFLINE_CANDIDATE_ONLY\n' >&2
    printf 'BLOCK_REASON=REAL_RUNTIME_NOT_AUTHORIZED\n' >&2
    exit 3
fi
# The exact I12.R1.3 loopback-corrected native preview was authenticated:
# BENCHMARK_PLUS_A_R4_ACTIVE_I12_R1_3_TCP_LOOPBACK_NATIVE_PREVIEW_20261120.zip
# SHA256: 1a6ef32a2d04ad29d179666980352c5984c9aa97c5045563f7ce55059005fb09.
# Its DebugService ELF is attested, but this does not approve a REAL run.
I12_ATTESTED_DEBUGSERVICE_SHA256='627f67ef3cbb0a6ef12f2893fded7501d07142ba6266cb4332623265db2ad1d0'
# R1.2 private-test identity is explicit; not a student release authorization.
# The outer trial driver requires an additional interactive confirmation.
I12_APPROVED_DEBUGSERVICE_SHA256='627f67ef3cbb0a6ef12f2893fded7501d07142ba6266cb4332623265db2ad1d0'
if [ -z "$I12_APPROVED_DEBUGSERVICE_SHA256" ]; then
    printf 'S05_H4_STATUS=BLOCKED\nBLOCK_REASON=I12_RUNTIME_IDENTITY_NOT_ATTESTED\n' >&2
    exit 3
fi
# If approved in a future separately authorized revision, pins below must match.
[ -z "${LD_PRELOAD:-}" ] && [ -z "${LD_AUDIT:-}" ] || { printf 'Unexpected inherited preload/audit environment\n' >&2; exit 3; }
for key in MARTE2_ROOT MARTE2_COMPONENTS_ROOT MARTE_APP; do
    case "$key" in
        MARTE2_ROOT) intended="$suite/runtime/MARTe2" ;;
        MARTE2_COMPONENTS_ROOT) intended="$suite/runtime/MARTe2-components" ;;
        MARTE_APP) intended="$wrapper" ;;
    esac
    inherited="${!key:-}"
    [ -z "$inherited" ] || [ "$inherited" = "$intended" ] || { printf '%s conflicts with installed suite\n' "$key" >&2; exit 3; }
    printf -v "$key" '%s' "$intended"
done
MARTE_TARGET=x86-linux
H4_REAL_MARTE_APP="$MARTE2_ROOT/Build/$MARTE_TARGET/App/MARTeApp.ex"
H4_DEBUGSERVICE_SO="$suite/runtime/marte-debug/Build/$MARTE_TARGET/Components/Interfaces/DebugService/libDebugService.so"
H4_TCPLOGGER_SO="$suite/runtime/marte-debug/Build/$MARTE_TARGET/Components/Interfaces/TCPLogger/libTcpLogger.so"
for file in "$H4_REAL_MARTE_APP" "$H4_DEBUGSERVICE_SO" "$H4_TCPLOGGER_SO"; do
    [ -f "$file" ] && [ ! -L "$file" ] || { printf 'Runtime file missing or symlinked: %s\n' "$file" >&2; exit 3; }
done
[ -x "$H4_REAL_MARTE_APP" ] || exit 3
# R1.2.1: authenticated byte identities of the path-clean R1.2 ELF derivative.
# These are NOT original upstream hashes; their SOURCE_PROVENANCE entries
# retain the upstream hashes and the source of each sanctioned transformation.
# No hash verification or interactive native-execution authorization is removed.
check_pin "$H4_REAL_MARTE_APP" 272973357944cd13f15e5323915921b9d6c32a087680b7b65c0158c3ef8ecbf4
check_pin "$MARTE2_ROOT/Build/$MARTE_TARGET/Core/MARTe2.so" 5e4d765e0a0fb4ec77c2a0b7f11b5a31625f5808e2cfaf5b8eaabfff01938719
check_pin "$H4_DEBUGSERVICE_SO" "$I12_ATTESTED_DEBUGSERVICE_SHA256"
check_pin "$H4_DEBUGSERVICE_SO" "$I12_APPROVED_DEBUGSERVICE_SHA256"
check_pin "$H4_TCPLOGGER_SO" d93242797bb195fa14500f5e57501570499474e20c4a392f15064836a544e1ff
# Pin the five path-clean Components ELF files from the R1.2 candidate.
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/FileDataSource/FileDataSource.so" 3ce52c0fb90c5cc6e869dc3e5f689741003583fbc3c9bec2240282863b51732a
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/LinuxTimer/LinuxTimer.so" 968b3bcc44eb71068384c2ad1bb394c23677c93ac051f9acf0fecf066e47c6bd
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/LoggerDataSource/LoggerDataSource.so" 148843281acf86b1365adc7f956b0d9c7fdd4f03698932283c494d0510f3edc4
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM/ConstantGAM.so" 85d44a5c06cac1cb2713d96afbfbf7eb2ed6d27ae27e0a4b291bcda5ec9fd1ad
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/IOGAM/IOGAM.so" 037967b8a09b198a1df6feb4132eaece29a30a39cc27a823387649a88c553645
export MARTE_APP MARTE2_ROOT MARTE2_COMPONENTS_ROOT MARTE_TARGET \
       H4_REAL_MARTE_APP H4_DEBUGSERVICE_SO H4_TCPLOGGER_SO
[ -f "$runner" ] || { printf 'Original H3 common runner missing.\n' >&2; exit 3; }
# The public boundary is this launcher file; runner's underscore helpers remain
# internal to the isolated launcher, not exposed as callable S05 interfaces.
# shellcheck source=/dev/null
source "$runner" || exit 3
# Preserve the H3 ConstantGAM library path and H4 wrapper execution pattern.
# Precheck before runner allocation to avoid an unnecessary empty RUN_DIR.
# shellcheck source=/dev/null
source "$suite/common/paths.sh" || exit 3
constant_dir="$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM"
[ -f "$constant_dir/ConstantGAM.so" ] || { printf 'ConstantGAM library not available.\n' >&2; exit 3; }
_marte_runner_prepare "${id}_${profile}_DEBUG_IDLE" "$config" State1 "$duration" || exit $?
run_dir="$RUN_DIR"
# The H3 runner has allocated an empty, private RUN_DIR. The offline R0
# adapter creates an exact append-only derivative INSIDE that run, so it and
# its provenance are included in the final H3 results.sha256 manifest.
if ! python3 "$adapter" prepare --scenario "$id" --profile "$profile" --output-dir "$run_dir"; then
    printf 'S05 Debug derivation failed; partial run preserved: %s\n' "$run_dir" >&2
    _marte_runner_close
    exit 3
fi
if ! python3 "$adapter" verify --scenario "$id" --profile "$profile" --output-dir "$run_dir" >/dev/null; then
    printf 'S05 Debug derivation changed; partial run preserved: %s\n' "$run_dir" >&2
    _marte_runner_close
    exit 3
fi
# The only change to H3 runner input is the authenticated derived configuration.
CONFIG_FILE="$run_dir/configuration_debug_idle.marte"
case ":${LD_LIBRARY_PATH-}:" in
    *":$constant_dir:"*) ;;
    *) LD_LIBRARY_PATH="$constant_dir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ;;
esac
export LD_LIBRARY_PATH
runner_rc=0
( _marte_runner_execute ) || runner_rc=$?
# R1 DEV: MARTe FileWriter output may inherit execute bits (observed mode 0700).
# Normalize exactly the known data output only, BEFORE validator/final manifests.
# Do not modify the frozen H3 runner, the data payload or the integrity verifier.
if ! python3 - "$run_dir" "$_marte_run_fd" "$_marte_run_id" <<'PY_S05_OUTPUT_MODE'
import os, stat, sys
from pathlib import Path

run, run_fd, pinned_id = sys.argv[1], int(sys.argv[2]), sys.argv[3]
def fail(reason):
    print('S05_OUTPUT_MODE_STATUS=FAIL:' + reason, file=sys.stderr)
    sys.exit(1)

try:
    directory = os.fstat(run_fd)
    named_directory = os.stat(run, follow_symlinks=False)
    key = lambda item: (item.st_dev, item.st_ino)
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
            or key(directory) != key(named_directory)
            or pinned_id != str(directory.st_dev) + ':' + str(directory.st_ino)
            or str(Path(run).resolve(strict=True)) != run):
        fail('RUN_DIR_BINDING')
    fd = os.open('s05_output.bin', os.O_RDONLY | os.O_NOFOLLOW |
                 os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=run_fd)
    try:
        before = os.fstat(fd)
        named_file = os.stat('s05_output.bin', dir_fd=run_fd, follow_symlinks=False)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid()
                or before.st_nlink != 1 or key(before) != key(named_file)):
            fail('OUTPUT_IDENTITY')
        mode = stat.S_IMODE(before.st_mode)
        if mode not in (0o700, 0o600):
            fail('OUTPUT_MODE_UNEXPECTED:' + oct(mode))
        if mode == 0o700:
            os.fchmod(fd, 0o600)
        after = os.fstat(fd)
        if (key(after) != key(before) or stat.S_IMODE(after.st_mode) != 0o600
                or key(after) != key(os.stat('s05_output.bin', dir_fd=run_fd,
                                            follow_symlinks=False))):
            fail('OUTPUT_POSTCHECK')
        print('S05_OUTPUT_MODE_STATUS=PASS_0700_TO_0600' if mode == 0o700
              else 'S05_OUTPUT_MODE_STATUS=PASS_ALREADY_0600')
    finally:
        os.close(fd)
except (OSError, ValueError) as error:
    fail('IO_OR_BINDING:' + str(error))
PY_S05_OUTPUT_MODE
then
    printf 'S05 output mode normalization failed; partial evidence preserved.\n' >&2
    runner_rc=3
fi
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
derived_sha="$(sha256sum -- "$CONFIG_FILE")"; derived_sha="${derived_sha%% *}"
# H4 evidence is independent of the existing S05 scientific validator.
debug_rc=2
python3 "$debug_evidence" "$id" "$profile" "$run_dir" 2>&1 | _marte_run_tee debug_idle_validation.txt >/dev/null
debug_codes=("${PIPESTATUS[@]}")
debug_rc="${debug_codes[0]}"
[ "${debug_codes[1]}" -eq 0 ] || debug_rc=3
debug_status="NOT_DEMONSTRATED"
if [ "$debug_rc" -eq 0 ]; then debug_status="PASS"; fi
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
# Scientific PASS without Debug marker evidence is NOT a Debug IDLE PASS.
if [ "$debug_status" != "PASS" ] && [ "$final_rc" -eq 0 -o "$final_rc" -eq 10 ]; then
    final="INCONCLUSIVE"
    reason="DEBUG_IDLE_RUNTIME_NOT_DEMONSTRATED"
    final_rc=2
fi
{
    printf 'EXECUTION_MODE=DEBUG_IDLE\n'
    printf 'DEBUG_IDLE_STATUS=%s\n' "$debug_status"
    printf 'DEBUG_IDLE_VALIDATOR_RC=%s\n' "$debug_rc"
    printf 'DERIVED_CONFIG_SHA256=%s\n' "$derived_sha"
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
printf 'DEBUG_IDLE_STATUS=%s\n' "$debug_status"
exit "$final_rc"
