#!/usr/bin/env bash
set -u

SUITE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"

SOURCE_CONFIG="$SUITE/configurations/generated/S01/from_patcher/smoke_s1_timing_from_s00.marte"
OUTPUT_DIR="$SUITE/configurations/generated/S02/from_patcher"
OUTPUT_CONFIG="$OUTPUT_DIR/smoke_s2_binary_recording_from_s01.marte"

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

EXPECTED_SOURCE_SHA256="1513e1ca72eba56d53079ac7328908f12ddc72772456e2d75bcbacb6465d2427"

if [ ! -f "$SOURCE_CONFIG" ]; then
    printf "SOURCE_STATUS=NOT_FOUND\n"
    printf "SOURCE_CONFIG=%s\n" "$SOURCE_CONFIG"
    exit 20
fi

ACTUAL_SOURCE_SHA256="$(sha256sum -- "$SOURCE_CONFIG" | awk '{print $1}')"

printf "SOURCE_CONFIG=%s\n" "$SOURCE_CONFIG"
printf "EXPECTED_SOURCE_SHA256=%s\n" "$EXPECTED_SOURCE_SHA256"
printf "ACTUAL_SOURCE_SHA256=%s\n" "$ACTUAL_SOURCE_SHA256"

if [ "$ACTUAL_SOURCE_SHA256" != "$EXPECTED_SOURCE_SHA256" ]; then
    printf "SOURCE_HASH_STATUS=MISMATCH\n"
    exit 21
fi

printf "SOURCE_HASH_STATUS=MATCH\n"

l2_prepare_output "$OUTPUT_CONFIG" "$SUITE" NO "$SOURCE_CONFIG" || exit 22
l2_check_directory || exit 22

TEMP_CONFIG="$(mktemp "/proc/self/fd/$L2_DIR_FD/.s02_candidate_XXXXXX.marte")"

if [ -z "$TEMP_CONFIG" ]; then
    printf "TEMPORARY_FILE_STATUS=FAIL\n"
    exit 22
fi

trap 'rm -f -- "$TEMP_CONFIG"' EXIT

python3 - "$SOURCE_CONFIG" "$TEMP_CONFIG" <<'PY'
import re
import sys
from pathlib import Path

source = Path(sys.argv[1])
destination = Path(sys.argv[2])

text = source.read_text(encoding="utf-8")

for forbidden in (
    "+IOGAM_Writer =",
    "+FileWriter =",
    "__MARTE_RUN_DIR__",
):
    if forbidden in text:
        print("SOURCE_ALREADY_CONTAINS_S02_CONTENT=" + forbidden)
        sys.exit(30)

writer_gam = """        +IOGAM_Writer = {
            Class = IOGAM
            InputSignals = {
                Counter = {
                    DataSource = DDB1
                    Type = uint32
                }
                Time = {
                    DataSource = DDB1
                    Type = uint32
                }
                State1_Thread1_CycleTime = {
                    Alias = State1.Thread1_CycleTime
                    DataSource = Timings
                    Type = uint32
                }
            }
            OutputSignals = {
                Counter = {
                    DataSource = FileWriter
                    Type = uint32
                }
                Time = {
                    DataSource = FileWriter
                    Type = uint32
                }
                State1_Thread1_CycleTime = {
                    DataSource = FileWriter
                    Type = uint32
                }
            }
        }
"""

file_writer = """        +FileWriter = {
            Class = FileDataSource::FileWriter
            NumberOfBuffers = 100
            CPUMask = 0x1
            StackSize = 10000000
            Filename = "__MARTE_RUN_DIR__/s02_output.bin"
            Overwrite = "yes"
            FileFormat = "binary"
            StoreOnTrigger = 0
            RefreshContent = 0
            Signals = {
                Counter = {
                    Type = uint32
                }
                Time = {
                    Type = uint32
                }
                State1_Thread1_CycleTime = {
                    Type = uint32
                }
            }
        }
"""

patched, functions_count = re.subn(
    r"(?m)^    }\n    \+Data = \{\n",
    writer_gam + "    }\n    +Data = {\n",
    text,
    count=1,
)

patched, data_count = re.subn(
    r"(?m)^    }\n    \+States = \{\n",
    file_writer + "    }\n    +States = {\n",
    patched,
    count=1,
)

patched, thread_count = re.subn(
    r"Functions = \{GAMTimer GAMDisplay\}",
    "Functions = {GAMTimer GAMDisplay IOGAM_Writer}",
    patched,
    count=1,
)

print("FUNCTIONS_TRANSFORM_COUNT=" + str(functions_count))
print("DATA_TRANSFORM_COUNT=" + str(data_count))
print("THREAD_TRANSFORM_COUNT=" + str(thread_count))

if (functions_count, data_count, thread_count) != (1, 1, 1):
    print("TRANSFORM_STATUS=FAIL")
    sys.exit(31)

checks = {
    "IOGAM_WRITER_COUNT": patched.count("+IOGAM_Writer ="),
    "FILE_WRITER_COUNT": patched.count("+FileWriter ="),
    "FILE_WRITER_CLASS_COUNT": patched.count("Class = FileDataSource::FileWriter"),
    "PLAIN_FILE_WRITER_CLASS_COUNT": patched.count("Class = FileWriter"),
    "FILEWRITER_OUTPUT_COUNT": patched.count("DataSource = FileWriter"),
    "RUN_DIR_PLACEHOLDER_COUNT": patched.count("__MARTE_RUN_DIR__"),
    "BINARY_FORMAT_COUNT": patched.count('FileFormat = "binary"'),
    "OVERWRITE_YES_COUNT": patched.count('Overwrite = "yes"'),
    "CONTINUOUS_MODE_COUNT": patched.count("StoreOnTrigger = 0"),
}

for name, value in checks.items():
    print(name + "=" + str(value))

expected = {
    "IOGAM_WRITER_COUNT": 1,
    "FILE_WRITER_COUNT": 1,
    "FILE_WRITER_CLASS_COUNT": 1,
    "PLAIN_FILE_WRITER_CLASS_COUNT": 0,
    "FILEWRITER_OUTPUT_COUNT": 3,
    "RUN_DIR_PLACEHOLDER_COUNT": 1,
    "BINARY_FORMAT_COUNT": 1,
    "OVERWRITE_YES_COUNT": 1,
    "CONTINUOUS_MODE_COUNT": 1,
}

if checks != expected:
    print("STRUCTURAL_CHECK_STATUS=FAIL")
    sys.exit(32)

required_thread = "Functions = {GAMTimer GAMDisplay IOGAM_Writer}"

if patched.count(required_thread) != 1:
    print("THREAD_FUNCTION_LIST_STATUS=FAIL")
    sys.exit(33)

destination.write_text(patched, encoding="utf-8")

print("STRUCTURAL_CHECK_STATUS=PASS")
print("TRANSFORM_STATUS=PASS")
PY

PYTHON_RC=$?

if [ "$PYTHON_RC" -ne 0 ]; then
    printf "PYTHON_TRANSFORM_EXIT_CODE=%s\n" "$PYTHON_RC"
    exit 23
fi

if [ -f "$OUTPUT_CONFIG" ]; then
    if cmp -s -- "$TEMP_CONFIG" "$OUTPUT_CONFIG"; then
        printf "OUTPUT_STATUS=ALREADY_VALID\n"
        printf "OUTPUT_CONFIG=%s\n" "$OUTPUT_CONFIG"
        printf "OUTPUT_SHA256=%s\n" \
            "$(sha256sum -- "$OUTPUT_CONFIG" | awk '{print $1}')"
        exit 0
    fi

    printf "OUTPUT_STATUS=EXISTS_BUT_DIFFERS\n"
    printf "OUTPUT_CONFIG=%s\n" "$OUTPUT_CONFIG"
    exit 24
fi

chmod 0644 "$TEMP_CONFIG"

if ! l2_publish "$TEMP_CONFIG"; then
    printf "OUTPUT_STATUS=PUBLISH_FAILED\n"
    exit 25
fi


printf "OUTPUT_STATUS=CREATED\n"
printf "OUTPUT_CONFIG=%s\n" "$OUTPUT_CONFIG"
printf "OUTPUT_SHA256=%s\n" \
    "$(sha256sum -- "$OUTPUT_CONFIG" | awk '{print $1}')"
