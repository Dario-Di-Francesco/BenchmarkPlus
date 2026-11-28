# S05 MARTe Debug IDLE R1.2.1 — Runtime identity pin reconciliation

Date: 2026-11-23. Status: OFFLINE-VERIFIED CANDIDATE — NATIVE UBUNTU NOT YET EXECUTED.

## Reproduction of the R1.2 failure

The previously issued R1.2 path-clean archive retained SHA-256 pins for eight
*original* native ELF files in `suite/launcher/s05_h4_debug_idle_entry.sh`.
After successful `start.py --check` and scenario creation, a user-authorized
native run stopped at `Identity mismatch: .../MARTeApp.ex`, with
`DEBUG_IDLE_RESULT_VERIFICATION=FAIL` and `S05_EXIT_CODE=3`. This is a genuine
candidate regression, not a shutdown anomaly, and R1.2 is rejected for native use.

## Narrow correction in R1.2.1

- Keep all nine R1.2 runtime ELF files, scientific sources, scenario definitions,
  original data validator, core runner and H4 wrapper BYTE-IDENTICAL to R1.2.
- Update only the eight hardcoded native ELF SHA-256 pins in
  `s05_h4_debug_idle_entry.sh` to the exact SHA-256 of each *R1.2 path-clean*
  binary, while preserving all fail-closed `check_pin` validations.
- Keep the original DebugService pin and the runtime gate that requires explicit
  human confirmation. Do not disable pin verification or relax filesystem checks.
- Update the launcher SHA-256 pin in `debug_idle_menu.py` because the launcher
  has intentionally changed. Keep the menu's authentication check.
- Update package provenance, English release documentation and SHA-256 manifest.
  Historical upstream SHA-256 values remain recorded separately.

These changes are NOT a claim that the transformed binaries equal the upstream
originals or have been functionally qualified. The transformed runtime is a new
reviewable identity with an explicit audit trail.

## Verification requirements

A passing ZIP CRC, package SHA-256 manifest, `start.py --check`, menu smoke,
scenario generation and pin-consistency inspection do not demonstrate native
functionality. On a clean, isolated Ubuntu 22.04.5 x86-64 copy, perform a fresh
one-shot MINIMAL, TEST and DIAGNOSTIC run with full validated per-run evidence.
Preserve any failures without automatic retry; do not promote without native PASS.
Existing shutdown anomalies remain open and RT measurements NOT QUALIFIED.
No student release, REAL/CODAC installation, FORCE, or installer integration
is authorized by this candidate.
