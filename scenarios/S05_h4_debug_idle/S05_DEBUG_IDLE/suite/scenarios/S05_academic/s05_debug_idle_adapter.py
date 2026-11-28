#!/usr/bin/env python3
"""Offline-only S05 Debug IDLE configuration derivation; never launches MARTe2.

Install next to the authentic S05 Portable R1 s05.py. The scientific sources,
H3 runner, H4 wrapper and existing launchers are never modified or invoked.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import s05

# Fixed S05 Portable R1 source; this candidate deliberately fails closed on
# different source revisions until a separate review updates the contract.
S05_R1_SHA256 = "5309a54107a1118d888a3a7bab671f002011e3c4ca0f7f05c6545181c9434143"
# Identical 131-byte append across authentic S03-H4 MINIMAL/TEST/DIAGNOSTIC
# in the verified R4.1.1 reference. No changes to scientific graph.
DEBUG_APPEND = (b'\n+DebugService = {\n'
                b'    Class = DebugService\n'
                b'    ControlPort = 8080\n'
                b'    UdpPort = 8081\n'
                b'    LogPort = 0\n'
                b'    StreamIP = "127.0.0.1"\n'
                b'}\n')
DEBUG_APPEND_SHA256 = "f6e6e9c118dfdd526b35762d071686cc74cf51e9ed169050417f3dc4b2dd2e36"
OUTPUT_CONFIG = "configuration_debug_idle.marte"
OUTPUT_PROVENANCE = "debug_idle_derivation.json"
OUTPUT_SET = {OUTPUT_CONFIG, OUTPUT_PROVENANCE}
SCHEMA = "S05-DEBUG-IDLE-OFFLINE-R0"


class AdapterError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_source(identifier, profile):
    own = Path(__file__).absolute().parent
    source_module = own / "s05.py"
    if source_module.is_symlink() or not source_module.is_file() or sha(source_module.read_bytes()) != S05_R1_SHA256:
        raise AdapterError("S05 Portable R1 source identity mismatch")
    if sha(DEBUG_APPEND) != DEBUG_APPEND_SHA256:
        raise AdapterError("H4 append identity mismatch")
    if profile not in s05.PROFILE_FILES:
        raise AdapterError("Unknown S05 profile")
    # The owner validator verifies six archive files, hashes and metadata.
    info = s05.verify(identifier)
    source = s05.scenario_folder(identifier) / s05.PROFILE_FILES[profile]
    data = source.read_bytes()
    if sha(data) != info["profiles"][profile]["sha256"]:
        raise AdapterError("S05 profile source changed after archive verification")
    if b'+DebugService = {' in data or b'Class = DebugService' in data:
        raise AdapterError("DebugService already appears in immutable source")
    if data.count(s05.RUN_PLACEHOLDER.encode("ascii")) != 1 or not data.endswith(b"\n"):
        raise AdapterError("S05 source placeholder / ending is unexpected")
    if not all(byte < 128 for byte in data):
        raise AdapterError("S05 source must be ASCII")
    return info, data


def checked_output_directory(path):
    raw = str(path)
    if not s05.f02_absolute(raw):
        raise AdapterError("Output directory must be absolute and F02-safe")
    directory = Path(raw)
    if directory.is_symlink() or not directory.is_dir() or str(directory.resolve(strict=True)) != raw:
        raise AdapterError("Output directory must be an existing physical directory")
    # Do not put mutable derivatives anywhere inside the immutable module.
    module = Path(__file__).absolute().parent.resolve(strict=True)
    if directory == module or module in directory.parents:
        raise AdapterError("Output directory cannot be inside the S05 module")
    return directory


def expected_provenance(identifier, profile, source, derived):
    return {
        "schema": SCHEMA,
        "scenario_id": identifier,
        "profile": profile,
        "source_file": s05.PROFILE_FILES[profile],
        "source_sha256": sha(source),
        "derived_file": OUTPUT_CONFIG,
        "derived_sha256": sha(derived),
        "debug_append_sha256": DEBUG_APPEND_SHA256,
        "debug_origin": "S03-H4-R4.1.1-canonical-append",
        "marte_executed": False,
        "debug_idle_verified": False,
        "timing_qualified": False,
    }


def prepare(identifier, profile, output):
    _, source = checked_source(identifier, profile)
    directory = checked_output_directory(output)
    if next(directory.iterdir(), None) is not None:
        raise AdapterError("Output directory must be empty (no overwrite)")
    derived = source + DEBUG_APPEND
    record = expected_provenance(identifier, profile, source, derived)
    encoded = (json.dumps(record, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    # Exclusive file creation, fail-closed; preserve partial files if write fails.
    with (directory / OUTPUT_CONFIG).open("xb") as stream:
        stream.write(derived)
    with (directory / OUTPUT_PROVENANCE).open("xb") as stream:
        stream.write(encoded)
    verify_prepared(identifier, profile, output)
    return record


def verify_prepared(identifier, profile, output):
    _, source = checked_source(identifier, profile)
    directory = checked_output_directory(output)
    if {entry.name for entry in directory.iterdir()} != OUTPUT_SET:
        raise AdapterError("Derivative directory must contain exactly two files")
    for name in OUTPUT_SET:
        entry = directory / name
        if entry.is_symlink() or not entry.is_file():
            raise AdapterError("Derived evidence must be regular files, no symlinks")
    derived = (directory / OUTPUT_CONFIG).read_bytes()
    if derived != source + DEBUG_APPEND:
        raise AdapterError("Derivative is not an exact append-only S05 Debug IDLE configuration")
    try:
        provenance = json.loads((directory / OUTPUT_PROVENANCE).read_text(encoding="ascii"))
    except (ValueError, UnicodeError) as exc:
        raise AdapterError("Malformed provenance") from exc
    if provenance != expected_provenance(identifier, profile, source, derived):
        raise AdapterError("S05 Debug IDLE provenance mismatch")
    return provenance


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--scenario", required=True, help="legacy S05 hash or S05_DEBUG_IDLE readable archive")
    parser.add_argument("--profile", required=True, choices=tuple(s05.PROFILE_FILES))
    parser.add_argument("--output-dir", required=True, help="Existing empty physical directory for prepare")
    args = parser.parse_args(argv)
    try:
        if args.action == "prepare":
            record = prepare(args.scenario, args.profile, args.output_dir)
        else:
            record = verify_prepared(args.scenario, args.profile, args.output_dir)
    except (AdapterError, s05.ScenarioError, OSError, RuntimeError) as exc:
        print(f"S05_DEBUG_IDLE_OFFLINE_STATUS=FAIL\nREASON={exc}", file=sys.stderr)
        return 2
    print("S05_DEBUG_IDLE_OFFLINE_STATUS=PASS")
    print(f"SCENARIO_ID={record['scenario_id']}")
    print(f"PROFILE={record['profile']}")
    print(f"SOURCE_CONFIG_SHA256={record['source_sha256']}")
    print(f"DERIVED_CONFIG_SHA256={record['derived_sha256']}")
    print("MARTE_EXECUTED=NO")
    print("DEBUG_IDLE_RUNTIME_STATUS=NOT_TESTED")
    print("MEASUREMENT_ELIGIBILITY=NO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
