#!/usr/bin/env python3
"""S05 FileWriter v1.10.4 binary checker (offline synthetic-qualified only).

Adapted from S03-H3's fail-closed header/payload/first-error approach.
Reads the trusted-on-verification S05 writer_signals metadata and streams records.
No MARTe2 launch, no scenario mutation, no performance qualification.
"""
import argparse
import os
from pathlib import Path
import struct
import sys

from s05 import ScenarioError, verify

# FileWriter v1.10.4 writes uint16 TypeDescriptor.all, a 32-byte NUL-padded
# signal name and uint32 NumberOfElements, followed by records in signal order.
# MARTe2 Core v1.10.4: uint32=(32 << 6)|(1 << 2) == 0x0804;
# float64=(64 << 6)|(2 << 2) == 0x1008. Host order tested only synthetically.
TYPE = {"uint32": (0x0804, "I", 4), "float64": (0x1008, "d", 8)}
HEADER_SIGNAL_BYTES = 38
U32_MOD = 2 ** 32


class BinaryProblem(Exception):
    def __init__(self, code, expected, observed, signal="NONE", record="NONE", offset="NONE"):
        super().__init__(code)
        self.code, self.expected, self.observed = code, expected, observed
        self.signal, self.record, self.offset = signal, record, offset


def mismatch(code, expected, observed, signal="NONE", record="NONE", offset="NONE"):
    raise BinaryProblem(code, expected, observed, signal, record, offset)


def validate(identifier, path, minimum=2):
    """Return a short status report; each result uses verified archived metadata."""
    result = {"SCENARIO": identifier, "BINARY_STATUS": "FAIL",
              "FUNCTIONAL_BINARY_STATUS": "NOT_DEMONSTRATED",
              "SEMANTIC_BINARY_STATUS": "NOT_DEMONSTRATED",
              "HEADER_STATUS": "NOT_EVALUATED",
              "RECORD_LAYOUT_STATUS": "NOT_EVALUATED",
              "COUNTER_STATUS": "NOT_EVALUATED", "TIME_STATUS": "NOT_EVALUATED",
              "CYCLE_TIME_STATUS": "NOT_EVALUATED", "SIGNAL_VALUES_STATUS": "NOT_EVALUATED",
              "FIRST_ERROR_CODE": "NONE"}
    try:
        if minimum < 2:
            mismatch("MINIMUM_SAMPLES_INVALID", ">=2", minimum)
        info = verify(identifier)  # verifies manifest, model, signal schema; no rerender
        expected_signals = info["writer_signals"]
        expected_count = len(expected_signals)
        record_struct = struct.Struct("<" + "".join(TYPE[item["type"]][1] for item in expected_signals))
        expected_record_bytes = 12 + 8 * (expected_count - 3)
        if record_struct.size != expected_record_bytes:
            mismatch("MODEL_RECORD_SIZE_INVALID", expected_record_bytes, record_struct.size)
        binary = Path(path)
        if binary.is_symlink() or not binary.is_file():
            mismatch("BINARY_NOT_REGULAR_FILE", "regular file without symlink", binary)
        size = binary.stat().st_size
        result["FILE_SIZE_BYTES"] = size
        header_bytes = 4 + HEADER_SIGNAL_BYTES * expected_count
        result["EXPECTED_HEADER_BYTES"] = header_bytes
        result["EXPECTED_RECORD_BYTES"] = record_struct.size
        result["EXPECTED_SIGNAL_COUNT"] = expected_count
        with binary.open("rb") as fp:
            raw = fp.read(4)
            if len(raw) != 4:
                mismatch("HEADER_TOO_SMALL", 4, len(raw), offset=0)
            count = struct.unpack("<I", raw)[0]
            if count != expected_count:
                mismatch("SIGNAL_COUNT_MISMATCH", expected_count, count, offset=0)
            for index, expected in enumerate(expected_signals):
                offset = 4 + index * HEADER_SIGNAL_BYTES
                descriptor = fp.read(HEADER_SIGNAL_BYTES)
                if len(descriptor) != HEADER_SIGNAL_BYTES:
                    mismatch("TRUNCATED_SIGNAL_HEADER", HEADER_SIGNAL_BYTES,
                             len(descriptor), expected["name"], offset=offset)
                observed_type = struct.unpack_from("<H", descriptor, 0)[0]
                want_type = TYPE[expected["type"]][0]
                if observed_type != want_type:
                    mismatch("SIGNAL_TYPE_MISMATCH", hex(want_type), hex(observed_type),
                             expected["name"], offset=offset)
                raw_name = descriptor[2:34]
                try:
                    observed_name = raw_name.split(b"\0", 1)[0].decode("ascii")
                except UnicodeDecodeError:
                    mismatch("SIGNAL_NAME_NOT_ASCII", expected["name"], repr(raw_name),
                             expected["name"], offset=offset+2)
                # All generator output names are shorter than 32 bytes.
                if raw_name != expected["name"].encode("ascii").ljust(32, b"\0"):
                    mismatch("SIGNAL_NAME_OR_ORDER_MISMATCH", expected["name"],
                             observed_name, expected["name"], offset=offset+2)
                elements = struct.unpack_from("<I", descriptor, 34)[0]
                if elements != 1:
                    mismatch("SIGNAL_ELEMENTS_MISMATCH", 1, elements, expected["name"], offset=offset+34)
            result["HEADER_STATUS"] = "PASS"
            payload = size - header_bytes
            if payload < 0:
                mismatch("TRUNCATED_HEADER", header_bytes, size)
            if payload % record_struct.size:
                mismatch("TRUNCATED_RECORD", "multiple of " + str(record_struct.size),
                         payload, offset=header_bytes+(payload//record_struct.size)*record_struct.size)
            samples = payload // record_struct.size
            result["COMPLETE_SAMPLE_COUNT"] = samples
            result["RECORD_LAYOUT_STATUS"] = "PASS"
            if samples < minimum:
                mismatch("INSUFFICIENT_SAMPLES", f">={minimum}", samples)
            previous_counter = None
            previous_time = None
            cycle_nonzero = False
            first_semantic_error = None
            for record_index in range(samples):
                raw_record = fp.read(record_struct.size)
                if len(raw_record) != record_struct.size:
                    mismatch("RECORD_READ_SHORT", record_struct.size, len(raw_record),
                             record=record_index, offset=header_bytes+record_index*record_struct.size)
                values = record_struct.unpack(raw_record)
                counter, now, cycle = values[:3]
                if previous_counter is None:
                    if counter != 1:
                        mismatch("COUNTER_INITIAL_MISMATCH", 1, counter,
                                 "Counter", record_index, header_bytes)
                elif counter != (previous_counter+1) % U32_MOD:
                    mismatch("COUNTER_SEQUENCE_MISMATCH", (previous_counter+1) % U32_MOD,
                             counter, "Counter", record_index,
                             header_bytes+record_index*record_struct.size)
                if previous_time is not None:
                    delta = (now-previous_time) % U32_MOD
                    # Allows uint32 wrap but not an ordinary backwards jump.
                    if delta > 2**31:
                        mismatch("TIME_REGRESSION", f"forward from {previous_time}", now,
                                 "Time", record_index,
                                 header_bytes+record_index*record_struct.size+4)
                if cycle > 0:
                    cycle_nonzero = True
                for signal_index in range(3, expected_count):
                    want = expected_signals[signal_index]["value"]
                    observed = values[signal_index]
                    if observed != float(want) and first_semantic_error is None:
                        first_semantic_error = BinaryProblem(
                            "SIGNAL_VALUE_MISMATCH", want, observed,
                            expected_signals[signal_index]["name"], record_index,
                            header_bytes+record_index*record_struct.size + 12 + 8*(signal_index-3))
                previous_counter = counter
                previous_time = now
            result["COUNTER_STATUS"] = "PASS"
            result["TIME_STATUS"] = "PASS"
            result["SIGNAL_VALUES_STATUS"] = "PASS"
            if not cycle_nonzero:
                mismatch("NO_NONZERO_CYCLE_TIME", ">0 in at least one sample", 0,
                         "State1_Thread1_CycleTime")
            result["CYCLE_TIME_STATUS"] = "PASS"
            result["FUNCTIONAL_BINARY_STATUS"] = "PASS"
            if first_semantic_error is not None:
                raise first_semantic_error
            result["SEMANTIC_BINARY_STATUS"] = "PASS"
            result["BINARY_STATUS"] = "PASS"
    except ScenarioError as exc:
        result["FIRST_ERROR_CODE"] = "INVALID_SCENARIO_ARCHIVE"
        result["OBSERVED"] = str(exc)
    except BinaryProblem as exc:
        result.update(FIRST_ERROR_CODE=exc.code, EXPECTED=str(exc.expected),
                      OBSERVED=str(exc.observed), SIGNAL_NAME=str(exc.signal),
                      RECORD_INDEX=str(exc.record), BYTE_OFFSET=str(exc.offset))
        # A structural, counter or timer failure is not a semantic demonstration.
        # A wrong float64 value is a proven semantic failure.
        if exc.code == "SIGNAL_VALUE_MISMATCH":
            result["HEADER_STATUS"] = "PASS"
            result["RECORD_LAYOUT_STATUS"] = "PASS"
            result["SIGNAL_VALUES_STATUS"] = "FAIL"
            # This point is reached only after all counter/time/cycle checks passed.
            result["FUNCTIONAL_BINARY_STATUS"] = "PASS"
            result["SEMANTIC_BINARY_STATUS"] = "FAIL"
        elif exc.code in ("COUNTER_INITIAL_MISMATCH", "COUNTER_SEQUENCE_MISMATCH"):
            result["COUNTER_STATUS"] = "FAIL"
            result["FUNCTIONAL_BINARY_STATUS"] = "FAIL"
        elif exc.code == "TIME_REGRESSION":
            result["TIME_STATUS"] = "FAIL"
            result["FUNCTIONAL_BINARY_STATUS"] = "FAIL"
        elif exc.code == "NO_NONZERO_CYCLE_TIME":
            result["COUNTER_STATUS"] = "PASS"
            result["TIME_STATUS"] = "PASS"
            result["SIGNAL_VALUES_STATUS"] = "PASS"
            result["CYCLE_TIME_STATUS"] = "FAIL"
            result["FUNCTIONAL_BINARY_STATUS"] = "FAIL"
    except (OSError, ValueError, TypeError, struct.error) as exc:
        result["FIRST_ERROR_CODE"] = "BINARY_READ_ERROR"
        result["OBSERVED"] = str(exc)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate an S05 FileWriter binary against a verified archived scenario (offline)")
    parser.add_argument("scenario", help="S05_<12 lowercase hex>")
    parser.add_argument("binary", help="FileWriter binary to check (read only)")
    parser.add_argument("--min-samples", type=int, default=2,
                        help="minimum complete records to accept (default 2)")
    args = parser.parse_args(argv)
    report = validate(args.scenario, args.binary, args.min_samples)
    for key, value in report.items():
        print(f"{key}={str(value).replace(chr(10), ' ')}")
    print("MEASUREMENT_STATUS=NOT_QUALIFIED")
    print("MARTE2_RUNTIME_STATUS=NOT_TESTED_BY_THIS_VALIDATOR")
    return 0 if report["BINARY_STATUS"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
