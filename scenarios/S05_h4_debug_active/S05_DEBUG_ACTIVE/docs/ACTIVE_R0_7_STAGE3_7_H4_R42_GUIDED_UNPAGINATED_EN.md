# S05 Academic Debug ACTIVE — R0.7 Stage 3.7

**Status:** student-menu correction / offline synthetic tests; **not** a new native qualification or an official ACTIVE PASS.

## Authority and provenance

- Base: `S05_DEBUG_ACTIVE_R0_7_STAGE3_6_UNIFIED_S05_H4_STUDENT_MENU_20261122.zip`, SHA-256 `90a052622069156898265104ecb9b50aac0ef3ea0481663cba0a7c10e39d919b`.
- UI behavior reference: `BENCHMARK_PLUS_ACTIVE_DDB1_ENGLISH_PORTABLE_R4_2_20261122 (6).zip`, SHA-256 `23574aaf0a90b0fef55db300d2601416d8270dde3b8da5930e600e0753342ca8`, `CANDIDATE/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py`.
- Ported/adapted interaction patterns: `_guided_header`, `_guided_read`, `_guided_confirm`, `_guided_select_count`, `_guided_select_unique_names`, `_guided_confirm_names`, `i10_choose_operation`, `choose_view_interactively`, `choose_monitor_period_interactively`.
- S05-specific adapter: `s05_h4_r42_guided.py`. This is a **localized adaptation of the H4 R4.2 console behavior**, not a claim that the full upstream H4 CLI is embedded or native-qualified.

## Corrected student flow

1. Start at S05: create a scenario or select a verified archived scenario.
2. Select **MINIMAL** or **TEST**. Do **not** expose DIAGNOSTIC in Debug ACTIVE.
3. H4-style count: choose 1..N, where N is the **entire authenticated S05 writer-signal catalog**.
4. H4-style progressive selection: print **all currently remaining signals in one complete terminal listing**, even if it contains >99 signals. No pagination, omission or truncation. Remove each selected signal and renumber the complete remaining list for the next choice.
5. Confirm the selected names. Answering N restarts signal selection, as in H4 R4.2.
6. Present the exact fifteen H4 I11 operation combinations per selected signal. An invalid number or a disallowed FORCE retries in place. Do not throw back to the S05 root menu.
7. Confirm operations, then request explicit FORCE values only for authorized preview targets. In the demonstration scope, only one eligible terminal `float64` DDB output can be selected for FORCE. A typed numerical 0 is valid; `q` cancels.
8. Choose **CONCISE** or **VERBOSE** and ask the fixed MONITOR period (100/250/500/1000 ms) only if MONITOR was chosen. In this S05 adapter, VERBOSE prints a bounded existing launcher/debug log **after** a native run; it does not claim real-time streaming.
9. Show a single final review and ask for an explicit `y` to launch. Plans are saved internally only for the previously qualified private R_1/S_1 MINIMAL one-shot; all other combinations are offline preview only.
10. Report the unchanged official verdict (including known shutdown anomalies), distinct from the functional observations.

**No source-point selection screen:** the scenario's verified producer (`DDB_0`, `DDB_i`, or `Timings`) is used automatically for each signal. FileWriter/Display remain internal to existing S05 scientific recording and runtime configuration; they are **not** selectable by the student.

**No changes to scientific or native internals:** original generator, all S05 scenario files, runner, validator, native ELF, S05 DebugService protocol, native private gate and end-of-run verdict remain identical to Stage 3.6. No REAL/CODAC/Golden, sudo, installation or services.

## Tests and limits

173 / 173 Python offline synthetic tests pass, including 16 new tests for a real 33-signal S05 scenario, 125-signal synthetic catalog, 3-digit choices, renumbering, cancellation, signal confirmation/retry, 15 operations, disallowed FORCE retry, explicit FORCE numeric zero, MONITOR period, TEST guard and insufficient duration. No MARTe2 execution or live FORCE performed in this build. Native testing remains pending on Ubuntu 22.04 x86-64 under user authorization.

**Important:** displaying all scenario signals does not authorize or prove that all signals, operation combinations, frequencies or TEST mode work natively. The only native-enabled candidate scope remains the historical narrow private R_1/S_1 MINIMAL experiment functionally observed at 20 and 100 Hz; the official S05_ACTIVE_FAIL on known shutdown remains unchanged.
