#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(
    cd "$(dirname "${BASH_SOURCE[0]}")" &&
    pwd
)"
SUITE="$(cd "$SCRIPT_DIR/../.." && pwd)"

DEFAULT_SOURCE="$SUITE/configurations/generated/S02/from_patcher/smoke_s2_binary_recording_from_s01.marte"
DEFAULT_OUTPUT="$SUITE/configurations/generated/S03/from_patcher/smoke_s3_semantic_sentinels_from_s02.marte"

SOURCE_CONFIG="${1:-$DEFAULT_SOURCE}"
OUTPUT_CONFIG="${2:-$DEFAULT_OUTPUT}"

EXPECTED_SOURCE_SHA256="8ecc8ba55e46e9f6fb8f304404d4070ff4c2ea5b9c783a69113bc08b457859d1"
EXPECTED_OUTPUT_SHA256="0f8916735ff67a9be2b167b52f147687fe131a063f410a81bfbf3bf9ff65f1e4"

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
    ancestor = requested
    missing = []
    while not os.path.lexists(ancestor):
        missing.append(ancestor.name)
        ancestor = ancestor.parent
    parent = ancestor.resolve(strict=True).joinpath(*reversed(missing))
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

# Recheck the read-only ALREADY_VALID path too: it must not accept an
# external alias or a directory substituted while comparing the existing leaf.
l2_check_output() {
    l2_check_directory || return 1
    python3 - "$OUTPUT_CONFIG" "$SUITE" "$L2_PARENT" "$L2_EXPLICIT_OUTPUT" "$TEMP_CONFIG" "$1" <<'PY_S03_EXISTING'
import os, sys
from pathlib import Path
try:
    target, suite, parent, explicit, temporary, mode = sys.argv[1:]
    if os.path.lexists(target):
        actual = Path(target).resolve(strict=True)
        boundary = Path(parent) if explicit == 'YES' else Path(suite).resolve(strict=True) / 'configurations'
        if not actual.is_relative_to(boundary) or not actual.is_file():
            raise ValueError('Existing output is outside its operation boundary or not regular')
        if mode == 'COMPARE' and actual.read_bytes() != Path(temporary).read_bytes():
            raise ValueError('Existing output changed during comparison')
    elif mode == 'COMPARE':
        raise ValueError('Existing output disappeared during comparison')
except (OSError, ValueError, RuntimeError) as error:
    print('ERROR: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY_S03_EXISTING
    local comparison_rc=$?
    [ "$comparison_rc" -eq 0 ] || return "$comparison_rc"
    l2_check_directory
}

fail() {
    code="$1"
    shift
    printf "S03_BUILD_STATUS=FAIL\n" >&2
    printf "S03_BUILD_ERROR=%s\n" "$*" >&2
    exit "$code"
}

if [ ! -f "$SOURCE_CONFIG" ]; then
    fail 20 "SOURCE_NOT_FOUND:$SOURCE_CONFIG"
fi

SOURCE_SHA256="$(sha256sum -- "$SOURCE_CONFIG" | awk '{print $1}')"

printf "SOURCE_CONFIG=%s\n" "$SOURCE_CONFIG"
printf "EXPECTED_SOURCE_SHA256=%s\n" "$EXPECTED_SOURCE_SHA256"
printf "ACTUAL_SOURCE_SHA256=%s\n" "$SOURCE_SHA256"

if [ "$SOURCE_SHA256" != "$EXPECTED_SOURCE_SHA256" ]; then
    fail 21 "SOURCE_HASH_MISMATCH:$SOURCE_SHA256"
fi

OUTPUT_DIR="$(dirname "$OUTPUT_CONFIG")"
if [ -e "$OUTPUT_CONFIG" ] && [ ! -f "$OUTPUT_CONFIG" ]; then
    fail 23 "OUTPUT_EXISTS_NOT_REGULAR_FILE:$OUTPUT_CONFIG"
fi
L2_EXPLICIT_OUTPUT="$( [ "$#" -ge 2 ] && printf YES || printf NO )"
if ! l2_prepare_output "$OUTPUT_CONFIG" "$SUITE" "$L2_EXPLICIT_OUTPUT" "$SOURCE_CONFIG"; then
    fail 22 "OUTPUT_DIRECTORY_CREATE_FAILED:$OUTPUT_DIR"
fi

TEMP_CONFIG="$(mktemp "/proc/self/fd/$L2_DIR_FD/.s03_candidate_XXXXXX.marte")" ||
    fail 24 "TEMPORARY_FILE_CREATE_FAILED:$OUTPUT_DIR"

cleanup() {
    rm -f -- "$TEMP_CONFIG"
}
trap cleanup EXIT HUP INT TERM

PYTHONHASHSEED=0 python3 - "$SOURCE_CONFIG" "$TEMP_CONFIG" <<'PY_S03_PATCHER'
import sys
from pathlib import Path


source = Path(sys.argv[1])
destination = Path(sys.argv[2])
text = source.read_text(encoding="utf-8")


def require_count(haystack, needle, expected, label):
    observed = haystack.count(needle)
    print(f"{label}_COUNT={observed}")
    if observed != expected:
        raise RuntimeError(f"{label}_COUNT_EXPECTED_{expected}_OBSERVED_{observed}")


def replace_once(haystack, old, new, label):
    require_count(haystack, old, 1, label)
    return haystack.replace(old, new, 1)


for forbidden in (
    "+SentinelProducer =",
    "SentinelScalarA",
    "SentinelScalarB",
    "SentinelVector",
    "s03_output.bin",
):
    if forbidden in text:
        raise RuntimeError("SOURCE_ALREADY_CONTAINS_S03_CONTENT:" + forbidden)

constant_gam = """        +SentinelProducer = {
            Class = ConstantGAM
            OutputSignals = {
                SentinelScalarA = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfElements = 1
                    Default = 324508639
                }
                SentinelScalarB = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfElements = 1
                    Default = 610839776
                }
                SentinelVector = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfDimensions = 1
                    NumberOfElements = 3
                    Default = {16909060 286397204 555885348}
                }
            }
        }
"""

sentinel_signals = """                SentinelScalarA = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfElements = 1
                }
                SentinelScalarB = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfElements = 1
                }
                SentinelVector = {
                    DataSource = DDB1
                    Type = uint32
                    NumberOfDimensions = 1
                    NumberOfElements = 3
                }
"""

filewriter_signals = """                SentinelScalarA = {
                    Type = uint32
                    NumberOfElements = 1
                }
                SentinelScalarB = {
                    Type = uint32
                    NumberOfElements = 1
                }
                SentinelVector = {
                    Type = uint32
                    NumberOfDimensions = 1
                    NumberOfElements = 3
                }
"""

text = replace_once(
    text,
    "        +GAMDisplay = {\n",
    constant_gam + "        +GAMDisplay = {\n",
    "SENTINEL_PRODUCER_ANCHOR",
)

writer_start = text.index("        +IOGAM_Writer = {\n")
writer_end = text.index("    }\n    +Data = {\n", writer_start)
writer = text[writer_start:writer_end]

writer = replace_once(
    writer,
    """                State1_Thread1_CycleTime = {
                    Alias = State1.Thread1_CycleTime
                    DataSource = Timings
                    Type = uint32
                }
            }
            OutputSignals = {
""",
    """                State1_Thread1_CycleTime = {
                    Alias = State1.Thread1_CycleTime
                    DataSource = Timings
                    Type = uint32
                }
""" + sentinel_signals + """            }
            OutputSignals = {
""",
    "WRITER_INPUT_ANCHOR",
)

writer_output_signals = sentinel_signals.replace("DataSource = DDB1", "DataSource = FileWriter")
writer = replace_once(
    writer,
    """                State1_Thread1_CycleTime = {
                    DataSource = FileWriter
                    Type = uint32
                }
            }
        }
""",
    """                State1_Thread1_CycleTime = {
                    DataSource = FileWriter
                    Type = uint32
                }
""" + writer_output_signals + """            }
        }
""",
    "WRITER_OUTPUT_ANCHOR",
)

text = text[:writer_start] + writer + text[writer_end:]

filewriter_start = text.index("        +FileWriter = {\n")
filewriter_end = text.index("    }\n    +States = {\n", filewriter_start)
filewriter = text[filewriter_start:filewriter_end]

filewriter = replace_once(
    filewriter,
    '            Filename = "__MARTE_RUN_DIR__/s02_output.bin"\n',
    '            Filename = "__MARTE_RUN_DIR__/s03_output.bin"\n',
    "OUTPUT_FILENAME_ANCHOR",
)

filewriter = replace_once(
    filewriter,
    """                State1_Thread1_CycleTime = {
                    Type = uint32
                }
            }
        }
""",
    """                State1_Thread1_CycleTime = {
                    Type = uint32
                }
""" + filewriter_signals + """            }
        }
""",
    "FILEWRITER_SIGNAL_ANCHOR",
)

text = text[:filewriter_start] + filewriter + text[filewriter_end:]

text = replace_once(
    text,
    "Functions = {GAMTimer GAMDisplay IOGAM_Writer}",
    "Functions = {GAMTimer SentinelProducer GAMDisplay IOGAM_Writer}",
    "THREAD_FUNCTION_LIST_ANCHOR",
)

# Canonicalise the historical trailing blank line so the generated candidate
# is byte-stable across copies and archive extraction tools.
text = text.rstrip("\n") + "\n"

checks = {
    "SENTINEL_PRODUCER": text.count("+SentinelProducer ="),
    "CONSTANT_GAM_CLASS": text.count("Class = ConstantGAM"),
    "SENTINEL_SCALAR_A_DECLARATIONS": text.count("SentinelScalarA ="),
    "SENTINEL_SCALAR_B_DECLARATIONS": text.count("SentinelScalarB ="),
    "SENTINEL_VECTOR_DECLARATIONS": text.count("SentinelVector ="),
    "VECTOR_DIMENSION_DECLARATIONS": text.count("NumberOfDimensions = 1"),
    "VECTOR_CARDINALITY_DECLARATIONS": text.count("NumberOfElements = 3"),
    "S03_OUTPUT_FILENAME": text.count("__MARTE_RUN_DIR__/s03_output.bin"),
    "S02_OUTPUT_FILENAME": text.count("s02_output.bin"),
    "RUN_DIR_PLACEHOLDER": text.count("__MARTE_RUN_DIR__"),
    "FILEWRITER_CLASS": text.count("Class = FileDataSource::FileWriter"),
    "THREAD_FUNCTION_LIST": text.count(
        "Functions = {GAMTimer SentinelProducer GAMDisplay IOGAM_Writer}"
    ),
}

expected = {
    "SENTINEL_PRODUCER": 1,
    "CONSTANT_GAM_CLASS": 1,
    "SENTINEL_SCALAR_A_DECLARATIONS": 4,
    "SENTINEL_SCALAR_B_DECLARATIONS": 4,
    "SENTINEL_VECTOR_DECLARATIONS": 4,
    "VECTOR_DIMENSION_DECLARATIONS": 4,
    "VECTOR_CARDINALITY_DECLARATIONS": 4,
    "S03_OUTPUT_FILENAME": 1,
    "S02_OUTPUT_FILENAME": 0,
    "RUN_DIR_PLACEHOLDER": 1,
    "FILEWRITER_CLASS": 1,
    "THREAD_FUNCTION_LIST": 1,
}

for name in sorted(checks):
    print(f"{name}_COUNT={checks[name]}")

if checks != expected:
    raise RuntimeError(f"STRUCTURAL_CHECK_MISMATCH:{checks!r}")

destination.write_text(text, encoding="utf-8")
print("TRANSFORM_STATUS=PASS")
print("STRUCTURAL_CHECK_STATUS=PASS")
PY_S03_PATCHER

PYTHON_RC=$?
if [ "$PYTHON_RC" -ne 0 ]; then
    fail 25 "TRANSFORM_FAILED_RC_$PYTHON_RC"
fi

GENERATED_SHA256="$(sha256sum -- "$TEMP_CONFIG" | awk '{print $1}')"
printf "GENERATED_SHA256=%s\n" "$GENERATED_SHA256"

if [ "$GENERATED_SHA256" != "$EXPECTED_OUTPUT_SHA256" ]; then
    fail 26 "OUTPUT_HASH_MISMATCH:$GENERATED_SHA256"
fi

l2_check_output CHECK || fail 29 "ATOMIC_PUBLISH_FAILED:$OUTPUT_CONFIG"
if [ -f "$OUTPUT_CONFIG" ]; then
    if cmp -s -- "$TEMP_CONFIG" "$OUTPUT_CONFIG"; then
        l2_check_output COMPARE || fail 29 "ATOMIC_PUBLISH_FAILED:$OUTPUT_CONFIG"
        printf "S03_BUILD_STATUS=ALREADY_VALID\n"
        printf "OUTPUT_CONFIG=%s\n" "$OUTPUT_CONFIG"
        printf "OUTPUT_SHA256=%s\n" "$GENERATED_SHA256"
        exit 0
    fi
    fail 27 "OUTPUT_EXISTS_BUT_DIFFERS:$OUTPUT_CONFIG"
fi

chmod 0644 "$TEMP_CONFIG" || fail 28 "OUTPUT_CHMOD_FAILED:$TEMP_CONFIG"
if ! l2_publish "$TEMP_CONFIG"; then
    fail 29 "ATOMIC_PUBLISH_FAILED:$OUTPUT_CONFIG"
fi

printf "S03_BUILD_STATUS=CREATED\n"
printf "OUTPUT_CONFIG=%s\n" "$OUTPUT_CONFIG"
printf "OUTPUT_SHA256=%s\n" "$GENERATED_SHA256"
