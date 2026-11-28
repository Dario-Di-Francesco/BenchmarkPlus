REFERENCE ONLY - describes unmodified R4.2. NOT the current candidate.

# S04 MARTe Debug ACTIVE — integrated direct R4.2 REUSE-FIRST candidate

Date: 2026-11-22. Status: **native TEST CANDIDATE; not natively qualified or an installed student release**.

## Goal and reuse

**No feature reduction.** S04 uses the **exact, unchanged S03-H4 R4.2 source file** `S03H4_R42/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py` (SHA-256 pinned) and its unchanged authoritative `validate_h4_active_primary.py`.

S04 invokes its original interactive `i10_one_session(... plan_only=True)` to select and validate a guided plan **once**, then obtains **one explicit TTY consent for the full campaign** via its original `i10_confirm(...)`. For every run, S04 calls **original `run_i10()`**, then original `i12_show_integrated_active_validation()`. Only after the run officially passes, native closeout is clean and ports are clear does S04 continue. No custom debug protocol, FORCE/UNFORCE algorithm, new scientific validator, replays or retries.

S04 reuses old S04 IDLE's filesystem safety, registered results root, exclusive campaign storage, SHA manifests, and aggregate revalidation. A slim adapter `S04_ACTIVE/s04h4_r42_campaign_owner.py` retains authorization in-memory, protects the approved plan, rejects replay/concurrency, and produces receipts. `S04_ACTIVE/s04h4_active_engine_v2.py` manages serial 3/10/N. `S04_ACTIVE/s04h4_r42_campaign.py` is the standalone terminal entrypoint, NOT a main Benchmark+ menu modification.

Original R4.2 still has the same five signals, all 15 operation combinations for the eligible scalar signals, non-FORCE combinations for Vector/Counter/Time, DDB1-only uint32 FORCE on ScalarA/ScalarB, original MONITOR periods 100/250/500/1000 ms, MINIMAL/TEST, CONCISE/VERBOSE, and original duration rules. Original advanced `--advanced-sources` selection is passed through, including FileWriter observation. **Important original limitation:** authoritative `H4_ACTIVE_SINGLE_VERDICT_V2` R4.2 scientific validation itself only accepts DDB1 targets; an advanced FileWriter selection is not necessarily eligible for `H4_ACTIVE_PASS` and S04 will NOT turn it into a campaign PASS. This is inherited, not an S04 reduction. FileWriter binary recording in standard DDB1 runs is unaffected.

## Modes

- DEVELOPMENT: exactly 3 sequential runs
- ACCEPTANCE: exactly 10 sequential runs
- AD_HOC_TEST: N=1..100 sequential runs

Each run must produce its own `h4_active_result.json` with `H4_ACTIVE_PASS`; S04 re-runs original scientific verification, authenticates the approved plan and checks registered evidence + private file SHA manifest. Any FORCE/UNFORCE failure, dirty closeout, occupied ports, damaged proof, missing run or unapproved plan stops the campaign, without an automatic retry. RT performance remains `OUT_OF_SCOPE_NOT_VALIDATED`.

## Usage on an authorized isolated academic Ubuntu 22.04 R5.2 installation

From this package's top-level directory, with **no other MARTe Debug run sharing TCP 8080 / UDP 8081**:

Read-only package tests (do not start MARTe2):

    PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -q

Read-only suite preflight (no MARTe2):

    PYTHONDONTWRITEBYTECODE=1 python3 -B S04_ACTIVE/s04h4_r42_campaign.py --suite-root "$HOME/Benchmark Suite" --preflight

One **explicitly opted-in real native DEVELOPMENT campaign** (3 complete, serial R4.2 experiments; menu and one campaign approval):

    PYTHONDONTWRITEBYTECODE=1 python3 -B S04_ACTIVE/s04h4_r42_campaign.py --suite-root "$HOME/Benchmark Suite" --purpose DEVELOPMENT --native-campaign

For 10 runs replace DEVELOPMENT with ACCEPTANCE. For N use `--purpose AD_HOC_TEST --runs 7` (1..100). Include `--advanced-sources` only when deliberately choosing original advanced FileWriter observation. CLI requires a real TTY; no auto-confirmation. If any native run aborts, **do not retry** before examining its evidence and verifying actual port/process/restore state.

## Native qualification boundary

55/55 isolated offline tests PASS (including 3/10/N synthetic FORCE transitions and negative cases), but **NO native multi-run R5.2 FORCE test** was run in the build environment. Prior user evidence proves only a single real S04 VALUE run PASS on Ubuntu (2026-11-22); it does not qualify this integrated candidate. The native candidate must be tried with approved inputs and its full evidence reviewed before release. Do not edit installer/menu, original sources, REAL/CODAC/Golden, or S04 Core/DEBUG_IDLE. No sudo or cleanup of unrelated processes.

## Installer owner handoff

Cleanup V2 A2 exclusively owns installed Benchmark+ menu, installer and runtime integration. For a future integration copy the standalone S04 ACTIVE modules and the two original R4.2 sources from this package, retain exact source hashes and user-owned private results registration. Preserve `--suite-root` and TTY; do not bypass campaign consent. This handoff is not a menu-change authorization.
