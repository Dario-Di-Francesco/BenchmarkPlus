# S05 Debug ACTIVE R0.7 Stage 1 — R4.2 guided offline planning

**Date:** 2026-11-22. **Status:** OFFLINE candidate only, not native-qualified or student release.

## Objective and bounded scope

Reuse the authenticated S05 R0.6 implementation and the latest S03-H4 ACTIVE R4.2 student interaction patterns with the smallest possible deltas. Keep S05 Core, S05 Debug IDLE R1.1, academic science, and runtime originals unchanged. No Benchmark+ menu or installer changes.

### Source authority

- New H4 R4.2 source archive SHA-256: `23574aaf0a90b0fef55db300d2601416d8270dde3b8da5930e600e0753342ca8`.
- S05 ACTIVE R0.6 parent ZIP SHA-256: `b331865e7cd1ed5144f611211e3dbef57661aed2902d9164a26ae75090b8ecb6`.
- Earlier H4 I12 source stays preserved, and its existing TCP/ownership function bodies are NOT recopied.

### Implemented in this Stage 1

1. Retain the S05 generator-driven dynamic catalog; no fixed Sentinel names and no conversion of `float64` to `uint32`.
2. Reuse R4.2 guided UX semantics: explicit review and confirmation, operation selection per selected signal, and monitor period choices (100, 250, 500, 1000 ms).
3. Save an **offline-only** JSON selection plan in registered private `runs/plans/` after explicit user confirmation, without overwriting or escalating native/force authority.
4. Refuse saving an insufficient-duration plan. Existing scenario duration and profile are immutable. No user-configurable standalone runtime duration or display mode is pretended in this stage.
5. Preserve all 15 H4 operation combinations and the current restricted one-output-FORCE planning gate. This is not a general support claim.
6. Preserve native execution restrictions and private one-shot eligibility; this stage does not launch MARTe2.

### Files changed from R0.6

- `debug_active_menu.py`: guided monitor-period selection, plan review/confirm and guarded offline JSON save.
- `start.py`: pass the already registered private results directory to menu.
- `tests/test_s05_menu_offline.py`: explicit decline after preview.
- `tests/test_s05_dynamic_selection_offline.py`: explicit decline after large dynamic preview.
- `tests/test_s05_r07_offline_plan.py` [NEW]: 5 focused offline tests covering confirmation/save, period choices, collision, tampering, insufficient duration, no authority escalation.
- `README.md`, `TEST_REPORT.md`, this note, and the SHA-256 manifest: documentary/integrity updates.

### Not implemented or proven in Stage 1

- Full R4.2 interactive execution, visual mode selection or general FORCE selection.
- R4.2 single authoritative ACTIVE validator adapted to S05's generated `float64` binary.
- Native S05 ACTIVE `float64` FORCE/UNFORCE and real TRACE/MONITOR UDP qualification.
- A successful native DISCOVER after the prior Ubuntu R0.5 TCP-owner failure.
- Timing/RT qualification, student installer, runtime promotion.

### Minimal next development boundary

1. Prove the already available private one-shot protocol path against the exact S05 runtime without bypassing process-ownership, target type, canonical alias or UNFORCE gates. Keep any functional/semantic or shutdown failures visible.
2. Adapt H4 R4.2 single-verdict *principles* to an S05-specific ACTIVE report, using authenticated S05 generated writer metadata and actual samples. Do not copy the fixed H4 binary parser or reinterpret intentional FORCE as a normal semantic PASS.
3. Wire the saved S05 plan to a controlled standalone launcher only after native compatibility and independent ACTIVE evaluation have been demonstrated. Do not install or modify Core/IDLE.

### Independent verification targets

`python3 -B start.py --check` => `S05_STATIC_INTEGRITY=PASS`.
`python3 -B -m unittest discover -s tests -q` => **73 tests PASS**.
No new MARTe2/DebugService native execution occurred during this package build.
