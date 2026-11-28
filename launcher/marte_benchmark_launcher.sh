#!/usr/bin/env bash
set -u

LAUNCHER_DIR="$(
    cd "$(dirname "${BASH_SOURCE[0]}")" &&
    pwd
)"

print_usage() {
    printf "Usage:\n"
    printf "  %s\n" "$0"
    printf "  %s S01 [duration-seconds]\n" "$0"
    printf "  %s S02 [duration-seconds]\n" "$0"
    printf "  %s S03 [duration-seconds]\n" "$0"
    printf "\n"
    printf "Automatic dependencies:\n"
    printf "  S01: chain S00 -> S01; runs and validates S01.\n"
    printf "  S02: chain S00 -> S01 -> S02; runs and validates S02.\n"
    printf "  S03: chain S00 -> S01 -> S02 -> S03; validates the sentinels.\n"
}

# Help and library loading never source operational environment.
if [ "$#" -eq 1 ] && { [ "$1" = --help ] || [ "$1" = -h ]; }; then
    print_usage
    exit 0
fi
SUITE="$(cd -- "$LAUNCHER_DIR/.." && pwd -P)" || exit 2
_marte_launcher_own_suite="$SUITE"
if [ -n "${MARTE_BENCHMARK_SUITE_ROOT-}" ]; then
    _marte_alternative="$(python3 - "$MARTE_BENCHMARK_SUITE_ROOT" <<'PY_SUITE'
import os, re, sys
p=sys.argv[1]
if not p.startswith('/') or p=='/' or any(s in ('','.','..') or re.fullmatch(r'[A-Za-z0-9._ -]+',s,re.ASCII) is None for s in p[1:].split('/')):
    sys.exit(1)
try: print(os.path.realpath(p,strict=True))
except OSError: sys.exit(1)
PY_SUITE
)" || exit 2
    if [ "$_marte_alternative" != "$SUITE" ]; then
        [ "${S03H3_TEST_ONLY_OVERRIDE-}" = YES ] || exit 2
        python3 - "$_marte_alternative" <<'PY_COMPLETE_SUITE' || exit 2
from pathlib import Path
import sys
root=Path(sys.argv[1])
required=['launcher/marte_benchmark_launcher.sh', 'configurations/generated/S00/smoke_s0_core.marte', 'configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte', 'configurations/generated/S02/from_patcher/smoke_s2_binary_recording_from_s01.marte', 'configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte', 'patchers/configuration/build_s01_from_s00.sh', 'patchers/configuration/build_s02_from_s01.sh', 'patchers/configuration/build_s03_from_s02.sh', 'scenarios/S02_binary_recording/validate.sh', 'scenarios/S03_semantic_sentinels/validate.sh', 'scenarios/S03_semantic_sentinels/parse_s03_binary.py', 'common/marte_runner.sh', 'common/paths.sh', 'common/environment.sh', 'launcher/marte_benchmark_launcher_s03h1.sh', 'patchers/configuration/build_s03h1_from_s02.sh', 'scenarios/S03H1_execution_profiles/validate.sh', 'scenarios/S03H1_execution_profiles/verify_s03h1_config.py', 'scenarios/S03H1_execution_profiles/export_s03_csv.py', 'configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte', 'configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_diagnostic_from_s02.marte', 'launcher/marte_benchmark_launcher_s03h3.sh', 'patchers/configuration/build_s03h3_minimal_from_s03h1_test.sh', 'scenarios/S03H3_execution_profiles/validate.sh', 'scenarios/S03H3_execution_profiles/verify_s03h3_minimal_structure.py', 'configurations/generated/S03H3/from_patcher/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte', 'launcher/marte_benchmark_menu.sh']
for item in required:
    p=root/item
    try:
        if not p.is_file() or not p.resolve(strict=True).is_relative_to(root):
            raise ValueError(item)
    except (OSError,ValueError,RuntimeError):
        print('Incomplete or external alternate-suite entry: '+item,file=sys.stderr)
        sys.exit(1)
PY_COMPLETE_SUITE
        SUITE="$_marte_alternative"
    fi
fi
PATCHER_S01="$SUITE/patchers/configuration/build_s01_from_s00.sh"
PATCHER_S02="$SUITE/patchers/configuration/build_s02_from_s01.sh"
PATCHER_S03="${MARTE_S03_PATCHER_OVERRIDE:-$SUITE/patchers/configuration/build_s03_from_s02.sh}"
RUNNER="$SUITE/common/marte_runner.sh"
VALIDATOR_S01="$SUITE/scenarios/S01_timing_display/validate.sh"
VALIDATOR_S02="$SUITE/scenarios/S02_binary_recording/validate.sh"
VALIDATOR_S03="${MARTE_S03_VALIDATOR_OVERRIDE:-$SUITE/scenarios/S03_semantic_sentinels/validate.sh}"

S00_CONFIG="$SUITE/configurations/generated/S00/smoke_s0_core.marte"
S01_PATCHED_CONFIG="$SUITE/configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte"
S02_PATCHED_CONFIG="$SUITE/configurations/generated/S02/from_patcher/smoke_s2_binary_recording_from_s01.marte"
S03_PATCHED_CONFIG="${MARTE_S03_CONFIG_OVERRIDE:-$SUITE/configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte}"

# Paths are resolved lazily by _marte_launcher_load before an actual scenario.
CONSTANT_GAM_LIB_DIR=""
CONSTANT_GAM_LIB=""
_marte_launcher_load() {
    if [ "${_marte_launcher_loaded-}" = YES ]; then return 0; fi
    source "$SUITE/common/paths.sh" || return 2
    _marte_paths_check_s00 || return 50
    if [ -n "$MARTE2_COMPONENTS_ROOT" ]; then
        CONSTANT_GAM_LIB_DIR="$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM"
        CONSTANT_GAM_LIB="$CONSTANT_GAM_LIB_DIR/ConstantGAM.so"
    else
        CONSTANT_GAM_LIB_DIR=""
        CONSTANT_GAM_LIB=""
    fi
    local key current expected actual
    for key in MARTE_S03_PATCHER_OVERRIDE MARTE_S03_VALIDATOR_OVERRIDE MARTE_S03_CONFIG_OVERRIDE; do
        current="${!key-}"; [ -n "$current" ] || continue
        _marte_paths_f02 "$current" || return 2
        actual="$(_marte_paths_resolve "$current")" || return 2
        case "$key" in
            MARTE_S03_PATCHER_OVERRIDE) expected="$SUITE/patchers/configuration/build_s03_from_s02.sh" ;;
            MARTE_S03_VALIDATOR_OVERRIDE) expected="$SUITE/scenarios/S03_semantic_sentinels/validate.sh" ;;
            MARTE_S03_CONFIG_OVERRIDE) expected="$SUITE/configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte" ;;
        esac
        if [ "$actual" != "$(_marte_paths_resolve "$expected")" ]; then
            [ "${S03H3_TEST_ONLY_OVERRIDE-}" = YES ] || return 2
        else
            # An alias of the ordinary file is not a replacement. Execute the
            # canonical component so its own BASH_SOURCE stays in this suite.
            case "$key" in
                MARTE_S03_PATCHER_OVERRIDE) PATCHER_S03="$expected" ;;
                MARTE_S03_VALIDATOR_OVERRIDE) VALIDATOR_S03="$expected" ;;
                MARTE_S03_CONFIG_OVERRIDE) S03_PATCHED_CONFIG="$expected" ;;
            esac
        fi
    done
    source "$RUNNER" || return 30
    _marte_launcher_loaded=YES
}
_marte_launcher_runner() {
    _marte_runner_prepare "$@"
    local rc=$?
    if [ "$rc" -ne 0 ]; then
        RUNNER_RC="$rc"; printf 'FINAL RESULT: FAIL_RUNNER\n'; return 61
    fi
    _marte_expected_run="$RUN_DIR"
    CAPTURE="/proc/self/fd/$_marte_run_fd/.launcher_capture"
    _marte_capture_id=""
    ( _marte_runner_execute ) 2>&1 | _marte_run_tee .launcher_capture
    RUNNER_CODES=("${PIPESTATUS[@]}")
    RUNNER_RC="${RUNNER_CODES[0]}"; CAPTURE_TEE_RC="${RUNNER_CODES[1]}"
    if [ "$CAPTURE_TEE_RC" -eq 0 ]; then
        _marte_capture_id="$(_marte_run_operation fileid .launcher_capture)" || return 62
    fi
    return 0
}

_marte_capture_report() {
    _marte_run_operation check || return 1
    python3 - "$_marte_run_fd" "$_marte_capture_id" <<'PY_L4_CAPTURE'
import os, stat, sys
try:
    run_fd=int(sys.argv[1]); expected=sys.argv[2]
    fd=os.open('.launcher_capture',os.O_RDONLY | os.O_NOFOLLOW,dir_fd=run_fd)
    with os.fdopen(fd,'r',encoding='utf-8',errors='surrogateescape',newline='\n') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or str(info.st_dev)+':'+str(info.st_ino)!=expected:
            raise ValueError('Private capture changed; preserved')
        lines=[line[len('RUN_DIR='):].rstrip('\n') for line in stream if line.startswith('RUN_DIR=')]
        after=os.fstat(stream.fileno())
        named=os.stat('.launcher_capture',dir_fd=run_fd,follow_symlinks=False)
        if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) or (named.st_dev,named.st_ino)!=(info.st_dev,info.st_ino):
            raise ValueError('Private capture changed while reading; preserved')
        if lines and any(char in lines[-1] for char in ('\r', '\x00')):
            raise ValueError('Invalid control byte in reported RUN_DIR')
        if lines: print(lines[-1])
except (OSError,ValueError,UnicodeError) as error:
    print('ERROR: '+str(error),file=sys.stderr);sys.exit(1)
PY_L4_CAPTURE
}

_marte_capture_cleanup() {
    [ -z "${_marte_capture_id-}" ] || {
        _marte_run_operation discard .launcher_capture "$_marte_capture_id" || {
            printf 'ERROR: Private capture could not be safely removed; partial run preserved: %s\n' "$RUN_DIR" >&2
            return 1
        }
        _marte_capture_id=""
    }
}
_marte_launcher_accept_run() {
    [ "$1" = "$_marte_expected_run" ] || {
        printf 'ERROR: Rejected reported RUN_DIR; expected the owned new run: %s\n' "$_marte_expected_run" >&2
        return 64
    }
    _marte_run_operation check || return 64
    case "${RUN_DIR##*/}" in *_launcher) ;; *) return 64 ;; esac
}
EXPECTED_S00_SHA256="49a9b48595aab88cd8fd11d1e58ace4ab11d7d0a649e9b143bdc25c8866253d5"
EXPECTED_S01_SHA256="1513e1ca72eba56d53079ac7328908f12ddc72772456e2d75bcbacb6465d2427"
EXPECTED_S02_SHA256="8ecc8ba55e46e9f6fb8f304404d4070ff4c2ea5b9c783a69113bc08b457859d1"
EXPECTED_S03_SHA256="0f8916735ff67a9be2b167b52f147687fe131a063f410a81bfbf3bf9ff65f1e4"

DEFAULT_DURATION_SECONDS="8"

S00_STATUS="NOT_CHECKED"
S01_STATUS="NOT_CHECKED"
S02_STATUS="NOT_CHECKED"
S03_STATUS="NOT_CHECKED"
S01_PATCHER_RC="NOT_RUN"
S02_PATCHER_RC="NOT_RUN"
S03_PATCHER_RC="NOT_RUN"


fail() {
    code="$1"
    shift
    printf "ERROR: %s\n" "$*" >&2
    exit "$code"
}

check_executable() {
    file="$1"
    description="$2"

    if [ ! -x "$file" ]; then
        fail 30 "$description missing or not executable: $file"
    fi
}

validate_duration() {
    duration="$1"

    case "$duration" in
        *[!0-9]*|"")
            printf "ERROR: invalid duration: %s\n" "$duration" >&2
            return 1
            ;;
    esac

    if [ "$duration" -le 0 ]; then
        printf "ERROR: duration must be greater than zero.\n" >&2
        return 1
    fi

    return 0
}

verify_file_hash() {
    file="$1"
    expected_hash="$2"
    description="$3"

    if [ ! -f "$file" ]; then
        printf "ERROR: %s missing: %s\n" "$description" "$file" >&2
        return 1
    fi

    actual_hash="$(sha256sum -- "$file" | awk '{print $1}')"

    if [ "$actual_hash" != "$expected_hash" ]; then
        printf "ERROR: unexpected hash for %s.\n" "$description" >&2
        printf "Expected: %s\n" "$expected_hash" >&2
        printf "Actual:  %s\n" "$actual_hash" >&2
        printf "File:    %s\n" "$file" >&2
        return 1
    fi

    printf "%s ready: %s\n" "$description" "$file"
    printf "SHA-256: %s\n" "$actual_hash"
    return 0
}

ensure_s00() {
    _marte_paths_check_s00 || return 50
    printf "\n============================================================\n"
    printf "DEPENDENCY S00 - BASE CONFIGURATION\n"
    printf "============================================================\n"

    if ! verify_file_hash \
        "$S00_CONFIG" \
        "$EXPECTED_S00_SHA256" \
        "S00 configuration"
    then
        S00_STATUS="FAILED"
        return 50
    fi

    S00_STATUS="READY"
    return 0
}

ensure_s01() {
    ensure_s00
    dependency_rc=$?

    if [ "$dependency_rc" -ne 0 ]; then
        return "$dependency_rc"
    fi

    printf "\n============================================================\n"
    printf "DEPENDENCY S01 - PATCH S00 -> S01\n"
    printf "============================================================\n"

    check_executable "$PATCHER_S01" "Patcher S01"

    timeout 10s "$PATCHER_S01"
    S01_PATCHER_RC=$?

    printf "S01 patcher code: %s\n" "$S01_PATCHER_RC"

    if [ "$S01_PATCHER_RC" -ne 0 ]; then
        S01_STATUS="FAILED"
        return 51
    fi

    if ! verify_file_hash \
        "$S01_PATCHED_CONFIG" \
        "$EXPECTED_S01_SHA256" \
        "S01 configuration"
    then
        S01_STATUS="FAILED"
        return 52
    fi

    S01_STATUS="READY"
    return 0
}

ensure_s02() {
    ensure_s01
    dependency_rc=$?

    if [ "$dependency_rc" -ne 0 ]; then
        return "$dependency_rc"
    fi

    printf "\n============================================================\n"
    printf "DEPENDENCY S02 - PATCH S01 -> S02\n"
    printf "============================================================\n"

    check_executable "$PATCHER_S02" "Patcher S02"

    timeout 10s "$PATCHER_S02"
    S02_PATCHER_RC=$?

    printf "S02 patcher code: %s\n" "$S02_PATCHER_RC"

    if [ "$S02_PATCHER_RC" -ne 0 ]; then
        S02_STATUS="FAILED"
        return 53
    fi

    if ! verify_file_hash \
        "$S02_PATCHED_CONFIG" \
        "$EXPECTED_S02_SHA256" \
        "S02 configuration"
    then
        S02_STATUS="FAILED"
        return 54
    fi

    S02_STATUS="READY"
    return 0
}

ensure_s03() {
    ensure_s02
    dependency_rc=$?

    if [ "$dependency_rc" -ne 0 ]; then
        return "$dependency_rc"
    fi

    printf "\n============================================================\n"
    printf "DEPENDENCY S03 - PATCH S02 -> S03\n"
    printf "============================================================\n"

    check_executable "$PATCHER_S03" "Patcher S03"
    check_executable "$VALIDATOR_S03" "S03 validator"

    if [ ! -f "$CONSTANT_GAM_LIB" ]; then
        printf "ERROR: ConstantGAM library missing: %s\n" "$CONSTANT_GAM_LIB" >&2
        S03_STATUS="FAILED"
        return 55
    fi

    case ":${LD_LIBRARY_PATH-}:" in
        *":${CONSTANT_GAM_LIB_DIR}:"*)
            ;;
        *)
            if [ -n "${LD_LIBRARY_PATH-}" ]; then
                LD_LIBRARY_PATH="${CONSTANT_GAM_LIB_DIR}:${LD_LIBRARY_PATH}"
            else
                LD_LIBRARY_PATH="$CONSTANT_GAM_LIB_DIR"
            fi
            ;;
    esac
    export LD_LIBRARY_PATH

    timeout 10s "$PATCHER_S03" "$S02_PATCHED_CONFIG" "$S03_PATCHED_CONFIG"
    S03_PATCHER_RC=$?

    printf "S03 patcher code: %s\n" "$S03_PATCHER_RC"

    if [ "$S03_PATCHER_RC" -ne 0 ]; then
        S03_STATUS="FAILED"
        return 56
    fi

    if ! verify_file_hash \
        "$S03_PATCHED_CONFIG" \
        "$EXPECTED_S03_SHA256" \
        "S03 configuration"
    then
        S03_STATUS="FAILED"
        return 57
    fi

    S03_STATUS="READY"
    return 0
}

# ------------------------------------------------------------------
# S02-H2 - contract-based reading of validation.txt
# ------------------------------------------------------------------
#
# parse_validation_field <field-name> <file>
#
# Requires EXACTLY one "NAME=VALUE" line in the specified file.
# The allowed value is an uppercase token [A-Z][A-Z0-9_]*.
#
# Sets:
#   PARSED_FIELD_VALUE  extracted value, or empty string
#   PARSED_FIELD_ERROR  MISSING | DUPLICATED | MALFORMED | NO_FILE, or empty
#
# Returns 0 if and only if the field is present exactly once and correctly formatted.
parse_validation_field() {
    field_name="$1"
    field_file="$2"

    PARSED_FIELD_VALUE=""
    PARSED_FIELD_ERROR=""

    if [ ! -f "$field_file" ]; then
        PARSED_FIELD_ERROR="NO_FILE"
        return 1
    fi

    field_occurrences="$(grep -c -- "^${field_name}=" "$field_file" || true)"

    if [ -z "$field_occurrences" ]; then
        field_occurrences=0
    fi

    if [ "$field_occurrences" -eq 0 ]; then
        PARSED_FIELD_ERROR="MISSING"
        return 1
    fi

    if [ "$field_occurrences" -gt 1 ]; then
        PARSED_FIELD_ERROR="DUPLICATED"
        return 1
    fi

    field_value="$(
        grep -- "^${field_name}=" "$field_file" |
        head -n 1 |
        cut -d '=' -f 2- |
        tr -d '\r'
    )"

    case "$field_value" in
        ""|*[!A-Z0-9_]*)
            PARSED_FIELD_ERROR="MALFORMED"
            return 1
            ;;
    esac

    case "$field_value" in
        [A-Z]*)
            ;;
        *)
            PARSED_FIELD_ERROR="MALFORMED"
            return 1
            ;;
    esac

    PARSED_FIELD_VALUE="$field_value"
    return 0
}

# ------------------------------------------------------------------
# classify_run <validator-rc> <tee-rc> <validation-file> <timing-contract>
#
# timing_contract:
#   required        scenario MUST expose FUNCTIONAL_STATUS and TIMING_STATUS
#   not_applicable  scenario has no timing status (S01 behavior)
#
# Sets:
#   FUNCTIONAL_RESULT        historical result based on the validator exit code
#   PARSED_FUNCTIONAL_STATUS
#   PARSED_TIMING_STATUS
#   MEASUREMENT_ELIGIBILITY  YES | NO | UNKNOWN | NOT_APPLICABLE
#   BLOCK_REASON             NONE or reason for blocking
#   FINAL_RESULT
#   FINAL_RC
# ------------------------------------------------------------------
classify_run() {
    classify_validator_rc="$1"
    classify_tee_rc="$2"
    classify_validation_file="$3"
    classify_timing_contract="$4"

    PARSED_FUNCTIONAL_STATUS="NOT_APPLICABLE"
    PARSED_TIMING_STATUS="NOT_APPLICABLE"
    MEASUREMENT_ELIGIBILITY="NOT_APPLICABLE"
    BLOCK_REASON="NONE"

    # --- Timing contract: fail closed on unknown tokens (H2-04) ---
    case "$classify_timing_contract" in
        required|not_applicable)
            ;;
        *)
            FUNCTIONAL_RESULT="NOT_EVALUATED"
            PARSED_FUNCTIONAL_STATUS="NOT_EVALUATED"
            PARSED_TIMING_STATUS="NOT_EVALUATED"
            MEASUREMENT_ELIGIBILITY="NO"
            BLOCK_REASON="TIMING_CONTRACT_UNRECOGNISED_$classify_timing_contract"
            FINAL_RESULT="INVALID_TIMING_CONTRACT"
            FINAL_RC=24
            return 0
            ;;
    esac

    # --- validation.txt absent: parsing is impossible ---
    if [ "$classify_tee_rc" -ne 0 ]; then
        FUNCTIONAL_RESULT="FAIL_VALIDATION_LOG"
        FINAL_RESULT="FAIL_VALIDATION_LOG"
        PARSED_FUNCTIONAL_STATUS="NOT_EVALUATED"
        PARSED_TIMING_STATUS="NOT_EVALUATED"
        MEASUREMENT_ELIGIBILITY="NO"
        BLOCK_REASON="VALIDATION_LOG_NOT_WRITTEN"
        FINAL_RC=67
        return 0
    fi

    # --- Historical functional result from the validator exit code ---
    case "$classify_validator_rc" in
        0)
            FUNCTIONAL_RESULT="PASS"
            FINAL_RC=0
            FUNCTIONAL_ESTABLISHED=1
            ;;
        10)
            FUNCTIONAL_RESULT="PASS_WITH_KNOWN_SHUTDOWN_ANOMALY"
            FINAL_RC=10
            FUNCTIONAL_ESTABLISHED=1
            ;;
        11)
            FUNCTIONAL_RESULT="PASS_WITH_UNCLASSIFIED_SHUTDOWN_ANOMALY"
            FINAL_RC=11
            FUNCTIONAL_ESTABLISHED=1
            ;;
        20|21)
            FUNCTIONAL_RESULT="INCONCLUSIVE"
            FINAL_RC=20
            FUNCTIONAL_ESTABLISHED=0
            ;;
        *)
            FUNCTIONAL_RESULT="FAIL_VALIDATOR"
            FINAL_RC=68
            FUNCTIONAL_ESTABLISHED=0
            ;;
    esac

    FINAL_RESULT="$FUNCTIONAL_RESULT"

    if [ "$classify_timing_contract" = "not_applicable" ]; then
        return 0
    fi

    # ------------------------------------------------------------------
    # Required timing contract.
    #
    # H2-01: parsing is ALWAYS attempted when validation output capture
    # succeeded, regardless of the validator exit code. The
    # H1 validator emits FUNCTIONAL_STATUS and TIMING_STATUS even before
    # exiting with 20; hiding them would incorrectly propagate the status.
    #
    # The validator exit code still determines numerical precedence:
    # 20 remains 20, 68 remains 68. Parsing enriches the summary;
    # it does not rewrite a previously issued functional verdict.
    # ------------------------------------------------------------------

    CLASSIFY_PARSE_ERROR="NONE"

    if parse_validation_field "FUNCTIONAL_STATUS" "$classify_validation_file"; then
        PARSED_FUNCTIONAL_STATUS="$PARSED_FIELD_VALUE"
    else
        PARSED_FUNCTIONAL_STATUS="PARSE_ERROR_$PARSED_FIELD_ERROR"
        CLASSIFY_PARSE_ERROR="FUNCTIONAL_STATUS_$PARSED_FIELD_ERROR"
    fi

    if parse_validation_field "TIMING_STATUS" "$classify_validation_file"; then
        PARSED_TIMING_STATUS="$PARSED_FIELD_VALUE"
    else
        PARSED_TIMING_STATUS="PARSE_ERROR_$PARSED_FIELD_ERROR"
        if [ "$CLASSIFY_PARSE_ERROR" = "NONE" ]; then
            CLASSIFY_PARSE_ERROR="TIMING_STATUS_$PARSED_FIELD_ERROR"
        fi
    fi

    # --- No run is eligible for performance measurements ---
    MEASUREMENT_ELIGIBILITY="NO"

    if [ "$CLASSIFY_PARSE_ERROR" != "NONE" ]; then
        BLOCK_REASON="$CLASSIFY_PARSE_ERROR"

        if [ "$FUNCTIONAL_ESTABLISHED" -eq 1 ]; then
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
        fi

        return 0
    fi

    if [ "$FUNCTIONAL_ESTABLISHED" -eq 0 ]; then
        # Exit 20/21/other: the functional verdict takes precedence, but
        # any fields actually present are still reported.
        if [ "$PARSED_FUNCTIONAL_STATUS" = "PASS" ]; then
            BLOCK_REASON="FUNCTIONAL_STATUS_CONFLICT_WITH_EXIT_CODE"
        else
            BLOCK_REASON="FUNCTIONAL_STATUS_NOT_PASS"
        fi
        return 0
    fi

    if [ "$PARSED_FUNCTIONAL_STATUS" != "PASS" ]; then
        BLOCK_REASON="FUNCTIONAL_STATUS_NOT_PASS"
        FINAL_RESULT="FUNCTIONAL_STATUS_CONFLICT"
        FINAL_RC=23
        return 0
    fi

    case "$PARSED_TIMING_STATUS" in
        NOT_VALID_*)
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            FINAL_RESULT="FUNCTIONAL_PASS_TIMING_NOT_VALID"
            FINAL_RC=12
            ;;
        UNASSESSED_*)
            MEASUREMENT_ELIGIBILITY="UNKNOWN"
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            FINAL_RESULT="FUNCTIONAL_PASS_TIMING_UNASSESSED"
            FINAL_RC=13
            ;;
        VALID)
            # H2-05: the installed H1 vocabulary does not emit VALID and the
            # complete PERFORMANCE MEASUREMENT GATE does not yet exist.
            # H2 alone never grants performance-measurement eligibility.
            BLOCK_REASON="TIMING_STATUS_VALID_NOT_YET_CONTRACTED"
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
            ;;
        *)
            BLOCK_REASON="TIMING_STATUS_UNRECOGNISED_$PARSED_TIMING_STATUS"
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
            ;;
    esac

    return 0
}

# ------------------------------------------------------------------
# S03 - separate functional, semantic and timing contracts.
#
# Candidate exit codes (not installed):
#   14  functional and semantic PASS, invalid timing
#   15  functional and semantic PASS, timing not assessed
#   20  inconclusive validator or missing input
#   22  uninterpretable S03 contract / unauthorized VALID timing
#   23  conflicting FUNCTIONAL_STATUS
#   25  conflicting SEMANTIC_STATUS
#   67  validation.txt not written
#   68  unrecognized validator exit code
#   69  launcher_summary.txt not written
# ------------------------------------------------------------------
classify_s03_run() {
    classify_validator_rc="$1"
    classify_tee_rc="$2"
    classify_validation_file="$3"

    PARSED_FUNCTIONAL_STATUS="NOT_EVALUATED"
    PARSED_SEMANTIC_STATUS="NOT_EVALUATED"
    PARSED_TIMING_STATUS="NOT_EVALUATED"
    PARSED_VALIDATOR_ELIGIBILITY="NOT_EVALUATED"
    MEASUREMENT_ELIGIBILITY="NO"
    BLOCK_REASON="NONE"

    if [ "$classify_tee_rc" -ne 0 ]; then
        FUNCTIONAL_RESULT="FAIL_VALIDATION_LOG"
        FINAL_RESULT="FAIL_VALIDATION_LOG"
        BLOCK_REASON="VALIDATION_LOG_NOT_WRITTEN"
        FINAL_RC=67
        return 0
    fi

    case "$classify_validator_rc" in
        0)
            FUNCTIONAL_RESULT="PASS"
            FUNCTIONAL_ESTABLISHED=1
            FINAL_RC=0
            ;;
        10)
            FUNCTIONAL_RESULT="PASS_WITH_KNOWN_SHUTDOWN_ANOMALY"
            FUNCTIONAL_ESTABLISHED=1
            FINAL_RC=10
            ;;
        11)
            FUNCTIONAL_RESULT="PASS_WITH_UNCLASSIFIED_SHUTDOWN_ANOMALY"
            FUNCTIONAL_ESTABLISHED=1
            FINAL_RC=11
            ;;
        20|21)
            FUNCTIONAL_RESULT="INCONCLUSIVE"
            FUNCTIONAL_ESTABLISHED=0
            FINAL_RC=20
            ;;
        *)
            FUNCTIONAL_RESULT="FAIL_VALIDATOR"
            FUNCTIONAL_ESTABLISHED=0
            FINAL_RC=68
            ;;
    esac
    FINAL_RESULT="$FUNCTIONAL_RESULT"

    S03_PARSE_ERROR="NONE"
    for field_name in \
        FUNCTIONAL_STATUS \
        SEMANTIC_STATUS \
        TIMING_STATUS \
        MEASUREMENT_ELIGIBILITY
    do
        if parse_validation_field "$field_name" "$classify_validation_file"; then
            case "$field_name" in
                FUNCTIONAL_STATUS)
                    PARSED_FUNCTIONAL_STATUS="$PARSED_FIELD_VALUE"
                    ;;
                SEMANTIC_STATUS)
                    PARSED_SEMANTIC_STATUS="$PARSED_FIELD_VALUE"
                    ;;
                TIMING_STATUS)
                    PARSED_TIMING_STATUS="$PARSED_FIELD_VALUE"
                    ;;
                MEASUREMENT_ELIGIBILITY)
                    PARSED_VALIDATOR_ELIGIBILITY="$PARSED_FIELD_VALUE"
                    ;;
            esac
        else
            case "$field_name" in
                FUNCTIONAL_STATUS)
                    PARSED_FUNCTIONAL_STATUS="PARSE_ERROR_$PARSED_FIELD_ERROR"
                    ;;
                SEMANTIC_STATUS)
                    PARSED_SEMANTIC_STATUS="PARSE_ERROR_$PARSED_FIELD_ERROR"
                    ;;
                TIMING_STATUS)
                    PARSED_TIMING_STATUS="PARSE_ERROR_$PARSED_FIELD_ERROR"
                    ;;
                MEASUREMENT_ELIGIBILITY)
                    PARSED_VALIDATOR_ELIGIBILITY="PARSE_ERROR_$PARSED_FIELD_ERROR"
                    ;;
            esac
            if [ "$S03_PARSE_ERROR" = "NONE" ]; then
                S03_PARSE_ERROR="${field_name}_$PARSED_FIELD_ERROR"
            fi
        fi
    done

    if [ "$S03_PARSE_ERROR" != "NONE" ]; then
        BLOCK_REASON="$S03_PARSE_ERROR"
        FINAL_RESULT="INCONCLUSIVE_S03_CONTRACT"
        if [ "$FUNCTIONAL_ESTABLISHED" -eq 1 ]; then
            FINAL_RC=22
        fi
        return 0
    fi

    case "$PARSED_FUNCTIONAL_STATUS" in
        PASS|NOT_DEMONSTRATED)
            ;;
        *)
            BLOCK_REASON="FUNCTIONAL_STATUS_UNRECOGNISED_$PARSED_FUNCTIONAL_STATUS"
            FINAL_RESULT="INCONCLUSIVE_S03_CONTRACT"
            FINAL_RC=22
            return 0
            ;;
    esac

    case "$PARSED_SEMANTIC_STATUS" in
        PASS|FAIL|NOT_DEMONSTRATED)
            ;;
        *)
            BLOCK_REASON="SEMANTIC_STATUS_UNRECOGNISED_$PARSED_SEMANTIC_STATUS"
            FINAL_RESULT="INCONCLUSIVE_S03_CONTRACT"
            FINAL_RC=22
            return 0
            ;;
    esac

    if [ "$PARSED_VALIDATOR_ELIGIBILITY" != "NO" ]; then
        BLOCK_REASON="ELIGIBILITY_CONTRACT_VIOLATION_$PARSED_VALIDATOR_ELIGIBILITY"
        FINAL_RESULT="INCONCLUSIVE_S03_CONTRACT"
        FINAL_RC=22
        return 0
    fi

    if [ "$FUNCTIONAL_ESTABLISHED" -eq 0 ]; then
        if [ "$PARSED_FUNCTIONAL_STATUS" != "PASS" ]; then
            BLOCK_REASON="FUNCTIONAL_STATUS_NOT_PASS"
        elif [ "$PARSED_SEMANTIC_STATUS" != "PASS" ]; then
            BLOCK_REASON="SEMANTIC_STATUS_$PARSED_SEMANTIC_STATUS"
        else
            BLOCK_REASON="VALIDATOR_EXIT_NOT_PASS"
        fi
        FINAL_RESULT="S03_VALIDATION_INCONCLUSIVE"
        return 0
    fi

    if [ "$PARSED_FUNCTIONAL_STATUS" != "PASS" ]; then
        BLOCK_REASON="FUNCTIONAL_STATUS_CONFLICT_WITH_EXIT_CODE"
        FINAL_RESULT="FUNCTIONAL_STATUS_CONFLICT"
        FINAL_RC=23
        return 0
    fi

    if [ "$PARSED_SEMANTIC_STATUS" != "PASS" ]; then
        BLOCK_REASON="SEMANTIC_STATUS_CONFLICT_$PARSED_SEMANTIC_STATUS"
        FINAL_RESULT="SEMANTIC_STATUS_CONFLICT"
        FINAL_RC=25
        return 0
    fi

    case "$PARSED_TIMING_STATUS" in
        NOT_VALID_*)
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            FINAL_RESULT="FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID"
            FINAL_RC=14
            ;;
        UNASSESSED_*)
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            FINAL_RESULT="FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_UNASSESSED"
            FINAL_RC=15
            ;;
        VALID)
            BLOCK_REASON="TIMING_STATUS_VALID_NOT_YET_CONTRACTED"
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
            ;;
        NOT_EVALUATED)
            BLOCK_REASON="TIMING_STATUS_NOT_EVALUATED"
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
            ;;
        *)
            BLOCK_REASON="TIMING_STATUS_UNRECOGNISED_$PARSED_TIMING_STATUS"
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            FINAL_RC=22
            ;;
    esac

    return 0
}

emit_s03_summary() {
    summary_destination="$1"

    {
        printf "============================================================\n"
        printf "S03 CANDIDATE LAUNCHER SUMMARY\n"
        printf "============================================================\n"
        printf "Scenario: S03\n"
        printf "Duration: %s seconds\n" "${duration:-NOT_AVAILABLE}"
        printf "Dependency chain: S00 -> S01 -> S02 -> S03\n"
        printf "S00 status: %s\n" "$S00_STATUS"
        printf "S01 status: %s\n" "$S01_STATUS"
        printf "S02 status: %s\n" "$S02_STATUS"
        printf "S03 status: %s\n" "$S03_STATUS"
        printf "S01 patcher code: %s\n" "$S01_PATCHER_RC"
        printf "S02 patcher code: %s\n" "$S02_PATCHER_RC"
        printf "S03 patcher code: %s\n" "$S03_PATCHER_RC"
        printf "Configuration: %s\n" "${S03_PATCHED_CONFIG:-NOT_AVAILABLE}"
        printf "Run directory: %s\n" "${RUN_DIR:-NOT_AVAILABLE}"
        printf "Run log: %s\n" "${RUN_LOG:-NOT_AVAILABLE}"
        printf "Validation: %s\n" "${VALIDATION_LOG:-NOT_AVAILABLE}"
        printf "Runner code: %s\n" "${RUNNER_RC:-NOT_AVAILABLE}"
        printf "Validator code: %s\n" "${VALIDATOR_RC:-NOT_AVAILABLE}"
        printf "Historical validator result: %s\n" "${FUNCTIONAL_RESULT:-NOT_AVAILABLE}"
        printf "FUNCTIONAL_STATUS=%s\n" "$PARSED_FUNCTIONAL_STATUS"
        printf "SEMANTIC_STATUS=%s\n" "$PARSED_SEMANTIC_STATUS"
        printf "TIMING_STATUS=%s\n" "$PARSED_TIMING_STATUS"
        printf "MEASUREMENT_ELIGIBILITY=%s\n" "$MEASUREMENT_ELIGIBILITY"
        printf "BLOCK_REASON=%s\n" "$BLOCK_REASON"
        printf "FINAL_RESULT=%s\n" "$FINAL_RESULT"
        printf "FINAL_RC=%s\n" "$FINAL_RC"
    } | _marte_run_tee launcher_summary.txt

    summary_codes=("${PIPESTATUS[@]}")
    if [ "${summary_codes[1]}" -ne 0 ]; then
        return 69
    fi
    return 0
}


run_prepared_s03() {
    duration="$1"

    check_executable "$RUNNER" "Common runner"
    check_executable "$VALIDATOR_S03" "S03 validator"

    trap '_marte_capture_cleanup; _marte_runner_close' EXIT HUP INT TERM

    printf "\n============================================================\n"
    printf "COMMON RUNNER EXECUTION - S03\n"
    printf "============================================================\n"

    _marte_launcher_runner "S03_launcher" "$S03_PATCHED_CONFIG" "State1" "$duration" || return $?

    if [ "$RUNNER_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_RUNNER\n"
        return 61
    fi
    if [ "$CAPTURE_TEE_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_LAUNCHER_LOG\n"
        return 62
    fi

    local reported_run
    reported_run="$(_marte_capture_report)" || return 64
    if [ -z "$reported_run" ]; then
        printf "ERROR: RUN_DIR not found.\n" >&2
        return 63
    fi
    _marte_launcher_accept_run "$reported_run" || return $?
    RUN_LOG="$RUN_DIR/run.log"
    VALIDATION_LOG="$RUN_DIR/validation.txt"
    LAUNCHER_SUMMARY="$RUN_DIR/launcher_summary.txt"

    if [ ! -f "$RUN_LOG" ]; then
        printf "ERROR: run.log missing: %s\n" "$RUN_LOG" >&2
        return 65
    fi

    printf "\n============================================================\n"
    printf "S03 VALIDATION\n"
    printf "============================================================\n"

    timeout 20s "$VALIDATOR_S03" "$RUN_DIR" 2>&1 | _marte_run_tee validation.txt
    VALIDATION_CODES=("${PIPESTATUS[@]}")
    VALIDATOR_RC="${VALIDATION_CODES[0]}"
    VALIDATION_TEE_RC="${VALIDATION_CODES[1]}"

    classify_s03_run "$VALIDATOR_RC" "$VALIDATION_TEE_RC" "$VALIDATION_LOG"

    if ! emit_s03_summary "$LAUNCHER_SUMMARY"; then
        FINAL_RESULT="FAIL_LAUNCHER_SUMMARY"
        FINAL_RC=69
        printf "ERROR: S03 launcher summary not written: %s\n" \
            "$LAUNCHER_SUMMARY" >&2
    fi

    if ! _marte_capture_cleanup || ! _marte_run_operation finalize; then
        printf "ERROR: Run not finalized; partial outputs preserved.\n" >&2
        _marte_runner_close
        return 73
    fi
    _marte_runner_close
    printf "\nFINAL RESULT: %s\n" "$FINAL_RESULT"
    printf "Summary: %s\n" "$LAUNCHER_SUMMARY"

    trap - EXIT HUP INT TERM
    return "$FINAL_RC"
}

run_prepared_scenario() {
    scenario_name="$1"
    scenario_id="$2"
    config_file="$3"
    validator="$4"
    validator_input_mode="$5"
    duration="$6"
    dependency_chain="$7"
    timing_contract="$8"

    check_executable "$RUNNER" "Common runner"
    check_executable "$validator" "Validatore $scenario_name"

    trap '_marte_capture_cleanup; _marte_runner_close' EXIT HUP INT TERM

    printf "\n============================================================\n"
    printf "COMMON RUNNER EXECUTION - %s\n" "$scenario_name"
    printf "============================================================\n"

    _marte_launcher_runner "${scenario_id}_launcher" "$config_file" "State1" "$duration" || return $?

    printf "\nCommon runner code: %s\n" "$RUNNER_RC"
    printf "Launcher tee code:  %s\n" "$CAPTURE_TEE_RC"

    if [ "$RUNNER_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_RUNNER\n"
        return 61
    fi

    if [ "$CAPTURE_TEE_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_LAUNCHER_LOG\n"
        return 62
    fi

    local reported_run
    reported_run="$(_marte_capture_report)" || return 64

    if [ -z "$reported_run" ]; then
        printf "ERROR: RUN_DIR not found.\n" >&2
        return 63
    fi

    _marte_launcher_accept_run "$reported_run" || return $?
    RUN_LOG="$RUN_DIR/run.log"
    VALIDATION_LOG="$RUN_DIR/validation.txt"
    LAUNCHER_SUMMARY="$RUN_DIR/launcher_summary.txt"

    if [ ! -f "$RUN_LOG" ]; then
        printf "ERROR: run.log missing: %s\n" "$RUN_LOG" >&2
        return 65
    fi

    case "$validator_input_mode" in
        run_log)
            VALIDATOR_INPUT="$RUN_LOG"
            ;;
        run_dir)
            VALIDATOR_INPUT="$RUN_DIR"
            ;;
        *)
            printf "ERROR: unknown validator input mode: %s\n" \
                "$validator_input_mode" >&2
            return 66
            ;;
    esac

    printf "\n============================================================\n"
    printf "%s VALIDATION\n" "$scenario_name"
    printf "============================================================\n"

    timeout 15s "$validator" "$VALIDATOR_INPUT" 2>&1 |
        _marte_run_tee validation.txt

    VALIDATION_CODES=("${PIPESTATUS[@]}")
    VALIDATOR_RC="${VALIDATION_CODES[0]}"
    VALIDATION_TEE_RC="${VALIDATION_CODES[1]}"

    classify_run \
        "$VALIDATOR_RC" \
        "$VALIDATION_TEE_RC" \
        "$VALIDATION_LOG" \
        "$timing_contract"

    {
        printf "============================================================\n"
        printf "LAUNCHER SUMMARY\n"
        printf "============================================================\n"
        printf "Scenario:                 %s\n" "$scenario_name"
        printf "Duration:                   %s seconds\n" "$duration"
        printf "Dependency chain:        %s\n" "$dependency_chain"
        printf "S00 status:                %s\n" "$S00_STATUS"
        printf "S01 status:                %s\n" "$S01_STATUS"
        printf "S02 status:                %s\n" "$S02_STATUS"
        printf "S01 patcher code:       %s\n" "$S01_PATCHER_RC"
        printf "S02 patcher code:       %s\n" "$S02_PATCHER_RC"
        printf "Configuration:           %s\n" "$config_file"
        printf "Run directory:            %s\n" "$RUN_DIR"
        printf "Run log:                  %s\n" "$RUN_LOG"
        printf "Validation:              %s\n" "$VALIDATION_LOG"
        printf "Runner code:            %s\n" "$RUNNER_RC"
        printf "Validator code:        %s\n" "$VALIDATOR_RC"
        printf "Functional result:         %s\n" "$FUNCTIONAL_RESULT"
        printf "FUNCTIONAL_STATUS:        %s\n" "$PARSED_FUNCTIONAL_STATUS"
        printf "TIMING_STATUS:            %s\n" "$PARSED_TIMING_STATUS"
        printf "MEASUREMENT_ELIGIBILITY:  %s\n" "$MEASUREMENT_ELIGIBILITY"
        printf "Block reason:            %s\n" "$BLOCK_REASON"
        printf "Final launcher code:   %s\n" "$FINAL_RC"
        printf "Final result:         %s\n" "$FINAL_RESULT"
    } | _marte_run_tee launcher_summary.txt


    SUMMARY_CODES=("${PIPESTATUS[@]}")
    SUMMARY_TEE_RC="${SUMMARY_CODES[1]}"

    # H2-06: the summary document carries the new contract.
    # If it was not written, the result cannot be verified after the fact
    # and cannot be presented as a valid outcome.
    if [ "$SUMMARY_TEE_RC" -ne 0 ]; then
        printf "ERROR: launcher summary not written: %s\n" \
            "$LAUNCHER_SUMMARY" >&2
        FINAL_RESULT="FAIL_LAUNCHER_SUMMARY"
        FINAL_RC=69
    fi

    if ! _marte_capture_cleanup || ! _marte_run_operation finalize; then
        printf "ERROR: Run not finalized; partial outputs preserved.\n" >&2
        _marte_runner_close
        return 73
    fi
    _marte_runner_close
    printf "\nFINAL RESULT: %s\n" "$FINAL_RESULT"
    printf "Summary: %s\n" "$LAUNCHER_SUMMARY"

    trap - EXIT HUP INT TERM

    return "$FINAL_RC"
}

run_s01() {
    duration="$1"

    if ! validate_duration "$duration"; then
        return 31
    fi

    _marte_launcher_load || return $?

    S00_STATUS="NOT_CHECKED"
    S01_STATUS="NOT_CHECKED"
    S02_STATUS="NOT_REQUIRED"
    S03_STATUS="NOT_REQUIRED"
    S01_PATCHER_RC="NOT_RUN"
    S02_PATCHER_RC="NOT_REQUIRED"
    S03_PATCHER_RC="NOT_REQUIRED"

    printf "============================================================\n"
    printf "SCENARIO S01 — TIMING DISPLAY\n"
    printf "============================================================\n"
    printf "Duration: %s seconds\n" "$duration"
    printf "Automatic chain: S00 -> S01\n"

    ensure_s01
    PREPARE_RC=$?

    if [ "$PREPARE_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_DEPENDENCY_CHAIN\n"
        return "$PREPARE_RC"
    fi

    run_prepared_scenario \
        "S01" \
        "S01" \
        "$S01_PATCHED_CONFIG" \
        "$VALIDATOR_S01" \
        "run_log" \
        "$duration" \
        "S00 -> S01" \
        "not_applicable"
}

run_s02() {
    duration="$1"

    if ! validate_duration "$duration"; then
        return 31
    fi

    _marte_launcher_load || return $?

    S00_STATUS="NOT_CHECKED"
    S01_STATUS="NOT_CHECKED"
    S02_STATUS="NOT_CHECKED"
    S03_STATUS="NOT_REQUIRED"
    S01_PATCHER_RC="NOT_RUN"
    S02_PATCHER_RC="NOT_RUN"
    S03_PATCHER_RC="NOT_REQUIRED"

    printf "============================================================\n"
    printf "SCENARIO S02 — BINARY RECORDING\n"
    printf "============================================================\n"
    printf "Duration: %s seconds\n" "$duration"
    printf "Automatic chain: S00 -> S01 -> S02\n"

    ensure_s02
    PREPARE_RC=$?

    if [ "$PREPARE_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_DEPENDENCY_CHAIN\n"
        return "$PREPARE_RC"
    fi

    run_prepared_scenario \
        "S02" \
        "S02" \
        "$S02_PATCHED_CONFIG" \
        "$VALIDATOR_S02" \
        "run_dir" \
        "$duration" \
        "S00 -> S01 -> S02" \
        "required"
}

run_s03() {
    duration="$1"

    if ! validate_duration "$duration"; then
        return 31
    fi

    _marte_launcher_load || return $?

    S00_STATUS="NOT_CHECKED"
    S01_STATUS="NOT_CHECKED"
    S02_STATUS="NOT_CHECKED"
    S03_STATUS="NOT_CHECKED"
    S01_PATCHER_RC="NOT_RUN"
    S02_PATCHER_RC="NOT_RUN"
    S03_PATCHER_RC="NOT_RUN"

    printf "============================================================\n"
    printf "SCENARIO S03 - SENTINELS AND SEMANTIC VALIDATION\n"
    printf "============================================================\n"
    printf "Duration: %s seconds\n" "$duration"
    printf "Automatic chain: S00 -> S01 -> S02 -> S03\n"
    printf "Performance gate: CLOSED\n"

    ensure_s03
    PREPARE_RC=$?

    if [ "$PREPARE_RC" -ne 0 ]; then
        printf "FINAL RESULT: FAIL_DEPENDENCY_CHAIN\n"
        return "$PREPARE_RC"
    fi

    run_prepared_s03 "$duration"
}

ask_duration_and_run() {
    scenario="$1"

    printf "Duration in seconds [%s]: " "$DEFAULT_DURATION_SECONDS"

    if ! IFS= read -r duration; then
        printf "\nERROR: input unavailable.\n" >&2
        return 2
    fi

    if [ -z "$duration" ]; then
        duration="$DEFAULT_DURATION_SECONDS"
    fi

    case "$scenario" in
        S01)
            run_s01 "$duration"
            ;;
        S02)
            run_s02 "$duration"
            ;;
        S03)
            run_s03 "$duration"
            ;;
        *)
            printf "ERROR: unknown internal scenario: %s\n" "$scenario" >&2
            return 2
            ;;
    esac
}

interactive_menu() {
    printf "============================================================\n"
    printf "MARTe2 BENCHMARK SUITE\n"
    printf "============================================================\n"
    printf "1) S01 - automatic chain S00 -> S01, runs and validates CycleTime\n"
    printf "2) S02 - automatic chain S00 -> S01 -> S02, records and validates binary data\n"
    printf "3) S03 - chain S00 -> S01 -> S02 -> S03, validates the sentinels\n"
    printf "0) Exit\n"
    printf "\nSelection: "

    if ! IFS= read -r selection; then
        printf "\nERROR: input unavailable.\n" >&2
        return 2
    fi

    case "$selection" in
        1|S01|s01)
            ask_duration_and_run "S01"
            ;;
        2|S02|s02)
            ask_duration_and_run "S02"
            ;;
        3|S03|s03)
            ask_duration_and_run "S03"
            ;;
        0)
            printf "Exit.\n"
            return 0
            ;;
        *)
            printf "Invalid selection: %s\n" "$selection" >&2
            return 2
            ;;
    esac
}

# S02-H2: allows loading only the functions (for testing) without
# running the interactive menu or argument dispatch.
#
# This mode is accepted ONLY when the file is loaded with
# "source". If the launcher is executed directly with the variable
# set, it must fail explicitly: an exit status of 0 without
# executing any run would be a false success.
if [ "${MARTE_LAUNCHER_LIB_ONLY:-0}" = "1" ]; then
    if [ "${BASH_SOURCE[0]}" != "$0" ]; then
        return 0
    fi

    printf "ERROR: MARTE_LAUNCHER_LIB_ONLY=1 is allowed only with 'source'.\n" >&2
    printf "Launcher executed directly: no run started.\n" >&2
    exit 3
fi

case "$#" in
    0)
        interactive_menu
        exit $?
        ;;
    1)
        case "$1" in
            S01|s01)
                run_s01 "$DEFAULT_DURATION_SECONDS"
                exit $?
                ;;
            S02|s02)
                run_s02 "$DEFAULT_DURATION_SECONDS"
                exit $?
                ;;
            S03|s03)
                run_s03 "$DEFAULT_DURATION_SECONDS"
                exit $?
                ;;
            -h|--help)
                print_usage
                exit 0
                ;;
            *)
                print_usage >&2
                exit 2
                ;;
        esac
        ;;
    2)
        case "$1" in
            S01|s01)
                run_s01 "$2"
                exit $?
                ;;
            S02|s02)
                run_s02 "$2"
                exit $?
                ;;
            S03|s03)
                run_s03 "$2"
                exit $?
                ;;
            *)
                print_usage >&2
                exit 2
                ;;
        esac
        ;;
    *)
        print_usage >&2
        exit 2
        ;;
esac
