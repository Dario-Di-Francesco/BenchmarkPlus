# S06 MARTe ACTIVE Fast Track R1.1.1 — H3 run attribution correction

**Status:** offline-only targeted correction, native S06 R1.1.1 not yet qualified.

## Defect observed on 2026-11-23

A DEVELOPMENT=3 native attempt on R1.1 aborted the first iteration with `RUN_1:S05_RUN_NOT_ATTRIBUTED` and `0/3` authenticated passes. This stop is safe and must not be interpreted as an S05 ACTIVE PASS, FORCE/UNFORCE success, clean closeout or timing qualification.

The S05 H3 `marte_runner.sh` allocation scheme uses `YYYYMMDD_HHMMSS_<scenario>` for the first allocation in a given second and `YYYYMMDD_HHMMSS_1_<scenario>`, `..._2_...` for collisions. The R1.1 S06 `verify_delta()` regular expression incorrectly required a collision integer for **every** run directory. Thus a normal first H3 run was rejected. A missing or malformed S05 launcher result can cause the same stop; inspect the sealed original launcher report to rule out additional errors.

## Narrow change

- Make the collision counter optional in the exact S06 run-directory matcher, preserving the date/time, actual S05 scenario, profile, `_DEBUG_ACTIVE` suffix, direct child, regular result log and unchanged sibling metadata checks.
- Correct synthetic failure tests so they reach intended launcher status checks rather than stopping early on the unrelated bad regex.
- Add seven explicit offline tests: no-counter first run, `_1` and `_10` collisions, and rejection of `_0`, wrong scenario, wrong profile and `_DEBUG_IDLE` suffix.
- No code in S05 or its H3 runner was changed. No native source, binaries, DebugService, FORCE scope, operation list, original S05 pins, verification of `S05_ACTIVE_PASS` or safety gates was changed.

## Offline checks

Original S05 274/274 offline tests PASS. S06 R1.1.1 50/50 offline tests PASS. Packaged manifest and SHA-256 rechecked. No MARTe2, local TCP/UDP or real FORCE executed.

## Native next step

Retrieve and review the original R1.1 `original_launcher_report.json` and referenced student launcher log from the preserved campaign `run_001`; this establishes whether the S05 one-shot launched, whether a real RUN_DIR was produced and what verdict occurred. If no runtime/port uncertainty remains, use a new **isolated** R1.1.1 extraction and test AD_HOC_TEST=1 before any three- or ten-run campaign. Do not automatically retry an incomplete ACTIVE run. Do not alter the original R1.1 evidence.
