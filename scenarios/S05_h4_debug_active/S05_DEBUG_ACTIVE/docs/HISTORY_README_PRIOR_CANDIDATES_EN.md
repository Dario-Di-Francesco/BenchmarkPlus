# Archived S05 development history (not the current student guide)

This file preserves the original cumulative `README.md` from the 2026-11-23
private candidate, without revising its historical claims. Statements such as
"OFFLINE ONLY", old menu instructions, test counts and original release
restrictions refer to earlier **stages**. They do not describe the current
menu as a whole. Read `README.md` and `docs/STUDENT_QUICK_START_EN.md` first.

---

# S05 Academic — Current private menu candidate (2026-11-23)

Menu option 5: previously tested fixed D30P100 at 22 Hz, 30 FORCE, 30 TRACE,
30 MONITOR requests at 100 ms; this is an exploratory demonstration.
Menu option 6: bundled 100 Hz, 20-second, one S_1 FORCE=2001 private trial,
using the original private one-shot policy and existing controller.
The actual maximum sustainable MARTe2 frequency is unknown until measured
on the target Ubuntu device. No general-purpose student ACTIVE authorization,
public release, clean shutdown, or real-time timing certification is claimed.
See `docs/EXPERIMENT_100HZ_SINGLE_FORCE_MENU_EN.md`.

---

# Stage3.9.3 private student-like end-to-end candidate (OFFLINE ONLY)

One original 22 Hz / 20 s / 33-signal / 30-FORCE scenario, menu-integrated,
with mandatory authentication of all 30 mutating targets and explicit PARTIAL
status for any unavailable read-only temporal signal. No native proof or
FORCE command was executed during development. No general S05 ACTIVE release
or official PASS is asserted. See
`docs/EXPERIMENT_STAGE3_9_3_STUDENT_E2E_PRIVATE_EN.md`.

---

# S05 R0.7 Stage 3.9.1 — Original S05 output and existing-run report correction

**Purpose:** Fix the Stage 3.9 human-facing output, not the MARTe2 controller or scientific validator. The Stage 3.9 `RUN_DIR=NOT_AVAILABLE` report could occur because the original runner and final launcher both write the same `RUN_DIR` line. Identical duplicate entries now resolve to the existing private results; conflicting paths still fail closed.

The private runner, MARTe2 ELF binaries, scientific generator and original validation remain byte-identical to Stage 3.9. This update changes only `run_exact33_experiment.py` report formatting/reading, adds six offline tests, and documents the new read-only `--show-log` mode. Existing run evidence is read, not overwritten; no MARTe2 is started in report-only mode.

For an existing Stage 3.9 experiment log inside an older private S05 copy, use `python3 -B run_exact33_experiment.py --show-log /absolute/path/to/previous/s05_exact33_experiment_*.log` from an extracted Stage 3.9.1 copy. Add `--full-runtime-log` to show every MARTe2 log line rather than the last 60. Use `--run` separately only for a new deliberate real experiment. A controller return code 12 is *not* a PASS: the original S05 and Debug status fields remain unchanged.

Offline regression tests: **196/196 PASS**. Native 33/30 execution is **not** validated by this package. Read-only report access can reveal whether original S05 results exist, and whether the controller failed, without repeating FORCE.

---

# CURRENT STATUS — R0.7 STAGE 3.8: ALL S05 R/S FORCE SELECTION (OFFLINE)

All authenticated float64 R_* and S_* signals are now eligible for FORCE and all 15 H4 operation combinations in the student menu, in MINIMAL and TEST, including multiple selected targets. Counter/Time/CycleTime remain observation-only; DIAGNOSTIC is not an ACTIVE profile. The full signal catalog remains unpaginated and DDB is selected automatically, with no FileWriter menu. **This changes the OFFLINE selection and plan contract only.** Native authorization remains deliberately limited to the previously tested private S_1=2001 smoke. Do not interpret an all-R/S preview as a live execution permission or a successful native test. The known shutdown anomaly remains an official FAIL in the current verdict. See `docs/ACTIVE_R0_7_STAGE3_8_ALL_RS_FORCE_MENU_POLICY_EN.md` and `TEST_REPORT.md`.

---

# S05 Debug ACTIVE R0.7 Stage 3.5 — Saved student plan -> approved native trial

**Private academic candidate, not a general or public ACTIVE release.**
The preceding R0.7 Stage 3.4 passed 137/137 offline tests. On the user's
Ubuntu, S05 20 Hz and 100 Hz private native trials both demonstrated DISCOVER,
VALUE, TRACE, MONITOR, float64 S_1 FORCE/UNFORCE and binary ACTIVE PASS.
**The official verdict remained S05_ACTIVE_FAIL solely because of the
pre-existing documented MARTe2 shutdown anomaly.** Do not relabel it PASS.

Stage 3.5 adds only `s05_student_private_launch.py`, a small offline setup
script, ten focused offline tests, and a top-level student menu option 4:

- Menu option 1: create an original S05 scenario.
- Menu option 2: dynamically select signals/points and save a plan OFFLINE;
  the plan is not a grant to execute native debug commands.
- Menu option 4: choose an existing saved plan, revalidate it against the
  authenticated scenario and the existing `require_private_smoke` gate, review
  settings, then type **RUN PRIVATE ACTIVE** explicitly to launch the existing
  H3/H4 private one-shot. The subprocess has a private session and unique log.
- Plans outside the exact tested scope remain **OFFLINE ONLY**: MINIMAL,
  N=2 M=1 P=2, SEED=12345, CONST_VALUE=1000, 100 Hz 12–30 s (or 20 Hz
  exactly 20 s), DDB_0/R_1 + DDB_1/S_1 only, one S_1 float64 FORCE=2001.
  The existing signal identity, discovery, process/TCP ownership, port,
  checksum, binary and one-verdict checks remain unmodified.
- `python3 -B prepare_100hz_student_trial.py` is an optional offline helper
  that creates the **already tested** 100 Hz/20 s scenario and an ordinary
  registered, saved student plan. It performs no native execution.

**Explicit limitations:** This is a menu-to-native connection for an
already-tested private scenario, NOT authorization for arbitrary student
signals, multiple FORCE targets, public academic release, arbitrary timing,
network targets or RT certification. The generic `--execute` stays disabled.
The original scientific generator, validator, H3 runner, H4 launcher/bridge,
DebugService and pinned ELF libraries are unchanged. Known shutdown errors
are retained and cause the original official FAIL; functional observations
remain available as separate diagnostic evidence.

No real MARTe2 session has been run in the packaging environment for Stage 3.5.
Any local native trial requires a deliberate student confirmation and no other
MARTe Debug instance using its TCP/UDP ports.

See `docs/ACTIVE_R0_7_STAGE3_5_STUDENT_MENU_PRIVATE_EN.md`.

---

# S05 Debug ACTIVE R0.7 Stage 3 — Sealed ACTIVE single verdict (offline candidate)

**104/104 offline tests PASS. No native S05 ACTIVE FORCE/UNFORCE run is claimed.**
Stage 3 adds a single post-finalization S05 ACTIVE result for private one-shot
runs, and conservatively refuses PASS without verified clean shutdown.
The interactive student menu still saves plans only: unrestricted native
execution is **not** enabled. See
`docs/ACTIVE_R0_7_STAGE3_SEALED_SINGLE_VERDICT_EN.md`.

---

# S05 Debug ACTIVE R0.7 Stage 1 — R4.2 guided OFFLINE plan candidate

**Not a native-qualified S05 ACTIVE release.** R0.7 Stage 1 makes a minimal
student-menu improvement: choose a validated MONITOR period and explicitly
confirm a plan before storing it under `runs/plans/`. The native FORCE path
remains restricted to the earlier separate R0.6 private one-shot, and this
student menu never executes MARTe2 or emits ACTIVE network commands.

See `docs/ACTIVE_R0_7_STAGE1_R42_GUIDED_PLANNING_EN.md` for exact source reuse,
changes, safeguards, and what is NOT yet validated.

---

# S05 Academic — MARTe Debug ACTIVE R0.6 (private native one-shot candidate)

**ONE PRIVATE ACTIVE SMOKE CAPABLE (NOT YET TESTED NATIVELY); unrestricted FORCE remains prohibited. Not a student/public release.**

This is a separate S05 ACTIVE candidate derived from the authenticated S05 Debug IDLE R1.1 distribution. Neither the Core nor IDLE editions were modified. R0.2 corrected R0.1's over-restricted single-signal preview: it reuses S03-H4 I11/I12 signal selection semantics and **verbatim original I12 function bodies** for TCP framing, operation mapping, session/process ownership and shutdown auditing. It adapts only S05-specific scenario metadata, DataSource names, and `float64` payloads.

## What students will be able to select in the preview

- An authentic archived S05 scenario and one of its original MINIMAL/TEST/DIAGNOSTIC profiles.
- Any subset of distinct signals from the authenticated S05 scenario; each may have multiple observation points. No inherited ten-pair H4 limit. Plans remain bounded to 2 MiB, and native FORCE is still blocked.
- Which DataSource point(s) to inspect (`DDB_0`, generated `DDB_i`, `FileWriter`, and `Display` for TEST/DIAGNOSTIC).
- One of the **15 original S03-H4 I11 combinations** of `TRACE`, `VALUE`, `MONITOR`, `FORCE`, selected per signal (the same operation combination applies to every chosen point for that signal).
- For a `FORCE` preview, one terminal `float64` S05 output on its producer DDB only, with a finite exact-integer `float64` demonstration value. No arbitrary `Counter`/`Time`, roots, intermediate outputs, vectors or FileWriter forcing.

The signal catalog is read from the *unchanged* S05 generator model and authenticated `scenario.json`, not hardcoded `S_1` names. An output such as `S_1` may feed a later GAM in a different scenario and is therefore not automatically a terminal target. Canonical names shown by the menu are **candidates**, not verified runtime DISCOVER identities.

**The student menu remains PLAN-ONLY.** R0.5 adds a separate explicit private `--discover-only` CLI path to inspect actual S05 DebugService aliases over verified local TCP, with no FORCE/UNFORCE/TRACE/MONITOR. The `--execute` driver still denies all attempts and the launcher only accepts `--discover-only`. Their same-session integration logic is present but not activated. See `docs/ACTIVE_R0_3_FAST_TRACK_EN.md`. The pinned library and scientific runner are unchanged.

## Source-level reuse from S03-H4 I12 R1.4.1

- `h4_i12_reuse.py`: copies the **exact bodies** of 12 original I12 functions/classes, including `TcpReplies`, `i11_features`, the H4 feature constraints, JSON duplicate-key rejection, process/session identity, loopback TCP listener verification and private-process shutdown auditing. The H4 I11 15-combination operation map is preserved.
- `docs/reference/S03H4_I12_R1_4_1_TRIAL_ONLY_REFERENCE.txt`: **byte-identical** source reference from the authenticated H4 I12 handoff; historical TWO-SMOKE approval never becomes S05 authorization.
- `s05_h4_selection.py`: only the S05-specific dynamic catalog and selection differences, building a bounded H4-style plan. This is a static preview, not an ACTIVE wire-level qualification.
- `s05_h4_udp.py`: same H4 binary header/entry framing; minimal typed decoder for S05 `float64` and `uint32` payloads, exercised only with synthetic datagrams. No separate UDP protocol is introduced.
- `s05_debug_active_session.py`: R0.1's injected fake FORCE/UNFORCE transcript, now reusing the unchanged I12 duplicate-key rule. This is **not a native session coordinator**.

## Evidence and governance

- 29 focused **offline synthetic tests** pass, covering multi-signal point selection, H4 combinations, exact-source reuse, `float64`, H4-style UDP framing, and simulated FORCE/UNFORCE restoration.
- Original S05 generator, six scenario files, scientific validator, H3 runner, H4 wrapper, IDLE adapter, evidence parser and all nine pinned ELF files remain byte-identical to R1.1.
- The native lifecycle bridge (one session owning the runner, TCP connection and RUN_DIR before manifest finalization) is **not implemented**. Real mapping, float64 command effect and real trace/monitor payload remain unverified.
- A deliberate FORCE may legitimately cause a scientific FAIL. Preserve original validator results; keep ACTIVE effect, UNFORCE restoration, shutdown and timing separate.

## Offline verification, if reviewed and deliberately chosen

From the extracted `S05_DEBUG_ACTIVE/` directory, and **only from a private test copy**, the following are read-only with respect to the project payload (Python bytecode creation is disabled):

1. `python3 -B start.py --check`: verifies SHA-256 integrity of the packaged files; `-B` disables `.pyc` writes, `--check` does not create run directories.
2. `python3 -B -m unittest discover -s tests -v`: runs synthetic/unit tests; `-m unittest` selects Python's standard test tool, `discover -s tests` restricts test discovery, `-v` prints detailed results. It does not create native processes or contact a network service.

These are examples, not instructions to start MARTe2. No commands were executed on the user's Ubuntu machine.

**NEXT:** Independent static review of this candidate and, if accepted, a separately authorized offline implementation of the thin native lifecycle bridge. A still later **separate Human GO** would be necessary for any one actual native smoke. Nothing in R0.2 authorizes that smoke.

## R0.3 integrated offline bridge

See `docs/ACTIVE_R0_3_FAST_TRACK_EN.md` and `docs/ACTIVE_R0_4_DYNAMIC_SELECTION_EN.md`. The native bridge remains hard-disabled.

## R0.5 focused native read-only discovery gate

The last user-validated private S05 plan is the **selection to inspect**, not an authorization to execute its FORCE. The R0.5 launcher demands an explicit seventh argument `--discover-only` and reuses the authentic H3 RUN_DIR/runner and H4 preload wrapper. It authenticates the fixed binaries, requires a fresh process session (`setsid`), verifies no pre-existing TCP 8080/UDP 8081 service, pins listener and accepted socket ownership using the original I12 checks, and transmits exactly **DISCOVER**. Response aliases, types and IDs are checked against the scenario metadata, and the native trial records whether they match. On failure it writes `DISCOVERY_NOT_VERIFIED` with a bounded, filtered alias inventory. The original S05 scientific validation is run unchanged after the session and any known shutdown anomaly remains visible.

This phase does **not** perform any FORCE/UNFORCE, value reads, tracing, monitoring or RT qualification, even though the selected plan contains a future FORCE proposal. Do not set old R0.3 environment gates, edit the DebugService, modify an original scenario, or bypass target discovery.

The 12-second scenario already generated on the student's Ubuntu and its verified `S05_ACTIVE_PLAN_PRIVATE.json` must be copied into a fresh private R0.5 extraction, keeping the six scenario files and their local checksum manifest together. Do not reconfigure or regenerate the student's original scenario. No installation or sudo.

## R0.5.1 narrow TCP ownership timing correction

The first authorized native Ubuntu 22.04.5 DISCOVER-only run returned `TCP_SERVICE_NOT_OWNED_BY_PRIVATE_SESSION` before sending DISCOVER. The original I12 R1.4.1 implementation attests accepted-socket ownership **after** DISCOVER returns; R0.5 performed this check immediately after TCP connect, when the server may not have accepted the socket. R0.5.1 restores the original I12 ordering: connect, DISCOVER request/reply, strict listener + accepted socket session ownership proof, and only then interpretation of the untrusted discovery reply. The existing full ownership attestation is not weakened. No FORCE, UNFORCE, TRACE, MONITOR or VALUE operations are enabled. This ordering is a plausible fix, not a proven diagnosis: if ownership fails again, preserve failure and inspect socket/session identity without bypassing checks.

The new package has not been run natively. Student S05 Core and IDLE, original scientific scenarios, validator, runner, H4 wrapper and all runtime ELF files are byte-identical to R0.5.

## R0.6 — Narrow one-shot native ACTIVE command bridge (not run natively here)

After the student explicitly requested trying the full original H4 sequence on an
isolated academic S05, the general `--execute` CLI remains blocked but a
**separate** `--execute-private-once` path was added. The launcher calls it only
with `--active-private-once`. It checks the archived scenario and plan again:
MINIMAL, N=2 M=1 P=2 SEED=12345 FREQ=100 CONST_VALUE=1000, duration 12–30s,
selected signals only DDB_0/R_1 and DDB_1/S_1, exactly one terminal float64
S_1 FORCE=2001 with expected baseline 1001. TRACE/MONITOR combinations need
a longer scenario (15s minimum). Other scenarios and targets are denied.

Original I12 process/session/loopback and accepted-TCP ownership checks remain
mandatory, after the first DISCOVER reply (the I12 ordering). The reply is not
trusted until ownership is proven. Thereafter exact name/type/size/ID checks
are required before VALUE/FORCE/TRACE/MONITOR. FORCE requires two observed
forced values; UNFORCE two restored values and ACK. No sudo, no arbitrary
signals, no blanket disabling of safe-fail controls. The original scientific
validator runs unchanged and its FAIL remains FAIL independently. Shutdown and
real-time qualification remain independent; the prior known shutdown anomaly
remains open. No real Linux program, service or network was accessed in package
creation: **68/68 synthetic offline tests PASS; native result UNKNOWN**.

The student's standard menu still previews selections. Use the explicit
private CLI launcher only for a controlled one-shot academic smoke.

## R0.6 — Narrow one-shot native ACTIVE command bridge (not run natively here)

After the student explicitly requested trying the full original H4 sequence on an
isolated academic S05, the general `--execute` CLI remains blocked but a
**separate** `--execute-private-once` path was added. The launcher calls it only
with `--active-private-once`. It checks the archived scenario and plan again:
MINIMAL, N=2 M=1 P=2 SEED=12345 FREQ=100 CONST_VALUE=1000, duration 12–30s,
selected signals only DDB_0/R_1 and DDB_1/S_1, exactly one terminal float64
S_1 FORCE=2001 with expected baseline 1001. TRACE/MONITOR combinations need
a longer scenario (15s minimum). Other scenarios and targets are denied.

Original I12 process/session/loopback and accepted-TCP ownership checks remain
mandatory, after the first DISCOVER reply (the I12 ordering). The reply is not
trusted until ownership is proven. Thereafter exact name/type/size/ID checks
are required before VALUE/FORCE/TRACE/MONITOR. FORCE requires two observed
forced values; UNFORCE two restored values and ACK. No sudo, no arbitrary
signals, no blanket disabling of safe-fail controls. The original scientific
validator runs unchanged and its FAIL remains FAIL independently. Shutdown and
real-time qualification remain independent; the prior known shutdown anomaly
remains open. No real Linux program, service or network was accessed in package
creation: **68/68 synthetic offline tests PASS; native result UNKNOWN**.

The student's standard menu still previews selections. Use the explicit
private CLI launcher only for a controlled one-shot academic smoke.

## R0.6 — Narrow one-shot native ACTIVE command bridge (not run natively here)

After the student explicitly requested trying the full original H4 sequence on an
isolated academic S05, the general `--execute` CLI remains blocked but a
**separate** `--execute-private-once` path was added. The launcher calls it only
with `--active-private-once`. It checks the archived scenario and plan again:
MINIMAL, N=2 M=1 P=2 SEED=12345 FREQ=100 CONST_VALUE=1000, duration 12–30s,
selected signals only DDB_0/R_1 and DDB_1/S_1, exactly one terminal float64
S_1 FORCE=2001 with expected baseline 1001. TRACE/MONITOR combinations need
a longer scenario (15s minimum). Other scenarios and targets are denied.

Original I12 process/session/loopback and accepted-TCP ownership checks remain
mandatory, after the first DISCOVER reply (the I12 ordering). The reply is not
trusted until ownership is proven. Thereafter exact name/type/size/ID checks
are required before VALUE/FORCE/TRACE/MONITOR. FORCE requires two observed
forced values; UNFORCE two restored values and ACK. No sudo, no arbitrary
signals, no blanket disabling of safe-fail controls. The original scientific
validator runs unchanged and its FAIL remains FAIL independently. Shutdown and
real-time qualification remain independent; the prior known shutdown anomaly
remains open. No real Linux program, service or network was accessed in package
creation: **68/68 synthetic offline tests PASS; native result UNKNOWN**.

The student's standard menu still previews selections. Use the explicit
private CLI launcher only for a controlled one-shot academic smoke.


## R0.7 Stage 2 — Dynamic scientific/ACTIVE evidence assessment (offline)

See `docs/ACTIVE_R0_7_STAGE2_DYNAMIC_VALIDATOR_EN.md`. The new `s05_active_validation.py` combines the UNCHANGED S05 functional binary checks with R4.2-style authorized FORCE transition checks on a dynamic writer manifest, plus optional typed controller-evidence checks. It does not produce a final authoritative `S05_ACTIVE_PASS`, and does not start MARTe2. 91/91 offline tests PASS. The native FORCE/UNFORCE path is still not qualified on S05.

## R0.7 Stage 3.2 — DISCOVER alias fix (offline only)

Exact private S05 DataSource names remain required. MARTe Debug alias IDs may
legitimately repeat across approved broker paths to the same memory address.
Only same-signal, same-type, same-element, recognized aliases are accepted.
Cross-signal/shared-target ambiguity remains denied. Original scientific
files, runner, launcher and ELF runtime are unchanged. 119 offline tests PASS.
See `docs/ACTIVE_R0_7_STAGE3_2_DISCOVERY_ALIAS_FIX_EN.md`.
The earlier Ubuntu S05 ACTIVE result was FAIL; no live FORCE verified yet.

## R0.7 Stage 3.3 — private 20 Hz comparison

One offline-prepared 20 Hz, 20-second variant is admitted alongside the
original 100 Hz narrow smoke, without changing S05 scientific sources or
H4 protocol controls. Run `python3 -B prepare_20hz_trial.py` to generate one
immutable S05 scenario, a narrow ACTIVE plan, and register private results.
The read-only live VALUE probe now retains the two actual observed values
for each attempted phase, even if matching fails; neither the two-value
threshold nor its error policy has changed. Native trial not performed in
the authoring environment; no ACTIVE qualification or shutdown acceptance.

## R0.7 Stage 3.4 — bounded live VALUE transitions (private only)

The 20 Hz native test demonstrated FORCE `[1001,2001]` and UNFORCE
`[2001,1001]` VALUE transitions, plus a PASS for the force region in the
S05 binary, but ACTIVE overall FAIL with the unchanged known shutdown.
Stage 3.4 makes *only* these two transition probes allow bounded settling
(maximum 4 reads, 2 consecutive correct readings mandatory). No other
protocol/force target/frequency/plan/validator changes. Native not tested
in the authoring environment. See `docs/ACTIVE_R0_7_STAGE3_4_BOUNDED_VALUE_TRANSITIONS_EN.md`.

## R0.7 Stage 3.6 — Unified S05-first student menu (new current UI)

The student-facing `python3 -B start.py` now opens the **S05 main menu**:
Create new scenario / Run existing scenario / View previous results / Help / Exit.
After scenario selection, choose only **MINIMAL** or **TEST**, then dynamically
choose *all available* scenario signals and H4's 15 command combinations.
The final run review is followed by a single `y` confirmation; the internal
plan is created and revalidated automatically, with no separate saved-plan menu.
`DIAGNOSTIC` does not appear in the ACTIVE menu; the unchanged S05 generator
retains its immutable archive profiles for other products.

**Important qualification limit:** only the previously approved narrow private
R_1/S_1 MINIMAL smoke at 100 Hz (or 20 Hz/20 s) is natively runnable. TEST
and other signals/combos are visible/selectable for planning but cannot yet
run natively. No general FORCE permission is added. The official verdict may
remain FAIL solely due to the documented known MARTe2 shutdown anomaly.
See `docs/ACTIVE_R0_7_STAGE3_6_UNIFIED_S05_H4_MENU_EN.md`.

## R0.7 Stage 3.7 — H4 R4.2 guided menu correction (current UI)

Use `python3 -B start.py` after static verification and private preparation.
The interactive menu now applies the S03-H4 R4.2 guided order: choose the
number of signals, **show every available remaining signal in one complete
list with NO pagination**, choose distinct names, confirm the names, choose
15 H4 operations, confirm operations, enter explicit FORCE if eligible, then
choose CONCISE/VERBOSE and the MONITOR period when applicable. Invalid FORCE
choices retry in place rather than discarding the whole session.
No DDB/FileWriter/Display source-picking screen is present: the verified S05
source is assigned automatically. MINIMAL and TEST only; DIAGNOSTIC is
not offered for Debug ACTIVE. The existing private native authorization
remains exactly the narrow R_1/S_1 MINIMAL scope. No general dynamic
ACTIVE runtime qualification is claimed. Read
`docs/ACTIVE_R0_7_STAGE3_7_H4_R42_GUIDED_UNPAGINATED_EN.md`.


### R0.7 Stage 3.9.2 — GAMTimer alias (private experimental only)
See `docs/EXPERIMENT_STAGE3_9_2_GAMTIMER_DISCOVERY_ALIAS_EN.md`. A bounded, fail-closed DISCOVER alias allowlist for DDB_0 Counter/Time; no other behavior or authority widened. The native 33-target experiment remains unqualified.

## Stage3.9.4 private H4-style student evidence (2026-11-23)

The only permitted exact 33/30 exploratory route now has a live console view
adapted from S03-H4 R4.2, bounded TCP pacing and the native-authenticated
read-only CycleTime canonical alias. This does not qualify a student release,
force restoration, 15 operation combinations, or a safe domain boundary.
See `docs/EXPERIMENT_STAGE3_9_4_H4_LIVE_RATE_PRIVATE_EN.md`.
