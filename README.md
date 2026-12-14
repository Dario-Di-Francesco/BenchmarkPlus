# Benchmark+ — Academic framework for MARTe2

> **Documentation update — 14 December 2026 (R4.2).** This revision incorporates the acknowledged TRACE OFF correction in S03-H4/S04 ACTIVE and the S04 ACTIVE Statistics correction for sessions without FORCE. The reported functional test programme completed 295 native runs across two R4.2 candidates (223 on TRACE-only; 72 on TRACE + Statistics), 22 Statistics/Comparative analyses and one expected non-native refusal. The release packaging updates documentation and its integrity pins only. No official ACTIVE PASS or real-time qualification is implied.

Benchmark+ helps students generate, execute and analyse reproducible MARTe2 workloads on an authorized local Ubuntu workstation. It bundles the runtime and validators, so you can learn the benchmark without compiling or separately installing MARTe2. Functional and semantic results, Debug observations and descriptive statistics are distinct from real-time qualification.

## R4.2 Final — 14 December 2026

- S03-H4/S04 ACTIVE: the existing acknowledged TRACE OFF path also completes when TRACE is requested without MONITOR or FORCE.
- S04 ACTIVE Statistics and Comparative: no-FORCE campaigns are admitted using the appropriate native evidence; FORCE-specific evidence remains mandatory when requested.
- Reported functional programme: **295/295 native runs** (223 on the TRACE correction candidate, 72 on TRACE + Statistics), **22/22 Statistics/Comparative analyses**, **24/24 STRESS runs** included in the native total, and **1/1 expected non-native refusal**.

No runtime binaries, functional algorithms, admission rules or scientific validators were changed during final documentation packaging. Known shutdown anomalies remain; real-time performance is not qualified. See the [complete guide](docs/BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) and [known issues](docs/R4_KNOWN_ISSUES.md).

## Start here

| If you want to… | Read |
| --- | --- |
| Download, install and run your first scenario | **[Student Quick Start](docs/R4_STUDENT_QUICKSTART.md)** |
| Learn every menu, configure a workload and use Debug or Statistics | **[Complete Student User Guide](docs/BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md)** |
| Check the computer and installation prerequisites | [Host requirements](docs/R4_REQUIREMENTS.md) and [installer manual](docs/R4_INSTALLER_MANUAL.md) |
| Analyse saved campaigns and understand the comparison reports | [Statistics in the menu](docs/STATISTICS_IN_MENU.md) and [Comparative Statistics](docs/COMPARATIVE_STATISTICS_EN.md) |
| Understand limitations or investigate a refused run | [Known issues](docs/R4_KNOWN_ISSUES.md) |
| Check authorship, licences and third-party material | [Licence](LICENSE) and [notices](docs/R4_NOTICES.md) |

## What you can do

| Learning goal | Benchmark+ feature |
| --- | --- |
| Observe the basic application and verify recorded signals | S01–S03 |
| Explore execution profiles and the presence or use of MARTe Debug | S03-H3 / S03-H4 |
| Repeat fixed workloads under Core, Debug IDLE or Debug ACTIVE | S04 |
| Generate a configurable workload, then run one scenario | S05 |
| Repeat a configurable workload in a serial campaign | S06 |
| Analyse eligible saved campaigns, or compare the three modes of one family | Statistics and Comparative Statistics |

**Suggested learning order:** Quick Start → S01 → S02/S03 → profiles → S05 Core → S04/S06 Core campaigns → individual Statistics → Debug IDLE/ACTIVE → Comparative Statistics. Read the relevant complete-guide section before changing profiles or requesting Debug operations. ACTIVE is not a default beginner task.

## Download and first use

Use the maintainer-approved executable ZIP and its matching SHA-256 receipt, not the automatically generated repository source archive. The optional source companions are for source/provenance inspection, not additional installations. The Quick Start gives a complete, quoted-terminal workflow, including the host prerequisites and a fresh, separate results directory. A shell variable called RESULTS does not by itself register a directory: enter the actual new path at the installer prompt.

The declared reference is Ubuntu 22.04.5 LTS, x86-64/amd64, with Bash 5 and Python 3.10+. Use a normal user account and ASCII-safe physical paths. The installer does not install system dependencies or execute MARTe2. Confirm simulations separately; never bypass a refused integrity, ownership, isolation or closeout gate.


## Nominal Operating Domain and Experimental Evidence

![Benchmark+ nominal operating domain](docs/images/BENCHMARK_PLUS_NOMINAL_OPERATING_DOMAIN.png)

For S05 and S06, the total number of recorded signals is:

`S = (M + 1) × P + 3`

The extra three signals are **Counter**, **Time** and **CycleTime**. The unchanged prudential boundary used by Benchmark+ documentation is:

`f_max = 189.95 − (199/378) × S`

The exact implemented inside-region condition is:

`3780 × FREQ + 1990 × S ≤ 718011`

- **Green — Prudential operating region:** the configuration is inside the documentary prudential boundary.
- **Yellow — Prudential margin:** the configuration lies between the prudential boundary and the original experimental reference line through historical cases 69 and 77.
- **Grey — Outside the prudential region:** beyond the experimental reference line (the yellow margin is also outside the green region).

This figure combines the authenticated historical S05 exploratory catalog (25 observations: 13 exploratory functional PASS, 7 functional FAIL and 5 STOP/partial; cases 56–79, including both attempts of case 68) with R4 follow-up observations and the separate R4.1 native validation series through **13 December 2026**. Overlapping symbols denote different observations at the same or nearby coordinates, not a change to an earlier verdict. The **S05 CORE PASS** at **423 recorded signals / 222 Hz** is not evidence for ACTIVE operation at the same coordinates.

**R4.1 targeted native validation — 33 recorded and selected signals, 22 Hz.** The common workload used N=M=P=5, SEED=222, CONST_VALUE=222 and DURATION=20 s. The reported results are S05 ACTIVE MINIMAL 1/1, S05 ACTIVE TEST 1/1, S06 ACTIVE MINIMAL 3/3 and S06 ACTIVE TEST 3/3: **8/8 exploratory completions**, each with `EXPLORATORY_COMPLETE`, `CLEAN` closeout and `PASS_BOUNDED_TRANSITIONS`. In total, 18,322 samples were recorded, 549,660 values checked by the dynamic validator, zero incompatible values reported and 230/230 FORCE/restoration operations verified. Both targeted corrections succeeded in these configurations; all 45 original runtime ELF identities remained unchanged. Earlier R4 DISCOVER stops and campaign metadata refusal remain part of the evidence. See the complete guide for the separate version-specific results and limitations.

**R4.2 STRESS:** S05 and S06 each completed 12 exploratory functional runs, including 33 recorded signals / 170 Hz and 171 recorded signals / 99 Hz in MINIMAL and TEST. S06 correctly refused 33 / 200 Hz without native execution. These are additional reported observations; the historical figure is intentionally unchanged.

The operating-domain figure is an **advisory and documentary tool only**. It is **not** a guarantee of successful execution, scientific qualification, measurement eligibility, or real-time certification. A configuration outside the green region is not automatically impossible to run. Likewise, historical DISCOVER stops and metadata refusal, and the subsequent R4.1 corrections validated for the exercised configurations, do **not** redefine the prudential boundary.

For a step-by-step student explanation of how to choose `N`, `M`, `P` and `FREQ`, read the **[Student Quick Start](docs/R4_STUDENT_QUICKSTART.md)**. For the full mathematical explanation, the experimental methodology, and the interpretation of S05/S06 evidence, read the **[Complete Student User Guide](docs/BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md)**.

## Author

**Dario Di Francesco**

- **Degree Programme:** Automation and Robotics Engineering
- **University:** University of Naples Federico II

Benchmark+ was designed and developed by Dario Di Francesco as an academic project to provide a configurable, reproducible, and user-friendly framework for functional testing and performance analysis of MARTe2 applications.

This author attribution applies exclusively to Benchmark+. MARTe2 Core, MARTe2 Components and MARTe Debug retain their existing attributions and applicable terms. See [Attribution and redistribution status](docs/R4_NOTICES.md).

## Licence

Benchmark+-specific original code and documentation are licensed under the
European Union Public Licence, version 1.2 (EUPL-1.2). See [LICENSE](LICENSE).
This licence notice applies only to original Benchmark+ material for which
permission to license has been granted. Third-party components retain their
own copyright, attribution, and applicable licence terms. No MARTe Debug
authorship or ownership is attributed to the Benchmark+ author. See
[Third-party notices](docs/R4_NOTICES.md) and the [original EUPL 1.1 text](licenses/EUPL-1.1-EN.pdf).

The repositories are [Gitea](https://git.ferrarinas.it/dario/BenchmarkPlus) and
[GitHub](https://github.com/Dario-Di-Francesco/BenchmarkPlus). The original R4 Licensed executable and both source companion ZIPs with their receipts were downloaded from GitHub on 7 December 2026. R4 and R4.1 are historical revisions. For R4.2, use `BENCHMARK_PLUS_R42_FINAL_CANDIDATE_20261214.zip` and its matching `.zip.sha256` receipt from the maintainer-approved release (planned tag `r4.2-final`). Do not use automatically generated tag source archives. The source companions remain the previously distributed R4 companions; see the [notices](docs/R4_NOTICES.md) for attribution and source availability.

## Status of the 12 December technical reference

**R4 Licensed with consolidated Benchmark+ technical corrections.** Reference platform: Ubuntu 22.04.5 amd64. The original 7 December local installation confirmed GitHub download, integrity and Host Check, selected scenario/campaign results and the need for distinct empty results directories. Later local tests exercised S04 and S06 Core/IDLE/ACTIVE (three runs per mode), individual Statistics and both comparative formats. S06 ACTIVE admitted exploratory functional/semantic results with three known internal shutdown anomalies and zero official S05 passes. The later display-only correction was checked offline, not by another native campaign. All 45 original runtime ELF files remain unchanged.

For S05 ordinary general ACTIVE, choose `1` technical checks, `p` offline preparation or `0` cancel; only explicit `y` at `Start simulation? [y/N]:` authorizes one simulation. S06 retains its own campaign confirmation. The known debugger CycleTime MONITOR limitation remains: use TRACE + VALUE for CycleTime in the exercised plan. The narrow owned-zombie closeout correction does not waive safety checks; incomplete evidence or unverified closeout must not be accepted. Resource coverage and applicable FORCE-aware validation are distinct from an experiment verdict. Read the complete guide for demonstrated configurations and limits. Real-time qualification and measurement eligibility remain **NO**; no causal overhead claim, second-machine qualification, formal clearance or new publication is implied.

Historical integration notes and pinned module guides below describe their original checkpoints. Use the complete guide for current menu numbering, S05/S06 consent and closeout behavior. Do not copy or migrate earlier evidence to force Statistics admission.

## Menu of the 12 December technical reference

```text
1) S01                   9) S04 MARTe Debug ACTIVE
2) S02                  10) S05 Core
3) S03                  11) S05 MARTe Debug IDLE
4) S03-H3               12) S05 MARTe Debug ACTIVE
5) S03-H4 Debug IDLE    13) S06 Core
6) S03-H4 Debug ACTIVE  14) S06 MARTe Debug IDLE
7) S04 Core             15) S06 MARTe Debug ACTIVE
8) S04 Debug IDLE       16) Statistics
                        17) Change results directory
                         0) Exit
```

Statistics **16** offers **1 S04 Core, 2 S04 Debug Idle, 3 S04 Debug ACTIVE,
4 S06 Core, 5 S06 Debug Idle, 6 S06 Debug ACTIVE, 7 Comparative Statistics,
0 Back**. Comparative Statistics offers Concise (screen or terminal) and
Extended (PDF, JSON and SHA-256 manifest) after the S04/S06 family choice.
Use the [complete student guide](docs/BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) for installation and
[Comparative Statistics](docs/COMPARATIVE_STATISTICS_EN.md) for analysis of
locally registered campaigns.

## What is included / what must exist on the PC

- **Bundled:** MARTe2 application and components, DebugService/TCPLogger,
  five runtime trees, Benchmark+ scenarios, Statistics, installer, and documentation.
  A separate system-wide MARTe2 installation is **not** required.
- **Required host:** Ubuntu 22.04.5 LTS x86-64/amd64 (declared test reference),
  Python 3.10+, Bash 5, the required GNU/Linux shell tools and compatible
  system C/C++ libraries. See `docs/R4_REQUIREMENTS.md`.
- **Required for Statistics charts/PDF:** working **NumPy** and **Matplotlib**
  in the Python environment used by Benchmark+. These libraries are **not**
  installed by `install.sh`. Pure JSON analysis uses the Python standard library.
- **Optional PDF auto-open:** desktop GUI session, `/usr/bin/xdg-open`
  (typically the `xdg-utils` package) and a configured default PDF viewer.
  PDF generation is independent of these viewer components.

**Student installation and launching:** follow the explained installer commands in the complete guide, from an authenticated extracted distribution. It authenticates the entire payload, requests a separate
results directory, installs the bundled runtime, Statistics, validators and menus,
checks host dependencies without changing them, and offers to open the menu.
Default locations are `~/Benchmark Suite` and `~/Benchmark Results`. A new installation should instead use a distinct fresh prefix and explicitly select a new empty results folder at the installer prompt. Reusing an old results root can cause a private producer collision.
An installed `run-benchmark.sh` supports normal launch, `--verify-only` and
`--check-host` from the same installation. No separate Statistics setup is needed.

For a first installation, follow the **[Quick Start](docs/R4_STUDENT_QUICKSTART.md)**. The [complete student guide](docs/BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) is the authoritative detailed workflow for the corresponding technical reference. Requirements, installer manual, Statistics reference, known issues, notices and S06-specific guide provide additional detail.

## Integrity, installer and paths

Verify the ZIP against its separately obtained SHA-256 receipt, then verify the extracted files using the read-only commands explained in the complete guide. Local digests are not
cryptographic signatures. The installer verifies the exact expected payload
before writing, installs only in a **fresh/empty private prefix**, asks for a
separate user-owned results root (choose a new empty folder) and explicit `yes`, and registers the path in
`common/runs_root.path`. The resulting *installed* directory is machine-specific;
**Use the approved complete source ZIP and run the installer separately on each PC**.

There is no embedded hard-coded dependency on the original developer's HOME in
the operational Python/shell application paths. Some of the 45 unchanged ELF files retain historical compilation/debug strings.
The ELF loader metadata has no RPATH/RUNPATH entries. User directory names must follow the installer F02 ASCII
path restrictions, including the physical HOME path.

The installer uses no sudo/network and never starts MARTe2. It can open the
menu after explicit consent. Simulations require separate confirmation. The unchanged **Core** path uses registered S04 Core
campaigns and writes only to `~/Benchmark Statistics Reports P4`. The
**Debug Idle** path reads complete, locally registered S04-H4 Standalone V2
campaigns and writes only to `~/Benchmark Statistics Reports Debug Idle`.
There is no private-copy mechanism, producer execution from Statistics or
source overwrite.

The unchanged Core submenu displays the same best-effort **import-only
dependency status** as P4; missing optional dependencies do not trigger
installation or changes to the simulation data. Import success cannot certify
a different computer or imply real-time qualification.

## Release limitations

The original R4.1/R4.1.1 preload/path repairs are retained. The P4 integration
was tested locally on one Ubuntu 22.04.5 x86-64 desktop using S04 Core MINIMAL
and DIAGNOSTIC campaigns; this is not a clean second-machine qualification.
Known MARTe2 shutdown warnings remain open, and real-time performance is NOT
qualified. The menu word ACCEPTANCE is a preset, not release approval.

All 45 bundled ELF files have documented source/artifact traceability, but
historical builds were not independently reproduced. GitHub source companion access was observed on 7 December. See `docs/R4_NOTICES.md` for the maintainer-reported authorization and continuing source/notice obligations. The public release action is separate from preparing this archive.


<details>
<summary>Technical history and original integration checkpoints (reference only)</summary>

## Campaign names and H4 Statistics (local direct-read candidate)

New campaign IDs are `S04_CORE_YYYYMMDDThhmmssZ_DURATIONXCOUNT_PROFILE_HEX8`
and `S04_DEBUG_IDLE_YYYYMMDDThhmmssZ_DURATIONXCOUNT_PROFILE_HEX8`. For example,
`S04_CORE_20261119T075507Z_8X3_TEST_7ff86ec7` and
`S04_DEBUG_IDLE_20261119T075600Z_8X10_TEST_e5a44728`. The first integer
is the requested seconds per run; the second is the requested run count.
The profile is MINIMAL, TEST or DIAGNOSTIC. The purpose remains in
`campaign.json` (not in the name). Historical campaigns are neither renamed
nor modified; both legacy and new names are listed. New H4 names are checked
against their metadata by the same V2 validator.


Option 8 writes new H4 campaigns into the registered results root. Option 16 -> 2
lists those campaigns immediately, like Core; no manual/private copies or
`STATISTICS_H4_PRIVATE_RESULTS_ROOT` configuration is required. The pinned
H4 V2 native validator and read-only sample integrity checks remain mandatory.
The H4 source is validated again after acquisition and before publication.
Only local campaigns whose recorded root and suite match the active installation
are eligible. Statistics never writes to original evidence, and reports are
published under `~/Benchmark Statistics Reports Debug Idle`. The current guide describes the integrated route; further qualification and formal clearance are separate.

## Historical S05 Core and S06 Core Ubuntu checkpoint

Menu option 10 opens the unchanged S05 student menu for scenario creation, one Core run and help.
Menu option 13 opens S06 Core: create an S05 scenario with the same generator, or select and confirm an archived scenario, choose DEVELOPMENT (3 runs), ACCEPTANCE (10 runs), or AD_HOC_TEST (custom count), then MINIMAL/TEST/DIAGNOSTIC, and confirm. S06 uses the existing S04 serial orchestration/campaign analyzer while the unchanged S05 scientific validator judges each run. A new parameter selection creates a new immutable S05 scenario; it does not modify an archived one.

The strict suite integrity admission recognizes new student-created S05 scenario folders only if they match the exact six-file archive contract and pass S05's original semantic/SHA-256 checks. No arbitrary extra files, symlinks or edits to the shipped baseline are accepted.

**DEVELOPMENT CHECKPOINT — NOT A RELEASE:** The S06 Core development candidate with the targeted Python child-cache fix was exercised on the owner's isolated Ubuntu 22.04 PC: DEVELOPMENT 3/3 MINIMAL, ACCEPTANCE 10/10 TEST and AD_HOC_TEST 3/3 TEST each achieved scientific and repeatability PASS in the observed logs (16 run results total). Installed-suite integrity was checked after the initial campaign and again after later campaigns. These results do not establish a clean MARTe2 shutdown, real-time qualification, fresh-student-host portability, or general release approval. The development candidate SHA-256 and the version-pinned S04/S05 interface are recorded in the separate S06 installer handoff. The standalone S06 student guide is included in the authenticated current payload at `scenarios/S06_core/README.md`; the later 7 December local campaign is documented in the complete guide. Redistribution licensing and runtime build-path hygiene remain open.

This integrated local candidate retains the previously tested S05 Core submenu and private archive-creation permissions. Slot 6 reuses the authenticated R4.2-B ACTIVE controller and adjacent validator already bundled for S04, in a fresh loopback-only network namespace.

## S03-H4 ACTIVE — R4.2-B isolated interactive DDB1 reuse

Option 6 invokes the existing S04 R4.2-B one-session controller in the R5.2 runtime profile, with mandatory rootless network isolation and no host-network fallback. The student must explicitly confirm one session; direct FORCE is available only for DDB1 uint32 SentinelScalarA and SentinelScalarB, and UNFORCE restoration is verified. The authoritative result is H4_ACTIVE_SINGLE_VERDICT_V2, not the historical H4 baseline validator output. See `docs/S03H4_ACTIVE_R42_INTEGRATION.md`. The earlier R13 trial concerned a different checkpoint. On 7 December one local integrated S03-H4 ACTIVE session reported H4_ACTIVE_PASS; RT qualification and formal release clearance are not established.

## S04 MARTe Debug ACTIVE R4.2-B / R1 — separate isolated DEV module

Option **9: S04 — MARTe Debug ACTIVE** opens the original R1 campaign menu
(AD_HOC_TEST, DEVELOPMENT, ACCEPTANCE) in the foreground. This does not
replace S03-H4 ACTIVE (option 6), S04 Core (7) or S04 Debug IDLE (8).
The authenticated original B controller/validator lives in a separate S04
subtree and is also reused by the isolated option 6; no runtime library or
scientific validator has been changed.

**Security gate:** after two explicit confirmations, actual S04 ACTIVE runs
require `unshare -Urn` and an isolated loopback-only network. If that capability
is unavailable, the module must refuse the run, without sudo and without a
host-network fallback. The global Benchmark+ minimum host profile did not
previously include namespaces. Read `docs/S04_ACTIVE_HOST_REQUIREMENTS.md`
and `docs/S04_ACTIVE_R42B_INTEGRATION.md`.

At the R1 integration checkpoint only offline menu/installer qualification existed; the original B engine's 14/14 native functional PASS runs did not exercise the integrated menu. On 7 December the integrated S04 ACTIVE DEVELOPMENT campaign reported 3/3 validated. Later local integrated S04 testing admitted 3/3 runs per mode, with CLEAN external ACTIVE closeout; Core/IDLE were MINIMAL 8 s, ACTIVE TEST 20 s, not matched. No RT qualification. The parent menu will not claim PASS from an exit code alone
because user cancellation can also exit zero. No independent scientific replay,
real-time qualification, student release or redistributability is claimed.

## Historical S06 MARTe Debug IDLE R0.4.1 integration (23 November 2026)

The current menu opens the S06 Debug IDLE R0.4.1 producer with **14**.
Its campaign results are under `<RESULTS_ROOT>/S06_DEBUG_IDLE`; the private
registration is stored inside the installed producer. See
[the S06 Debug IDLE integration guide](docs/S06_DEBUG_IDLE_R041_INTEGRATION.md).

The 23 November integration record was offline; the 7 December logs did not establish a new S06 IDLE campaign. A later local S06 IDLE DEVELOPMENT/MINIMAL campaign with the common B parameters admitted three of three runs. See the complete guide.
The identified newer Statistics S06 context/diagram R2 supplement is NOT
included because its exact authenticated archive was not supplied; the
existing Statistics modules remain unmodified apart from local producer routing.

## Historical S05 MARTe Debug IDLE R1.2.1 integration (23 November 2026)

Menu option **11** opens the separate authenticated S05 Debug IDLE R1.2.1
standalone from `scenarios/S05_h4_debug_idle/S05_DEBUG_IDLE/start.py`.
The R1.2.1 S05 component has its own pinned runtime and scenario archives.
Its external results directory is `<RESULTS_ROOT>/S05_DEBUG_IDLE`. Set the
central results root with option **17** before any S05/S06 Debug IDLE or
ACTIVE producer registers its own results.

**Benchmark+ R5 DEV — readable S05 Debug IDLE scenario names:** New scenarios use `S05_DEBUG_IDLE_N5_M5_P5_SEED555_C222_F20_D20_241120261120` (example: local creation time 24 November 2026 11:20). All seven input parameters appear in the archive name. Same-minute duplicates receive `_01`, `_02`, etc., without overwriting. Existing `S05_<12 lowercase hex>` archives remain selectable and verifiable; their names and bytes are not migrated. The internal scientific digest and three profile configurations are unchanged for identical parameters. Results remain in the installer-registered external `S05_DEBUG_IDLE` directory. That was the historical naming checkpoint. The 7 December integrated DIAGNOSTIC run is described in the complete guide.

On first launch, S05 records its absolute private results root. Keep the final
installed suite at the same physical ASCII-safe writable location thereafter.
`start.py --check` checks static files only; it does not launch MARTe2 or
qualify native results. Earlier standalone evidence and the 7 December integrated DIAGNOSTIC run demonstrated data PASS **with a known shutdown anomaly**. The new log confirms DEBUG_IDLE_RESULT_VERIFICATION=PASS after a results-root collision was resolved. Other profiles are not established by that observation; timing and formal redistribution qualification remain open.
Read `docs/S05_DEBUG_IDLE_R121_INTEGRATION.md` before a native trial.


## Historical R3 DEV menu extension — S05 MARTe Debug ACTIVE

R3 introduced the independent S05 MARTe Debug ACTIVE integration. The
current student interface uses option **12** and writes results to
`<RESULTS_ROOT>/S05_DEBUG_ACTIVE`. See
[the historical R12 integration note](docs/S05_DEBUG_ACTIVE_INTEGRATION_R12.md); use the complete guide for current usage.

## Historical R6 private DEV menu

R6 introduced S06 MARTe Debug ACTIVE at option **15** with the R1.1.13
producer. See [the R13 guide](docs/S06_DEBUG_ACTIVE_INTEGRATION_R13.md) for
the current SEMANTIC producer, result registration and native gates.

### Historical readable ACTIVE campaign and scenario names (R10 DEV)

New interactive S05 and S06 Debug ACTIVE scenario archives use the existing
`S05_DEBUG_ACTIVE_N..._M..._P..._SEED..._C..._F..._D..._<DDMMYYYYHHMM>` convention.
New S06 ACTIVE campaigns use `S06_ACTIVE_<UTC>_<actual scenario archive>_<profile>_<purpose>_<unique suffix>`, matching Core/IDLE. Existing legacy archive IDs remain valid; their verified parameters may be shown as `LEGACY_<hash>` labels, not fabricated dates or new directory names. The S06 individual and comparative menus retain the real original campaign paths and mark all listings as not yet admitted. No historical evidence is renamed or migrated. Fixed S05 demonstrations retain their original identifiers and native gates.

## Historical R12 DEV — S05 ACTIVE Student Semantic

Main menu option 12 now uses the approved four-choice student interface and
the generalized private experiment route. The original scientific validator
remains independent of the new Counter-bounded dynamic assessment. The
central results binding and R10 descriptive naming remain in force. Other
menu options, S06 ACTIVE and all Statistics (including Central Zoom) are
unchanged at that checkpoint. See `docs/S05_DEBUG_ACTIVE_INTEGRATION_R12.md`. The original 7 December S05 ACTIVE failure and unverified closeout remain historical outcomes. The CycleTime MONITOR limitation persists, while the later targeted Benchmark+ zombie-credential correction addresses a specific closeout mismatch; it does not retrospectively change that verdict or guarantee clean closeout. See the complete guide for current behavior.

## Historical R13–R15 integration and current SEMANTIC workflow

Main menu 15 now opens the frozen SEMANTIC producer, adapted solely to the
central Benchmark+ result registration. Option 12 retains R12 S05 ACTIVE.
See [the historical S06 integration record](docs/S06_DEBUG_ACTIVE_INTEGRATION_R13.md) and the complete guide for the current workflow.
The frozen producer uses second-based descriptive S05 aliases and its original
short S06 campaign IDs; R10's longer S06 campaign ID is historical.
This was the R13 integration state. R14 adds the frozen S06 ACTIVE Statistics
R1.2 consumer with the exact R13 integrated producer lineage and central
registration. Use menu 16, source 6, with an existing authenticated campaign
in its original location. All three modes and direct viewer return are kept.
R15 integrates the authorized R2.5.1 Comparative Statistics consumer. Both
three-way routes use the authenticated shared Statistics adapters; S06 SEMANTIC
reports distinguish configured duration, planned windows and recorded samples.
Later S06 ACTIVE local evidence was admitted under the corresponding authenticated producer lineage; the final display-only correction preserves the historical pins. Do not repin, migrate or rename historical evidence to obtain admission.

</details>
