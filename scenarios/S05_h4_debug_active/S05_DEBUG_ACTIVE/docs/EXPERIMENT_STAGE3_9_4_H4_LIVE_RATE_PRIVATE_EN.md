# S05 Stage3.9.4 — H4-style live events + bounded command pacing (private)

Date: 2026-11-23. **Private OFFLINE candidate only; not qualified on Ubuntu.**
This delta uses the unmodified Stage3.9.3 33/30 sealed scenario and values.

## Motivation and actual native evidence

The 2026-11-23 Stage3.9.3 Ubuntu log showed 30/30 FORCE ACKs, 30/30 forced values observed, 0 UNFORCE ACKs, 0 restored values. The native DebugService emitted `client exceeded rate limit (100 cmd/s) — disconnecting.` The full raw DISCOVER in `active_session.txt` authenticates `HelloWorldApp.Data.Timings.State1.Thread1_CycleTime`, different from the originally expected underscore-spelled Data.Timings canonical. Original S05 scientific validator reported semantic mismatch at an intentionally forced signal; **do not change that validator** or assert ACTIVE/scientific PASS.

## Minimal private changes

- `s05_h4_live_view.py`: a thin StudentView-style H4 console event adapter and a minimum-gap pacing wrapper **around the existing H4Transport**. Commands are unchanged and not pipelined. Every send, including cleanup UNFORCE, is paced at >=30 ms. This means at most approximately 34 command starts in any one-second interval, below the DebugService native 100/s disconnect policy. It is a conservative operational setting, **not** a discovered system capacity or a fixed student domain boundary.
- `s05_exact33_native.py`: existing exact 33/30 protocol emits H4-style authenticated live events. The read-only Timings signal may map to the **one precisely observed native dot spelling**, provided native canonical, type, elements, ID, broker aliases and collision checks all pass. Any other mapping failure remains an explicit partial or blocked result. The original selected signal name, scenario, 30 requested values and plan SHA-256 are unchanged. No FORCE on Counter/Time/CycleTime.
- `s05_active_runtime.py`: optional first-sample callback on the already-reused typed UDP decoder, without changing the decoding or its success criterion. This provides authentic per-signal H4-style `LIVE UDP PREVIEW` lines, not new synchronization claims.
- `suite/launcher/s05_h4_experimental_exact33_entry.sh`: mirrors the controller's existing `active_session.txt` stream to the parent launcher. This does **not** change the H3 runner, execution, validation or report ownership.
- `s05_student_private_launch.py`: retains the original subprocess.run process/session lifecycle and unchanged byte-for-byte student launcher capture. An observer thread mirrors only `[S05-H4][DEBUG]` lines to both terminal views and MARTe2 source lines to VERBOSE; it has no access to the socket or process control.
- `s05_student_flow.py` / `run_exact33_experiment.py`: preserve the original S05 scientific, Debug IDLE, ACTIVE and shutdown result sections. In the H4-style student view, avoid a repeated raw runtime-log dump; instead reference the unchanged stored `run.log`. Show bounded diagnostic error summaries, not an unbounded `Broken pipe` wall.

## Strict boundaries

- The exact original scenario `S05_215d6522377d`, profile MINIMAL, `N=M=P=5`, 22 Hz, 20 seconds, 33 signals, the original **30 exact FORCE values**, 33 TRACE, 30 MONITOR at 500 ms, and SHA-256 `f6c0b974f9864cdefc6c37978e8a414d3842333344645a5c7913dc9d171936cf` are unchanged.
- No new general native multi-FORCE privilege. All other plans still use the original fail-closed private single-S_1 or offline path. No expansion of STUDENT TEST native, S04, S06 or MARTe Debug TCP wildcard.
- No source/ELF modifications to MARTe2 Core v1.10.4, Components, DebugService, S03-H4, S04, H3 original common runner, S05 generator, S05 scientific validator or original official verdict.
- TRACE and MONITOR retain separated phases, no SAME_CYCLE proof. An observation of UDP entries is not a certified real-time or scientific PASS. H3 process timeout/shutdown anomalies remain separately reported.
- Never report `S05_ACTIVE_PASS` from the exploratory controller. A failed or incomplete native run remains NOT_QUALIFIED.

## Offline verification and next native decision

225/225 tests PASS (217 inherited + 8 focused for pacing, session-view filtering, native Timings canonical authentication and negative ambiguity cases). Original package integrity must be rechecked from an extracted fresh copy before any use.

**No MARTe2, real TCP/UDP, FORCE, UNFORCE, network, sudo or native execution was performed in preparing this candidate.** The native Stage3.9.4 full 33/30 experiment, and the earlier proposed A-F boundary-test matrix, remain separate on-Ubuntu evidence tasks; no student operational domain can yet be certified. Do not automatically retry after a native fail. Preserve native raw evidence and evaluate after a single authorised run.
