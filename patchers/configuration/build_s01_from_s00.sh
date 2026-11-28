#!/usr/bin/env bash
set -eu

SUITE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"

DEFAULT_SOURCE="$SUITE/configurations/generated/S00/smoke_s0_core.marte"
DEFAULT_OUTPUT="$SUITE/configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte"

SOURCE="${1:-$DEFAULT_SOURCE}"
OUTPUT="${2:-$DEFAULT_OUTPUT}"

EXPECTED_SOURCE_SHA256="49a9b48595aab88cd8fd11d1e58ace4ab11d7d0a649e9b143bdc25c8866253d5"
EXPECTED_OUTPUT_SHA256="1513e1ca72eba56d53079ac7328908f12ddc72772456e2d75bcbacb6465d2427"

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

fail() {
    code="$1"
    shift
    printf "ERROR: %s\n" "$*" >&2
    exit "$code"
}

if [ ! -f "$SOURCE" ]; then
    fail 2 "Source configuration not found: $SOURCE"
fi

SOURCE_SHA256="$(sha256sum "$SOURCE" | awk '{print $1}')"

if [ "$SOURCE_SHA256" != "$EXPECTED_SOURCE_SHA256" ]; then
    fail 3 "Unrecognized source configuration hash: $SOURCE_SHA256"
fi

if grep -q 'State1_Thread1_CycleTime' "$SOURCE"; then
    fail 4 "Source configuration already contains the S01 signal"
fi

l2_prepare_output "$OUTPUT" "$SUITE" "$( [ "$#" -ge 2 ] && printf YES || printf NO )" "$SOURCE" ||
    fail 5 "Output boundary could not be established: $OUTPUT"
TMP="$(mktemp "/proc/self/fd/$L2_DIR_FD/.s01_candidate.XXXXXX")" || fail 5 "Temporary output creation failed"
cleanup() { rm -f -- "$TMP"; }
trap cleanup EXIT HUP INT TERM
if [ -e "$OUTPUT" ]; then
    if [ ! -f "$OUTPUT" ]; then fail 5 "Output is not a regular file: $OUTPUT"; fi
    OUTPUT_SHA256="$(sha256sum -- "$OUTPUT" | awk '{print $1}')"
    if [ "$OUTPUT_SHA256" = "$EXPECTED_OUTPUT_SHA256" ]; then
        printf "RESULT ALREADY PRESENT AND CORRECT\n"
        printf "Output: %s\n" "$OUTPUT"
        printf "SHA-256: %s\n" "$OUTPUT_SHA256"
        exit 0
    fi
    fail 6 "Output exists with unexpected content: $OUTPUT"
fi
l2_check_directory || fail 5 "Output directory changed"

set +e
awk '
BEGIN {
    inGamDisplay = 0
    inInputSignals = 0
    inOutputSignals = 0
    inputInsertions = 0
    outputInsertions = 0
}

{
    if ($0 ~ /^        \+GAMDisplay[[:space:]]*=[[:space:]]*\{[[:space:]]*$/) {
        inGamDisplay = 1
    }

    if (inGamDisplay &&
        $0 ~ /^            InputSignals[[:space:]]*=[[:space:]]*\{[[:space:]]*$/) {
        inInputSignals = 1
    }

    if (inGamDisplay &&
        $0 ~ /^            OutputSignals[[:space:]]*=[[:space:]]*\{[[:space:]]*$/) {
        inOutputSignals = 1
    }

    if (inInputSignals &&
        $0 ~ /^            \}[[:space:]]*$/) {
        print "                State1_Thread1_CycleTime = {"
        print "                    Alias = State1.Thread1_CycleTime"
        print "                    DataSource = Timings"
        print "                    Type = uint32"
        print "                }"
        inputInsertions++
        inInputSignals = 0
    }

    if (inOutputSignals &&
        $0 ~ /^            \}[[:space:]]*$/) {
        print "                State1_Thread1_CycleTime = {"
        print "                    DataSource = Display"
        print "                    Type = uint32"
        print "                }"
        print "            }  "
        outputInsertions++
        inOutputSignals = 0
        next
    }

    print

    if (inGamDisplay &&
        $0 ~ /^        \}[[:space:]]*$/) {
        inGamDisplay = 0
    }
}

END {
    if (inputInsertions != 1 || outputInsertions != 1) {
        exit 42
    }
}
' "$SOURCE" > "$TMP"

AWK_RC=$?
set -e

if [ "$AWK_RC" -ne 0 ]; then
    fail 7 "Transformation was not applied uniquely; awk code: $AWK_RC"
fi

GENERATED_SHA256="$(sha256sum "$TMP" | awk '{print $1}')"

if [ "$GENERATED_SHA256" != "$EXPECTED_OUTPUT_SHA256" ]; then
    fail 8 "Generated output differs from manual S01: $GENERATED_SHA256"
fi

chmod 0644 -- "$TMP" || fail 5 "Output mode could not be set"
l2_publish "$TMP" || fail 6 "Exclusive output publication failed: $OUTPUT"

printf "PATCH S00 -> S01 COMPLETED\n"
printf "Source: %s\n" "$SOURCE"
printf "Output: %s\n" "$OUTPUT"
printf "Source SHA-256: %s\n" "$SOURCE_SHA256"
printf "Output SHA-256: %s\n" "$GENERATED_SHA256"
