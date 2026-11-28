# S05 MARTe Debug IDLE — Quick Start (English)

**Status:** Private technical candidate; not approved for public/student distribution.
**Platform:** Ubuntu 22.04.5 LTS x86-64; Python 3.10 or later, Bash,
GNU `sha256sum`, `timeout` and `unzip`, `ss` (iproute2), and compatible
system libraries. Native MARTe2 and DebugService binaries are bundled.
No `sudo` or external MARTe2 installation is expected for this private trial.

## 1. Extract safely

Extract the original ZIP to a new, writable, physical path that uses only
ASCII letters, digits, spaces, dots, underscores or hyphens in each directory
component. Do not use symbolic links. Use the FINAL installation directory
before starting S05. A home directory with non-ASCII characters may not be
usable; the installer owner must supply an approved compatible location.
Never unpack over an older version or redistribute a previously run copy.

Check the ZIP SHA-256 against the separately supplied signed/approved handoff
reference before extracting. Once extracted, check `SHA256SUMS.txt` from the
`S05_DEBUG_IDLE/` package root. The source scenario has its own independent
manifest. Keep the unpacked file permissions, especially the executable bits
of MARTeApp and the shell launchers.

## 2. Start

Run `python3 -B start.py --check` from the `S05_DEBUG_IDLE/` directory for a
read-only static integrity check. Start the interactive student menu with
`python3 -B start.py`. If your menu/installer launches from another working
directory, invoke `start.py` by its full absolute installed path.
Only `start.py` is supported; `suite/scenarios/S05_academic/s05.py` also contains
historical Core-only menu code and is NOT a Debug IDLE entry point.

The first normal start creates `runs/` and a private path record at
`suite/common/runs_root.path`. Keep the package at that location thereafter.
The installer must not pre-copy that path record from another machine.

## 3. Create and execute a small scenario

From the menu, choose **Create S05 scenario**. One tested private example is:

| Parameter | Example | Meaning |
|---|---:|---|
| N | 2 | Number of data sources |
| M | 2 | Number of copy GAMs |
| P | 2 | Signals copied per GAM |
| SEED | 12345 | Reproducible wiring seed |
| FREQ | 100 | Requested cycles per second (Hz) |
| DURATION | 5 | Duration in seconds |
| CONST_VALUE | 1000 | Known signal value for scientific verification |

Confirm creation. Use **Run S05 scenario** to select the archived scenario
and one of **MINIMAL**, **TEST** or **DIAGNOSTIC**. Confirm one execution.
The run is one-shot: no automatic retries and no active debug FORCE commands.
The scenario archives and profile definitions are immutable.

## 4. Read the result

Each run produces its own folder under `runs/` with binary output, configuration,
`validation.txt`, `s05_summary.txt`, Debug IDLE evidence and SHA-256 results.

- `FUNCTIONAL_STATUS=PASS` and `SEMANTIC_STATUS=PASS` mean that this run passed
  the specified binary scientific checks.
- `DEBUG_IDLE_STATUS=PASS` means H4 log markers were observed; it does NOT
  independently prove that no external process sent a debug command.
- `FINAL_RESULT=FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY` with
  `S05_EXIT_CODE=10` means valid scientific output **with a known shutdown
  problem**. It is not a clean shutdown or real-time qualification.
- `FINAL_RESULT=FAIL`, `VALIDATOR_RC=2`, or `COUNTER_SEQUENCE_MISMATCH`
  indicate that the scientific output must NOT be presented as valid.
- `MEASUREMENT_ELIGIBILITY=NO` and `TIMING_STATUS=NOT_QUALIFIED` mean that
  no real-time performance claims can be made.

The private Ubuntu trials demonstrated all three profiles at 100 Hz for 5 s,
with the shutdown anomaly. This is evidence for those conditions only; some
higher-frequency experiments failed. There is NO proven universal safe
frequency threshold.

## 5. If something fails

- Check that TCP loopback port 8080 and UDP port 8081 are available.
- Start from a fresh shell without inherited MARTe2 library overrides
  such as `LD_PRELOAD`, `LD_AUDIT` or `LD_LIBRARY_PATH`.
- Confirm that the installed directory is writable, ASCII-safe and not a
  symbolic link. Do not rename or move it after first start.
- Check executable permissions after extraction.
- Preserve the entire failed run directory: never delete evidence or alter
  the scientific validator to turn a FAIL into a PASS.
- Report the scenario ID, profile, `s05_summary.txt` and `validation.txt` to
  your instructor or the project maintainer. Do not send large logs by default.

For package-level notices and release limitations, read
`docs/UPSTREAM_CANDIDATE_NOTICES.md`.
