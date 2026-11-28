#!/usr/bin/env bash
set -u
set -o pipefail

PATCHER_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
SUITE="$(cd -- "$PATCHER_DIR/../.." && pwd -P)"

PARENT="$SUITE/configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte"
OUTPUT_DIR="$SUITE/configurations/generated/S03H3/from_patcher"
OUTPUT="$OUTPUT_DIR/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte"
VERIFIER="$SUITE/scenarios/S03H3_execution_profiles/verify_s03h3_minimal_structure.py"
EXPECTED_PARENT_SHA256="d037561b32760fbd0e2aec9f1eefc5efda27b1918eca4742c89092a8a2f7e92e"

# Local publication boundary: no shared service or public configuration.
l2_prepare_output() {
    local target="$1" suite="$2" explicit="$3" source="$4" prepared
    prepared="$(python3 - "$target" "$suite" "$explicit" "$source" <<'PY_L2_PREPARE'
import os, re, stat, sys
from pathlib import Path

def f02(value):
    if not value.startswith('/') or value == '/' or any(
        part in ('', '.', '..') or re.fullmatch(r'[A-Za-z0-9._ -]+', part, flags=re.ASCII) is None
        for part in value.split('/')[1:]
    ):
        raise ValueError('Invalid absolute F02 path: ' + value)

try:
    target, suite, explicit, source = sys.argv[1:]
    for value in (target, suite, source):
        f02(value)
    suite = Path(suite).resolve(strict=True)
    # Explicit output arguments select their operation-local parent. Default
    # outputs are confined to configurations in this physical installation.
    requested = Path(target).parent
    parent = requested.resolve(strict=False)
    f02(str(parent))
    f02(str(Path(source).resolve(strict=True)))
    boundary = parent if explicit == 'YES' else suite / 'configurations'
    if not parent.is_relative_to(boundary):
        raise ValueError('Output escapes the active configuration directory')
    if os.path.lexists(target):
        physical = Path(target).resolve(strict=True)
        if not physical.is_relative_to(boundary) or not physical.is_file():
            raise ValueError('Output target is outside its operation boundary or not regular')
    # Resolve safe aliases first; then open physical components without following
    # substitutions. All creation uses a pinned directory, including ancestors.
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parent.parts[1:]:
            try:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(part, 0o755, dir_fd=fd)
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        actual = requested.resolve(strict=True)
        check = actual.stat()
        if actual != parent or (check.st_dev, check.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError('Output directory changed during preparation')
        print(parent)
        print(str(info.st_dev) + ':' + str(info.st_ino))
    finally:
        os.close(fd)
except (OSError, ValueError, RuntimeError) as error:
    print('ERROR: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_L2_PREPARE
)" || return 1
    L2_PARENT="${prepared%$'\n'*}"
    L2_ID="${prepared##*$'\n'}"
    L2_TARGET="$target"
    exec {L2_DIR_FD}< "$L2_PARENT" || return 1
    l2_check_directory
}

l2_check_directory() {
    python3 - "$L2_DIR_FD" "$L2_ID" "$L2_TARGET" "$L2_PARENT" <<'PY_L2_CHECK'
import os, sys
from pathlib import Path
try:
    fd, identity, target, parent = sys.argv[1:]
    pinned = os.fstat(int(fd))
    actual = Path(target).parent.resolve(strict=True)
    current = actual.stat()
    if (str(pinned.st_dev) + ':' + str(pinned.st_ino) != identity
        or actual != Path(parent)
        or (current.st_dev, current.st_ino) != (pinned.st_dev, pinned.st_ino)):
        raise ValueError('Output directory changed before writing')
except (OSError, ValueError, RuntimeError) as error:
    print('ERROR: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_L2_CHECK
}

l2_publish() {
    # The temporary and final name share the pinned directory. link() is atomic
    # and refuses every existing leaf, including dangling links and collisions.
    l2_check_directory || return 1
    python3 - "$L2_DIR_FD" "$1" "$L2_TARGET" <<'PY_L2_PUBLISH'
import os, sys
from pathlib import Path
try:
    fd = int(sys.argv[1])
    os.link(Path(sys.argv[2]).name, Path(sys.argv[3]).name,
            src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
except OSError as error:
    print('ERROR: Exclusive publication failed: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_L2_PUBLISH
    local publication_rc=$?
    [ "$publication_rc" -eq 0 ] || return "$publication_rc"
    l2_check_directory
}

TEMP_OUTPUT=""

cleanup() {
    if [ -n "$TEMP_OUTPUT" ]; then
        rm -f -- "$TEMP_OUTPUT"
    fi
}
trap cleanup EXIT HUP INT TERM

fail() {
    local code="$1"
    local reason="$2"
    printf 'PATCHER_STATUS=FAIL\n' >&2
    printf 'PATCHER_ERROR=%s\n' "$reason" >&2
    printf 'SOURCE_MODIFIED_IN_PLACE=NO\n' >&2
    exit "$code"
}

if [ "$#" -ne 0 ]; then
    printf 'Usage: %s\n' "$0" >&2
    exit 2
fi

if [ ! -f "$PARENT" ]; then
    fail 10 "CANONICAL_TEST_PARENT_MISSING"
fi
if [ ! -f "$VERIFIER" ]; then
    fail 11 "MINIMAL_VERIFIER_MISSING"
fi

PARENT_SHA256_BEFORE="$(sha256sum -- "$PARENT" | awk '{print $1}')" || \
    fail 12 "PARENT_HASH_UNAVAILABLE"
if [ "$PARENT_SHA256_BEFORE" != "$EXPECTED_PARENT_SHA256" ]; then
    fail 13 "CANONICAL_TEST_PARENT_SHA256_MISMATCH"
fi

if ! l2_prepare_output "$OUTPUT" "$SUITE" NO "$PARENT"; then
    fail 14 "OUTPUT_DIRECTORY_CREATION_FAILED"
fi
TEMP_OUTPUT="$(mktemp "/proc/self/fd/$L2_DIR_FD/.s03h3_minimal.XXXXXX")" || \
    fail 15 "TEMPORARY_OUTPUT_CREATION_FAILED"

if ! python3 - "$PARENT" "$TEMP_OUTPUT" <<'PY'
import sys
from pathlib import Path

parent = Path(sys.argv[1])
target = Path(sys.argv[2])
text = parent.read_bytes().decode("utf-8")

gamdisplay_start = "        +GAMDisplay = {\n"
writer_start = "        +IOGAM_Writer = {\n"
display_block = (
    "        +Display = {\n"
    "            Class = GAMDataSource\n"
    "        }\n"
)
old_functions = (
    "                    Functions = "
    "{GAMTimer SentinelProducer GAMDisplay IOGAM_Writer}"
)
new_functions = (
    "                    Functions = "
    "{GAMTimer SentinelProducer IOGAM_Writer}"
)

checks = {
    "GAMDISPLAY_ANCHOR": text.count(gamdisplay_start),
    "WRITER_ANCHOR": text.count(writer_start),
    "DISPLAY_BLOCK": text.count(display_block),
    "FUNCTIONS_ANCHOR": text.count(old_functions),
    "MINIMAL_FUNCTIONS_PREEXISTING": text.count(new_functions),
}
if checks != {
    "GAMDISPLAY_ANCHOR": 1,
    "WRITER_ANCHOR": 1,
    "DISPLAY_BLOCK": 1,
    "FUNCTIONS_ANCHOR": 1,
    "MINIMAL_FUNCTIONS_PREEXISTING": 0,
}:
    for name, value in checks.items():
        print(f"{name}_COUNT={value}", file=sys.stderr)
    raise SystemExit(20)

start = text.index(gamdisplay_start)
end = text.index(writer_start, start)
if end <= start:
    raise SystemExit(21)

result = text[:start] + text[end:]
result = result.replace(display_block, "", 1)
result = result.replace(old_functions, new_functions, 1)
target.write_bytes(result.encode("utf-8"))
PY
then
    fail 16 "STRUCTURAL_TRANSFORMATION_FAILED"
fi

PARENT_SHA256_AFTER="$(sha256sum -- "$PARENT" | awk '{print $1}')" || \
    fail 17 "PARENT_POST_HASH_UNAVAILABLE"
if [ "$PARENT_SHA256_AFTER" != "$PARENT_SHA256_BEFORE" ]; then
    fail 18 "SOURCE_MODIFIED_IN_PLACE"
fi

if ! python3 "$VERIFIER" CANONICAL "$PARENT" "$TEMP_OUTPUT"; then
    fail 19 "CANONICAL_STRUCTURAL_COMPLETENESS_FAILED"
fi

if [ -e "$OUTPUT" ]; then
    if [ ! -f "$OUTPUT" ]; then
        fail 20 "OUTPUT_EXISTS_NOT_REGULAR_FILE"
    fi
    if ! cmp -s -- "$TEMP_OUTPUT" "$OUTPUT"; then
        fail 21 "EXISTING_OUTPUT_DIFFERS_FROM_DETERMINISTIC_RESULT"
    fi
    if ! python3 "$VERIFIER" CANONICAL "$PARENT" "$OUTPUT" >/dev/null; then
        fail 22 "EXISTING_OUTPUT_COMPLETENESS_FAILED"
    fi
    printf 'PATCHER_RESULT=ALREADY_VALID\n'
else
    chmod 0644 -- "$TEMP_OUTPUT" || fail 23 "OUTPUT_MODE_SET_FAILED"
    l2_publish "$TEMP_OUTPUT" || fail 24 "OUTPUT_PUBLICATION_FAILED"
    if ! python3 "$VERIFIER" CANONICAL "$PARENT" "$OUTPUT" >/dev/null; then
        fail 25 "PUBLISHED_OUTPUT_COMPLETENESS_FAILED"
    fi
    printf 'PATCHER_RESULT=CREATED\n'
fi

OUTPUT_SHA256="$(sha256sum -- "$OUTPUT" | awk '{print $1}')" || \
    fail 26 "OUTPUT_HASH_UNAVAILABLE"
printf 'PATCHER_STATUS=PASS\n'
printf 'PATCHER_DETERMINISM=PASS\n'
printf 'PATCHER_PARENT_HASH_MATCH=PASS\n'
printf 'CANONICAL_STRUCTURAL_COMPLETENESS_STATUS=PASS\n'
printf 'SOURCE_MODIFIED_IN_PLACE=NO\n'
printf 'MINIMAL_CONFIG=%s\n' "$OUTPUT"
printf 'MINIMAL_CONFIG_SHA256=%s\n' "$OUTPUT_SHA256"
