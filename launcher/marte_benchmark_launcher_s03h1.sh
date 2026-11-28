#!/usr/bin/env bash
set -u
set -o pipefail

LAUNCHER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CANDIDATE_ROOT="$(cd "$LAUNCHER_DIR/.." && pwd)"

if [ "$#" -eq 1 ] && { [ "$1" = --help ] || [ "$1" = -h ]; }; then
    printf 'Usage: %s S03H1 <duration-seconds> TEST|DIAGNOSTIC\n' "$0"
    exit 0
fi
SUITE="$(cd -- "$LAUNCHER_DIR/.." && pwd -P)" || exit 50
if [ -n "${MARTE_BENCHMARK_SUITE_ROOT-}" ]; then
    _marte_alternative="$(python3 - "$MARTE_BENCHMARK_SUITE_ROOT" <<'PY_SUITE'
import os, re, sys
p=sys.argv[1]
if not p.startswith('/') or p=='/' or any(s in ('','.','..') or re.fullmatch(r'[A-Za-z0-9._ -]+',s,re.ASCII) is None for s in p[1:].split('/')):
    sys.exit(1)
try: print(os.path.realpath(p,strict=True))
except OSError: sys.exit(1)
PY_SUITE
)" || exit 50
    if [ "$_marte_alternative" != "$SUITE" ]; then
        python3 - "$_marte_alternative" <<'PY_COMPLETE_SUITE' || exit 50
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
        [ "${S03H3_TEST_ONLY_OVERRIDE-}" = YES ] || exit 2
        SUITE="$_marte_alternative"
    fi
fi
PATCHER="$SUITE/patchers/configuration/build_s03h1_from_s02.sh"
VALIDATOR="$SUITE/scenarios/S03H1_execution_profiles/validate.sh"
CONFIG_VERIFIER="$SUITE/scenarios/S03H1_execution_profiles/verify_s03h1_config.py"
CSV_EXPORTER="$SUITE/scenarios/S03H1_execution_profiles/export_s03_csv.py"
TEST_CONFIG="$SUITE/configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte"
DIAGNOSTIC_CONFIG="$SUITE/configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_diagnostic_from_s02.marte"

RUNNER="$SUITE/common/marte_runner.sh"
LIVE_PATHS="$SUITE/common/paths.sh"
LIVE_ENVIRONMENT="$SUITE/common/environment.sh"
LIVE_OPERATIONAL_LAUNCHER="$SUITE/launcher/marte_benchmark_launcher.sh"
LIVE_PATCHER_S01="$SUITE/patchers/configuration/build_s01_from_s00.sh"
LIVE_PATCHER_S02="$SUITE/patchers/configuration/build_s02_from_s01.sh"
LIVE_PATCHER_S03="$SUITE/patchers/configuration/build_s03_from_s02.sh"
LIVE_VALIDATOR_S02="$SUITE/scenarios/S02_binary_recording/validate.sh"
LIVE_VALIDATOR_S03="$SUITE/scenarios/S03_semantic_sentinels/validate.sh"
LIVE_PARSER_S03="$SUITE/scenarios/S03_semantic_sentinels/parse_s03_binary.py"
LIVE_S00_CONFIG="$SUITE/configurations/generated/S00/smoke_s0_core.marte"
LIVE_S01_CONFIG="$SUITE/configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte"
LIVE_S02_CONFIG="$SUITE/configurations/generated/S02/from_patcher/smoke_s2_binary_recording_from_s01.marte"
LIVE_S03_CONFIG="$SUITE/configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte"

EXPECTED_TEST_CONFIG_SHA256="d037561b32760fbd0e2aec9f1eefc5efda27b1918eca4742c89092a8a2f7e92e"
EXPECTED_DIAGNOSTIC_CONFIG_SHA256="cd999ff249452298d650a22c8fe5b0b03bf48c0735f4630befdec8209cbb13a3"
EXPECTED_PATCHER_SHA256="0d0946dbc5d612e5447c5f37fd9fddf24b8645374bff0f79ab1d25e45fd55e88"
EXPECTED_VALIDATOR_SHA256="82b3c1eecd679b65b06fe522b852668b8d104686132a17f05b2059d60d2dc69c"
EXPECTED_CONFIG_VERIFIER_SHA256="2f1c41b186bd2e79a9fb51fab0461a7a0dce104bf0852c0ec1ade2c55a017443"
EXPECTED_CSV_EXPORTER_SHA256="f742f12051009d743bdc74420899b8d0c25c7663ad3f93accd444fdb6121a3d5"

print_usage() {
    printf "Usage:\n"
    printf "  %s S03H1 <duration-seconds> TEST\n" "$0"
    printf "  %s S03H1 <duration-seconds> DIAGNOSTIC\n" "$0"
    printf "\n"
    printf "The candidate does not install or modify the S03 R3 baseline.\n"
}

fail() {
    code="$1"
    shift
    printf "S03_H1_LAUNCHER_STATUS=FAIL\n" >&2
    printf "S03_H1_LAUNCHER_ERROR=%s\n" "$*" >&2
    exit "$code"
}

validate_duration() {
    candidate_duration="$1"
    case "$candidate_duration" in
        *[!0-9]*|"")
            return 1
            ;;
    esac
    [ "$candidate_duration" -gt 0 ]
}

verify_hash() {
    candidate_file="$1"
    candidate_expected="$2"
    candidate_label="$3"
    if [ ! -f "$candidate_file" ]; then
        printf "HASH_CHECK=%s STATUS=MISSING FILE=%s\n" \
            "$candidate_label" "$candidate_file" >&2
        return 1
    fi
    candidate_actual="$(sha256sum -- "$candidate_file" | awk '{print $1}')"
    printf "HASH_CHECK=%s EXPECTED=%s ACTUAL=%s FILE=%s\n" \
        "$candidate_label" "$candidate_expected" "$candidate_actual" "$candidate_file"
    [ "$candidate_actual" = "$candidate_expected" ]
}

verify_candidate_components() {
    verify_hash "$PATCHER" "$EXPECTED_PATCHER_SHA256" "S03H1_PATCHER" || return 1
    verify_hash "$VALIDATOR" "$EXPECTED_VALIDATOR_SHA256" "S03H1_VALIDATOR" || return 1
    verify_hash "$CONFIG_VERIFIER" "$EXPECTED_CONFIG_VERIFIER_SHA256" "S03H1_CONFIG_VERIFIER" || return 1
    verify_hash "$CSV_EXPORTER" "$EXPECTED_CSV_EXPORTER_SHA256" "S03H1_CSV_EXPORTER" || return 1
    verify_hash "$CANDIDATE_CONFIG" "$EXPECTED_CANDIDATE_CONFIG_SHA256" "S03H1_${MODE}_CONFIG" || return 1
    return 0
}

PROTECTED_PATHS=(
    "$LIVE_OPERATIONAL_LAUNCHER"
    "$LIVE_S00_CONFIG"
    "$LIVE_S01_CONFIG"
    "$LIVE_S02_CONFIG"
    "$LIVE_S03_CONFIG"
    "$LIVE_PATCHER_S01"
    "$LIVE_PATCHER_S02"
    "$LIVE_PATCHER_S03"
    "$LIVE_VALIDATOR_S02"
    "$LIVE_VALIDATOR_S03"
    "$LIVE_PARSER_S03"
    "$RUNNER"
    "$LIVE_PATHS"
    "$LIVE_ENVIRONMENT"
)
PROTECTED_EXPECTED_HASHES=(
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
)

verify_protected_baseline() {
    candidate_index=0
    while [ "$candidate_index" -lt "${#PROTECTED_PATHS[@]}" ]; do
        verify_hash \
            "${PROTECTED_PATHS[$candidate_index]}" \
            "${PROTECTED_EXPECTED_HASHES[$candidate_index]}" \
            "PROTECTED_${candidate_index}" || return 1
        candidate_index=$((candidate_index + 1))
    done
    return 0
}

write_protected_hashes() {
    candidate_destination="$1"
    sha256sum -- "${PROTECTED_PATHS[@]}" >"$candidate_destination"
}

parse_contract_field() {
    candidate_field="$1"
    candidate_file="$2"
    PARSED_FIELD_VALUE=""
    PARSED_FIELD_ERROR=""
    if [ ! -f "$candidate_file" ]; then
        PARSED_FIELD_ERROR="NO_FILE"
        return 1
    fi
    candidate_count="$(grep -Ec "^${candidate_field}=[A-Z][A-Z0-9_]*$" "$candidate_file" || true)"
    candidate_any_count="$(grep -Ec "^${candidate_field}=" "$candidate_file" || true)"
    if [ "$candidate_any_count" -eq 0 ]; then
        PARSED_FIELD_ERROR="MISSING"
        return 1
    fi
    if [ "$candidate_any_count" -ne 1 ]; then
        PARSED_FIELD_ERROR="DUPLICATED"
        return 1
    fi
    if [ "$candidate_count" -ne 1 ]; then
        PARSED_FIELD_ERROR="MALFORMED"
        return 1
    fi
    PARSED_FIELD_VALUE="$(sed -n "s/^${candidate_field}=//p" "$candidate_file")"
    return 0
}

classify_s03h1_run() {
    classify_validator_rc="$1"
    classify_tee_rc="$2"
    classify_validation_file="$3"
    classify_csv_rc="$4"
    classify_invariance_status="$5"

    FINAL_RC=20
    FINAL_RESULT="INCONCLUSIVE"
    BLOCK_REASON="NONE"
    PARSED_MODE_STATUS="NOT_EVALUATED"
    PARSED_PROFILE_CONFIG_STATUS="NOT_EVALUATED"
    PARSED_OBSERVABILITY_STATUS="NOT_EVALUATED"
    PARSED_FUNCTIONAL_STATUS="NOT_EVALUATED"
    PARSED_SEMANTIC_STATUS="NOT_EVALUATED"
    PARSED_TIMING_STATUS="NOT_EVALUATED"
    PARSED_MEASUREMENT_ELIGIBILITY="NOT_EVALUATED"

    if [ "$classify_tee_rc" -ne 0 ]; then
        FINAL_RC=67
        FINAL_RESULT="FAIL_VALIDATION_LOG"
        BLOCK_REASON="VALIDATION_LOG_NOT_WRITTEN"
        return 0
    fi

    CONTRACT_PARSE_ERROR="NONE"
    for candidate_field in \
        MODE_STATUS \
        PROFILE_CONFIG_STATUS \
        OBSERVABILITY_STATUS \
        FUNCTIONAL_STATUS \
        SEMANTIC_STATUS \
        TIMING_STATUS \
        MEASUREMENT_ELIGIBILITY
    do
        if parse_contract_field "$candidate_field" "$classify_validation_file"; then
            case "$candidate_field" in
                MODE_STATUS) PARSED_MODE_STATUS="$PARSED_FIELD_VALUE" ;;
                PROFILE_CONFIG_STATUS) PARSED_PROFILE_CONFIG_STATUS="$PARSED_FIELD_VALUE" ;;
                OBSERVABILITY_STATUS) PARSED_OBSERVABILITY_STATUS="$PARSED_FIELD_VALUE" ;;
                FUNCTIONAL_STATUS) PARSED_FUNCTIONAL_STATUS="$PARSED_FIELD_VALUE" ;;
                SEMANTIC_STATUS) PARSED_SEMANTIC_STATUS="$PARSED_FIELD_VALUE" ;;
                TIMING_STATUS) PARSED_TIMING_STATUS="$PARSED_FIELD_VALUE" ;;
                MEASUREMENT_ELIGIBILITY) PARSED_MEASUREMENT_ELIGIBILITY="$PARSED_FIELD_VALUE" ;;
            esac
        elif [ "$CONTRACT_PARSE_ERROR" = "NONE" ]; then
            CONTRACT_PARSE_ERROR="${candidate_field}_${PARSED_FIELD_ERROR}"
        fi
    done

    if [ "$CONTRACT_PARSE_ERROR" != "NONE" ]; then
        FINAL_RC=22
        FINAL_RESULT="INCONCLUSIVE_S03H1_CONTRACT"
        BLOCK_REASON="$CONTRACT_PARSE_ERROR"
        return 0
    fi
    if [ "$PARSED_MEASUREMENT_ELIGIBILITY" != "NO" ]; then
        FINAL_RC=22
        FINAL_RESULT="INCONCLUSIVE_S03H1_CONTRACT"
        BLOCK_REASON="ELIGIBILITY_CONTRACT_VIOLATION_${PARSED_MEASUREMENT_ELIGIBILITY}"
        return 0
    fi
    if [ "$classify_invariance_status" != "PASS" ]; then
        FINAL_RC=71
        FINAL_RESULT="FAIL_PROTECTED_BASELINE_CHANGED"
        BLOCK_REASON="PROTECTED_BASELINE_INVARIANCE_${classify_invariance_status}"
        return 0
    fi
    if [ "$classify_csv_rc" -ne 0 ]; then
        FINAL_RC=70
        FINAL_RESULT="FAIL_DERIVED_CSV_EXPORT"
        BLOCK_REASON="CSV_EXPORT_RC_${classify_csv_rc}"
        return 0
    fi

    case "$classify_validator_rc" in
        0|10|11)
            ;;
        20|21)
            FINAL_RC=20
            FINAL_RESULT="S03H1_VALIDATION_INCONCLUSIVE"
            BLOCK_REASON="VALIDATOR_RC_${classify_validator_rc}"
            return 0
            ;;
        *)
            FINAL_RC=68
            FINAL_RESULT="FAIL_VALIDATOR_EXIT"
            BLOCK_REASON="UNRECOGNISED_VALIDATOR_RC_${classify_validator_rc}"
            return 0
            ;;
    esac

    for candidate_status in \
        "$PARSED_MODE_STATUS" \
        "$PARSED_PROFILE_CONFIG_STATUS" \
        "$PARSED_OBSERVABILITY_STATUS" \
        "$PARSED_FUNCTIONAL_STATUS" \
        "$PARSED_SEMANTIC_STATUS"
    do
        if [ "$candidate_status" != "PASS" ]; then
            FINAL_RC=25
            FINAL_RESULT="S03H1_CONTRACT_STATUS_NOT_PASS"
            BLOCK_REASON="REQUIRED_STATUS_${candidate_status}"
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
            FINAL_RESULT="INCONCLUSIVE_TIMING_CONTRACT"
            BLOCK_REASON="TIMING_STATUS_${PARSED_TIMING_STATUS}"
            ;;
    esac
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

run_s03h1() {
    duration="$1"
    MODE="$2"

    case "$MODE" in
        TEST)
            CANDIDATE_CONFIG="$TEST_CONFIG"
            EXPECTED_CANDIDATE_CONFIG_SHA256="$EXPECTED_TEST_CONFIG_SHA256"
            ;;
        DIAGNOSTIC)
            CANDIDATE_CONFIG="$DIAGNOSTIC_CONFIG"
            EXPECTED_CANDIDATE_CONFIG_SHA256="$EXPECTED_DIAGNOSTIC_CONFIG_SHA256"
            ;;
        *)
            printf "ERROR: Unrecognized MODE: %s\n" "$MODE" >&2
            return 2
            ;;
    esac

    if [ ! -d "$SUITE" ]; then
        printf "ERROR: Operational suite missing: %s\n" "$SUITE" >&2
        return 50
    fi
    if ! verify_candidate_components; then
        printf "ERROR: Candidate integrity not demonstrated.\n" >&2
        return 51
    fi
    if ! verify_protected_baseline; then
        printf "ERROR: Protected baseline missing or hash unexpected.\n" >&2
        return 52
    fi

    source "$RUNNER" || return 60
    _marte_profile_work || return $?
    GENERATED_CONFIG="$_marte_work_path/generated_${MODE}.marte"
    PATCHER_LOG="$_marte_work_path/patcher.log"
    PROTECTED_BEFORE="$_marte_work_path/protected_baseline_before.sha256"

    "$PATCHER" "$LIVE_S02_CONFIG" "$GENERATED_CONFIG" "$MODE" >"$PATCHER_LOG" 2>&1
    PATCHER_RC=$?
    if [ "$PATCHER_RC" -ne 0 ]; then
        printf "ERROR: Candidate patcher failed rc=%s\n" "$PATCHER_RC" >&2
        cat -- "$PATCHER_LOG" >&2
        return 54
    fi
    if ! cmp -s -- "$GENERATED_CONFIG" "$CANDIDATE_CONFIG"; then
        printf "ERROR: Generated configuration differs from packaged configuration.\n" >&2
        return 55
    fi

    write_protected_hashes "$PROTECTED_BEFORE" || return 56

    if [ ! -f "$LIVE_PATHS" ]; then
        printf "ERROR: paths.sh missing: %s\n" "$LIVE_PATHS" >&2
        return 57
    fi
    # shellcheck source=/dev/null
    source "$LIVE_PATHS" || return 57
    CONSTANT_GAM_LIB_DIR="$MARTE2_COMPONENTS_ROOT/Build/$MARTE_TARGET/Components/GAMs/ConstantGAM"
    CONSTANT_GAM_LIB="$CONSTANT_GAM_LIB_DIR/ConstantGAM.so"
    if [ ! -f "$CONSTANT_GAM_LIB" ]; then
        printf "ERROR: ConstantGAM missing: %s\n" "$CONSTANT_GAM_LIB" >&2
        return 58
    fi
    case ":${LD_LIBRARY_PATH-}:" in
        *":${CONSTANT_GAM_LIB_DIR}:"*) ;;
        *)
            if [ -n "${LD_LIBRARY_PATH-}" ]; then
                LD_LIBRARY_PATH="${CONSTANT_GAM_LIB_DIR}:${LD_LIBRARY_PATH}"
            else
                LD_LIBRARY_PATH="$CONSTANT_GAM_LIB_DIR"
            fi
            ;;
    esac
    export LD_LIBRARY_PATH

    printf "============================================================\n"
    printf "S03-H1 EXECUTION PROFILES - CANDIDATE RUN\n"
    printf "============================================================\n"
    printf "MODE=%s\n" "$MODE"
    printf "DURATION=%s\n" "$duration"
    printf "CURRENT_OPERATIONAL_BASELINE=S03_R3_INSTALLED\n"
    printf "S03_H1_INSTALLATION_AUTHORIZED=NO\n"

    _marte_profile_runner "S03H1_${MODE}_launcher" "$CANDIDATE_CONFIG" State1 "$duration" || return $?
    case "${RUN_DIR##*/}" in *_S03H1_${MODE}_launcher) ;; *) return 62 ;; esac

    RUN_LOG="$RUN_DIR/run.log"
    RUNNER_SUMMARY="$RUN_DIR/runner_summary.txt"
    RUN_HASHES="$RUN_DIR/hashes.sha256"
    OUTPUT_FILE="$RUN_DIR/s03_output.bin"
    CSV_FILE="$RUN_DIR/s03_output.csv"
    MODE_FILE="$RUN_DIR/s03h1_mode.txt"
    VALIDATION_LOG="$RUN_DIR/validation.txt"
    CSV_REPORT="$RUN_DIR/csv_export.txt"
    LAUNCHER_SUMMARY="$RUN_DIR/launcher_summary.txt"
    PROTECTED_BEFORE_RUN="$RUN_DIR/protected_baseline_before.sha256"
    PROTECTED_AFTER_RUN="$RUN_DIR/protected_baseline_after.sha256"
    INVARIANCE_REPORT="$RUN_DIR/protected_baseline_invariance.txt"

    _marte_run_tee protected_baseline_before.sha256 <"$PROTECTED_BEFORE" >/dev/null || return 73
    {
        printf "SCENARIO=S03H1\n"
        printf "MODE=%s\n" "$MODE"
        printf "CANDIDATE_CONFIG_SHA256=%s\n" "$EXPECTED_CANDIDATE_CONFIG_SHA256"
        printf "S03_H1_INSTALLATION_AUTHORIZED=NO\n"
    } | _marte_run_tee s03h1_mode.txt >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 73

    { sha256sum -- \
        "$MODE_FILE" \
        "${BASH_SOURCE[0]}" \
        "$PATCHER" \
        "$VALIDATOR" \
        "$CONFIG_VERIFIER" \
        "$CSV_EXPORTER" \
        "$LIVE_PARSER_S03" \
        "$RUN_LOG" \
        "$RUNNER_SUMMARY" &&
      { if [ -e "$OUTPUT_FILE" ] || [ -L "$OUTPUT_FILE" ]; then
            sha256sum -- "$OUTPUT_FILE"
        fi; } &&
      sha256sum -- "$PROTECTED_BEFORE_RUN" \
        "${PROTECTED_PATHS[@]}"; } \
        | _marte_profile_append_hashes || return 73

    S03_BASELINE_PARSER="$LIVE_PARSER_S03" \
        timeout 30s "$VALIDATOR" "$MODE" "$RUN_DIR" 2>&1 | _marte_run_tee validation.txt
    VALIDATION_CODES=("${PIPESTATUS[@]}")
    VALIDATOR_RC="${VALIDATION_CODES[0]}"
    VALIDATION_TEE_RC="${VALIDATION_CODES[1]}"

    _marte_profile_export 2>&1 | _marte_run_tee csv_export.txt
    CSV_CODES=("${PIPESTATUS[@]}")
    CSV_RC="${CSV_CODES[0]}"
    [ "${CSV_CODES[1]}" -eq 0 ] || CSV_RC=41

    sha256sum -- "${PROTECTED_PATHS[@]}" | _marte_run_tee protected_baseline_after.sha256 >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 73
    if cmp -s -- "$PROTECTED_BEFORE_RUN" "$PROTECTED_AFTER_RUN"; then
        PROTECTED_BASELINE_INVARIANCE="PASS"
    else
        PROTECTED_BASELINE_INVARIANCE="FAIL"
    fi
    {
        printf "PROTECTED_BASELINE_INVARIANCE=%s\n" "$PROTECTED_BASELINE_INVARIANCE"
        printf "CURRENT_OPERATIONAL_BASELINE=S03_R3_INSTALLED\n"
        printf "S03_H1_INSTALLATION_AUTHORIZED=NO\n"
    } | _marte_run_tee protected_baseline_invariance.txt >/dev/null
    [ "${PIPESTATUS[1]}" -eq 0 ] || return 73

    for evidence_file in \
        "$VALIDATION_LOG" \
        "$CSV_REPORT" \
        "$PROTECTED_AFTER_RUN" \
        "$INVARIANCE_REPORT"
    do
        if [ -f "$evidence_file" ]; then
            sha256sum -- "$evidence_file" | _marte_profile_append_hashes || return 73
        fi
    done
    if [ -f "$CSV_FILE" ]; then
        sha256sum -- "$CSV_FILE" | _marte_profile_append_hashes || return 73
    fi

    classify_s03h1_run \
        "$VALIDATOR_RC" \
        "$VALIDATION_TEE_RC" \
        "$VALIDATION_LOG" \
        "$CSV_RC" \
        "$PROTECTED_BASELINE_INVARIANCE"

    {
        printf "============================================================\n"
        printf "S03-H1 CANDIDATE LAUNCHER SUMMARY\n"
        printf "============================================================\n"
        printf "SCENARIO=S03H1\n"
        printf "MODE=%s\n" "$MODE"
        printf "DURATION=%s\n" "$duration"
        printf "RUN_DIR=%s\n" "$RUN_DIR"
        printf "RUNNER_RC=%s\n" "$RUNNER_RC"
        printf "VALIDATOR_RC=%s\n" "$VALIDATOR_RC"
        printf "CSV_EXPORT_RC=%s\n" "$CSV_RC"
        printf "CSV_STATUS=%s\n" "$( [ "$CSV_RC" -eq 0 ] && printf PASS || printf FAIL )"
        printf "MODE_STATUS=%s\n" "$PARSED_MODE_STATUS"
        printf "PROFILE_CONFIG_STATUS=%s\n" "$PARSED_PROFILE_CONFIG_STATUS"
        printf "OBSERVABILITY_STATUS=%s\n" "$PARSED_OBSERVABILITY_STATUS"
        printf "FUNCTIONAL_STATUS=%s\n" "$PARSED_FUNCTIONAL_STATUS"
        printf "SEMANTIC_STATUS=%s\n" "$PARSED_SEMANTIC_STATUS"
        printf "TIMING_STATUS=%s\n" "$PARSED_TIMING_STATUS"
        printf "MEASUREMENT_ELIGIBILITY=NO\n"
        printf "PROTECTED_BASELINE_INVARIANCE=%s\n" "$PROTECTED_BASELINE_INVARIANCE"
        printf "BLOCK_REASON=%s\n" "$BLOCK_REASON"
        printf "FINAL_RESULT=%s\n" "$FINAL_RESULT"
        printf "FINAL_RC=%s\n" "$FINAL_RC"
        printf "S03_H1_INSTALLATION_AUTHORIZED=NO\n"
        printf "CURRENT_OPERATIONAL_BASELINE=S03_R3_INSTALLED\n"
        printf "PERFORMANCE_MEASUREMENT_AUTHORIZED=NO\n"
        printf "S04_AUTHORIZED=NO\n"
        printf "MD00_AUTHORIZED=NO\n"
    } | _marte_run_tee launcher_summary.txt
    SUMMARY_CODES=("${PIPESTATUS[@]}")
    if [ "${SUMMARY_CODES[1]}" -ne 0 ]; then
        FINAL_RC=69
    else
        sha256sum -- "$LAUNCHER_SUMMARY" | _marte_profile_append_hashes || return 73
    fi

    _marte_profile_finalize || return $?
    _marte_runner_close

    printf "RUN_DIR=%s\n" "$RUN_DIR"
    printf "FINAL_RESULT=%s\n" "$FINAL_RESULT"
    printf "FINAL_RC=%s\n" "$FINAL_RC"

    _marte_profile_cleanup
    trap - EXIT HUP INT TERM
    return "$FINAL_RC"
}

if [ "${S03H1_LAUNCHER_LIB_ONLY:-0}" = "1" ]; then
    if [ "${BASH_SOURCE[0]}" != "$0" ]; then
        return 0
    fi
    printf "ERROR: S03H1_LAUNCHER_LIB_ONLY=1 requires source.\n" >&2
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
        if [ "$1" != "S03H1" ] && [ "$1" != "s03h1" ]; then
            print_usage >&2
            exit 2
        fi
        if ! validate_duration "$2"; then
            printf "ERROR: Invalid duration: %s\n" "$2" >&2
            exit 2
        fi
        case "$3" in
            TEST|DIAGNOSTIC) ;;
            *)
                printf "ERROR: Unrecognized MODE: %s\n" "$3" >&2
                exit 2
                ;;
        esac
        run_s03h1 "$2" "$3"
        exit $?
        ;;
    *)
        print_usage >&2
        exit 2
        ;;
esac
