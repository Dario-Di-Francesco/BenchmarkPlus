#!/usr/bin/env bash
set -u
set -o pipefail

LAUNCHER_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
INSTALLED_SUITE="$(cd -- "$LAUNCHER_DIR/.." && pwd -P)"
WORK_ROOT=""

print_usage() {
    printf 'Usage:\n'
    printf '  %s S03H4 <duration-seconds> MINIMAL\n' "$0"
    printf '  %s S03H4 <duration-seconds> TEST\n' "$0"
    printf '  %s S03H4 <duration-seconds> DIAGNOSTIC\n' "$0"
}

fail() {
    local code="$1"
    local reason="$2"
    printf 'S03_H3_LAUNCHER_STATUS=FAIL\n' >&2
    printf 'BLOCK_REASON=%s\n' "$reason" >&2
    exit "$code"
}

is_positive_decimal() {
    local value="$1"
    [[ "$value" =~ ^[0-9]+$ ]] && [[ "$value" =~ [1-9] ]]
}

verify_hash() {
    local file="$1"
    local expected="$2"
    local label="$3"
    local actual
    if [ ! -f "$file" ]; then
        printf 'HASH_CHECK=%s STATUS=MISSING FILE=%s\n' "$label" "$file" >&2
        return 1
    fi
    actual="$(sha256sum -- "$file" | awk '{print $1}')" || return 1
    printf 'HASH_CHECK=%s EXPECTED=%s ACTUAL=%s FILE=%s\n' \
        "$label" "$expected" "$actual" "$file"
    [ "$actual" = "$expected" ]
}

readonly -a HISTORICAL_RELATIVE_PATHS=(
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
)

readonly -a HISTORICAL_EXPECTED_HASHES=(
    "06f1389241e178602f3f8082aecc401f62d3d92eb91b502acf14f3ed9942d489"
    "49a9b48595aab88cd8fd11d1e58ace4ab11d7d0a649e9b143bdc25c8866253d5"
    "1513e1ca72eba56d53079ac7328908f12ddc72772456e2d75bcbacb6465d2427"
    "8ecc8ba55e46e9f6fb8f304404d4070ff4c2ea5b9c783a69113bc08b457859d1"
    "0f8916735ff67a9be2b167b52f147687fe131a063f410a81bfbf3bf9ff65f1e4"
    "6b8583eb19b14f7df5ea1170cd789d0b37f366d698d63f84797fd34733220666"
    "45fa41b7a1c6b7d13af9860eb940a56cacc34d66e6939593f8a2b621797d1bdb"
    "9ec282c98ca949803dce8930760fc273c76a0945585056d4f3b1cf8a6cefbfd9"
    "8f6925e37427ed6a7e60ad9fcd96a038189791f38f9e35847fc2025aad97083f"
    "577eb3e06ae901822ac35ff1876394a303658b3d4374325c696541a3fc50504e"
    "91c4d66770197e1986ed91eb6a4870e7da7df5a522ffdf4329b6d9250f238307"
    "e8abcfbc64520721151c656d3fcb88109e913c3361ec1299fb6962445ca47bd1"
    "1049079ae1a43f3f49ec82dee3088e7bf6a138954bc44ae0b0b362896c1a7157"
    "b979b14e22698e38d8b2e385839c1a300ff5cf0fde2ff343bcaaca29348acad0"
    "e7d1de80ba7ce3c31bf48aa1fb35cd5b068b87212399469a1da594f170859593"
    "0d0946dbc5d612e5447c5f37fd9fddf24b8645374bff0f79ab1d25e45fd55e88"
    "82b3c1eecd679b65b06fe522b852668b8d104686132a17f05b2059d60d2dc69c"
    "2f1c41b186bd2e79a9fb51fab0461a7a0dce104bf0852c0ec1ade2c55a017443"
    "f742f12051009d743bdc74420899b8d0c25c7663ad3f93accd444fdb6121a3d5"
    "d037561b32760fbd0e2aec9f1eefc5efda27b1918eca4742c89092a8a2f7e92e"
    "cd999ff249452298d650a22c8fe5b0b03bf48c0735f4630befdec8209cbb13a3"
)

readonly -a S03H3_ADD_RELATIVE_PATHS=(
    "launcher/marte_benchmark_launcher_s03h3.sh"
    "patchers/configuration/build_s03h3_minimal_from_s03h1_test.sh"
    "scenarios/S03H3_execution_profiles/validate.sh"
    "scenarios/S03H3_execution_profiles/verify_s03h3_minimal_structure.py"
    "configurations/generated/S03H3/from_patcher/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte"
)

readonly -a S03H4_ADD_RELATIVE_PATHS=(
    "launcher/marte_benchmark_launcher_s03h4.sh"
    "scenarios/S03H4_debug_idle/validate.sh"
    "configurations/generated/S03H4/debug_idle_from_s03h3_minimal.marte"
    "launcher/h4_marte_app_wrapper.sh"
    "configurations/generated/S03H4/debug_idle_from_s03h3_test.marte"
    "configurations/generated/S03H4/debug_idle_from_s03h3_diagnostic.marte"
    "scenarios/S03H4_debug_idle/verify_h4_extended_profile.py"
)

readonly EXPECTED_PATCHER_SHA256="1c62ea13da77a62a513b79a7420e1132bb7cbb583905dd139853869a80e4a0c8"
readonly EXPECTED_VALIDATOR_SHA256="4937f7d251f5cfc817af0e313c6e7ce15c4308e19cbdacadaa4f5aec3a98aad9"
readonly EXPECTED_MINIMAL_VERIFIER_SHA256="c8d2d4880ed9cb0e8f23427617e989f5f70e82a990a49489f2863a7b3fc2cb95"
readonly EXPECTED_MINIMAL_CONFIG_SHA256="2ee67c48d748e79ec7fdbc748bc4371eb02590d7522b41990d5cb2a3649796ec"
readonly EXPECTED_H4_CONFIG_SHA256="15acdebfcd9e63773a78e1adeaa50d2be725fc1753741247eab92665fbd66925"
readonly EXPECTED_H4_VALIDATOR_SHA256="9d0568c4f374be348edfb028e17cbff0fd87bb77a936f5d0f808a291f6cdebb2"
readonly EXPECTED_H4_PROFILE_VERIFIER_SHA256="d4b28a531ea13288e9c8caf15265b31b16c7ee1a4ade8bc62d78f878ea094ac5"
readonly EXPECTED_H4_TEST_CONFIG_SHA256="aeb9805d06a6d6e8d6645d26f9bef5a4a6659ceb581965e98d8876906aaa6f38"
readonly EXPECTED_H4_DIAGNOSTIC_CONFIG_SHA256="98b234eb37e32757eb8f810cf6d73d6fc415946115ffa130ee24c5db2c734027"
readonly EXPECTED_H4_WRAPPER_SHA256="5a3e16885e9ece494bbe87748b5583c3289d7ade29f6ec004fb0b7a6657c7246"
readonly EXPECTED_TEST_CONFIG_SHA256="d037561b32760fbd0e2aec9f1eefc5efda27b1918eca4742c89092a8a2f7e92e"
readonly EXPECTED_DIAGNOSTIC_CONFIG_SHA256="cd999ff249452298d650a22c8fe5b0b03bf48c0735f4630befdec8209cbb13a3"

resolve_suite() {
    if [ -n "${MARTE_BENCHMARK_SUITE_ROOT:-}" ]; then
        [[ "$MARTE_BENCHMARK_SUITE_ROOT" = /* ]] || \
            fail 50 "TEST_OVERRIDE_NOT_ABSOLUTE"
        [ -d "$MARTE_BENCHMARK_SUITE_ROOT" ] || \
            fail 50 "TEST_OVERRIDE_ROOT_MISSING"
        SUITE="$(cd -- "$MARTE_BENCHMARK_SUITE_ROOT" && pwd -P)"
        [ -n "$SUITE" ] && [ "$SUITE" != "/" ] || \
            fail 50 "TEST_OVERRIDE_ROOT_UNSAFE"
        if [ "$SUITE" != "$INSTALLED_SUITE" ]; then
            [ "${S03H3_TEST_ONLY_OVERRIDE:-NO}" = "YES" ] || \
                fail 50 "TEST_OVERRIDE_NOT_ACKNOWLEDGED"
        fi
    elif [ "${S03H3_TEST_ONLY_OVERRIDE:-NO}" = "YES" ]; then
        fail 50 "TEST_OVERRIDE_ROOT_NOT_PROVIDED"
    else
        SUITE="$INSTALLED_SUITE"
    fi
    readonly SUITE
}

verify_historical_baseline() {
    local index=0
    while [ "$index" -lt "${#HISTORICAL_RELATIVE_PATHS[@]}" ]; do
        verify_hash \
            "$SUITE/${HISTORICAL_RELATIVE_PATHS[$index]}" \
            "${HISTORICAL_EXPECTED_HASHES[$index]}" \
            "HISTORICAL_${index}" || return 1
        index=$((index + 1))
    done
}

verify_candidate_components() {
    verify_hash "$PATCHER" "$EXPECTED_PATCHER_SHA256" "S03H3_PATCHER" || return 1
    verify_hash "$H3_VALIDATOR" "$EXPECTED_VALIDATOR_SHA256" "S03H3_VALIDATOR" || return 1
    verify_hash "$MINIMAL_VERIFIER" "$EXPECTED_MINIMAL_VERIFIER_SHA256" "S03H3_MINIMAL_VERIFIER" || return 1
    verify_hash "$MINIMAL_CONFIG" "$EXPECTED_MINIMAL_CONFIG_SHA256" "S03H3_MINIMAL_CONFIG" || return 1
    verify_hash "$H4_CONFIG" "$EXPECTED_H4_CONFIG_SHA256" "S03H4_CONFIG" || return 1
    verify_hash "$H4_VALIDATOR" "$EXPECTED_H4_VALIDATOR_SHA256" "S03H4_VALIDATOR" || return 1
    verify_hash "$H4_WRAPPER" "$EXPECTED_H4_WRAPPER_SHA256" "S03H4_WRAPPER" || return 1
    verify_hash "$H4_PROFILE_VERIFIER" "$EXPECTED_H4_PROFILE_VERIFIER_SHA256" "S03H4_PROFILE_VERIFIER" || return 1
    verify_hash "$H4_TEST_CONFIG" "$EXPECTED_H4_TEST_CONFIG_SHA256" "S03H4_TEST_CONFIG" || return 1
    verify_hash "$H4_DIAGNOSTIC_CONFIG" "$EXPECTED_H4_DIAGNOSTIC_CONFIG_SHA256" "S03H4_DIAGNOSTIC_CONFIG" || return 1
}

build_protected_paths() {
    PROTECTED_PATHS=()
    local relative
    for relative in "${HISTORICAL_RELATIVE_PATHS[@]}"; do
        PROTECTED_PATHS+=("$SUITE/$relative")
    done
    for relative in "${S03H3_ADD_RELATIVE_PATHS[@]}"; do
        PROTECTED_PATHS+=("$SUITE/$relative")
    done
    for relative in "${S03H4_ADD_RELATIVE_PATHS[@]}"; do
        PROTECTED_PATHS+=("$SUITE/$relative")
    done
    PROTECTED_PATHS+=("$SUITE/launcher/marte_benchmark_menu.sh")
}

write_protected_snapshot() {
    local destination="$1"
    [ "${#PROTECTED_PATHS[@]}" -eq 34 ] || return 1
    sha256sum -- "${PROTECTED_PATHS[@]}" >"$destination"
}

write_protected_path_list() {
    local destination="$1"
    printf '%s\n' "${PROTECTED_PATHS[@]}" >"$destination"
}

parse_contract_field() {
    local field="$1"
    local file="$2"
    local count
    PARSED_FIELD_VALUE=""
    PARSED_FIELD_ERROR=""
    count="$(grep -Ec "^${field}=" "$file" || true)"
    if [ "$count" -eq 0 ]; then
        PARSED_FIELD_ERROR="MISSING"
        return 1
    fi
    if [ "$count" -ne 1 ]; then
        PARSED_FIELD_ERROR="DUPLICATED"
        return 1
    fi
    PARSED_FIELD_VALUE="$(sed -n "s/^${field}=//p" "$file")"
    [ -n "$PARSED_FIELD_VALUE" ] || {
        PARSED_FIELD_ERROR="MALFORMED"
        return 1
    }
}

classify_s03h3_run() {
    local validator_rc="$1"
    local validation_tee_rc="$2"
    local validation_file="$3"
    local csv_rc="$4"
    local invariance_status="$5"
    local dependency_status="$6"
    local requested_mode="$7"
    local field

    FINAL_RC=22
    FINAL_RESULT="INCONCLUSIVE_S03H3_CONTRACT"
    BLOCK_REASON="NOT_EVALUATED"
    PARSED_MODE_STATUS="NOT_EVALUATED"
    PARSED_PROFILE_CONFIG_STATUS="NOT_EVALUATED"
    PARSED_PROFILE_RUNTIME_STATUS="NOT_EVALUATED"
    PARSED_OBSERVABILITY_STATUS="NOT_EVALUATED"
    PARSED_FUNCTIONAL_STATUS="NOT_EVALUATED"
    PARSED_SEMANTIC_STATUS="NOT_EVALUATED"
    PARSED_TIMING_STATUS="NOT_EVALUATED"
    PARSED_MEASUREMENT_ELIGIBILITY="NOT_EVALUATED"
    PARSED_COMPLETE_SAMPLE_COUNT="NOT_EVALUATED"
    PARSED_DEBUG_IDLE_STATUS="NOT_EVALUATED"

    if [ "$dependency_status" != "PASS" ]; then
        FINAL_RC=51
        FINAL_RESULT="FAIL_DEPENDENCY_INTEGRITY"
        BLOCK_REASON="DEPENDENCY_INTEGRITY_NOT_PASS"
        return 0
    fi
    if [ "$validation_tee_rc" -ne 0 ]; then
        FINAL_RC=67
        FINAL_RESULT="FAIL_VALIDATION_LOG"
        BLOCK_REASON="VALIDATION_LOG_NOT_WRITTEN"
        return 0
    fi
    case "$validator_rc" in
        0|10|11|20|21) ;;
        *)
            FINAL_RC=68
            FINAL_RESULT="FAIL_VALIDATOR_EXIT"
            BLOCK_REASON="UNRECOGNIZED_VALIDATOR_RC_${validator_rc}"
            return 0
            ;;
    esac
    if [ "$csv_rc" -ne 0 ]; then
        FINAL_RC=70
        FINAL_RESULT="FAIL_DERIVED_CSV_EXPORT"
        BLOCK_REASON="CSV_EXPORT_RC_${csv_rc}"
        return 0
    fi
    if [ "$invariance_status" != "PASS" ]; then
        FINAL_RC=71
        FINAL_RESULT="FAIL_PROTECTED_BASELINE_CHANGED"
        BLOCK_REASON="PROTECTED_BASELINE_INVARIANCE_${invariance_status}"
        return 0
    fi

    CONTRACT_PARSE_ERROR="NONE"
    for field in \
        MODE \
        MODE_STATUS \
        PROFILE_CONFIG_STATUS \
        PROFILE_RUNTIME_STATUS \
        OBSERVABILITY_STATUS \
        OBSERVABILITY_REASON \
        DEBUG_IDLE_STATUS \
        FUNCTIONAL_STATUS \
        SEMANTIC_STATUS \
        TIMING_STATUS \
        MEASUREMENT_ELIGIBILITY \
        COMPLETE_SAMPLE_COUNT \
        VALIDATION_RESULT
    do
        if parse_contract_field "$field" "$validation_file"; then
            case "$field" in
                MODE) PARSED_MODE="$PARSED_FIELD_VALUE" ;;
                MODE_STATUS) PARSED_MODE_STATUS="$PARSED_FIELD_VALUE" ;;
                PROFILE_CONFIG_STATUS) PARSED_PROFILE_CONFIG_STATUS="$PARSED_FIELD_VALUE" ;;
                PROFILE_RUNTIME_STATUS) PARSED_PROFILE_RUNTIME_STATUS="$PARSED_FIELD_VALUE" ;;
                OBSERVABILITY_STATUS) PARSED_OBSERVABILITY_STATUS="$PARSED_FIELD_VALUE" ;;
                OBSERVABILITY_REASON) PARSED_OBSERVABILITY_REASON="$PARSED_FIELD_VALUE" ;;
                DEBUG_IDLE_STATUS) PARSED_DEBUG_IDLE_STATUS="$PARSED_FIELD_VALUE" ;;
                FUNCTIONAL_STATUS) PARSED_FUNCTIONAL_STATUS="$PARSED_FIELD_VALUE" ;;
                SEMANTIC_STATUS) PARSED_SEMANTIC_STATUS="$PARSED_FIELD_VALUE" ;;
                TIMING_STATUS) PARSED_TIMING_STATUS="$PARSED_FIELD_VALUE" ;;
                MEASUREMENT_ELIGIBILITY) PARSED_MEASUREMENT_ELIGIBILITY="$PARSED_FIELD_VALUE" ;;
                COMPLETE_SAMPLE_COUNT) PARSED_COMPLETE_SAMPLE_COUNT="$PARSED_FIELD_VALUE" ;;
                VALIDATION_RESULT) PARSED_VALIDATION_RESULT="$PARSED_FIELD_VALUE" ;;
            esac
        elif [ "$CONTRACT_PARSE_ERROR" = "NONE" ]; then
            CONTRACT_PARSE_ERROR="${field}_${PARSED_FIELD_ERROR}"
        fi
    done

    if [ "$CONTRACT_PARSE_ERROR" = "NONE" ]; then
        [ "$PARSED_MODE" = "$requested_mode" ] || CONTRACT_PARSE_ERROR="MODE_MISMATCH"
        for field in \
            "$PARSED_MODE_STATUS" \
            "$PARSED_PROFILE_CONFIG_STATUS" \
            "$PARSED_PROFILE_RUNTIME_STATUS" \
            "$PARSED_OBSERVABILITY_STATUS" \
            "$PARSED_DEBUG_IDLE_STATUS" \
            "$PARSED_FUNCTIONAL_STATUS" \
            "$PARSED_SEMANTIC_STATUS"
        do
            case "$field" in
                PASS|FAIL|NOT_DEMONSTRATED) ;;
                *) CONTRACT_PARSE_ERROR="STATUS_VOCABULARY_INVALID"; break ;;
            esac
        done
    fi
    if [ "$CONTRACT_PARSE_ERROR" = "NONE" ]; then
        [[ "$PARSED_OBSERVABILITY_REASON" =~ ^[A-Z][A-Z0-9_]*$ ]] || \
            CONTRACT_PARSE_ERROR="OBSERVABILITY_REASON_MALFORMED"
        [[ "$PARSED_TIMING_STATUS" =~ ^(NOT_VALID_|UNASSESSED_)[A-Z0-9_]+$ ]] || \
            CONTRACT_PARSE_ERROR="TIMING_STATUS_UNRECOGNIZED"
        [ "$PARSED_MEASUREMENT_ELIGIBILITY" = "NO" ] || \
            CONTRACT_PARSE_ERROR="ELIGIBILITY_CONTRACT_VIOLATION"
        [[ "$PARSED_COMPLETE_SAMPLE_COUNT" =~ ^[0-9]+$ ]] || \
            CONTRACT_PARSE_ERROR="COMPLETE_SAMPLE_COUNT_MALFORMED"
        [[ "$PARSED_VALIDATION_RESULT" =~ ^[A-Z][A-Z0-9_]*$ ]] || \
            CONTRACT_PARSE_ERROR="VALIDATION_RESULT_MALFORMED"
        if [ "$PARSED_OBSERVABILITY_STATUS" = "PASS" ]; then
            [ "$PARSED_OBSERVABILITY_REASON" = "NONE" ] || \
                CONTRACT_PARSE_ERROR="OBSERVABILITY_REASON_CONFLICT"
        else
            [ "$PARSED_OBSERVABILITY_REASON" != "NONE" ] || \
                CONTRACT_PARSE_ERROR="OBSERVABILITY_REASON_MISSING"
        fi
        case "$validator_rc:$PARSED_VALIDATION_RESULT" in
            0:PASS_CLEAN_SHUTDOWN|\
            10:PASS_KNOWN_SHUTDOWN_ANOMALY|\
            11:PASS_UNCLASSIFIED_SHUTDOWN_ANOMALY|\
            20:FUNCTIONAL_OR_SEMANTIC_NOT_DEMONSTRATED|\
            21:FAIL_REQUIRED_INPUT)
                ;;
            *)
                CONTRACT_PARSE_ERROR="VALIDATION_RESULT_RC_CONFLICT"
                ;;
        esac
    fi

    if [ "$requested_mode" = "MINIMAL" ]; then
        for field in \
            CANONICAL_STRUCTURAL_COMPLETENESS_STATUS \
            MINIMAL_RUNTIME_CONFIG_STATUS
        do
            if parse_contract_field "$field" "$validation_file"; then
                [ "$PARSED_FIELD_VALUE" = "PASS" ] || \
                    CONTRACT_PARSE_ERROR="${field}_NOT_PASS"
            else
                CONTRACT_PARSE_ERROR="${field}_${PARSED_FIELD_ERROR}"
            fi
        done
    fi

    if [ "$CONTRACT_PARSE_ERROR" != "NONE" ]; then
        FINAL_RC=22
        FINAL_RESULT="INCONCLUSIVE_S03H3_CONTRACT"
        BLOCK_REASON="$CONTRACT_PARSE_ERROR"
        return 0
    fi

    case "$validator_rc" in
        11|20|21)
            FINAL_RC=20
            FINAL_RESULT="S03H3_VALIDATION_INCONCLUSIVE"
            BLOCK_REASON="VALIDATOR_RC_${validator_rc}"
            return 0
            ;;
    esac

    for field in \
        "$PARSED_MODE_STATUS" \
        "$PARSED_PROFILE_CONFIG_STATUS" \
        "$PARSED_PROFILE_RUNTIME_STATUS" \
        "$PARSED_OBSERVABILITY_STATUS" \
        "$PARSED_DEBUG_IDLE_STATUS" \
        "$PARSED_FUNCTIONAL_STATUS" \
        "$PARSED_SEMANTIC_STATUS"
    do
        if [ "$field" != "PASS" ]; then
            FINAL_RC=25
            FINAL_RESULT="S03H3_CONTRACT_STATUS_NOT_PASS"
            BLOCK_REASON="MANDATORY_STATUS_NOT_PASS"
            return 0
        fi
    done

    case "$PARSED_TIMING_STATUS" in
        NOT_VALID_*)
            FINAL_RC=14
            FINAL_RESULT="FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID"
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            ;;
        UNASSESSED_*)
            FINAL_RC=15
            FINAL_RESULT="FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_UNASSESSED"
            BLOCK_REASON="$PARSED_TIMING_STATUS"
            ;;
        *)
            FINAL_RC=22
            FINAL_RESULT="INCONCLUSIVE_S03H3_CONTRACT"
            BLOCK_REASON="TIMING_STATUS_UNRECOGNIZED"
            ;;
    esac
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

# These helpers are launcher-private; the common runner remains byte-identical.
_marte_profile_capture_cleanup() {
    [ -z "${_marte_capture_id-}" ] || {
        if ! _marte_run_operation discard .launcher_capture "$_marte_capture_id"; then
            printf 'ERROR: Private capture could not be safely removed; partial run preserved: %s\n' "$RUN_DIR" >&2
            return 1
        fi
        _marte_capture_id=""
    }
}
_marte_profile_cleanup() {
    _marte_profile_capture_cleanup
    _marte_runner_close
    if [ -n "${WORK_ROOT-}" ] && [ -n "${_marte_work_fd-}" ]; then
        python3 - "$WORK_ROOT" "$_marte_work_fd" "$_marte_work_id" <<'PY_L4_CLEAN'
import os, stat, sys
from pathlib import Path
try:
    path,fd,expected=sys.argv[1:];fd=int(fd)
    pinned=os.fstat(fd);current=Path(path).resolve(strict=True)
    if str(current)!=path or str(pinned.st_dev)+':'+str(pinned.st_ino)!=expected or (current.stat().st_dev,current.stat().st_ino)!=(pinned.st_dev,pinned.st_ino):
        raise ValueError('Temporary directory changed; preserved')
    allowed={'generated_TEST.marte','generated_DIAGNOSTIC.marte','patcher.log','protected_before.sha256','protected_baseline_before.sha256','csv_stage.csv','csv_stage_report.txt'}
    for name in os.listdir(fd):
        if name not in allowed or not stat.S_ISREG(os.stat(name,dir_fd=fd,follow_symlinks=False).st_mode):
            raise ValueError('Unexpected temporary entry; preserved: '+name)
    for name in os.listdir(fd): os.unlink(name,dir_fd=fd)
    os.rmdir(path)
except (OSError,ValueError,RuntimeError) as error:
    print('ERROR: '+str(error),file=sys.stderr);sys.exit(1)
PY_L4_CLEAN
        exec {_marte_work_fd}<&-
        unset _marte_work_fd
    fi
    WORK_ROOT=""
}
_marte_profile_work() {
    WORK_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/s03_launcher.XXXXXX")" || return 53
    WORK_ROOT="$(cd -- "$WORK_ROOT" && pwd -P)" || return 53
    exec {_marte_work_fd}< "$WORK_ROOT" || return 53
    _marte_work_id="$(python3 -c 'import os,sys; s=os.fstat(int(sys.argv[1])); print(str(s.st_dev)+":"+str(s.st_ino))' "$_marte_work_fd")" || return 53
    _marte_work_path="/proc/self/fd/$_marte_work_fd"
    # Keep historical signal/RC policy: cleanup does not assign a signal RC.
    trap '_marte_profile_cleanup' EXIT HUP INT TERM
}
_marte_profile_runner() {
    _marte_runner_prepare "$@"
    local rc=$?
    RUNNER_RC="$rc"
    [ "$rc" -eq 0 ] || { printf 'ERROR: Common runner failed rc=%s\n' "$rc" >&2; return 60; }
    _marte_expected_run="$RUN_DIR"
    _marte_capture_id=""
    ( _marte_runner_execute ) 2>&1 | _marte_run_tee .launcher_capture
    RUNNER_CODES=("${PIPESTATUS[@]}")
    RUNNER_RC="${RUNNER_CODES[0]}"; CAPTURE_TEE_RC="${RUNNER_CODES[1]}"
    [ "$RUNNER_RC" -eq 0 ] || { printf 'ERROR: Common runner failed rc=%s\n' "$RUNNER_RC" >&2; return 60; }
    if [ "$CAPTURE_TEE_RC" -eq 0 ]; then
        _marte_capture_id="$(_marte_run_operation fileid .launcher_capture)" || return 61
    fi
    [ "$CAPTURE_TEE_RC" -eq 0 ] || return 61
    local reported
    reported="$(_marte_capture_report)" || return 62
    # E-04/FN-02: private library fixture, only rejecting paths are admissible.
    # No runtime CLI or environment hook is introduced.
    if [ "${S03H4_LAUNCHER_LIB_ONLY-}" = 1 ] && [ "${S03H3_TEST_ONLY_OVERRIDE-}" = YES ] && [ "${_marte_h3_fixture_report+x}" = x ]; then
        reported="$_marte_h3_fixture_report"
        if [ "$reported" = "$_marte_expected_run" ]; then
            printf 'ERROR: Simulated RUN_DIR is valid; fixture stopped before consumer writes.\n' >&2
            return 62
        fi
    fi
    if [ "$reported" != "$_marte_expected_run" ]; then
        printf 'ERROR: Rejected reported RUN_DIR; expected the owned new run: %s\n' "$_marte_expected_run" >&2
        return 62
    fi
    _marte_run_operation check || return 62
}
_marte_profile_append_hashes() {
    # Preserve the historical input manifest additions; never reopen a closed run.
    python3 -c "$(cat <<'PY_L4_APPEND'
import os, stat, sys
from pathlib import Path
try:
    root,rfd,rid,run,fd,ident=sys.argv[1:];rfd=int(rfd);fd=int(fd)
    def check():
        for path,pinned,expected in ((root,rfd,rid),(run,fd,ident)):
            actual=Path(path).resolve(strict=True);s=actual.stat();p=os.fstat(pinned)
            if str(actual)!=path or str(s.st_dev)+':'+str(s.st_ino)!=expected or (s.st_dev,s.st_ino)!=(p.st_dev,p.st_ino):
                raise ValueError('Directory identity changed: '+path)
        if str(Path(run).parent)!=root or os.path.lexists('/proc/self/fd/'+str(fd)+'/results.sha256'):
            raise ValueError('Run is outside its root or already finalized')
    check()
    out=os.open('hashes.sha256',os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW,dir_fd=fd)
    with os.fdopen(out,'wb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode): raise ValueError('Input manifest is not regular')
        data=sys.stdin.buffer.read();check();stream.write(data);stream.flush()
        current=os.stat('hashes.sha256',dir_fd=fd,follow_symlinks=False)
        if (info.st_dev,info.st_ino)!=(current.st_dev,current.st_ino): raise ValueError('Input manifest changed')
    check()
except (OSError,ValueError,RuntimeError) as error:
    print('ERROR: '+str(error),file=sys.stderr);sys.exit(1)
PY_L4_APPEND
)" "$RUNS_ROOT" "$_marte_root_fd" "$_marte_root_id" "$RUN_DIR" "$_marte_run_fd" "$_marte_run_id"
}
_marte_profile_export() {
    _marte_run_operation check || return 41
    # The unchanged exporter creates only a process-owned temporary CSV. The
    # launcher publishes that closed artifact through its pinned run directory.
    "$CSV_EXPORTER" "$OUTPUT_FILE" "$_marte_work_path/csv_stage.csv" >"$_marte_work_path/csv_stage_report.txt" 2>&1
    local rc=$?
    if [ "$rc" -eq 0 ]; then
        _marte_run_tee s03_output.csv <"$_marte_work_path/csv_stage.csv" >/dev/null || return 41
    fi
    # Keep the report's historical final CSV_PATH, rather than a temporary alias.
    while IFS= read -r line; do
        case "$line" in CSV_PATH=*) printf 'CSV_PATH=%s\n' "$CSV_FILE" ;; *) printf '%s\n' "$line" ;; esac
    done <"$_marte_work_path/csv_stage_report.txt"
    return "$rc"
}
_marte_profile_finalize() {
    if ! _marte_profile_capture_cleanup || ! _marte_run_operation finalize; then
        printf 'ERROR: Run not finalized; partial outputs preserved: %s\n' "$RUN_DIR" >&2
        return 73
    fi
}

run_s03h4() {
    local duration="$1"
    MODE="$2"
    local expected_selected_hash
    local patcher_log
    local protected_before
    local capture
    local run_dir
    local validation_log
    local csv_report
    local launcher_summary
    local protected_after
    local invariance_report
    local protected_path_list

    resolve_suite
    [ -d "$SUITE" ] || return 50

    PATCHER="$SUITE/patchers/configuration/build_s03h3_minimal_from_s03h1_test.sh"
    H3_VALIDATOR="$SUITE/scenarios/S03H3_execution_profiles/validate.sh"
    VALIDATOR="$SUITE/scenarios/S03H4_debug_idle/validate.sh"
    H4_VALIDATOR="$VALIDATOR"
    H4_CONFIG="$SUITE/configurations/generated/S03H4/debug_idle_from_s03h3_minimal.marte"
    H4_WRAPPER="$SUITE/launcher/h4_marte_app_wrapper.sh"
    H4_PROFILE_VERIFIER="$SUITE/scenarios/S03H4_debug_idle/verify_h4_extended_profile.py"
    H4_TEST_CONFIG="$SUITE/configurations/generated/S03H4/debug_idle_from_s03h3_test.marte"
    H4_DIAGNOSTIC_CONFIG="$SUITE/configurations/generated/S03H4/debug_idle_from_s03h3_diagnostic.marte"
    MINIMAL_VERIFIER="$SUITE/scenarios/S03H3_execution_profiles/verify_s03h3_minimal_structure.py"
    MINIMAL_CONFIG="$SUITE/configurations/generated/S03H3/from_patcher/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte"
    TEST_CONFIG="$SUITE/configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte"
    DIAGNOSTIC_CONFIG="$SUITE/configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_diagnostic_from_s02.marte"
    RUNNER="$SUITE/common/marte_runner.sh"
    LIVE_PATHS="$SUITE/common/paths.sh"
    CSV_EXPORTER="$SUITE/scenarios/S03H1_execution_profiles/export_s03_csv.py"
    PARSER="$SUITE/scenarios/S03_semantic_sentinels/parse_s03_binary.py"

    case "$MODE" in
        MINIMAL)
            SELECTED_CONFIG="$H4_CONFIG"
            expected_selected_hash="$EXPECTED_H4_CONFIG_SHA256"
            ;;
        TEST)
            SELECTED_CONFIG="$H4_TEST_CONFIG"
            expected_selected_hash="$EXPECTED_H4_TEST_CONFIG_SHA256"
            ;;
        DIAGNOSTIC)
            SELECTED_CONFIG="$H4_DIAGNOSTIC_CONFIG"
            expected_selected_hash="$EXPECTED_H4_DIAGNOSTIC_CONFIG_SHA256"
            ;;
        *) return 2 ;;
    esac

    verify_historical_baseline || return 52
    verify_candidate_components || return 51
    verify_hash "$SELECTED_CONFIG" "$expected_selected_hash" "SELECTED_${MODE}_CONFIG" || return 51
    # Retain H3 canonical structure check and add immutable H4 pin.
    python3 "$MINIMAL_VERIFIER" CANONICAL "$TEST_CONFIG" "$MINIMAL_CONFIG" >/dev/null 2>&1 || return 55
    build_protected_paths
    local protected_path
    for protected_path in "${PROTECTED_PATHS[@]}"; do
        [ -f "$protected_path" ] || return 51
    done

    source "$RUNNER" || return 60
    _marte_profile_work || return $?
    patcher_log="$_marte_work_path/patcher.log"
    protected_before="$_marte_work_path/protected_before.sha256"

    "$PATCHER" >"$patcher_log" 2>&1
    PATCHER_RC=$?
    [ "$PATCHER_RC" -eq 0 ] || return 54
    verify_hash "$MINIMAL_CONFIG" "$EXPECTED_MINIMAL_CONFIG_SHA256" "MINIMAL_REGENERATION" || return 55
    python3 "$MINIMAL_VERIFIER" CANONICAL "$TEST_CONFIG" "$MINIMAL_CONFIG" >/dev/null 2>&1 || return 55
    write_protected_snapshot "$protected_before" || return 56

    [ -f "$LIVE_PATHS" ] || return 57
    # shellcheck source=/dev/null
    source "$LIVE_PATHS" || return 57
    # H4-only wrapper; these selections are never assigned in the H3 launcher.
    H4_REAL_MARTE_APP="${MARTE2_ROOT}/Build/${MARTE_TARGET}/App/MARTeApp.ex"
    [ -x "$H4_REAL_MARTE_APP" ] || return 58
    [ -n "${H4_DEBUGSERVICE_SO:-}" ] && [ -n "${H4_TCPLOGGER_SO:-}" ] || return 58
    [ -f "$H4_DEBUGSERVICE_SO" ] && [ -f "$H4_TCPLOGGER_SO" ] || return 58
    [ -z "${LD_PRELOAD:-}" ] || return 58
    MARTE_APP="$H4_WRAPPER"
    export MARTE_APP H4_REAL_MARTE_APP H4_DEBUGSERVICE_SO H4_TCPLOGGER_SO
    CONSTANT_GAM_LIB_DIR="$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM"
    CONSTANT_GAM_LIB="$CONSTANT_GAM_LIB_DIR/ConstantGAM.so"
    [ -f "$CONSTANT_GAM_LIB" ] || return 58
    case ":${LD_LIBRARY_PATH-}:" in
        *":${CONSTANT_GAM_LIB_DIR}:"*) ;;
        *) LD_LIBRARY_PATH="${CONSTANT_GAM_LIB_DIR}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}" ;;
    esac
    export LD_LIBRARY_PATH

    printf '============================================================\n'
    printf 'S03-H4 DEBUG_IDLE (H3 SCIENTIFIC CONTRACT)\n'
    printf '============================================================\n'
    printf 'MODE=%s\n' "$MODE"
    printf 'DURATION=%s\n' "$duration"
    printf 'DEPENDENCY_INTEGRITY_STATUS=PASS\n'

    _marte_profile_runner "S03H4_${MODE}_launcher" "$SELECTED_CONFIG" State1 "$duration" || return $?
    run_dir="$RUN_DIR"
    case "${run_dir##*/}" in *_S03H4_${MODE}_launcher) ;; *) return 62 ;; esac

    RUN_LOG="$run_dir/run.log"
    RUN_CONFIG="$run_dir/configuration.marte"
    RUNNER_SUMMARY="$run_dir/runner_summary.txt"
    RUN_HASHES="$run_dir/hashes.sha256"
    OUTPUT_FILE="$run_dir/s03_output.bin"
    CSV_FILE="$run_dir/s03_output.csv"
    MODE_FILE="$run_dir/s03h4_mode.txt"
    validation_log="$run_dir/validation.txt"
    csv_report="$run_dir/csv_export.txt"
    launcher_summary="$run_dir/launcher_summary.txt"
    PROTECTED_BEFORE_RUN="$run_dir/protected_baseline_before.sha256"
    protected_after="$run_dir/protected_baseline_after.sha256"
    invariance_report="$run_dir/protected_baseline_invariance.txt"
    protected_path_list="$run_dir/protected_successor_paths.txt"

    for protected_path in "$RUN_LOG" "$RUN_CONFIG" "$RUNNER_SUMMARY" "$RUN_HASHES" "$OUTPUT_FILE"; do
        [ -f "$protected_path" ] || return 63
    done

    _marte_run_tee protected_baseline_before.sha256 <"$protected_before" >/dev/null || return 64
    printf '%s\n' "${PROTECTED_PATHS[@]}" | _marte_run_tee protected_successor_paths.txt >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 64
    {
        printf 'SCENARIO=S03H4\n'
        printf 'MODE=%s\n' "$MODE"
        printf 'SELECTED_CONFIG_SHA256=%s\n' "$expected_selected_hash"
    } | _marte_run_tee s03h4_mode.txt >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 64

    sha256sum -- \
        "$MODE_FILE" \
        "${BASH_SOURCE[0]}" \
        "$PATCHER" \
        "$VALIDATOR" \
        "$MINIMAL_VERIFIER" \
        "$CSV_EXPORTER" \
        "$PARSER" \
        "$RUN_LOG" \
        "$RUNNER_SUMMARY" \
        "$OUTPUT_FILE" \
        "$PROTECTED_BEFORE_RUN" \
        "$protected_path_list" \
        "${PROTECTED_PATHS[@]}" \
        | _marte_profile_append_hashes || return 64

    timeout 30s "$VALIDATOR" "$MODE" "$run_dir" 2>&1 | _marte_run_tee validation.txt
    VALIDATION_CODES=("${PIPESTATUS[@]}")
    VALIDATOR_RC="${VALIDATION_CODES[0]}"
    VALIDATION_TEE_RC="${VALIDATION_CODES[1]}"

    _marte_profile_export 2>&1 | _marte_run_tee csv_export.txt
    CSV_CODES=("${PIPESTATUS[@]}")
    CSV_EXPORT_RC="${CSV_CODES[0]}"
    [ "${CSV_CODES[1]}" -eq 0 ] || CSV_EXPORT_RC=41
    if [ "$CSV_EXPORT_RC" -eq 0 ]; then
        CSV_EXPORT_STATUS="PASS"
    else
        CSV_EXPORT_STATUS="FAIL"
    fi

    sha256sum -- "${PROTECTED_PATHS[@]}" | _marte_run_tee protected_baseline_after.sha256 >/dev/null
    if [ "${PIPESTATUS[1]}" -eq 0 ] && cmp -s -- "$PROTECTED_BEFORE_RUN" "$protected_after"; then
        PROTECTED_BASELINE_INVARIANCE="PASS"
    else
        PROTECTED_BASELINE_INVARIANCE="FAIL"
    fi
    {
        printf 'PROTECTED_BASELINE_INVARIANCE=%s\n' "$PROTECTED_BASELINE_INVARIANCE"
        printf 'PROTECTED_SUCCESSOR_BASELINE_COUNT=34\n'
    } | _marte_run_tee protected_baseline_invariance.txt >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 64

    for protected_path in "$validation_log" "$csv_report" "$protected_after" "$invariance_report"; do
        [ -f "$protected_path" ] && sha256sum -- "$protected_path" | _marte_profile_append_hashes || return 64
    done
    if [ -f "$CSV_FILE" ]; then
        sha256sum -- "$CSV_FILE" | _marte_profile_append_hashes || return 64
    elif [ "$CSV_EXPORT_RC" -eq 0 ] || [ -e "$CSV_FILE" ] || [ -L "$CSV_FILE" ]; then
        return 64
    fi

    classify_s03h3_run \
        "$VALIDATOR_RC" \
        "$VALIDATION_TEE_RC" \
        "$validation_log" \
        "$CSV_EXPORT_RC" \
        "$PROTECTED_BASELINE_INVARIANCE" \
        "PASS" \
        "$MODE"

    {
        printf '============================================================\n'
        printf 'S03-H4 LAUNCHER SUMMARY\n'
        printf '============================================================\n'
        printf 'SCENARIO=S03H4\n'
        printf 'MODE=%s\n' "$MODE"
        printf 'DURATION=%s\n' "$duration"
        printf 'RUN_DIR=%s\n' "$run_dir"
        printf 'RUNNER_RC=%s\n' "$RUNNER_RC"
        printf 'VALIDATOR_RC=%s\n' "$VALIDATOR_RC"
        printf 'CSV_EXPORT_RC=%s\n' "$CSV_EXPORT_RC"
        printf 'DEPENDENCY_INTEGRITY_STATUS=PASS\n'
        printf 'PROTECTED_BASELINE_INVARIANCE=%s\n' "$PROTECTED_BASELINE_INVARIANCE"
        printf 'CSV_EXPORT_STATUS=%s\n' "$CSV_EXPORT_STATUS"
        printf 'MODE_STATUS=%s\n' "$PARSED_MODE_STATUS"
        printf 'PROFILE_CONFIG_STATUS=%s\n' "$PARSED_PROFILE_CONFIG_STATUS"
        printf 'PROFILE_RUNTIME_STATUS=%s\n' "$PARSED_PROFILE_RUNTIME_STATUS"
        printf 'OBSERVABILITY_STATUS=%s\n' "$PARSED_OBSERVABILITY_STATUS"
        printf 'DEBUG_IDLE_STATUS=%s\n' "$PARSED_DEBUG_IDLE_STATUS"
        printf 'FUNCTIONAL_STATUS=%s\n' "$PARSED_FUNCTIONAL_STATUS"
        printf 'SEMANTIC_STATUS=%s\n' "$PARSED_SEMANTIC_STATUS"
        printf 'TIMING_STATUS=%s\n' "$PARSED_TIMING_STATUS"
        printf 'MEASUREMENT_ELIGIBILITY=NO\n'
        printf 'BLOCK_REASON=%s\n' "$BLOCK_REASON"
        printf 'FINAL_RESULT=%s\n' "$FINAL_RESULT"
        printf 'FINAL_RC=%s\n' "$FINAL_RC"
        printf 'PERFORMANCE_MEASUREMENT_AUTHORIZED=NO\n'
        printf 'S04_AUTHORIZED=NO\n'
        printf 'MD00_AUTHORIZED=NO\n'
    } | _marte_run_tee launcher_summary.txt
    SUMMARY_CODES=("${PIPESTATUS[@]}")
    if [ "${SUMMARY_CODES[1]}" -ne 0 ]; then
        FINAL_RC=69
        FINAL_RESULT="FAIL_LAUNCHER_SUMMARY"
        BLOCK_REASON="LAUNCHER_SUMMARY_NOT_WRITTEN"
    else
        sha256sum -- "$launcher_summary" | _marte_profile_append_hashes || return 64
    fi

    _marte_profile_finalize || return $?
    _marte_runner_close

    printf 'RUN_DIR=%s\n' "$run_dir"
    printf 'FINAL_RESULT=%s\n' "$FINAL_RESULT"
    printf 'FINAL_RC=%s\n' "$FINAL_RC"

    _marte_profile_cleanup
    trap - EXIT HUP INT TERM
    return "$FINAL_RC"
}

if [ "${S03H4_LAUNCHER_LIB_ONLY:-0}" = "1" ]; then
    if [ "${BASH_SOURCE[0]}" != "$0" ]; then
        return 0
    fi
    printf 'S03H4_LAUNCHER_LIB_ONLY=1 requires source.\n' >&2
    exit 3
fi

case "$#" in
    1)
        case "$1" in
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
    3)
        [ "$1" = "S03H4" ] || {
            print_usage >&2
            exit 2
        }
        is_positive_decimal "$2" || {
            printf 'Invalid duration: %s\n' "$2" >&2
            exit 2
        }
        case "$3" in
            MINIMAL|TEST|DIAGNOSTIC) ;;
            *)
                printf 'Unrecognized profile: %s\n' "$3" >&2
                exit 2
                ;;
        esac
        run_s03h4 "$2" "$3"
        exit $?
        ;;
    *)
        print_usage >&2
        exit 2
        ;;
esac
