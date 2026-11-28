# S05 Stage3.9.3 — single student-like E2E exploratory candidate

Date: 2026-11-22. Scope: private offline preparation only; **no native MARTe2
run in the authoring environment**. Original Stage3.9.2 source ZIP is unchanged.

## What was changed and why

User priority: run the original `S05_215d6522377d` 22 Hz / 20 s / 33-signal /
30-FORCE plan in one meaningful student-like run, without separate repeated
native diagnostics. No new plan values are introduced: it remains pinned to
`f6c0b974f9864cdefc6c37978e8a414d3842333344645a5c7913dc9d171936cf`.

- `s05_student_flow.py`: after choosing the existing scenario and MINIMAL,
  optionally reuse the **already supplied** complete selection; the normal
  15-combination guided menu remains available. One pre-run review and one
  explicit final run confirmation are retained.
- `s05_student_private_launch.py`: permit only that exact authenticated
  transcript-locked plan to enter the **already existing exploratory**
  `s05_h4_experimental_exact33_entry.sh`; all other plans retain the existing
  `require_private_smoke()` policy and default native launcher.
- `s05_exact33_native.py`: authenticate **all 30 mutating targets** with their
  exact canonical, types, elements, distinct IDs and shared-alias rules. If
  Counter/Time/CycleTime cannot be mapped, record the exact missing passive
  signal and keep the total verdict PARTIAL; do not attempt commands on an
  unmapped signal. Preserve the bounded raw DISCOVER reply in diagnostic
  evidence with a SHA-256. Missing/ambiguous FORCE target still stops before
  any FORCE command. On every attempted FORCE, retain ownership attestation,
  reverse-order UNFORCE and restoration evidence.
- `tests/test_s05_r07393_e2e_private_offline.py`: focused offline and
  fully mocked E2E command checks, including the missing-Timings case.

A generated deterministic scenario `S05_215d6522377d` is bundled in addition
as an archived fixture, to make it selectable from the existing S05 menu in a
fresh private copy; its individual scenario manifest and the outer payload
manifest both authenticate it. It does not change `s05.py` or any other Core
or IDLE program. All 30 force values stay in `s05_exact33_prepare.py`.

## Preserve existing boundaries

- Same single scenario/profile/plan hash, no general multi-FORCE authorization.
- Same existing exact 33/30 native controller and H4 TCP identity checks.
- No wildcard TCP policy; no DebugService recompile, no sudo, no REAL/CODAC.
- No change to MARTe2 Core v1.10.4, Components, DebugService, H3 runner,
  original S05 generator, scientific validator, original scenario fixtures,
  original official ACTIVE assessor, S03-H4, S04, Cleanup, Statistics or S06.
- 20 s scientific duration and the original 15 s controller closeout reserve
  remain unchanged; deadline failures and known shutdown anomalies stay visible.
- A missing passive mapping yields incomplete TRACE and a **PARTIAL** outcome,
  even if all 30 FORCE, UNFORCE and VALUE observations happen to succeed.
- This is a private exploratory run, **not** release, scientific/RT proof or
  official `S05_ACTIVE_PASS`. Only real native evidence can establish outcome.

## Current test result and next gate

Focused 11/11 offline tests PASS; complete inherited suite 217/217 PASS on
a fresh ZIP extraction, with SHA-256 manifest integrity 102/102 PASS. No actual MARTe2, socket,
FORCE or UNFORCE has been executed while building this candidate.

If the final private native session is authorized later, only one launch in a
fresh isolated Ubuntu 22.04 x86-64 copy should be performed after explicit
review. Collect the complete run evidence even if the outcome is PARTIAL; do
not automatically retry, change the plan, bypass ownership or edit the aliases.
