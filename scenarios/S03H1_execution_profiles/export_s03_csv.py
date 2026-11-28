#!/usr/bin/env python3
"""Export the approved S03 binary record layout to a derived CSV artifact."""

import argparse
import csv
import hashlib
import os
import re
import struct
import sys
import tempfile
from pathlib import Path


UINT32_TYPE_HEX = "0408"
SIGNAL_HEADER_BYTES = 38
EXPECTED_SIGNALS = (
    ("Counter", 1),
    ("Time", 1),
    ("State1_Thread1_CycleTime", 1),
    ("SentinelScalarA", 1),
    ("SentinelScalarB", 1),
    ("SentinelVector", 3),
)
EXPECTED_HEADER_BYTES = 4 + len(EXPECTED_SIGNALS) * SIGNAL_HEADER_BYTES
EXPECTED_RECORD_BYTES = 32
CSV_COLUMNS = (
    "Counter",
    "Time",
    "CycleTime",
    "SentinelScalarA",
    "SentinelScalarB",
    "SentinelVector0",
    "SentinelVector1",
    "SentinelVector2",
)


class ExportError(Exception):
    """A fail-closed binary or publication error."""


def decode_name(raw):
    try:
        return raw.split(b"\x00", 1)[0].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ExportError("NON_ASCII_SIGNAL_NAME") from exc


def read_records(binary_path):
    try:
        data = binary_path.read_bytes()
    except OSError as exc:
        raise ExportError(f"BINARY_READ_FAILED:{exc}") from exc

    if len(data) < EXPECTED_HEADER_BYTES:
        raise ExportError(
            f"HEADER_TOO_SMALL:EXPECTED_{EXPECTED_HEADER_BYTES}:OBSERVED_{len(data)}"
        )

    signal_count = struct.unpack_from("<I", data, 0)[0]
    if signal_count != len(EXPECTED_SIGNALS):
        raise ExportError(
            f"SIGNAL_COUNT_MISMATCH:EXPECTED_{len(EXPECTED_SIGNALS)}:OBSERVED_{signal_count}"
        )

    offset = 4
    observed = []
    for _ in range(signal_count):
        type_hex = data[offset : offset + 2].hex()
        offset += 2
        name = decode_name(data[offset : offset + 32])
        offset += 32
        elements = struct.unpack_from("<I", data, offset)[0]
        offset += 4
        observed.append((name, type_hex, elements))

    expected = tuple(
        (name, UINT32_TYPE_HEX, elements) for name, elements in EXPECTED_SIGNALS
    )
    if tuple(observed) != expected:
        raise ExportError(
            "HEADER_CONTRACT_MISMATCH:"
            f"EXPECTED_{expected!r}:OBSERVED_{tuple(observed)!r}"
        )
    if offset != EXPECTED_HEADER_BYTES:
        raise ExportError(
            f"HEADER_SIZE_MISMATCH:EXPECTED_{EXPECTED_HEADER_BYTES}:OBSERVED_{offset}"
        )

    payload = data[offset:]
    remainder = len(payload) % EXPECTED_RECORD_BYTES
    if remainder != 0:
        raise ExportError(
            f"PAYLOAD_ALIGNMENT_ERROR:REMAINDER_{remainder}:RECORD_{EXPECTED_RECORD_BYTES}"
        )
    if not payload:
        raise ExportError("NO_COMPLETE_RECORDS")

    records = [
        struct.unpack_from("<8I", payload, record_offset)
        for record_offset in range(0, len(payload), EXPECTED_RECORD_BYTES)
    ]
    return data, records


def write_csv_atomic(output_path, records):
    # The explicit output selects this operation's parent, not a global archive.
    # Resolve permitted aliases, then pin the physical directory for every write.
    for value in (str(output_path),):
        if (not value.startswith("/") or value == "/" or any(
            part in ("", ".", "..") or re.fullmatch(r"[A-Za-z0-9._ -]+", part, flags=re.ASCII) is None
            for part in value.split("/")[1:]
        )):
            raise ExportError(f"INVALID_OUTPUT_PATH:{output_path}")

    output_path = Path(output_path)
    ancestor = output_path.parent
    missing = []
    while not os.path.lexists(ancestor):
        missing.append(ancestor.name)
        ancestor = ancestor.parent
    try:
        physical_parent = ancestor.resolve(strict=True).joinpath(*reversed(missing))
    except (OSError, RuntimeError) as exc:
        raise ExportError(f"OUTPUT_DIRECTORY_UNRESOLVABLE:{output_path.parent}") from exc
    physical = str(physical_parent)
    if physical == "/" or any(
        part in ("", ".", "..") or re.fullmatch(r"[A-Za-z0-9._ -]+", part, flags=re.ASCII) is None
        for part in physical.split("/")[1:]
    ):
        raise ExportError(f"INVALID_OUTPUT_DIRECTORY:{physical_parent}")

    def checked_leaf():
        if not os.path.lexists(output_path):
            return None
        try:
            resolved = output_path.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ExportError(f"OUTPUT_UNRESOLVABLE:{output_path}") from exc
        if not resolved.is_relative_to(physical_parent):
            raise ExportError(f"OUTPUT_OUTSIDE_BOUNDARY:{output_path}")
        if not resolved.is_file():
            raise ExportError(f"OUTPUT_NOT_REGULAR_FILE:{output_path}")
        return resolved

    # Reject nonregular, external and indeterminate leaves before any creation.
    checked_leaf()
    directory_fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    temporary_name = None
    try:
        for component in physical_parent.parts[1:]:
            try:
                child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=directory_fd)
            except FileNotFoundError:
                os.mkdir(component, 0o755, dir_fd=directory_fd)
                child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = child
        pinned = os.fstat(directory_fd)

        def check_directory():
            try:
                current_parent = output_path.parent.resolve(strict=True)
                current = current_parent.stat()
            except (OSError, RuntimeError) as exc:
                raise ExportError(f"OUTPUT_DIRECTORY_CHANGED:{output_path.parent}") from exc
            if (current_parent != physical_parent or
                    (current.st_dev, current.st_ino) != (pinned.st_dev, pinned.st_ino)):
                raise ExportError(f"OUTPUT_DIRECTORY_CHANGED:{output_path.parent}")

        check_directory()
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{output_path.name}.", suffix=".tmp",
            dir=f"/proc/self/fd/{directory_fd}", text=True,
        )
        temporary_name = Path(temporary_path).name
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(CSV_COLUMNS)
            writer.writerows(records)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o644)

        check_directory()
        existing = checked_leaf()
        if existing is not None:
            existing_identity = existing.stat()
            existing_data = existing.read_bytes()
            check_directory()
            current = checked_leaf()
            if current is None or current != existing:
                raise ExportError(f"OUTPUT_CHANGED:{output_path}")
            current_identity = current.stat()
            if ((current_identity.st_dev, current_identity.st_ino, current_identity.st_size,
                     current_identity.st_mtime_ns, current_identity.st_ctime_ns) !=
                    (existing_identity.st_dev, existing_identity.st_ino, existing_identity.st_size,
                     existing_identity.st_mtime_ns, existing_identity.st_ctime_ns)):
                raise ExportError(f"OUTPUT_CHANGED:{output_path}")
            if Path(temporary_path).read_bytes() == existing_data:
                return "ALREADY_VALID"
            raise ExportError(f"OUTPUT_EXISTS_BUT_DIFFERS:{output_path}")

        # link() publishes the complete file atomically, refusing every occupied
        # leaf, including a symlink created after the last check. Never replace.
        os.link(temporary_name, output_path.name, src_dir_fd=directory_fd,
                dst_dir_fd=directory_fd, follow_symlinks=False)
        check_directory()
        return "CREATED"
    finally:
        try:
            if temporary_name is not None:
                os.unlink(temporary_name, dir_fd=directory_fd)
        finally:
            os.close(directory_fd)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Create a human-readable CSV from the S03 FileWriter binary. "
            "The binary remains the primary evidence."
        )
    )
    parser.add_argument("binary", type=Path)
    parser.add_argument("csv_output", nargs="?")
    args = parser.parse_args()

    output_path = args.csv_output
    if output_path is None:
        output_path = args.binary.with_suffix(".csv")

    try:
        binary_data, records = read_records(args.binary)
        publication = write_csv_atomic(output_path, records)
        csv_data = Path(output_path).read_bytes()
    except ExportError as exc:
        print("CSV_EXPORT_STATUS=FAIL")
        print(f"CSV_EXPORT_ERROR={exc}")
        return 40
    except OSError as exc:
        print("CSV_EXPORT_STATUS=FAIL")
        print(f"CSV_EXPORT_ERROR=OS_ERROR:{exc}")
        return 41

    print("PRIMARY_EVIDENCE=s03_output.bin")
    print("DERIVED_ARTIFACT=s03_output.csv")
    print(f"BINARY_PATH={args.binary}")
    print(f"BINARY_SHA256={sha256_bytes(binary_data)}")
    print(f"CSV_PATH={output_path}")
    print(f"CSV_SHA256={sha256_bytes(csv_data)}")
    print(f"CSV_RECORD_COUNT={len(records)}")
    print(f"CSV_PUBLICATION={publication}")
    print("CSV_EXPORT_STATUS=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
