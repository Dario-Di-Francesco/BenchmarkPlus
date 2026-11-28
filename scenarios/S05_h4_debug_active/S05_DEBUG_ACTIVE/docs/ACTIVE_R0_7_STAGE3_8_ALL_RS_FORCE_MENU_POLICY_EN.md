# S05 Academic MARTe Debug ACTIVE — R0.7 Stage 3.8

## Human-requested change

All authentic scalar `R_1 ... R_P` roots and `S_1 ... S_(M*P)` outputs from the selected S05 scenario must offer all 15 S03-H4 R4.2 operation combinations, including FORCE, in both the `MINIMAL` and `TEST` academic profile. This must not depend on whether a signal is initial, intermediate or terminal. `DIAGNOSTIC` is excluded from the ACTIVE menu and ACTIVE planner. `Counter`, `Time`, `State1_Thread1_CycleTime` (uint32) remain observable, but FORCE is not offered.

The original H4 guided interaction and complete, unpaginated S05 signal list remain: guided count, names without duplicates, names confirmation, 15 operation combinations, operations confirmation, explicit FORCE values, display choice, MONITOR period if needed, review and guarded start. There is no DDB/FileWriter selection screen. The producing DDB is assigned from the authenticated S05 scenario. FileWriter remains an unchanged internal scientific recorder.

## Changes implemented in this candidate

- `s05_h4_selection.py`: FORCE-selection eligibility now covers **all authenticated scalar float64 R/S signals**, independently of `leaf` and of MINIMAL/TEST. The planner can represent multiple distinct FORCE selections. Each one must target its authenticated producing DDB, have an explicit non-baseline finite exactly representable integer float64 value, and remain inside the bounded plan size and scenario duration controls.
- `s05_student_flow.py`: remove the old `force_taken` global cap. Each selected R/S name offers all 15 operations; all requested FORCE values are collected separately. An unqualified selection shows its real native execution block and never auto-starts MARTe2.
- `s05_active_validation.py`: reinforce the existing single-leaf scientific evidence contract. The **old binary validator is not reused to claim success for R roots or intermediate S outputs**, because their downstream dependents can change; explicit `DEPENDENCY_AWARE_FORCE_VALIDATION_NOT_YET_QUALIFIED` failure.
- `s05_h4_r42_guided.py`: documentation reflects the corrected eligibility; the R4.2 menu logic, full catalogue and the no-source-prompt workflow are retained.

## Important separation: FORCE selectable does not mean FORCE natively qualified

The native `s05_active_runtime.require_private_smoke()` authorization is **unchanged**. Only the previously exercised private MINIMAL N=2/M=1/P=2, seed=12345, 100 Hz (or the approved 20 Hz comparison), 12–30 second case with exactly **one S_1=2001 FORCE** and selected DDB_0/R_1 + DDB_1/S_1 is eligible for private live launch. The H4 ownership proof, exact DISCOVER identity/type/alias checks and fail-closed runtime guards remain unchanged.

Other R/S FORCE selections, multiple FORCE requests and any TEST native execution are **OFFLINE PLAN ONLY** until a separate, controlled Ubuntu evidence campaign qualifies the native behavior. This is not a product-level release or a certification of all target combinations. Original `S05_ACTIVE_FAIL` on known MARTe2 shutdown remains unchanged.

## Why root/intermediate native validation requires further work

A FORCE on R_1, R_2 or an S signal consumed by a subsequent GAM can alter descendants. The Stage 2 single-leaf binary validator assumes all non-forced outputs remain at their baseline, so it cannot be used as a proof for these scenarios. Next steps must identify dependency-aware expected values and phase boundaries, then verify FORCE effect, descendant propagation, UNFORCE restoration and actual file records under an explicitly authorized private native test. Neither the upstream S05 scientific validator nor the MARTe2 runtime/DebugService may be silently changed.

## Offline verification and preserved files

183 Python unittest tests PASS in the author's isolated container. Includes 10 additional FORCE selection tests, the previous 173 tests maintained (updated where obsolete behavior was deliberately superseded), 33-signal scenario with 30 R/S candidates and both profiles, all 15 operation combinations, multiple FORCE plans, non-R/S exclusion, invalid source/value rejection and unchanged native fail-closed policy. No native MARTe2, TCP, UDP, real FORCE, sudo, target/CODAC or Golden data touched. Existing native smoke must still be repeated on Ubuntu after this package is reviewed; offline tests do not replace that evidence.

Updated: 2026-11-22. Package: S05_DEBUG_ACTIVE_R0_7_STAGE3_8_ALL_RS_FORCE_SELECTION_OFFLINE_20261122.
