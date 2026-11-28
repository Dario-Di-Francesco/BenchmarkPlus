# Known issues and qualification limits

- Candidate only: student release approval and fresh Ubuntu qualification are pending.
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
- Third-party license texts, exact corresponding binary sources and Benchmark+
  redistribution rights remain unresolved. No student/public release yet.
- The seven R2 core/component binaries differ from A1. Embedded historical build
  paths in ELF debug/diagnostic data remain, with no loader RPATH/RUNPATH. Exact
  corresponding source/build provenance is still a release gate.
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
