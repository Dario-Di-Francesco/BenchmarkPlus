#!/usr/bin/env bash
# EXPERIMENTAL EXACT 33/30: private copy of the unchanged R0.6 launcher.
# The standard launcher remains unchanged. One transcript-pinned experiment only.
# Adapted from the pinned, unchanged S05 V0.5D Core intake.
# It uses the original H3 common runner and the exact H4 MARTeApp wrapper.
# A real one-run trial requires explicit Human confirmation in a private suite.
set -u
if [ "$#" -ne 7 ]; then
    printf 'BLOCKED: seven explicit arguments required.\n' >&2
    exit 2
fi
mode="$7"
case "$mode" in
    --discover-only|--active-private-once|--experimental-exact-33|--experimental-domain) ;;
    *) printf 'BLOCKED: unsupported ACTIVE mode.\n' >&2; exit 2 ;;
esac
id="$1"; profile="$2"; config="$3"; duration="$4"; validator="$5"; plan_file="$6"
case "$id" in S05_????????????) ;; *) printf 'Invalid S05 scenario ID.\n' >&2; exit 2 ;; esac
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
bridge="${suite%/suite}/s05_active_runtime.py"
experiment="${suite%/suite}/s05_exact33_native.py"
verdict="${suite%/suite}/s05_active_verdict.py"
# All paths are suite-relative. The Core S05 launcher remains unchanged.
for file in "$runner" "$paths" "$adapter" "$debug_evidence" "$wrapper" "$bridge" "$verdict" "$experiment"; do
    [ -f "$file" ] && [ ! -L "$file" ] || { printf 'Missing Debug IDLE prerequisite: %s\n' "$file" >&2; exit 3; }
done
check_pin() {
    [ "$(sha256sum -- "$1" | cut -d' ' -f1)" = "$2" ] || { printf 'Identity mismatch: %s\n' "$1" >&2; exit 3; }
}
check_pin "$runner" e8abcfbc64520721151c656d3fcb88109e913c3361ec1299fb6962445ca47bd1
check_pin "$paths" 1049079ae1a43f3f49ec82dee3088e7bf6a138954bc44ae0b0b362896c1a7157
check_pin "$adapter" 6f0c7b45fd9243e2090632073f57bc7817c63dc75575442b9b5012847abe114c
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
# R0.6 requires an explicit scope check before any native command.
# The unrestricted Python --execute remains blocked; only a prevalidated
# MINIMAL 100 Hz academic S_1 FORCE one-shot may be selected.
if ! python3 "$bridge" --validate-plan --plan "$plan_file" \
    --expected-scenario "$id" --expected-profile "$profile" --expected-duration "$duration"; then
    printf 'S05 ACTIVE selection plan invalid.\n' >&2; exit 3
fi
if { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
    validation_mode='--validate-exact'
    if [ "$mode" = '--experimental-domain' ]; then validation_mode='--validate-domain'; fi
    if ! python3 "$experiment" "$validation_mode" --plan "$plan_file" \
        --expected-scenario "$id" --expected-profile "$profile" --expected-duration "$duration"; then
        printf 'Exact transcript plan not authorized for experimental test.\n' >&2
        exit 3
    fi
fi
if [ "$(python3 - "$$" <<'PY_SESSION'
import os,sys
p=int(sys.argv[1]); print('YES' if os.getsid(p)==p and os.getpgid(p)==p else 'NO')
PY_SESSION
)" != 'YES' ]; then
    printf 'S05 ACTIVE requires one privately owned setsid session.\n' >&2; exit 3
fi
if ! PYTHONPATH="${suite%/suite}" python3 - <<'PY_PORTS'
import h4_i12_reuse as h4
if not h4.i12_tcp_and_udp_ports_clear():
    raise SystemExit('Existing debug ports: refusing launch')
PY_PORTS
then
    printf 'Existing or unverifiable H4 ports.\n' >&2; exit 3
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
# Matched I12.R1.3 preview runtime: Core/App/TCPLogger unchanged from R4.1.1;
# only the native DebugService ELF differs. An explicit approval is still needed.
check_pin "$H4_REAL_MARTE_APP" 183d9f4f73ac2da14a8195494606919383ed7e33ff8ad834d32f23b4549b51de
check_pin "$MARTE2_ROOT/Build/$MARTE_TARGET/Core/MARTe2.so" f1c39cd2c34211a72f6e164becd8f4baa6e7e1fd037fc2b587fd9a542d66d80b
check_pin "$H4_DEBUGSERVICE_SO" "$I12_ATTESTED_DEBUGSERVICE_SHA256"
check_pin "$H4_DEBUGSERVICE_SO" "$I12_APPROVED_DEBUGSERVICE_SHA256"
check_pin "$H4_TCPLOGGER_SO" c8581ac86a8217cf89ea7c708a2d1f9316f258223fdbf27f932eacc4f6174f0b
# Pin the five Components ELF files from the same authenticated preview build.
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/FileDataSource/FileDataSource.so" 215d89438bcfcaf1944589589bcba64aa2c4d1c1f9110563138ada9976dd8b23
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/LinuxTimer/LinuxTimer.so" 2d3837bc8ad0aa1d6708041950f4c0a4f2531e12ec06b9e6f371f1a4fc497188
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/DataSources/LoggerDataSource/LoggerDataSource.so" 15d3afbf2a98ea90bc15df7f3f206e1ac5e240fc58afbebd30e1c3c4d446c67e
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM/ConstantGAM.so" 3c14932fe3bfba6bf634b61150fc74972ef02702d5b9af66a331a3a43afb3a5f
check_pin "$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/IOGAM/IOGAM.so" b940891700cc708a4ba4229326a76a026d60e1efb0377168420c2fc886729a53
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
_marte_runner_prepare "${id}_${profile}_DEBUG_ACTIVE" "$config" State1 "$duration" || exit $?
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
# Keep the selected plan in the SAME H3-owned RUN_DIR and final manifest.
# The bridge revalidates the copied bytes against the original S05 scenario.
if ! python3 - "$plan_file" <<'PY_ACTIVE_PLAN' | _marte_run_tee active_plan.json >/dev/null
import sys
with open(sys.argv[1], 'rb') as source:
    sys.stdout.buffer.write(source.read(2097153))  # MAX_PLAN_BYTES + 1: fail closed on oversized files
PY_ACTIVE_PLAN
then
    printf 'Unable to retain the ACTIVE plan safely.\n' >&2
    _marte_runner_close
    exit 3
fi
if ! python3 "$bridge" --validate-plan --plan "$run_dir/active_plan.json" \
      --expected-scenario "$id" --expected-profile "$profile" --expected-duration "$duration" >/dev/null; then
    printf 'Retained ACTIVE plan failed revalidation.\n' >&2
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
# Run the *unchanged* H3 executor exactly once, concurrently with the I12-style
# typed controller. The parent shell remains the sole RUN_DIR/manifest owner.
runner_rc=0
( _marte_runner_execute ) &
runner_pid=$!
bridge_rc=0
controller="$bridge"
if [ "$mode" = '--active-private-once' ]; then
    operation='--execute-private-once'
elif { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
    operation='--execute-exact'
    if [ "$mode" = '--experimental-domain' ]; then operation='--execute-domain'; fi
    controller="$experiment"
else
    operation='--discover-only'
fi
python3 "$controller" "$operation" --plan "$run_dir/active_plan.json" --leader-pid "$$" --runner-pid "$runner_pid" \
    --expected-scenario "$id" --expected-profile "$profile" --expected-duration "$duration" \
    2>&1 | _marte_run_tee active_session.txt
bridge_codes=("${PIPESTATUS[@]}")
bridge_rc="${bridge_codes[0]}"
[ "${bridge_codes[1]}" -eq 0 ] || bridge_rc=3
wait "$runner_pid" || runner_rc=$?
# The completed runner is reaped by wait. Reuse the original I12 passive
# loopback port audit after the controller has closed its sockets.
closeout_ports='NOT_VERIFIED'
if PYTHONPATH="${suite%/suite}" python3 - <<'PY_CLOSEOUT_PORTS'
import h4_i12_reuse as h4
raise SystemExit(0 if h4.i12_tcp_and_udp_ports_clear() else 1)
PY_CLOSEOUT_PORTS
then
    closeout_ports='PASS'
fi
# Exact33 only: passive proof that no live private-session member remains
# except this launcher and its own audit helper. No signal or retry is sent.
closeout_session='NOT_APPLICABLE'
if { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
    closeout_session='NOT_VERIFIED'
    if PYTHONPATH="${suite%/suite}" python3 - "$$" <<'PY_CLOSEOUT_SESSION'
import os, sys
from types import SimpleNamespace
import h4_i12_reuse as h4
leader = int(sys.argv[1])
session = h4.i12_record_private_session(SimpleNamespace(pid=leader))
members = set(h4.i12_session_members(session))
raise SystemExit(0 if members == {leader, os.getpid()} else 1)
PY_CLOSEOUT_SESSION
    then
        closeout_session='PASS'
    fi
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
        elif [ "$marte_rc" = "124" ] && [ "$known_shutdown_count" -eq 0 ]; then
            # GNU timeout returns 124 after the planned deadline even when
            # MARTe2 handles SIGINT and closes cleanly. Keep the distinct
            # planned-timeout status; do not confuse it with known anomalies.
            shutdown_status="CLEAN_PLANNED_TIMEOUT"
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
# Independent verdicts: a deliberately forced scientific mismatch remains FAIL.
# A protocol ACK without observed effect/restoration does NOT produce ACTIVE proof.
active_status='NOT_EXECUTED'
if { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
    active_status='EXPERIMENTAL_NOT_QUALIFIED'
    if [ "$closeout_ports" != 'PASS' ] || [ "$closeout_session" != 'PASS' ]; then
        final='EXPERIMENTAL_CLOSEOUT_NOT_VERIFIED'
        reason='EXPERIMENTAL_PORT_OR_SESSION_CLOSEOUT_NOT_VERIFIED'
        final_rc=12
    elif [ "$runner_rc" -ne 0 ]; then
        final='EXPERIMENTAL_RUNNER_NOT_VERIFIED'
        reason='EXPERIMENTAL_RUNNER_FAILURE'
        final_rc=12
    elif [ "$bridge_rc" -eq 0 ]; then
        final='EXPERIMENTAL_ALL_33_OBSERVED_NOT_OFFICIAL_PASS'
        if [ "$mode" = '--experimental-domain' ]; then final='EXPERIMENTAL_MATRIX_CASE_OBSERVED_NOT_OFFICIAL_PASS'; fi
        reason='EXPLORATORY_EVIDENCE_NO_ACTIVE_QUALIFICATION'
        final_rc=10
    else
        final='EXPERIMENTAL_PARTIAL_OR_FAILED'
        reason='EXPLORATORY_CONTROLLER_INCOMPLETE_OR_FAILED'
        final_rc=12
    fi
elif [ "$mode" = '--active-private-once' ]; then
    if [ "$bridge_rc" -eq 0 ]; then
        active_status='OBSERVED_FORCE_AND_UNFORCE'
        if [ "$runner_rc" -eq 0 ] && [ "$debug_status" = 'PASS' ] &&
           [ "$unknown_runtime_count" -eq 0 ]; then
            final="ACTIVE_OBSERVED_SCIENTIFIC_${semantic}_SHUTDOWN_${shutdown_status}"
            reason='ACTIVE_SEPARATE_FROM_SCIENCE_AND_SHUTDOWN'
            case "$semantic" in
                PASS) final_rc=10 ;;
                FAIL) final_rc=11 ;;
                *) final_rc=13 ;;
            esac
        else
            final='ACTIVE_OBSERVED_RUNTIME_NOT_QUALIFIED'
            reason='RUNNER_OR_DEBUG_MARKERS_OR_UNKNOWN_RUNTIME_ERROR'
            final_rc=13
        fi
    else
        final='ACTIVE_NOT_VERIFIED'
        reason='ACTIVE_BRIDGE_FAILED_OR_UNVERIFIED'
        final_rc=12
    fi
else
    if [ "$bridge_rc" -ne 0 ]; then
        final='DISCOVERY_NOT_VERIFIED'
        reason='DISCOVERY_BRIDGE_FAILED_OR_UNVERIFIED'
        final_rc=12
    else
        case "$final" in
            PASS|FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY)
                final="DISCOVERY_ONLY_${final}" ;;
        esac
    fi
fi
# Service H4 markers are not FORCE/UNFORCE evidence, and retain their own label.

if [ "$debug_status" != "PASS" ] && [ "$final_rc" -eq 0 -o "$final_rc" -eq 10 ]; then
    final="INCONCLUSIVE"
    reason="DEBUG_IDLE_RUNTIME_NOT_DEMONSTRATED"
    final_rc=2
fi
{
    printf 'EXECUTION_MODE=%s\n' "$mode"
    printf 'ACTIVE_STATUS=%s\n' "$active_status"
    printf 'ACTIVE_COMMAND_EVIDENCE=active_session.txt\n'
    printf 'DEBUG_SERVICE_MARKERS_STATUS=%s\n' "$debug_status"
    printf 'DEBUG_SERVICE_MARKERS_RC=%s\n' "$debug_rc"
    printf 'DERIVED_CONFIG_SHA256=%s\n' "$derived_sha"
    printf 'SCENARIO_ID=%s\n' "$id"
    printf 'PROFILE=%s\n' "$profile"
    printf 'SOURCE_CONFIG_SHA256=%s\n' "$source_sha"
    printf 'RUN_DIR=%s\n' "$run_dir"
    printf 'RUNNER_RC=%s\n' "$runner_rc"
    printf 'RUNNER_REAPED=YES\n'
    printf 'CLOSEOUT_PORTS_CLEAR=%s\n' "$closeout_ports"
    if { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
        printf 'CLOSEOUT_PRIVATE_SESSION_CLEAR=%s\n' "$closeout_session"
    fi
    printf 'ACTIVE_CONTROLLER_RC=%s\n' "$bridge_rc"
    printf 'ACTIVE_EVIDENCE=active_session.txt\n'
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
# H3 finalizes only AFTER scientific validation AND ACTIVE evidence are closed.
if ! _marte_run_operation finalize; then
    printf 'Finalization failed, partial results preserved: %s\n' "$run_dir" >&2
    _marte_runner_close
    exit 3
fi
_marte_runner_close
printf 'RUN_DIR=%s\n' "$run_dir"
# The H3 manifest is now immutable. A private ACTIVE session receives exactly
# one additional S05 verdict bound to the digest of that manifest. The older
# FINAL_RESULT line is retained only as a diagnostic, not a second verdict.
if { [ "$mode" = '--experimental-exact-33' ] || [ "$mode" = '--experimental-domain' ]; }; then
    printf 'EXPERIMENTAL_RUN=YES\n'
    printf 'EXPERIMENTAL_RESULT=%s\n' "$final"
    printf 'NO_OFFICIAL_S05_ACTIVE_VERDICT=EXPERIMENTAL_NOT_QUALIFIED\n'
    printf 'EXPERIMENTAL_CONTROLLER_RC=%s\n' "$bridge_rc"
    exit "$final_rc"
fi
if [ "$mode" = '--active-private-once' ]; then
    python3 "$verdict" --run-dir "$run_dir" --publish
    verdict_rc=$?
    printf 'LEGACY_DIAGNOSTIC_RESULT=%s\n' "$final"
    exit "$verdict_rc"
fi
printf 'FINAL_RESULT=%s\n' "$final"
printf 'DEBUG_SERVICE_MARKERS_STATUS=%s\n' "$debug_status"
exit "$final_rc"
