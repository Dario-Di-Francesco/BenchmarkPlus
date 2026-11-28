> **Packaging-note (2026-11-23):** Original test counts and native
> qualification statements below refer to the development checkpoints in
> which they were recorded. English/portability changes in this distribution
> concern documentation, filenames, .pyc removal and manifest regeneration;
> the native runtime, scientific source and controllers are unchanged.
> See `docs/STUDENT_QUICK_START_EN.md` and the packaging report for current
> status. No native or second-host execution is claimed by the update.

# Stage3.9.3 student-like E2E PRIVATE candidate — offline evidence

- 11/11 new focused synthetic / mocked tests PASS.
- Full inherited suite: **217/217 tests PASS** on a fresh private archive extraction.
- Static manifest: **102/102 SHA-256 PASS**; ZIP CRC PASS.
- No MARTe2, FORCE, UNFORCE, TCP or UDP socket opened during these tests.
- Source/byte invariants checked against input Stage3.9.2 runtime ZIP.
- Original S05 scientific and ACTIVE official verdict logic unchanged.

---

# Stage 3.9.1 original output correction — 22 November 2026

- 196/196 offline unittest cases PASS on the candidate; six focused tests added for reading identical duplicate `RUN_DIR` entries, rejecting conflicting roots, preserving original scientific FAIL and runtime logs, and missing-file behavior.
- `.zip` extraction and binary executable permissions are verified on a fresh private extraction.
- No MARTe2 native 33/30 test performed during package creation.
- The official S05 ACTIVE verdict remains **not issued** for the experimental multi-FORCE session; the original `validation.txt`, `runner_summary.txt`, `s05_summary.txt` and `run.log` are displayed verbatim, never corrected/relabelled.

---

# Stage 3.5 — Student menu native handoff (offline)

- Parent: R0.7 Stage 3.4, immutable files preserved apart from the menu/start/docs and newly added files.
- Focused checks: approved scope, launch-command construction, explicit phrase confirmation,
  no launch for denied targets/profile/frequency/force values, registered-root & symlink checks,
  filename integrity, occupied-port denial, subprocess session isolation, no hiding of official FAIL,
  cancellation behavior, generic `--execute` remaining disabled.
- All process executions mocked; **zero MARTe2/DebugService execution in these tests**.
- The final test count and SHA-256 digest are recorded in the build/release result.
- The original shutdown known anomaly remains unaltered and is **not** reclassified.

---

# R0.7 Stage 3.4 — targeted bounded VALUE transition rework

The previous user-native 20 Hz run showed genuine `float64` FORCE and UNFORCE
phase changes (`[1001,2001]`, `[2001,1001]`) and binary-active PASS.
One narrow change permits at most four readings after FORCE and UNFORCE
until TWO consecutive exact target reads occur; never accepts one match.
All other operations and scientific data remain fixed. Known shutdown
anomaly is still open. No new native run in this authoring environment.

---

# R0.7 Stage 3.3 — private 20 Hz observation candidate

- The previously tested 100 Hz private one-shot remains unchanged. A 20 Hz / 20 s
  narrow comparison is permitted with the same N/M/P/seed/profile/force target.
- VALUE diagnostics record *actual replies*, not a fabricated PASS. Two exact
  matching readings remain obligatory. Bounded safe UNFORCE stays mandatory.
- No source generator, scientific validator, runner, launcher, runtime ELF,
  static scenario, Core, or Debug IDLE changes.
- Native 20 Hz not tested in the authoring environment. Prior Ubuntu 100 Hz
  binary forced values 2001 for 7 consecutive samples; live VALUE did not
  demonstrate effect; known shutdown anomaly persists.

---

# R0.7 Stage 3.2 — DISCOVER alias correction (22 November 2026)

- Parent: R0.7 Stage 3.1 (metadata-only executable permissions repair).
- **119/119 offline tests PASS** (104 existing + 15 new alias safety cases).
- Only bridge code, alias tests and docs differ from parent; all original
  S05 scientific files, MARTe2/DebugService binaries, launcher and runner
  are byte-identical. All executable archive permissions retained.
- Genuine Ubuntu DISCOVER observed float64/1/IDs 0 and 4 with shared aliases.
  This correction has **not** yet been tried natively and is **not** an ACTIVE PASS.
- No native process, socket, UDP capture or FORCE performed in this build.

---

# S05 ACTIVE R0.7 Stage 3 test delta (22 November 2026)

- Parent: R0.7 Stage 2 (91 offline tests).
- **104/104 offline tests PASS**: 13 new sealed-session result cases.
- One new post-finalization validator module and one minimal launcher closeout
  integration. The original H3 runner/finalization and S05 scientific binaries,
  adapter and validators are byte-identical to parent.
- Official schema `S05_ACTIVE_SINGLE_VERDICT_V1`, file
  `s05_active_result.json`; invalid manifests cannot produce a verdict.
- A known shutdown anomaly causes ACTIVE FAIL, even if component evidence PASS.
- Tests used synthetic files and mocked controller JSON; no MARTe2 processes,
  TCP/UDP activity or FORCE/UNFORCE command was executed.

---

# S05 ACTIVE R0.7 Stage 2 test delta (22 November 2026)

- Parent: S05 ACTIVE R0.7 Stage 1 (73 offline tests).
- **91/91 offline tests PASS**: 18 new tests for dynamic FileWriter `float64` verification and controller evidence cross-checks.
- 7- and 9-signal generated synthetic scenarios checked; original S05 scientific validator intentionally still reports FAIL for forced semantic mismatches.
- Provenance/identity and protected baseline comparison: S05 generator, scientific validator, runner, wrapper, adapter, pinned MARTe2/DebugService ELF files: byte-identical to the parent.
- No native execution, TCP, UDP or FORCE. No active official verdict is issued by this phase.
- Targeted next step: integrate sealed authentic run evidence and closeout checks, then one real native compatibility trial on Ubuntu under explicit authorization.

---

# R0.7 Stage 1 test delta (22 November 2026)

- Authenticated parent: S05 ACTIVE R0.6 (`b331865e...`), 68 pre-existing offline tests.
- H4 R4.2 source reference authenticated (`23574aaf...`).
- **73/73 offline tests PASS**, including 5 new targeted menu/planning tests.
- Original S05 scientific generator, validator, runner, wrapper, adapter and nine runtime ELF files: **byte-identical** to the R0.6 parent.
- All native execution gates: unchanged. No native functional FORCE, UNFORCE, TRACE or MONITOR result is claimed.

---

# S05 ACTIVE R0.4 — Offline-only tests (21 November 2026)

**49/49 synthetic tests PASS.** 41 existing R0.3 tests plus 8 focused R0.4
cases. Tests use in-memory scenarios, mock console input, injected transports
and temporary plan documents. No MARTe2, sockets, FORCE/UNFORCE, installation,
or native benchmark were run.

- Dynamic menu: 12 distinct signals at 24 points; duplicate selection refused.
- Planner: 27 distinct/54 points and 213 distinct/426 points from the
  unchanged S05 generator model, without generating archived scenario files.
- Bounded 2 MiB plan: accepts a synthetic document exceeding the old 64 KiB
  limit; fails closed on oversized documents.
- One signal at two points counts once for distinct-signal selection.
- Existing H4 I12 methods and their exact source bytes: unchanged.
- FORCE preview still at most one terminal float64 output; native guards ON.
- Original scientific generator, archives, validator, runner, wrapper and
  pinned ELF objects: unchanged and independently hash-compared to R1.1.
- Real-time timing: NOT_QUALIFIED; live S05 mapping/ACTIVE: NOT_VERIFIED.

## R0.4.1 isolated correction

One additional offline test checks the embedded Python syntax of the launcher, including a dormant section; the original 49 tests remain intact. Native execution is still prohibited.

## R0.5 focused read-only DISCOVER upgrade

56/56 offline synthetic tests PASS in the development container. Python embedded heredocs and Bash launcher syntax checked. Original 50 R0.4.1 offline tests preserved and extended with 6 DISCOVER-only cases. The new native discovery route has NOT been executed; no network activity and no MARTe2 process was started by the test harness. `--execute` stays hard-disabled.

## R0.5.1 ownership-order corrective test

Only `native_discovery()` was changed. Two offline mock tests exercise the original H4 I12 post-DISCOVER attestation order and fail-closed behavior for an unowned service. No native process or real socket was used in this package build.

## R0.6 private one-shot path

68/68 synthetic tests PASS in isolated development workspace. Nine additional
focused offline tests check scope, force-value refusal, all four H4 operations
with restoration, post-DISCOVER TCP owner proof, exact alias mapping and
fail-closed rejection without ownership. Original I12 helper functions and
all pinned S05 generator/runner/validator/ELF files are unmodified.

No MARTe2, real FORCE/UNFORCE, TCP or UDP was executed here.

## R0.6 private one-shot path

68/68 synthetic tests PASS in isolated development workspace. Nine additional
focused offline tests check scope, force-value refusal, all four H4 operations
with restoration, post-DISCOVER TCP owner proof, exact alias mapping and
fail-closed rejection without ownership. Original I12 helper functions and
all pinned S05 generator/runner/validator/ELF files are unmodified.

No MARTe2, real FORCE/UNFORCE, TCP or UDP was executed here.

## R0.6 private one-shot path

68/68 synthetic tests PASS in isolated development workspace. Nine additional
focused offline tests check scope, force-value refusal, all four H4 operations
with restoration, post-DISCOVER TCP owner proof, exact alias mapping and
fail-closed rejection without ownership. Original I12 helper functions and
all pinned S05 generator/runner/validator/ELF files are unmodified.

No MARTe2, real FORCE/UNFORCE, TCP or UDP was executed here.

## R0.7 Stage 3.6 — Unified student menu

New top-level S05 -> verified scenario -> MINIMAL/TEST -> actual scenario signals
-> 15 H4 choices -> single review/confirmation -> guarded private native handoff
-> existing official result. Legacy manual saved-plan menus are no longer exposed.
New focused offline tests verify full dynamic selection (including nine signals),
TEST is display-only, FORCE restrictions, cancel safety, and mocked private
handoff. No live MARTe2 started in this environment. Only the existing narrow
private smoke remains native-authorized, not general dynamic FORCE.

## R0.7 Stage 3.7 — faithful H4 R4.2 guided-console correction

**173/173 offline Python unittest tests PASS** (157 inherited checks, updated
where former source-picking behavior was deliberately removed, plus 16 focused
new tests). Real 33-signal catalog and a 125-signal synthetic catalog are
fully visible with no pagination, even for 3-digit choices. Invalid operation
selections and disallowed FORCE retry at the current signal. Source assignments
are automatic, with no FileWriter interactive prompt. No native runtime,
ports, FORCE, or sudo used by the test authoring process. Official verdict
and historical shutdown status unchanged. See stage-specific document.

## R0.7 Stage 3.8 — universal R/S FORCE choices, fail-closed native scope

**183/183 offline Python unittest tests PASS.** The full authenticated 33-signal example offers FORCE on all 30 R/S signals in both MINIMAL and TEST, including intermediate outputs and multiple distinct FORCE requests in one OFFLINE plan; all 15 H4 combinations are available for every R/S signal. Counter, Time and CycleTime cannot be forced; DIAGNOSTIC is not an ACTIVE profile. The new validation safeguard blocks dependency-sensitive root/intermediate scientific PASS assertions. Prior private S_1 single FORCE runtime gate and original generator, scientific validator, launcher, H4 I12 helpers and binaries are retained without modifications. No MARTe2 native, real TCP/UDP/FORCE, REAL/CODAC/Golden, sudo or runtime benchmarking was executed. Stage 3.8 is not a release of general native FORCE.

## Stage3.9.4 private offline evidence

225/225 Python unittest offline/synthetic checks PASS. Existing 217 tests remain
PASS and eight additional tests cover a 300-command/simulated-clock pacing
burst, mandatory single-command framing, H4-style per-signal event labels,
CONCISE/VERBOSE terminal filters, unmodified launcher capture, the exact native
Timings dot canonical, and fail-closed incorrect types/aliases/force targets.
Python source and `bash -n` syntax verified. Native Ubuntu/DebugService and
end-to-end FORCE/UNFORCE/TRACE/MONITOR success **NOT yet verified** for this delta.
