# S05 Debug IDLE R1.1 — Documentation-only integration handoff

Date: 2026-11-21. Parent archive SHA-256:
`eb4d9c8f6db4116905cee51153db490a4208f6d4f562de4a46c089e8c6ae2be3`.

- Rewrote/extended `README.md` to identify the installer-facing launch point.
- Added `docs/STUDENT_QUICK_START_EN.md`.
- Added `docs/CLEANUP_V2_A2_INTEGRATION_CONTRACT_EN.md`.
- Added this changelog.
- Updated package `SHA256SUMS.txt` for the documentation change.
- Did **not** alter any Python code, shell code, ELF runtime, S05 scientific
  validator, scenario archive, profile configuration, SHA of upstream sources,
  active debug behavior, or the existing `SOURCE_PROVENANCE.json`.

Portability assessment: a fresh extraction in a compatible final writable
ASCII-safe physical path is installable without a developer-home runtime
dependency. R1.1 does **not** remove the inherited F02 path-policy limits
or implement migration after first launch. Cleanup must enforce the clear
contract above or request a separately governed S05 source change.

Historical evidence: native Ubuntu 22.04.5 user-provided output on the
unchanged R1 program demonstrated functional/scientific PASS for MINIMAL,
TEST and DIAGNOSTIC at 100 Hz / 5 s; all retained known shutdown
anomalies. R1.1 was verified by offline static checks only.

Public redistribution still requires review of upstream binary provenance,
licenses, embedded build paths and student acceptance on a second host.
