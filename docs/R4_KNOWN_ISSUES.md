# Known issues and qualification limits

## R4.2 current status (14 December 2026)

- The acknowledged TRACE OFF correction for S03-H4/S04 ACTIVE and the no-FORCE Statistics correction for S04 ACTIVE are included. Missing acknowledgements, unexpected FORCE evidence and invalid required evidence remain failures.
- The reported functional programme completed 295/295 native runs across two candidates (223 TRACE-only, 72 TRACE + Statistics), 22/22 Statistics/Comparative analyses and one expected S06 refusal at 33 signals / 200 Hz. STRESS 24/24 is included in the native total. This final package changes documentation and its integrity pins only.
- All 12 S06 STRESS runs retained `FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY` despite CLEAN external closeout. Known internal EventSem / `pthread_mutex_destroy` / RealTimeApplication shutdown messages remain. `campaign.json` may report `native_executed=false` even when native start and run evidence are present; interpret the complete evidence rather than that field alone.
- The CycleTime MONITOR limitation, unknown RAW timing scale, unverified same-cycle relation and bounded FORCE transitions remain. Static semantic FAIL under intentional FORCE is distinct from dynamic `PASS_BOUNDED_TRANSITIONS`. No official ACTIVE PASS or real-time qualification is claimed.
- The historical source/notice and publication statements below describe their original checkpoints; refer to [current notices](R4_NOTICES.md).

## Historical limitations and observed outcomes (12 December 2026)

- The original R4 Licensed GitHub download, external/internal integrity checks, installation and Host Check succeeded on 7 December. Gitea access and the final consolidated release assets are not verified; no formal clearance or second-host qualification follows.
- Reusing a prior results root blocked S05 IDLE (`S05_START_BLOCKED=[Errno 17] File exists`, child RC 3). The operator reported switching to an empty root via option 17; the later DIAGNOSTIC run verified functional/semantic data with a known shutdown anomaly. Choose a distinct empty results root at installation. Option 17 is conditional on no S05/S06 Debug results registration; no migration/deletion.
- The original S05 ACTIVE attempt (B workload, MINIMAL, 33 selected signals, 100 ms MONITOR) failed with 32/33 MONITOR ACK, `ACTIVATION_INCOMPLETE`, `EXPLORATORY_FAILED` and RC 4 despite verified FORCE effects/restoration. Later diagnostics returned zero MONITOR registrations and zero UNMONITOR removals on the never-registered CycleTime signal. `RegisterMonitorSignal()` can split the hierarchical path at the last dot and look for the wrong DataSource. The bundled debugger is unchanged; MONITOR remains selectable. TRACE + VALUE on CycleTime (operation 5) was used in the later exercised S06 plan; it is not a universal workaround, automatic retry or debugger fix. The FileWriter still records CycleTime. Frequency or saturation is not established as the cause.
- The original `CLOSEOUT_UNVERIFIED` / `UNEXPECTED_MEMBER_IN_PRIVATE_SESSION` / `native_evidence_closed=false` result remains unchanged. The targeted Benchmark+ closeout correction accepts only a verified owned terminal zombie with matching identity, group/session and four UIDs despite root-owned proc stat. No relaxation for live/foreign members. Later cases include clean completion and scoped termination with missing finalized evidence. `CLEAN` external closeout is distinct from internal shutdown anomalies. STOP on unverified closeout or missing required evidence; preserve the evidence, no bypass or automatic retry.
- S05 ordinary general ACTIVE uses `1` technical checks, `p` offline preparation, `0` cancel; final `Start simulation? [y/N]:` requires explicit y. S06 has separate campaign consent. Zero requested TRACE/MONITOR targets are displayed as `NOT REQUESTED`; `INCOMPLETE` for a requested phase is not accepted. The FORCE-aware applicable check must pass and the original static status stays visible. Resource DEGRADED can reflect the 90-second sampler cap or other quality limits, not the experiment verdict.
- Later local S04 and S06 tests admitted 3/3 runs for each of Core/IDLE/ACTIVE, and exercised individual Statistics and Concise/Extended for both families. S04 profile/duration differed across modes; S06 ACTIVE native window exceeded nominal duration. S06 ACTIVE remained exploratory, with 3 known shutdown anomalies and 0 official S05 passes. Extended was `PUBLISHED_CONDITIONAL_DESIGN_PREVIEW`. RAW unit/common scale are unverified, zeros retained, no causal overhead conclusion or RT qualification. The final display-only change was checked offline; it did not rerun or republish the native campaigns.

See the [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) for the full documented scope. Historical evidence and legal notices retain their original status.

## Historical checkpoint limitations (retained)

- At the earlier candidate checkpoint, student release approval and fresh Ubuntu qualification were pending.
- R4.1.1 updates the option-7 engine pin and rejects an unexpected logger
  basename in the earlier DebugService search directory. Offline review only.
- R4.1 uses pinned H4 libraries through `LD_LIBRARY_PATH` plus basename-only
  `LD_PRELOAD` to support prefixes with spaces. Later R4.1.1 local Ubuntu
  exploratory logs observed 35 H4 DEBUG_IDLE runs across five campaigns and
  20 S04 Core runs. These observations are not a clean RT qualification or
  universal-profile validation. The R4.1 observations covered Core and Debug
  IDLE. Current Debug ACTIVE entry points and limits are documented in the
  student quick start.
- S04 Debug Idle prints captured stdout/stderr evidence paths on failure;
  abnormal child status remains ABORTED and is never reclassified as a pass.
- Known MARTe2 `pthread_mutex_destroy` / EventSem / RealTimeApplication shutdown
  warnings remain OPEN. Preserve original child return codes and logs.
- H4 RC 14 is expected historical functional/semantic status with timing NOT VALID.
  It does not prove clean shutdown or real-time measurement eligibility.
- Real-time measurement eligibility = NO. Human acceptance = NO.
- Menu purpose ACCEPTANCE is a preset, not official acceptance.
- Legacy H4 R1 pilot sources are retained for provenance/compatibility; option 8
  uses the separate V2.1.1 engine/UI/validator with all purposes/profiles.
- The P4 Statistics MINIMAL functional analysis and PDF auto-open were
  observed on one Ubuntu 22.04.5 desktop (10/10 eligible S04 Core runs,
  38-page PDF, `STATISTICS_CLI_RC=0`); the user reported a further
  DIAGNOSTIC success without supplying a detailed follow-up transcript.
  This is not a second-machine test. No new MARTe simulation was executed
  as part of this student-readiness documentation update.
- The developer's R3 campaign counts are reported historical background, not
  independently re-audited evidence included with this candidate.
- At the earlier checkpoint, third-party licence/source and distribution obligations remained unresolved. The current notices and guide describe available source companions, observed public access and still-unestablished formal clearance.
- The seven R2 core/component binaries differ from A1. Embedded historical build
  paths in ELF debug/diagnostic data remain, with no loader RPATH/RUNPATH. Available source/artifact mapping is documented; no independent historical rebuild is established.
- Package B is separate and is not installed or rebuilt by this A installer.
- Integrity assumes a trusted external archive digest. An owner able to rewrite
  both the code and trust metadata can bypass local hashes; they are not signatures.

- H4 local direct-read integration no longer creates private copies. The source
  is pinned to the locally registered results root and the unmodified V2 H4
  validator is run before analysis and once more before report publication.
  A malicious concurrent same-UID writer remains out of scope; use only
  completed campaigns. Fresh-machine Ubuntu integration remains to be checked.

## S06 Core development checkpoint — 21 November 2026

- The S06 PYC-child-environment DEV candidate was tested in an isolated Ubuntu 22.04 installation: DEVELOPMENT 3/3 MINIMAL, ACCEPTANCE 10/10 TEST, and AD_HOC_TEST 3/3 TEST produced **16/16 observed scientific PASS** outcomes, with repeatability and evidence-integrity PASS. This is a local functional result only, not general student acceptance or a real-time qualification.
- The original R4 S06 launch was stopped by a Python-created `__pycache__/s05.cpython-310.pyc` file rejected by the suite integrity guard. The DEV candidate preserves the strict guard and adds `PYTHONDONTWRITEBYTECODE=1` to S06's S05 child-process environment. No integrity bypass was approved. Verify installed integrity again after any campaign.
- Known MARTe2 shutdown anomalies persisted during these S06 scientific PASS runs. Do not label the shutdown clean, and do not infer timing qualification from academic eligibility.
- AD_HOC_TEST accepts a positive user-selected number of runs but does **not** enforce a separate maximum count; extreme counts and exceptional stop/failure paths have not been fully qualified.
- A clean second-student-host installation, compatibility with arbitrary new S04/S05 versions, runtime ELF build-path hygiene and redistribution permissions remain open. The host's non-ASCII physical path restriction is unchanged.
- The standalone English S06 student guide (`scenarios/S06_core/README.md`) is included in this merged local candidate after authenticated installer allowlist and digest reconciliation. No student/public release is authorized by this documentation update.

## R5.2 student installation scope

The single installer now exposes a read-only host diagnostic and optional menu
opening, plus a portable prefix-relative `run-benchmark.sh`. It does not install
missing NumPy/Matplotlib, system libraries or GUI tools, and it does not relax
the inherited F02 ASCII-only physical-path restrictions. Ubuntu 22.04 amd64
remains the reference platform. Fresh second-machine and real-time qualification
remain open, as do redistribution license/source obligations.

## R4 follow-up correction candidate (13 December 2026)

- S05/S06 ACTIVE TEST: admit the exact observed scalar GAMDisplay broker aliases for the authenticated source and TEST profile, retaining canonical-name, shared-ID, type, element-count and ownership checks. The external CycleTime MONITOR limitation is unchanged.
- S06 ACTIVE: compare every scientific generator metadata field and configuration hash, allowing only the recorded Python interpreter version to differ. Both original metadata records remain unchanged; the campaign prints the two versions when different. Previously aborted campaigns remain aborted.
- Offline replay and regression checks do not constitute a native TEST-profile qualification, RT qualification, or publication approval.
