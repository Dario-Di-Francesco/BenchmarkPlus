# S05 Debug ACTIVE R0.7 Stage 2 — Dynamic validation components

**Date:** 2026-11-22. **Status:** OFFLINE, SYNTHETIC VALIDATION ONLY; not a native qualification or student release.

## REUSE-FIRST implementation

- Authenticated S05 R0.7 Stage 1 is the parent. No changes to Core, Debug IDLE, scientific generator, existing S05 scientific validator, H3 runner, H4 wrapper, DebugService, or runtime ELF files.
- Source reference: S03-H4 ACTIVE R4.2 archive, SHA-256 `23574aaf0a90b0fef55db300d2601416d8270dde3b8da5930e600e0753342ca8`. Reuse the R4.2 three-phase binary verification policy, minimum 50 records, and the single authoritative verdict principle, **not** the H4 fixed Sentinel/uint32 binary layout.
- New `s05_active_validation.py` provides an independent **read-only** assessment of dynamically generated S05 binary records using the unchanged `validate_s05_binary.validate()` for structural, counter, time and cycle-time checks and `s05.verify()` for authenticated per-scenario writer metadata.
- It permits values different from baseline **only** for a terminal `float64` signal explicitly forced in the authenticated S05 plan. It checks baseline-before, at least two contiguous forced samples, baseline-after, and exact invariance of every other scientific signal. Unexpected values and tampered plans are rejected.
- Optional `validate_protocol` cross-checks a typed controller result against the plan, exact private TCP ownership and discovery mapping, per-signal VALUE readings, TRACE/MONITOR status, FORCE effect, and UNFORCE restoration. A protocol ACK alone does not establish an observed effect.
- The existing S05 scientific validator continues to report `SEMANTIC_BINARY_STATUS=FAIL` on deliberate forced mismatches. Stage 2 reports this truth without converting that scientific FAIL into a normal PASS.
- This code does not connect to MARTe2, create sockets, write results, or alter a runtime. The general native CLI remains blocked. The previous one-shot launcher is unchanged.

## Contract and LIMITATION

The Stage 2 schema is `S05_ACTIVE_VALIDATION_COMPONENTS_V1` and the stage-local status is `PASS`, `BINARY_ONLY_PASS`, or `FAIL`.
**Every output explicitly contains `active_verdict=NOT_ISSUED_OFFLINE`**. In particular, a synthetic `component_status=PASS` is never an authoritative `S05_ACTIVE_PASS`.

An authoritative session report still requires, in a separate stage: verified signed/hashed run evidence, a pinned selected plan, actual controller results, evidence consistency, clean process/socket closeout and known-shutdown anomaly treatment, and the H4-style single official S05 ACTIVE verdict. The current R0.6 controller does not retain full UDP sample counts or a comprehensive final session closeout proof. Those limitations must be addressed before claiming a complete official verdict. A real native S05 `float64` FORCE/UNFORCE test has NOT been executed for this candidate.

## Focused tests

18 additional synthetic offline tests: 7-signal and 9-signal generated scenarios, accepted authorized transition, unforced-signal corruption, missing baseline/restore, noncontiguous force, unexpected values, malformed layout and counter, absent force, wrong VALUE readings, ACK-only claims, wrong TCP ownership, missing MONITOR, tampered plan, symlinked binary, no-force normal semantics, and read-only CLI. Total **91/91 tests PASS**.

No change to installer or Benchmark+ main menu. English source, messages, documentation and output. All tests use isolated temporary generated scenario directories; no original scenario is overwritten.
