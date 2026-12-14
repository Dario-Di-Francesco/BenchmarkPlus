# Benchmark+ R4.2 — Complete student user guide

**Documentation revision:** 14 December 2026 (R4.2 final documentation) · **Operational walkthrough reference:** 12 December technical reference with the R4.1 and R4.2 targeted corrections · **Platform:** Ubuntu 22.04.5 LTS, amd64

> **Documentation update — 14 December 2026 (R4.2).** This revision incorporates the acknowledged TRACE OFF correction in S03-H4/S04 ACTIVE and the S04 ACTIVE Statistics correction for sessions without FORCE. The reported functional test programme completed 295 native runs across two R4.2 candidates (223 on TRACE-only; 72 on TRACE + Statistics), 22 Statistics/Comparative analyses and one expected non-native refusal. The release packaging updates documentation and its integrity pins only. No official ACTIVE PASS or real-time qualification is implied.

Benchmark+ is an academic framework for generating, executing and analysing MARTe2 workloads. It includes a prebuilt runtime, benchmark scenarios, original validators and Statistics tools. You do not need to compile or separately install MARTe2. The practical route is download → verify → prepare host → install → run selected scenarios → analyse admitted evidence. This guide describes the existing program; it does not extend its functionality or qualify real-time performance.

### How to use this guide

If this is your first installation, complete the [Student Quick Start](R4_STUDENT_QUICKSTART.md) first. It includes a complete download-to-S01 path. You can then use this manual as a reference instead of reading all thirteen sections in order.

| Stage | What to learn | Where to read |
| --- | --- | --- |
| First session | Obtain, verify, install and open the program | Sections 1–3; Quick Start |
| Basic experiments | Read the main menu, run S01–S03 and understand original results | Sections 4–5 |
| Design a workload | Choose S05 parameters and distinguish scenario generation from execution | Section 7 |
| Repeat an experiment | Create fixed S04 or configurable S06 serial campaigns | Sections 6 and 8 |
| Observe or intervene | Understand Debug IDLE, TRACE, VALUE, MONITOR and eligible FORCE | Sections 5–8, including all launch gates |
| Analyse | Select admitted campaigns and read the numerical reports | Sections 9–10 |
| Repeat safely | Keep your directories and evidence intact; interpret status markers | Sections 11–12 |

A **scenario** defines what may be executed. A **run** is one actual execution and its evidence. A **campaign** is a specified group of serial runs. A **report** is offline analysis of admitted evidence. These objects are not interchangeable. In particular, creating a scenario or displaying a report does not mean a simulation was executed successfully.

## Contents

1. [Obtain and verify the distribution](#1-obtain-and-verify-the-distribution)
2. [Prepare Ubuntu](#2-prepare-ubuntu)
3. [Install, verify and start](#3-install-verify-and-start)
4. [Understand the menu and results](#4-understand-the-menu-and-results)
5. [S01 to S03-H4](#5-s01-to-s03-h4)
6. [S04 campaigns](#6-s04-campaigns)
7. [S05 configurable workloads](#7-s05-configurable-workloads)
8. [S06 repeated workloads](#8-s06-repeated-workloads)
9. [Individual Statistics](#9-individual-statistics)
10. [Comparative Statistics](#10-comparative-statistics)
11. [Results directory and repeat use](#11-results-directory-and-repeat-use)
12. [Interpret results and troubleshoot](#12-interpret-results-and-troubleshoot)
13. [Optional source companions and licences](#13-optional-source-companions-and-licences)

**Before starting:** use a normal, authorized academic workstation and a fresh, isolated installation. Never point the suite at REAL, CODAC, Golden or production hardware. Read all confirmation screens; a menu selection is not itself a scientific verdict. All walkthroughs below are interactive (type the indicated choice at the displayed prompt, not at a shell). Examples identified as proposed have been checked against the menu/source but not newly executed. The 7 December observations concern the original R4 Licensed distribution. Later local observations of S04/S06 and S05 ACTIVE concern the technical revisions incorporated into this reference; the final display-only correction was verified offline, not through another native campaign. No example is a universal guarantee. This guide takes precedence over earlier module quick starts and historical integration notes for the current ordinary menu. Do not mix the guide or files with an older installed revision.

## 1. Obtain and verify the distribution

### Which file?

Obtain the **complete executable distribution ZIP and its matching SHA-256 receipt** from the [GitHub Releases](https://github.com/Dario-Di-Francesco/BenchmarkPlus/releases) or [GitFerrari Releases](https://git.ferrarinas.it/dario/BenchmarkPlus/releases) location approved by the maintainer. The R4.2 executable is `BENCHMARK_PLUS_R42_FINAL_CANDIDATE_20261214.zip` with its matching `.zip.sha256` receipt (planned tag `r4.2-final`). Earlier releases are separate revisions. Stop if the approved matching pair is unavailable.

| Asset | Purpose |
| --- | --- |
| Approved Benchmark+ executable distribution ZIP | Required: installer, executable suite and documentation |
| Matching ZIP SHA-256 receipt | Required: exact archive identity |
| `BenchmarkPlus_R4_MARTe2_RUNTIME_SOURCES_LICENSED_REVIEW.zip` | Optional: MARTe2 source and provenance review |
| Matching `.zip.sha256` receipt | Required if downloading that companion |
| `BenchmarkPlus_R4_MARTe_Debug_SOURCE_COMPANION_REVIEW.zip` | Optional: debugger source and provenance review |
| Matching `.zip.sha256` receipt | Required if downloading that companion |

**Historical download reference (original R4 Licensed only):** on 7 December 2026, the six assets of the [GitHub `r4-licensed` release](https://github.com/Dario-Di-Francesco/BenchmarkPlus/releases/tag/r4-licensed) were downloaded without explicit authentication, all three ZIP digests and internal manifests passed, and installation and Host Check succeeded. The original executable was named `BenchmarkPlus_R4_LICENSED_CANDIDATE.zip`; it is not the consolidated revision. The recorded [Gitea `r4` release](https://git.ferrarinas.it/dario/BenchmarkPlus/releases/tag/r4) was not demonstrated by that test. These links are historical, not verified current download links or authorization to redistribute. Do not substitute GitHub/Gitea's automatic tag source archive, a historical DEV candidate, an older companion or a receipt from another revision. Source companions have not changed in the technical consolidation.

### Set up a fresh workspace

Open a new Bash terminal as your normal user. The following lines work from any directory. `umask 077` makes new files private to your user by default for this shell. `mktemp -d` creates a unique physical directory under HOME and assigns its absolute path to `TEST_ROOT`; `mkdir` makes a new Downloads folder; `cd` enters it; `&&` stops the chain on failure. `printf` shows the chosen location. These commands create local directories, not a system installation. Use an ASCII-safe physical HOME; stop if any step fails. Keep this terminal open for the following commands (variables belong to that shell).

```bash
umask 077
TEST_ROOT=$(mktemp -d "$HOME/BenchmarkPlus-Student-XXXXXX") &&
mkdir "$TEST_ROOT/Downloads" &&
cd "$TEST_ROOT/Downloads" &&
printf '%s\n' "$TEST_ROOT"
```

In a browser, save the approved main ZIP and its matching receipt into the new Downloads directory. Download the optional companion pairs only if you intend to inspect the sources. The companion filenames above refer to the unchanged R4 source packages; confirm the receipt names actually supplied. Avoid renaming either file. Do not overwrite another version, bypass TLS validation, or proceed with a partial download. A network or access failure is a reason to stop and obtain the correct approved asset, not to switch revisions.

### Verify the external archive, then its contents

From Downloads, enter the actual executable ZIP's **basename** (including `.zip`, without a directory) at the prompt below. `read -r -p` stores the literal typed name in `MAIN_ZIP` (`-r` preserves backslashes and `-p` displays the prompt); the test checks that the name is nonempty, ends in `.zip`, has no slash, does not begin with a dash, and names an existing file. `cat --` prints the matching receipt, treating its quoted name as a filename rather than options. This is read-only except for the shell variable. Stop if the test fails or the receipt does not identify that exact ZIP as its sole archive entry. The example assumes the normal accompanying `<archive>.zip.sha256` receipt name; if a maintainer supplies a differently named receipt, use that exact receipt with the same checks instead. A hash is not a digital signature or permission to redistribute; obtain the receipt from a trusted distribution channel.

```bash
read -r -p 'Approved executable ZIP filename: ' MAIN_ZIP
[[ -n "$MAIN_ZIP" && "$MAIN_ZIP" == *.zip && "$MAIN_ZIP" != */* && "$MAIN_ZIP" != -* && -f "$MAIN_ZIP" ]] &&
cat -- "$MAIN_ZIP.sha256"
```

Only after inspecting the receipt, from Downloads in the same shell, `sha256sum --check` reads the receipt and verifies the archive bytes. It writes nothing. Require `OK` for the expected ZIP and exit status zero. On any mismatch, invalid receipt or missing file, do not extract or execute the archive.

```bash
sha256sum --check -- "$MAIN_ZIP.sha256"
```

If you downloaded both optional companions, check each in the same folder; `&&` prevents the next check if the first fails. These are read-only checks.

```bash
sha256sum --check BenchmarkPlus_R4_MARTe2_RUNTIME_SOURCES_LICENSED_REVIEW.zip.sha256 &&
sha256sum --check BenchmarkPlus_R4_MARTe_Debug_SOURCE_COMPANION_REVIEW.zip.sha256
```

Only after the main archive check passes, from Downloads, `unzip -qn` extracts quietly (`-q`) and never overwrites existing files (`-n`); `-d` specifies the fresh source destination. `cd` enters the extracted package root, and `sha256sum --check --quiet` verifies every recorded payload digest, suppressing success lines, but reporting errors. This writes a new source tree and then reads it; do not merge archives into an existing source tree. No program is executed. All three commands must succeed before continuing. The quoted `MAIN_ZIP` is the approved archive verified above; use the documented extraction root.

```bash
unzip -qn "$MAIN_ZIP" -d "$TEST_ROOT/Source" &&
cd "$TEST_ROOT/Source/benchmark-plus-r4" &&
sha256sum --check --quiet SHA256SUMS.txt
```

No output from the quiet check is normal on success; it checks listed files, while the installer also authenticates the exact allowed payload. The extracted `benchmark-plus-r4` folder is the **source**, not the installed program. Keep the original ZIP and receipts. See section 13 for optional companion extraction.

## 2. Prepare Ubuntu

### Reference platform and dependencies

Use Ubuntu 22.04.5 LTS x86-64/amd64, Bash 5 and Python 3.10+ within the declared tested scope (observed Python 3.10.12). Other releases/architectures are not qualified. GNU coreutils, findutils, grep, sed, awk, tar, gzip, `/proc` and POSIX file locking are required. The supplied ELF files require compatible Linux C/C++ libraries (glibc imports up to 2.34, libm, libstdc++, libgcc_s, x86-64 ELF interpreter). No compiler or separate MARTe2 package is required. See [Host requirements](R4_REQUIREMENTS.md).

From any directory, the following commands are read-only diagnostics: `cat` prints the operating system identification; `uname -m` prints the architecture; `python3 --version` and `bash --version` identify interpreters; `df -h "$HOME"` displays filesystem usage in human-readable units; `id -u` prints the numeric user ID. No redirection before `cat`: that would try to write to the system file. A user ID of zero is root; do not run Benchmark+ as root. No files are modified.

```bash
cat /etc/os-release
uname -m
python3 --version
bash --version
df -h "$HOME"
id -u
```

No arbitrary minimum CPU count, clock or RAM has been established. Ensure sufficient free disk space for the source, installation, campaign logs, binary recordings and reports. The installer estimates space for its payload; run output depends on workload, duration and repetition count. The nominal signal count for S05/S06 is `(M+1)*P+3`; more signals and longer/faster runs can significantly increase output.

| Needed capability | Additional preparation |
| --- | --- |
| Download and unpack | `curl` (optional if using browser), `unzip`, SHA-256 tools |
| Core and Debug scenarios | Original runtime dependencies and per-module checks; normal unprivileged user |
| Debug ports | `ss` from `iproute2`; TCP 8080 / UDP 8081 as checked by the relevant module |
| S03-H4 ACTIVE and S04 ACTIVE | `unshare` from `util-linux`, `ip`, `sh`, `/proc/net/tcp`, `/proc/net/udp`; kernel must allow a fresh unprivileged user/network namespace with loopback only; no host-network fallback |
| S06 ACTIVE | System `/usr/bin/python3` 3.10+, standard tools on `/usr/bin:/bin`, readable procfs and private state; original producer gates apply |
| Statistics JSON / Comparative terminal Concise | Python standard library and admitted native evidence (rendering requirements vary by individual route) |
| Statistics charts/PDF / Comparative Extended | NumPy and Matplotlib importable by the actual menu Python (reference NumPy 1.21.5 and Matplotlib 3.5.1); PDFs can be generated headless |
| Optional graphical display | GUI backend, `xdg-utils` and a PDF viewer such as Evince; Poppler tools for S04 IDLE image previews |

If tools are missing, have the workstation administrator install only the required packages. The following is an optional **system administration** example from any directory on the reference Ubuntu platform. `sudo apt update` refreshes system package indexes; `sudo apt install` installs the listed missing packages and dependencies after interactive consent. The list is the known full-feature set from the student test (omit already present/unneeded optional items). These commands modify system state and use the network; obtain authorization and review proposed changes. Do not proceed on repository signature errors, disable signature verification or use sudo to run Benchmark+. The 7 December test reported the listed packages already installed, not a verified clean-machine dependency installation.

First, from any directory, the authorized administrator refreshes package indexes with `sudo apt update` (writes system package index files and uses the network). Inspect the result, including warnings: even a zero return code does not establish that every repository signature was verified. Stop if the update reports errors or signature warnings.

```bash
sudo apt update
```

Only after a satisfactory index update, from any directory, the authorized administrator may run the following `sudo apt install` example to install missing packages. Review the proposed changes before confirming; it modifies installed system packages and may use the network. Omit unneeded optional packages.

```bash
sudo apt install curl unzip python3 python3-numpy python3-matplotlib iproute2 util-linux xdg-utils evince poppler-utils
```

### F02 storage rules

All relevant physical paths (including physical HOME itself) must meet the existing ASCII policy: letters, digits, spaces, dots, underscores and hyphens; no non-ASCII characters, control characters, shell punctuation or ambiguous `.`/`..` components. Do not use symlinks to evade restrictions. Source, installation and results must be disjoint; report directories must not overlap protected inputs. Use user-owned, writable, private locations with no group/other write access and satisfy each feature's checks. An alternate prefix or XDG path does not fix a non-ASCII physical HOME. The installer accepts user-space destinations under HOME or its allowed XDG roots, not arbitrary system paths. Do not move an installed tree or edit its registration.

## 3. Install, verify and start

**Choose a different empty results directory for each new installation.** An existing default folder may belong to a prior suite. In the 7 December test, accepting the old default produced a later Debug IDLE collision. A shell variable called `RESULTS` does not automatically change the installer prompt. Use the actual absolute directory at the prompt.

From the extracted `benchmark-plus-r4` source directory, the following lines assign the new suite and results paths (no filesystem change), create a private empty results directory (`mkdir` fails if it already exists), and print it. The final `bash ./install.sh --prefix ...` executes the authenticated installer with the selected fresh prefix; it checks hashes, destinations and disk space before copying, writes the installation and registration only after consent, then checks the host. It does not fetch packages or run MARTe2. `&&` prevents installation if creation or printing fails. Do not use an existing installation or populated results directory. Stop if the printed destinations are not the ones you intended.

```bash
SUITE="$TEST_ROOT/Benchmark Suite"
RESULTS="$TEST_ROOT/Benchmark Results"
mkdir "$RESULTS" &&
printf '%s\n' "$RESULTS" &&
bash ./install.sh --prefix "$SUITE"
```

At `Results directory [...]`, type the **printed absolute path** for the new empty results folder (not the literal `$RESULTS`, no enclosing quotation marks at the interactive prompt). Review Source, Prefix and Results. Type the exact word `yes` at `Install Benchmark+ and bundled runtime? Type yes:`. Wait for the installation message and Host Check. Press Enter or `n` at `Open the Benchmark+ menu now? [y/N]:` to leave the installer. The default installation and results names, if using the unparameterized installer, are `$HOME/Benchmark Suite` and `$HOME/Benchmark Results`; a pre-set `MARTE_ACADEMIC_RUNS_ROOT` can change the proposed result path, so always review it. `bash ./install.sh` without `--prefix` uses the default prefix, but the explicit fresh prefix above is preferred. The installer will not overwrite a populated prefix.

From any directory in the same shell, the first command calls the installed launcher with `--verify-only`, reading and checking the installed payload, registration and allowed generated data without executing MARTe2; the second calls `--check-host`, checking local prerequisites without package installation or starting MARTe2. The rootless isolation probe may create a temporary private namespace and enable its own loopback only; it does not change host networking. `&&` stops the chain if integrity fails. Paths are quoted to support spaces.

```bash
"$SUITE/run-benchmark.sh" --verify-only &&
"$SUITE/run-benchmark.sh" --check-host
```

Expected exact integrity markers: `R4_SUITE_INTEGRITY=PASS`, `MARTe2_EXECUTED=NO`. Host markers on a fully ready reference host include `HOST_CHECK_PLATFORM=REFERENCE_COMPATIBLE`, `HOST_CHECK_F02_HOME=PASS`, `HOST_CHECK_FULL_SUITE_STATIC_PREREQUISITES=YES`, `HOST_CHECK_MARTE_EXECUTED=NO`, `HOST_CHECK_REALTIME_QUALIFICATION=NO`. Check each feature's gate; `CLEAR_AT_CHECK` is only a snapshot of port state and `PASS_WITH_MODULE_GATES_PENDING` is not a launch authorization. Host Check may return 2 even when installation succeeded. Stop on integrity or relevant feature-prerequisite failure. Do not bypass missing isolation, process ownership or safety checks.

From any directory, the next command opens the main menu of the installed suite. It verifies startup; opening the main menu does not start a simulation. Later menu choices may register directories, archive scenarios, create reports or start private native runs after independent consent. Only start an authorized local scenario after reviewing its conditions.

```bash
"$SUITE/run-benchmark.sh"
```

## 4. Understand the menu and results

| Main choice | Feature | What it does |
| --- | --- | --- |
| 1 | S01 | Basic timing display, S00 dependency |
| 2 | S02 | Binary recording and timing fields |
| 3 | S03 | Semantic sentinel validation |
| 4 | S03-H3 | MINIMAL / TEST / DIAGNOSTIC profiles |
| 5 | S03-H4 — MARTe Debug IDLE | H3 workload with passive DebugService |
| 6 | S03-H4 — MARTe Debug ACTIVE | One isolated guided Debug session |
| 7 | S04 Core | Serial H3 campaigns |
| 8 | S04 MARTe Debug Idle | Serial H4 IDLE campaigns |
| 9 | S04 — MARTe Debug ACTIVE | Serial isolated guided H4 ACTIVE sessions |
| 10 | S05 Core | Generate and execute one configurable workload |
| 11 | S05 — MARTe Debug IDLE | One configurable passive-debug workload |
| 12 | S05 — MARTe Debug ACTIVE | Exploratory configurable active-debug experiment |
| 13 | S06 Core | Repeat one archived S05 Core workload |
| 14 | S06 — MARTe Debug IDLE | Repeat one independently archived IDLE workload |
| 15 | S06 MARTe Debug ACTIVE | Repeat one independently archived SEMANTIC ACTIVE workload |
| 16 | Statistics | Six individual sources and Comparative Statistics |
| 17 | Change results directory | Register a new safe central root, subject to gates |
| 0 | Exit | Leave main menu |

MINIMAL reduces ordinary observability/output; TEST provides additional testing records; DIAGNOSTIC provides more detailed logging. They are workload/profile choices, not RT certifications. ACTIVE menus do not all support DIAGNOSTIC. DEVELOPMENT and ACCEPTANCE select preset repetition counts; ACCEPTANCE is not external approval. AD_HOC_TEST allows custom counts within the producer's actual limits. Always select serial campaigns, not concurrent instances.

A successful workflow/exit code, successful evidence integrity, functional/semantic validation and timing qualification are different results. Always read the original launcher/validator/controller summary. Some submenus return zero when the student exits without any successful run; known shutdown anomalies can coexist with data PASS. A run may have correct data and ineligible timing, or partial Debug evidence and no admitted scientific result. Never classify solely from console previews.

### Understand the experiment before choosing a mode

The following is a teaching diagram of the ordinary workflow, not a screenshot or a new runtime architecture:

```text
Configuration / archived scenario
              |
              v
      Review and confirmation
              |
              v
       One local native run
              |
              v
    Original evidence + validation
              |
      (repeat for campaigns)
              |
              v
     Admission to Statistics
              |
              v
    Descriptive tables / reports
```

Think of the application as a repeated data-copy workload. Data sources hold values; the IOGAMs copy signals between the configured source and destination locations. The timer drives the application cycles, and the recording and validation paths supply evidence. Debug choices change the conditions being observed, not the distinction between an execution and its validation.

| Mode | Student-friendly meaning | Question to investigate |
| --- | --- | --- |
| Core | Run the workload without the Debug operations of the corresponding active experiment | Did the workload produce the expected data? |
| Debug IDLE | The debug capability is present, but no ACTIVE observation/forcing commands are requested | Did the passive-debug workload meet its own contract? |
| Debug ACTIVE | Selected observations or interventions occur under a reviewed, private operation plan | Were the requested operations and restoration verified, and was the session closed? |

Do not assume these modes automatically share identical capture windows, runtime context or scientific units. ACTIVE can request FORCE on eligible signals; that is an intentional intervention, not an ordinary timing measurement. Begin with the nonintrusive routes and read the exact scenario-specific instructions before proceeding. No demonstration substitutes for the native checks.

## 5. S01 to S03-H4

### Options 1–5: introductory native runs

For each choice, enter duration `5` seconds, choose the profile if asked, inspect the summary, then answer `y` at `Start execution? [y/N]:` only when ready. The table gives the actual prompt order. The configuration dependency chain is constructed/verified by the launcher. Each row is a separately confirmed run.

| Choice | After selection | Output / observed 7 December example |
| --- | --- | --- |
| 1 S01 | Duration 5 → y | Counter and CycleTime console log; `PASS_WITH_KNOWN_SHUTDOWN_ANOMALY`, RC 10 in observed run |
| 2 S02 | Duration 5 → y | `s02_output.bin`, binary parser PASS, functional PASS; `FUNCTIONAL_PASS_TIMING_NOT_VALID`, RC 12 in observed run |
| 3 S03 | Duration 5 → y | `s03_output.bin`, scalar/vector sentinel checks; functional/semantic PASS, `FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID`, RC 14 in observed run |
| 4 S03-H3 | Duration 5 → profile 3 DIAGNOSTIC → y | Profile and sentinel checks, BIN and CSV; same timing-not-valid classification, RC 14 in observed run |
| 5 S03-H4 IDLE | Duration 5 → profile 3 DIAGNOSTIC → y | Debug broker/register markers and BIN/CSV; `DEBUG_IDLE_STATUS=PASS`, functional/semantic PASS with timing not valid, RC 14 in observed run |

For options 4 and 5, profile 1 = MINIMAL, 2 = TEST, 3 = DIAGNOSTIC. The 7 December logs showed `TIMING_STATUS=NOT_VALID_PRIORITY_NOT_APPLIED` for the relevant timing contracts. The logger display and known reference configuration use a 10 Hz timer; do not infer a qualified timing result from the expected sample count. Use the printed `RUN_DIR`, `run.log`, `validation.txt`, launcher summary and BIN/CSV as available. An initial zero CycleTime sample is retained by the existing analysis. Do not change scheduler privileges to force a PASS.

### Option 6: one S03-H4 ACTIVE session

Requires the mandatory private loopback-only namespace and the original ownership/closeout checks. The standard menu exposes five DDB1 signals: SentinelScalarA, SentinelScalarB, SentinelVector, Counter and Time. Only the two supported scalar sentinels allow direct FORCE (uint32, distinct from their baseline). Vector, Counter and Time do not allow FORCE. FileWriter observation is an advanced route, not needed here.

**Proposed introductory observation-only example** (source-checked, not newly executed): select main 6; `Number of signals [1]` → 1; select SentinelScalarA by the displayed index; `Confirm selected signals?` → y; operation 5 `TRACE + VALUE`; confirm signal operations and sources → y; profile 1 MINIMAL; display 1 CONCISE; duration 20 seconds; no MONITOR period prompt when no MONITOR is chosen; review; `Start ONE academic H4 session? [y/N]:` → y. Cancel with 0 or the negative answer where offered if any review is unexpected. The full launcher log is preserved even in CONCISE display. Do not confuse this display choice with Comparative Concise.

Operations: TRACE obtains typed UDP observations; VALUE obtains a value response; MONITOR requests periodic observations; FORCE modifies an eligible local signal and requires verified UNFORCE/restoration. Standard combinations use displayed numbers: 1 TRACE, 2 VALUE, 3 MONITOR, 4 FORCE, 5 TRACE + VALUE, 6 TRACE + MONITOR, 7 TRACE + FORCE, 8 VALUE + MONITOR, 9 VALUE + FORCE, 10 MONITOR + FORCE, 11 TRACE + VALUE + MONITOR, 12 TRACE + VALUE + FORCE, 13 TRACE + MONITOR + FORCE, 14 VALUE + MONITOR + FORCE, 15 all four. Disabled choices must remain disabled. MONITOR periods are 1=100, 2=250, 3=500, 4=1000 ms, if requested. TRACE OFF is acknowledged before MONITOR if both are selected; do not claim simultaneous capture, packet-origin tagging or same-cycle synchronisation. Counter/Time are dynamic transport observations, not semantic equality checks.

**Observed example:** the 7 December test selected all five DDB1 signals, all four operations on the two scalar sentinels (values 55 and 22), TRACE/VALUE/MONITOR on the other three, MINIMAL, CONCISE, 20 s, 100 ms. Its controller reported `H4_ACTIVE_PASS`, verified restoration and clean private closeout for that session, and RT out of scope. This is not a guarantee of other plans or shutdown behavior. Use the printed report `h4_active_result.json` and `VERDICT: H4_ACTIVE_PASS` / `H4_ACTIVE_FAIL`, not a live preview or exit code alone. A STOP or unverified closeout means preserve evidence and seek assistance; no automatic retry.

## 6. S04 campaigns

These routes reuse fixed H3/H4 workloads. For a first three-mode comparison, a **proposed** common setup is MINIMAL, three serial runs, 20 s per run and the observation-only ACTIVE plan in section 5. These parameters align nominal duration, profile and run count, but do not prove matched capture windows, equivalence of RAW units, or report admission. A locally observed campaign with a different profile or duration must not be silently presented as this matched setup.

### Option 7 — S04 Core

Choose `7` → Purpose `1 DEVELOPMENT` (3 × 8 s) → Profile `1 MINIMAL` (2 TEST, 3 DIAGNOSTIC) → `Start execution?` y. For the proposed common 20 s setup, instead choose Purpose `3 AD_HOC_TEST` → Profile 1 → `Number of serial runs` 3 → duration 20 → y. Purpose 2 is 10 × 8 s. The program runs each scenario serially and stores the original launcher results plus campaign metadata under `.s04_academic_campaigns`. Inspect the `CAMPAIGN_DIR`, lifecycle, run validation, repeatability and integrity. A campaign completion is not timing qualification. Later local testing of the integrated S04 modes used three runs each: Core and IDLE were MINIMAL at 10 Hz for 8 s, whereas ACTIVE was TEST at 10 Hz for 20 s. The three modes were admitted (3/3 each), but their profiles and durations were not matched. These are observed examples, not evidence that the proposed 20 s common setup passed.

### Option 8 — S04 Debug IDLE

Choose `8` → Purpose `1 DEVELOPMENT` → Profile 1 MINIMAL → `Start execution?` y. The same 8 s preset and profile choices apply. For the proposed common setup use Purpose 3 → Profile 1 → number of runs 3 → duration 20 → y. The standalone V2.1.1 gate accepts AD_HOC_TEST counts 1–100 and durations 5–60 seconds. DebugService is present but no ACTIVE commands are sent. The 7 December test produced `RUNS_VALIDATED=3/3`, `CAMPAIGN_VALIDATION=PASS_LOCAL_FUNCTIONAL_SEMANTIC_REPEATABILITY`, `REPEATABILITY_STATUS=PASS`, `EVIDENCE_INTEGRITY_STATUS=PASS`, `MEASUREMENT_ELIGIBILITY=NO`. The original validator remains authoritative; inspect `.s04h4_standalone_v2` and printed campaign path.

### Option 9 — S04 Debug ACTIVE

**Different purpose numbering:** `9` → `2 DEVELOPMENT` (three runs), or `1 AD_HOC_TEST` (1–100; choose 3 for the common example); `3 ACCEPTANCE` means ten. Answer y to `Continue to guided setup?` (not yet a native launch). Follow the guided H4 signal count, signal selection, signal confirmation, operations and confirmation, optional FORCE values, profile, display, duration and optional MONITOR period sequence in section 5. For the common setup choose one SentinelScalarA, operation 5 TRACE + VALUE, MINIMAL, CONCISE, 20 s. At `S04 MARTe Debug ACTIVE — CAMPAIGN AUTHORIZATION`, read the campaign scope and full plan review; the inherited final prompt still says `Start ONE academic H4 session? [y/N]:`. Answer y only to authorize the entire displayed serial campaign, not just its first run. Unlike Core and IDLE, the guided duration belongs to the ACTIVE plan, not an automatic eight-second preset. The same plan is applied to each private session, serially. A failed run, unverified restoration or closeout stops the campaign; do not retry automatically.

The 7 December S04 ACTIVE log records a DEVELOPMENT campaign of 3 sessions, all five DDB1 signals, scalar FORCE values 555 and 52, TRACE/VALUE/MONITOR on all selected signals, MINIMAL, CONCISE, 20 s, 100 ms. It reports `S04_CAMPAIGN_STATUS=COMPLETED`, `RUNS_VALIDATED=3/3`, `S04_AGGREGATE_STATUS=S04_ACTIVE_CAMPAIGN_PASS`, `RT_QUALIFICATION=OUT_OF_SCOPE_NOT_VALIDATED`. This is a local functional campaign result, not a new test of the proposed observation-only plan. The later three-run S04 ACTIVE TEST campaign also completed with CLEAN external closeout; see the different exposure in the Core/IDLE/ACTIVE examples above. The closeout correction described in section 7 applies to these controller routes; no automatic retry or weakened ownership check is introduced. Use `.s04h4_active_v2` and the controller reports; `H4_ACTIVE_PASS` and campaign functional admission do not assert official scientific/RT PASS.

## 7. S05 configurable workloads

S05 generates an immutable scenario before any native execution. N is the number of DDB pools; M is the number of copy IOGAMs; P is the number of input/output signal pairs per IOGAM; SEED controls reproducible wiring; FREQ is requested frequency in Hz; DURATION is requested seconds; CONST_VALUE is the known constant for correctness checks. Profiles and metadata are generated and validated together. The requested duration is stored in the scenario, not chosen again at Run. Do not edit archived configurations or their hashes. A new selection produces a new scenario; a timestamped readable name or a legacy hash name identifies it. Do not confuse the name with a successful execution.

### Learn the seven parameters

Use the prompt order in the existing menu, rather than assuming the order of the words in a scenario filename. All seven settings identify the generated experiment. Changing a parameter creates a different workload definition; select the correct archived scenario instead of editing an old one.

| Parameter | Meaning | What changing it changes |
| --- | --- | --- |
| N | Number of DDB pools (data sources) | The available pools and wiring topology; it is not the number of IOGAMs |
| M | Number of copy IOGAMs | The number of copy functions in the workload |
| P | Input/output signal pairs per IOGAM | The amount of nominal copy work per function and the generated signal geometry |
| SEED | Reproducible wiring seed | The generated connections; keep it fixed when reproducing a workload |
| FREQ | Requested cycles per second, in Hz | The nominal period; higher requested frequency means a shorter nominal period, not proof it is achieved |
| DURATION | Requested duration in seconds | The nominal experiment length; an ACTIVE protocol may have a different native window |
| CONST_VALUE | Known constant used for value checks | The expected unforced value of relevant recorded signals |

For example, the workload B below uses N=M=P=5. The advisory geometry is `S=(M+1)*P+3`, giving `S=33`. The original guide identifies 30 scientific R/S signals plus Counter, Time and CycleTime for this geometry. N is the number of pools, not the count of recorded signals. The nominal copy-pair count for the configured copy IOGAMs is M times P (25 here); this is not a count of all runtime instructions or bytes copied. At 100 Hz, the requested period is 10 ms; over 20 s the nominal cycle count is 2,000. The original Core and IDLE observations for B reported 1,996 complete samples, illustrating why configured duration and frequency do not determine the observed sample count exactly. Do not turn this calculation into an expected validator threshold or a real-time guarantee.

When learning, change one setting at a time and record the full tuple, profile and mode. A different seed, signal selection, operation plan or duration changes the experiment. Keep these contexts visible in any later comparison. The prudential region and protocol estimates later in this section are advisory checks, not permission to override a gate.

For learning, the following parameter sets are useful. Enter values **in prompt order** (not shell commands).

| Parameter | Proposed modest example A | Observed workload B, 7 December |
| --- | ---: | ---: |
| N | 5 | 5 |
| M | 5 | 5 |
| P | 5 | 5 |
| SEED | 55 | 555 |
| FREQ | 20 | 100 |
| DURATION | 22 | 20 |
| CONST_VALUE | 2222 | 222 |

A is a previously proposed starting configuration, source-compatible and inside the prudential region; this guide does not establish a native PASS for its exact plan. B is a parameter tuple observed for S05 Core/IDLE and later for all three S06 modes. Its initial S05 ACTIVE attempt failed; the later S06 ACTIVE example uses a different, specifically selected operation plan. The tuple alone does not establish an ACTIVE PASS. S05's 33 recorded signals are the 30 R/S signals plus Counter, Time and CycleTime for this geometry. The Debug catalog selects eligible named signals and canonical source points; the exact plan still matters. Begin with a small observation plan, not all signals or FORCE.

### Option 10 — S05 Core

1. Select main 10, then `1) Create S05 scenario`.
2. Enter the seven values in the table (A for proposed learning, B to identify the observed workload); `c` cancels creation. Review Request, answer y at `Create? [y/N]:`. `CREATED` / an existing verified archive and `NOT RUN IN MARTe2` mean generation only.
3. Choose `2) Run S05 scenario`, select the saved scenario by the displayed number, then profile 1 MINIMAL, 2 TEST or 3 DIAGNOSTIC. Confirm the exact scenario/parameters and path with `Start MARTe2 execution? [y/N]:` → y. No automatic repeat.
4. Read `RESULTS_DIRECTORY`, `FUNCTIONAL_STATUS`, `SEMANTIC_STATUS`, `SHUTDOWN_STATUS`, `TIMING_STATUS`, `S05_EXIT_CODE` and the run's validator. Exit with submenu 0.

B with DIAGNOSTIC was observed on 7 December: `FUNCTIONAL_STATUS=PASS`, `SEMANTIC_STATUS=PASS`, 1996 complete samples, `SHUTDOWN_STATUS=KNOWN_ANOMALY`, `S05_EXIT_CODE=10`, `TIMING_STATUS=NOT_QUALIFIED`, `MEASUREMENT_ELIGIBILITY=NO`. This is data success with a known shutdown anomaly, not a clean termination. New archives are under installed `scenarios/S05_academic/scenarios/`; outputs under the registered results root.

### Option 11 — S05 Debug IDLE

Use main 11 → `1) Create S05 scenario` → seven parameters → `Create?` y; `2) Run S05 scenario` → choose the archive from this producer → profile (1 MINIMAL, 2 TEST, 3 DIAGNOSTIC) → `Start MARTe2 execution?` y. Submenu 0 exits. This standalone R1.2.1 route authenticates its own runtime and registers `<RESULTS_ROOT>/S05_DEBUG_IDLE`. It does not use a Core or S06 Debug archive merely because the same parameters exist. No active commands are sent. First use may register its results directory before any native confirmation. Choose the root before opening it.

**Observed:** with the old results root, startup returned `S05_START_BLOCKED=[Errno 17] File exists` and `S05_IDLE_CHILD_RC=3`; no successful IDLE run was established by that attempt. The root already contained earlier evidence. The operator reported switching to a new empty directory using option 17; the later log confirms the new root and DIAGNOSTIC workload B with functional/semantic PASS, `DEBUG_IDLE_RESULT_VERIFICATION=PASS`, 1996 complete samples, known shutdown anomaly, `S05_EXIT_CODE=10`, `TIMING_STATUS=NOT_QUALIFIED`. Exiting the submenu returned `S05_IDLE_CHILD_RC=0`; that is not the native result. Do not delete the conflicting directory. See section 11.

### Option 12 — S05 Debug ACTIVE (exploratory)

This route uses a different authenticated runtime and registration (`S05_DEBUG_ACTIVE`). It supports MINIMAL and TEST (TEST is exploratory), per-signal TRACE/VALUE/MONITOR, and FORCE on eligible scientific R/S signals in their canonical DDB source. Timing signals are read-only; do not try to force them. The program assigns sources automatically. No broad successful combination is guaranteed. The current general private route uses a sequential protocol; historical simultaneous plans are not equivalent evidence.

**Proposed bounded introduction using A:**

1. Main 12 → `1) Create S05 scenario` → seven parameters → review the prudential region → `Create this scenario? [y/N]:` y if inside. Outside the region the menu may offer a recommended historical scenario, modify, keep original or cancel; choose cancellation rather than assuming native permission. Do not confuse an archive that can be created with an admissible active plan.
2. `2) Run S05 scenario` → choose the desired saved scenario number → profile 1 MINIMAL. If previously tested settings appear, use `0` for manual selection, or choose an exact documented plan only after reviewing its original protocol and limitations.
3. Enter count 1 → choose a scientific R/S signal such as `R_1` by its **displayed name/index** → confirm selected names → choose 5 TRACE + VALUE → confirm operations. With multiple selected signals the general route may offer the same operation for every signal; no FORCE values or MONITOR period are needed for this example. If a historical recommendation review appears, 3 keeps the selected operations, 2 revises them, 0 cancels. Review estimated private/native and active windows and TCP margin; select 1 CONCISE (or 2 VERBOSE) for the display when prompted. If a duration extension is offered, cancel unless you want to create a different archived scenario; never silently change the original.
4. Inspect the final plan/eligibility at `Next step [1 = technical checks, p = prepare offline, 0 = cancel]:`. Choose `p` for preparation only, or `0` (also Enter) to stop without preparation/execution. A prepared plan is not a native result or consent to launch. Choose `1` to proceed to technical checks. Only if the checks admit the plan, the final `Start simulation? [y/N]:` requires an explicit `y` to authorize one local simulation; any other answer cancels. The authenticated plan and launch prerequisites are checked again before execution. Do not type a long confirmation phrase in this ordinary general route. Separate historical/restricted routes retain their own literal confirmations; they are not shortcuts around this workflow. S06 uses its separate campaign confirmation (section 8). A technical refusal remains a refusal. Exit with submenu 0.

The general route requests the MONITOR period before FORCE values when MONITOR is selected (1=100, 2=250, 3=500, 4=1000 ms). FORCE values are explicit finite values, not the baseline, and must pass the original signal/type checks; UNFORCE and restoration are mandatory. The guided review and conditional minimum-duration check determine the actual sequence. Do not simply paste old numerical selections if the signal list differs. The final controller/evidence, not a menu preview, determines whether requested observations completed. Look for `GENERAL_RESULT`, `S05_GENERAL_LAUNCHER_RC`, original scientific fields and closeout. Even `EXPLORATORY_COMPLETE` must not be converted into an official ACTIVE PASS; `RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO` remains the contract.

**Read the experiment summary and the original technical results together.** The functional binary check must pass; without FORCE, the applicable unforced static signal-value check must also pass. With FORCE, the original static comparison remains visible (intentional changes can make it FAIL), but the applicable FORCE-aware dynamic validation must pass (`PASS` or `PASS_BOUNDED_TRANSITIONS`). The latter permits only values consistent with the measured mutation brackets and the copy DAG; it does not demonstrate exact intra-cycle timing, cross-signal order or synchronization. A real mismatch or absent required evidence is not excused by FORCE. `TRACE: NOT REQUESTED` / `MONITOR: NOT REQUESTED` means that no targets were requested for that phase, not that an observation failed. A requested phase marked `INCOMPLETE` is still incomplete; never infer success from zero targets or acknowledgements alone.

Resource diagnostics are separate. The sampler has a 90-second cap, so a private native window of 105 seconds can legitimately outlast resource coverage. `Resource sampling: DEGRADED` indicates limited coverage/quality, not the experiment verdict. Inspect actual sampling elapsed time, the private native window, complete process CPU intervals and warnings in `resource_summary.json`; do not extrapolate partial coverage into full-run utilization. Resource diagnostics do not qualify real-time performance.

#### Nominal operating domain, prudential region and temporal feasibility

The nominal operating-domain chart used by the public documentation is shown below.

![Benchmark+ nominal operating domain](images/BENCHMARK_PLUS_NOMINAL_OPERATING_DOMAIN.png)

The total number of recorded signals is:

`S = (M + 1) × P + 3`

The extra three signals are **Counter**, **Time** and **CycleTime**. In other words, `M` and `P` determine the chart coordinate on the x-axis, while `FREQ` gives the y-axis coordinate. `N` still changes the workload, but it does not change the value of `S` used by this prudential model.

The unchanged prudential boundary is:

`f_max = 189.95 − (199/378) × S`

The exact implemented inside-region condition is:

`3780 × FREQ + 1990 × S ≤ 718011`

The original experimental reference line passes through historical cases **69** (21 signals, 200 Hz) and **77** (399 signals, 1 Hz). Its equation is `f_ref = 200 − (199/378) × (S − 21)`. Scaling both coordinates by 0.9 preserves the slope and reduces the intercept to 189.95 Hz. This is the unchanged prudential construction, not a regression fit or a confidence interval. The exact integer inequality is equivalent to the line for valid integer coordinates. The generator constraints remain separate.

For example, at N=M=P=5, S=33 and the model gives f_max ≈ 172.577 Hz. A nominal frequency of 22 Hz gives `3780 × 22 + 1990 × 33 = 148830`, below 718011. Frequencies of 172 and 173 Hz fall on opposite sides of the implemented integer membership check at that S. This is a geometric example only; it is not a recommendation to test near the boundary.

The public chart therefore distinguishes three documentary regions:

- **Green — Prudential operating region:** inside the prudential boundary.
- **Yellow — Prudential margin:** between the prudential boundary and the experimental reference line.
- **Grey — Outside the prudential region:** beyond the experimental reference line (the yellow margin is also outside the green region).

This chart is an **advisory/documentary model only**. It does **not** guarantee successful execution, scientific qualification, real-time behaviour, or measurement eligibility. A point outside the green region is **not automatically impossible** to run. The software behaviour and the documentary graph must be kept separate: DISCOVER stops, metadata refusal, Python-version mismatch, MONITOR incompleteness, or later R4.1 corrective work do **not** redefine the boundary.

The chart combines three different evidence layers:

1. **Historical S05 exploratory catalog:** 25 authenticated observations from cases **56–79** (including the two attempts of case 68), classified as **13 exploratory functional PASS**, **7 functional FAIL**, and **5 STOP/partial**.
2. **R4 follow-up observations:** later positive observations, technical stops, and separate Core/IDLE results, preserving their original classifications.
3. **R4.1 targeted native validation (13 December 2026):** eight additional exploratory completions at exactly 33 recorded signals and 22 Hz, represented by a separate outline marker. No historical point is removed or shifted. At crowded coordinates, overlapping symbols represent different tests; the version-specific tables below give the exact frequencies and outcomes.

The historical catalog includes simultaneous protocols; later student/SEMANTIC workflows use different operation phases and evidence contracts. A point on this graph records only signal count and nominal frequency, not N, topology/seed, profile, operation set, pacing, duration, actual native window, software revision or host state. Do not pool these experiments or treat the diagram as a probability-of-success map. For comparisons and reproduction, use the actual plan, producer, protocol, profile and evidence, not just matching coordinates.

The main R4 follow-up observations integrated into the chart are summarised below. The newer R4.1 series is shown separately.

| Scenario | Recorded signals | Frequency | Profile | Observed outcome | How to read it |
| --- | ---: | ---: | --- | --- | --- |
| S06 ACTIVE | 33 | 20 Hz | MINIMAL | 3/3 accepted | Later positive ACTIVE observation |
| S06 ACTIVE | 113 | 20 Hz | MINIMAL | 1/1 accepted | Later positive ACTIVE observation |
| S06 ACTIVE | 171 | 77 Hz | MINIMAL | 11/11 accepted | Later positive ACTIVE observation at the same coordinates as historical case 71 |
| S05 ACTIVE | 7 | 10 Hz | MINIMAL | Completed | Later positive ACTIVE observation |
| S05 ACTIVE | 33 | 100 Hz | MINIMAL | Positive runs and technical stops | Positive and technical-stop evidence both exist at the same coordinates |
| S06 CORE | 33 | 100 Hz | MINIMAL | 3/3 | Later positive CORE campaign |
| S06 IDLE | 33 | 100 Hz | MINIMAL | 3/3 | Later positive IDLE campaign |
| S06 ACTIVE | 33 | 100 Hz | MINIMAL | 3/3 accepted | Later positive ACTIVE campaign |
| S05 CORE | 423 | 222 Hz | TEST | Functional and semantic PASS | A CORE result only; **not** evidence for ACTIVE at the same coordinates |
| S05 ACTIVE | 33 | 55 Hz | MINIMAL | 2/2 completed | Later positive ACTIVE observation |
| S05 ACTIVE | 33 | 55 Hz | TEST | Three DISCOVER stops | Technical-stop evidence at the same coordinates |
| S06 ACTIVE | 33 | 22 Hz | MINIMAL | Successful individual run, campaign metadata refusal | Positive single-run evidence, but not a clean campaign admission |
| S06 ACTIVE | 33 | 22 Hz | TEST | DISCOVER stop | Technical-stop evidence |

**R4.1 — targeted native validation on 13 December 2026**

Both targeted corrections (DISCOVER and cross-Python scientific metadata compatibility) succeeded in the exercised native configurations. The reviewed native-validation results use this common scenario: N=M=P=5, SEED=222, CONST_VALUE=222, FREQ=22 Hz, DURATION=20 s, 33 recorded signals and 33 selected signals. The nominal duration is not a statement about the actual private/native window.

| Scenario | Profile | Functionally completed runs |
| --- | --- | ---: |
| S05 ACTIVE | MINIMAL | 1/1 |
| S05 ACTIVE | TEST | 1/1 |
| S06 ACTIVE | MINIMAL | 3/3 |
| S06 ACTIVE | TEST | 3/3 |
| **Total** | | **8/8** |

All eight reported runs achieved `EXPLORATORY_COMPLETE`, `CLEAN` closeout and `PASS_BOUNDED_TRANSITIONS`. The reported totals are **18,322 recorded samples**, **549,660 dynamically checked values**, **0 reported incompatible values** and **230/230 verified FORCE/restoration operations**. The original 45 ELF identities remained unchanged. These are aggregate results of the reviewed validation series, not statistics inferred from the chart or a specification of the per-run operation plan. The exact selection and command plan must still be reviewed for each new experiment. In all eight native runs Counter was selected; the auxiliary Counter-discovery path used when FORCE is requested without selecting Counter was covered by offline tests only.

The earlier R4 individual success, campaign metadata refusal and TEST DISCOVER stop at 33 / 22 Hz are retained with their original classifications. The R4.1 observations establish success of the targeted corrections for the exercised configurations, not universal compatibility, resolution of every DISCOVER failure, an official ACTIVE PASS or real-time qualification. They do not establish native validation for other R4.1 configurations, including the earlier 33 / 55 Hz TEST stops. The historical catalog and prudential frontier are unchanged.

**R4.2 functional validation — 14 December 2026.** The reported test programme completed the following blocks. The first 223 native runs used the TRACE correction candidate; the remaining 72 used the candidate containing both corrections. The final distribution preserves the functional implementation and all 45 ELF files of the latter candidate, updating documentation and its integrity pins only.

| Test block | Native results | Candidate |
| --- | ---: | --- |
| REGRESSION | 12/12 | TRACE |
| LOAD | 12/12 | TRACE |
| FULL ACTIVE | 160/160 | TRACE |
| S04 repeated campaigns | 39/39 | TRACE |
| S04 integrated retest | 9/9 | TRACE + Statistics |
| S06 repeated campaigns | 39/39 | TRACE + Statistics |
| S05 STRESS | 12/12 | TRACE + Statistics |
| S06 STRESS | 12/12 | TRACE + Statistics |
| **Total** | **295/295** | **223 + 72** |

The programme also reports **22/22 Statistics and Comparative analyses** and the expected non-native S06 refusal at 33 signals / 200 Hz (Q052). The STRESS matrix comprised both MINIMAL and TEST in each family at these six coordinates:

| N | M | P | Recorded signals | Frequency (Hz) | S05 | S06 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 1 | 2 | 7 | 100 | 2/2 | 2/2 |
| 5 | 5 | 5 | 33 | 100 | 2/2 | 2/2 |
| 5 | 5 | 5 | 33 | 170 | 2/2 | 2/2 |
| 10 | 10 | 10 | 113 | 20 | 2/2 | 2/2 |
| 20 | 20 | 8 | 171 | 77 | 2/2 | 2/2 |
| 20 | 20 | 8 | 171 | 99 | 2/2 | 2/2 |

The STRESS plan selected TRACE + VALUE + MONITOR + FORCE on `R_1`, TRACE + VALUE on `S_1` and TRACE + VALUE on `State1_Thread1_CycleTime`. Both compact STRESS evidence exports were checked against their manifests (222/222 and 309/309). Their recorded results show functional success, CLEAN external closeout and dynamic semantic `PASS_BOUNDED_TRANSITIONS`. Static semantic FAIL due to intentional FORCE is retained, and all 12 S06 STRESS runs retain `FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY`. Original BINs are not included in the compact exports; the validators were not independently rerun. Earlier test totals are the project record, not new tests of this documentation-only repackaging. These observations supplement the historical figure above; they do not alter its catalog, prudential boundary or any original verdict. They are not a qualified performance envelope, an official ACTIVE PASS or proof of exact intra-cycle order.

The planner separately estimates the time needed by the selected operations, command pacing, restoration and evidence window. A positive temporal margin is only an estimate. A SEMANTIC native window may exceed the nominal duration. Never override a blocked plan.

#### Known CycleTime MONITOR limitation and session closeout

In the original R4 Licensed test on 7 December, B was attempted with MINIMAL, 33 selected signals, FORCE on 30 eligible R/S signals, TRACE/VALUE/MONITOR on all 33 and period 100 ms. The displayed native window was 105 s, active window 30 s, estimated TCP margin +5.75 s. The recorded outcome was:

| Evidence | Observed result |
| --- | --- |
| FORCE ACK / effect verified | 30/30 each |
| UNFORCE ACK / restoration verified | 30/30 each |
| TRACE ACK / TRACE OFF ACK | 33/33 each |
| VALUE baseline observations | 33/33 |
| MONITOR ACK / UNMONITOR ACK | 32/33 each |
| MONITOR status | `ACTIVATION_INCOMPLETE` |
| General result / launcher RC | `EXPLORATORY_FAILED` / 4 |
| Functional, semantic, dynamic binary validation | `NOT_DEMONSTRATED` |

The failed command was MONITOR on `State1_Thread1_CycleTime`. `TRACE=TYPED_UDP_OBSERVED_ONLY`; do not equate ACK counts with full scientific validation. The canonical discovered path is `HelloWorldApp.Data.Timings.State1.Thread1_CycleTime`. In the bundled debugger, `RegisterMonitorSignal()` in `DebugServiceBase.cpp` separates the DataSource at the last dot: the embedded dot in the signal name can make it look for `Timings.State1` rather than `Timings`. Later diagnostic cases returned zero registrations for CycleTime MONITOR and zero removals when UNMONITOR was attempted on the never-registered signal. This supports the source-level explanation; it is not a demonstrated repair of the debugger. The original failed response was not captured in the 7 December evidence. Frequency, saturation, the prudential region and time exhaustion are not established causes. The debugger and MARTe2 binaries remain unchanged as the systems under test.

**For a new deliberately chosen experiment:** use **operation 5, TRACE + VALUE, on CycleTime** (also used in the later S06 ACTIVE example below). Other eligible signals may request MONITOR. The FileWriter still records CycleTime. MONITOR remains selectable, but a refused registration is a real incomplete requested observation and cannot be accepted as a successful run. Do not automatically retry, modify the signal path, silently remove a requested operation or claim that this selection fixes the debugger. TRACE + VALUE is demonstrated for the specific later exercised plan, not for every possible plan or an RT measurement.

The original failed S05 experiment also reported `CLOSEOUT_UNVERIFIED`, reason `UNEXPECTED_MEMBER_IN_PRIVATE_SESSION`, `native_evidence_closed=false` and incomplete observations. Clear ports and empty recorded process lists were snapshots, not proof of verified closure. That historical verdict is unchanged. The consolidated Benchmark+ closeout logic addresses one narrow false ownership mismatch: Linux may report root ownership of a terminal zombie's `/proc/PID/stat` even though all four real/effective/saved/filesystem UIDs remain those of the user. Only during closeout, the controller accepts the exception if the zombie's identity, group, session, start time and actual credentials are verified consistently; a terminal zombie is not treated as a live signal target. Live ownership, namespace isolation and other refusal checks are not relaxed. Later local S05 cases include clean completion as well as a scoped termination with incomplete native evidence; this is not a blanket clean-closeout guarantee.

Read `Session closeout` and `Native evidence closure` separately from functional and signal-value validation. `CLEAN` is external owned-session closeout, not absence of internal MARTe2 shutdown warnings. `RESIDUAL_SESSION_TERMINATED` is not normal clean shutdown. Scoped termination without the finalized native manifest cannot establish a scientific PASS. `CLOSEOUT_UNVERIFIED`, incomplete native evidence or STOP: preserve evidence, stop the affected workflow and seek authorized assistance; do not kill unrelated processes, change validators, delete evidence or retry automatically.

## 8. S06 repeated workloads

S06 is a serial campaign over one archived scenario/profile, not a sweep of different parameter tuples. Core uses the original S05 Core generator and scientific validator through the S04 serial backend. IDLE and ACTIVE use independently pinned producers; create or select the correct archive inside each menu. Copying an archive or registration between producers is not the workflow. Use identical input values for an intended comparison, but keep evidence from each producer separate. The same signal formula and prudential-domain interpretation described in section 7 still apply: `S=(M+1)×P+3`, and the documentary operating-domain chart remains an aid for planning, not a guarantee. S06 submenus use **4 Exit**, not 0 (0 commonly cancels the scenario selection).

### Option 13 — S06 Core

Main 13 → `1) Create scenario` → seven parameters (A or B) → `Create scenario?` y if no matching archive already exists; if S05 Core created a matching archive, use it without regenerating. `2) Run simulation` → choose scenario number → `Use this scenario?` y → `1 DEVELOPMENT` (3 runs), `2 ACCEPTANCE` (10), or `3 AD_HOC_TEST` (positive custom count) → profile 1 MINIMAL, 2 TEST or 3 DIAGNOSTIC → review archived configuration hash, duration and count → `Start benchmark? [y/N]:` y. Mode/profile choice 4 goes back. Use submenu 4 Exit after results. The campaign uses the same archived parameters on each run; duration is per run, not the campaign total. Do not use huge custom counts; no additional maximum is enforced by this menu.

**Observed on 7 December (original R4 Licensed):** B, DEVELOPMENT, MINIMAL, 3 serial runs. All three printed `S05_RC=10 SCIENCE=PASS RUN_VERDICT=PASS`. Final markers: `RUNS_REQUESTED=3`, `RUNS_OBSERVED=3`, `EXACT_RUN_SET=YES`, `S05_SCIENTIFIC_PASS_COUNT=3`, `S05_SCIENTIFIC_FAIL_COUNT=0`, `S05_KNOWN_SHUTDOWN_COUNT=3`, `REPEATABILITY_STATUS=PASS`, `CAMPAIGN_LIFECYCLE_STATUS=COMPLETED`, `EVIDENCE_INTEGRITY_STATUS=PASS`, `S06_ORCHESTRATOR_RC=0`. `TIMING_STATUS=NOT_QUALIFIED`, `MEASUREMENT_ELIGIBILITY=NO`, `PERFORMANCE_MEASUREMENT_AUTHORIZED=NO`. This is a locally validated scientific/repeatability campaign with three known shutdown anomalies, not external acceptance or RT qualification. Its campaign is under `.s04_academic_campaigns` with an `S06_CORE_...` ID. It does not validate any ACTIVE configuration. A later three-run Core campaign with the same B parameters was also exercised for the integrated S06 comparison.

### Option 14 — S06 Debug IDLE

Main 14 → `1) Create scenario` → enter A (proposed for comparison) → confirm y. `2) Run simulation` → choose the displayed archive from this producer → `Use this scenario?` y → `1 DEVELOPMENT` → `1 MINIMAL` → review and `Start benchmark?` y. The same 3/10/custom run choices and three profiles as Core are offered, and mode/profile Back is 4. Exit submenu with 4. DebugService is loaded without active commands. The separate producer registers `<RESULTS_ROOT>/S06_DEBUG_IDLE` and publishes campaigns under `.s06_idle_v1`. Its verifier, not the S05 IDLE standalone result, determines admission. Look for original per-run verdicts, `S06_ORCHESTRATOR_RC`, campaign integrity and repeatability; measurement eligibility remains NO. The later local S06 campaign with B, DEVELOPMENT and MINIMAL completed three IDLE runs admitted for Statistics; that was not demonstrated by the earlier 7 December logs. Its nominal/native duration was 20 seconds per run. Do not infer that the proposed A example or every IDLE profile has been tested.

### Option 15 — S06 Debug ACTIVE (SEMANTIC)

Main 15 → `1) Create scenario` → enter A → `Create scenario?` y. `2) Run simulation` → select matching producer archive → `Use this scenario?` y. Outside-region scenarios are blocked for this route. `1 DEVELOPMENT` (3), `2 ACCEPTANCE` (10) or `3 AD_HOC_TEST` (1–10); mode 4 Back. Profile `1 MINIMAL`, `2 TEST`, `3 Back`. For the proposed nonintrusive example choose one `R_1` by displayed name/index, confirm names, operation 5 TRACE + VALUE, confirm operations. Unlike general S05 quick selection, S06 requests individual operations; explicit FORCE values then MONITOR period are requested only when applicable. It uses full logs, not the S05 display choice. Review the SEMANTIC private/native window, active window, nominal duration, TCP estimate, profile, plan hash and number of runs. Answer y to `Start benchmark? [y/N]:` only if all gates admit the proposed local campaign. Exit 4. The duration check may refuse the plan rather than extend it. No retry; first unverified run stops the campaign.

The registered results namespace is `<RESULTS_ROOT>/S06_DEBUG_ACTIVE/.s06_active_r1`. Inspect `S06_ACTIVE_ORCHESTRATION`, `S06_ACTIVE_RUNS_FUNCTIONALLY_ACCEPTED`, `S06_ACTIVE_RUNS_OFFICIALLY_PASSED`, `S06_ACTIVE_KNOWN_SHUTDOWN_ANOMALIES`, `S06_ACTIVE_FUNCTIONAL_CLASSIFICATION`, and manifest. Official ACTIVE PASS is not asserted. Intentional FORCE may produce original static semantic FAIL while the bounded dynamic assessment passes; preserve both. The SEMANTIC producer records Counter mutation brackets, not automatically aligned windows with Core or IDLE. The earlier 7 December test did not demonstrate S06 ACTIVE; the later local campaign described next did. The menu explicitly recommends TRACE + VALUE on CycleTime. The proposed A plan has not been newly tested. No experiment should be launched to circumvent a STOP.

**Exercised advanced S06 comparison (later technical revision, not a required beginner load).** Use workload B in the separate Core, IDLE and ACTIVE producers: N=M=P=5, SEED=555, CONST_VALUE=222, FREQ=100 Hz, DURATION=20 s; DEVELOPMENT, MINIMAL, three serial runs in each mode. In the ACTIVE plan select all 33 signals using their displayed names. Choose operation 5 TRACE + VALUE for `State1_Thread1_CycleTime`; operation 11 TRACE + VALUE + MONITOR for Counter and Time; operation 15 TRACE + VALUE + MONITOR + FORCE for the 30 eligible R/S signals. The observed plan used FORCE values 1 through 30 for the eligible R/S targets, not Counter, Time or CycleTime, with a 100 ms MONITOR period. The exact target-to-value mapping is not specified here: review and record the actual mapping you select, and do not claim exact reproduction of the observed plan merely from matching the value range or parameter tuple. The reviewed private native window was 105 s and the active window 30 s, while Core and IDLE used 20 s native windows. Those windows are not scientifically matched. The program's timing estimate is not RT qualification.

The later local evidence recorded 3/3 admitted runs in each mode; S06 ACTIVE accepted 3/3 functionally/semantically exploratory runs, with 31,490 recorded ACTIVE samples in the admitted campaign, three known internal shutdown anomalies, zero official S05 passes and CLEAN external closeout. Read the actual markers `S06_ACTIVE_RUNS_FUNCTIONALLY_ACCEPTED=3/3`, `S06_ACTIVE_RUNS_OFFICIALLY_PASSED=0/3`, `S06_ACTIVE_KNOWN_SHUTDOWN_ANOMALIES=3` and the classification/manifest. Do not turn the exploratory classification or a clean external closeout into scientific equivalence, measurement eligibility or RT qualification. The specific observed plan is not a guarantee of other plans; the CycleTime MONITOR limitation remains.

**R4.1 follow-up:** the 33-signal / 22 Hz MINIMAL and TEST S06 ACTIVE campaigns each completed 3/3 runs in the targeted native validation. See [the operating-domain evidence](#nominal-operating-domain-prudential-region-and-temporal-feasibility) for the shared parameters, aggregate outcomes and preserved R4 stops. This is not a new verdict for the earlier 100 Hz or 55 Hz cases.

## 9. Individual Statistics

Statistics reads **completed, authenticated local campaigns**. It does not run MARTe2, change a FORCE, regenerate data or repair evidence. Produce campaigns using options 7–9 (S04), 13–15 (S06) in the intended registered root before analysing them. S01–S05 standalone runs are not directly selectable in this six-source menu. Empty lists, mismatched suite/producer registration, invalid/incomplete campaigns and changed hashes are not scientific failures to be repaired by editing files; they are admission limitations.

Choose main `16` then:

| Source number | Producer | Report directory under HOME |
| --- | --- | --- |
| 1 S04 Core | Main 7; `.s04_academic_campaigns` (S04 Core IDs) | `Benchmark Statistics Reports P4` |
| 2 S04 MARTe Debug Idle | Main 8; `.s04h4_standalone_v2` | `Benchmark Statistics Reports Debug Idle` |
| 3 S04 MARTe Debug ACTIVE | Main 9; `.s04h4_active_v2` | `Benchmark Statistics Reports P4` |
| 4 S06 Core | Main 13; `.s04_academic_campaigns` (S06 Core IDs) | `Benchmark Statistics Reports S06` |
| 5 S06 MARTe Debug Idle | Main 14; dedicated registration / `.s06_idle_v1` | `Benchmark Statistics Reports S06 Debug Idle` |
| 6 S06 MARTe Debug ACTIVE | Main 15; dedicated registration / `.s06_active_r1` | `Benchmark Statistics Reports P4` |

### Walkthrough for any of the six sources

1. Select the numbered **campaign** from the displayed locally registered list, checking its profile, purpose, duration and intended scenario. Listing is not validation. Some ACTIVE branches authenticate the selection before showing report modes; the original verifier is authoritative. If no campaign is listed, use the correct producer/root, not a manually copied historical fixture.
2. Choose **1 One run — JSON + charts where supported** and select the run number when asked; or **2 Whole campaign — JSON + charts where supported**; or **3 Whole campaign — JSON + PDF**. For a first report, choose 3 if NumPy/Matplotlib are available. For Core/IDLE routes mode 1/2 may still provide JSON where rendering is unavailable; do not assume every ACTIVE rendering path can fall back. The program prints a separate diagnostic for rendering failures.
3. Confirm the selected analysis (`Start Statistics analysis?`, `Start read-only Statistics analysis?`, `Generate selected Statistics?` or `Analyze saved evidence read-only?`, depending on branch) with y. Zero/negative answer cancels where offered. Wait for admission of saved native evidence, JSON publication and optional rendering. Note the printed report path. Inspect the actual child/CLI marker and output files, not only the parent return.
4. Close a directly launched viewer where applicable, or use the printed return prompt. S04 IDLE mode 2 can display a campaign preview and selected run images from the native H4 PDF if Poppler, GUI and TTY are available; close the image and press Enter before choosing another run (Enter at run selection finishes). ACTIVE menus may return to their saved campaign lists; select 0 Back when done. A delegated `xdg-open` viewer request does not guarantee a wait for window closure. Headless output remains saved when publication succeeds. Never change the inputs to make a chart pass.

The original independent verifier is specific to the source: S04 IDLE rechecks complete Standalone V2 native evidence, S04 ACTIVE uses R4.2-B native admission and compares BIN/CSV records, S06 Core and S06 IDLE retain their scientific admissions, S06 ACTIVE preserves native SEMANTIC and functional classifications without asserting official ACTIVE PASS. S04 ACTIVE reports descriptive RAW UINT32, zeros retained, `SAME_CYCLE=NOT_VERIFIED`, no new campaign scientific PASS. The separately identified S06 IDLE dynamic-context/diagram R2 supplement is not included in this suite; do not expect that supplement's features. Later local tests exercised individual Statistics for S04 and S06 (Core/IDLE/ACTIVE); the admitted S06 ACTIVE campaign was also readmitted in a subsequent offline exact-producer check. That does not establish universal compatibility with earlier archived campaigns. S04 ACTIVE uses the current exact producer identity; retain earlier R4 installations/results and analyse them with their corresponding authenticated producer when available. Do not copy, rename, migrate or edit historical evidence or pins to obtain admission.

**R4.2 S04 ACTIVE Statistics:** a valid plan without FORCE does not produce `h4_i12_force_result.json`. The adapter requires consistency with the saved plan and native verdict, and rejects unexpected FORCE evidence; it reads baseline MONITOR/TRACE/closeout results and shows restoration as `NOT_REQUESTED`. For a FORCE plan, the original FORCE evidence remains mandatory and verified. Do not create a dummy journal, move a campaign or weaken an admission gate. Produce and analyse campaigns using their matching registered installation. The same admission applies when these S04 ACTIVE results are used by Comparative Statistics.

Read `STATISTICS_CLI_RC` (S04 Core/IDLE), `STATISTICS_S06_CLI_RC` / `STATISTICS_S06_IDLE_CLI_RC` where applicable, `STATISTICS_S04_ACTIVE_PUBLICATION=PASS` if actually issued, and the published report/receipt. `STATISTICS_PARENT_STATUS=RETURNED_NOT_SCIENTIFIC_PASS` or selection status `RETURNED_RESULT_NOT_SCIENTIFIC_PASS` is an operational return, not a scientific PASS. `NO_CAMPAIGNS`, `CHILD_ERROR` and refusals require diagnosis; check `STATISTICS_SELECTION_STATUS` and the actual source result. The adapter may refuse `REGISTERED_SUITE_ROOT_MISMATCH` when recorded producer/suite identity is not the current installation. Do not edit registration or move authenticated input. See [Statistics in Benchmark+](STATISTICS_IN_MENU.md) for branch-specific detail.

### Read an individual report in the right order

1. Identify the admitted campaign and run set, then read the configuration and original verdicts. Ask: what was requested, what actually completed, and what does the validator permit?
2. Check observed sample counts, retained zeros and any missing evidence or resource coverage. Ask: what was actually recorded? A missing resource observation is not a measured zero.
3. Read the descriptive metrics and figures with their own labels and units. Do not interpret a raw number as microseconds merely because a theoretical period can be calculated from FREQ.
4. Check publication and the saved report path. A chart, a zero process return code or a published PDF cannot promote a failed scientific or closeout verdict.

| Report concept | How to read it |
| --- | --- |
| Sample count | Number of recorded values represented by that analysis, not the configured cycle count |
| Mean | Arithmetic average; a few large observations can pull it upward |
| Median | Middle of the ordered values (or average of the two central values for an even count) |
| Standard deviation | Measure of spread around the mean; use the report's actual definition rather than substituting a different estimator |
| Percentile | A position in the ordered distribution; a high percentile describes the observed upper tail, not a bound for future runs. Use the report's method for the exact value |
| Minimum and maximum | Smallest and largest observations in the admitted data, not guaranteed limits or WCET |
| Histogram / box plot | Distribution shape and spread; read the actual bin, axis and box/whisker conventions in the report |
| Recorded zeros | Preserve them as required by the producer and report; do not remove them to improve a statistic |

**Teaching example — invented RAW values, not Benchmark+ output.** Consider two sets with five observations each:

| | Set A | Set B |
| --- | --- | --- |
| Recorded values | 98, 99, 100, 101, 102 | 98, 99, 100, 101, 202 |
| Mean | 100 | 120 |
| Median | 100 | 100 |
| Minimum / maximum | 98 / 102 | 98 / 202 |

The median is the same but Set B has a larger extreme and a larger mean. Reporting only the median would hide that difference. These are dimensionless illustrative numbers, not results from Core or Debug. They cannot establish a debugger overhead, a deadline miss or a physical timing unit. In a separate toy example `[0,100,100,100,100]`, the mean is 80 with the zero retained, rather than 100 after silently deleting it. The original producer's evidence and admission rules always determine how real samples are treated.

## 10. Comparative Statistics

The normal menu compares **three modes of the same family**. It never falls back to two modes. Use the same scenario parameters, profile, purpose/run count and nominal duration as closely as the underlying contracts permit. For example, the proposed S04 common setup in section 6 or S06 workload A with DEVELOPMENT/MINIMAL and the proposed one-signal ACTIVE plan. These are prospective pairings, not proof of comparable scientific units or capture. The application authenticates actual campaigns; a nominally matched plan may be refused or expose different native windows. Later local tests exercised Concise and Extended for both families using the observed campaigns in sections 6 and 8. Extended reported `PUBLISHED_CONDITIONAL_DESIGN_PREVIEW`, not scientific equivalence. The final display-only technical correction did not republish native comparative reports. Neither S04 nor S06 observed exposure constitutes a matched scientific experiment.

### Exact menu route

1. Main `16` → `7 Comparative Statistics`.
2. Select `1 S04 - Core vs Debug Idle vs Debug ACTIVE` or `2 S06 - Core vs Debug Idle vs Debug ACTIVE`.
3. Select `1 Concise - On-screen summary table` or `2 Extended - Full PDF report` (0 Back).
4. Select one listed campaign for Core, one for IDLE and one for ACTIVE in the order shown. Review the **admitted context** (purpose, profile, frequency, duration, parameters, execution context, native verdicts). Listing alone does not admit a source. Missing or invalid input stops the workflow; do not import, move or fabricate campaigns to fill a slot.
5. Confirm `Display the offline descriptive summary? [y/N]:` for Concise, or `Publish the conditional layout preview (not a qualified comparison)? [y/N]:` for the ordinary Extended menu. Answer y only if the selected context is correct. The program rechecks source identities and evidence before output.

**Concise:** displays the same numerical projection and summary rows used by Extended. A Matplotlib window is used if available; otherwise the same table is printed to the terminal. Close the window/return normally. On success `COMPARATIVE_STATUS=DISPLAYED_CONCISE_SUMMARY`. It creates **no PDF, JSON, PNG or dedicated comparative report directory**. It does not execute a simulation.

**Extended:** publishes `comparison.pdf`, `comparison.json` and `SHA256SUMS.txt` in a unique directory under `~/Benchmark Comparative Statistics Reports`. The report contains exact statistics, distributions, boxplots, parameters, diagrams and audit appendix. The ordinary menu requests the conditional design preview; expect `COMPARATIVE_STATUS=PUBLISHED_CONDITIONAL_DESIGN_PREVIEW` only upon successful publication. It prints the saved folder and requests a PDF viewer. If the viewer is missing or headless, the saved report survives. A viewer process exit does not independently verify window closure. Do not rerun a simulation merely because a viewer is unavailable. Neither format starts MARTe2. Compare Concise and Extended using the **same three campaign selections**, not different ones. See [Comparative Statistics](COMPARATIVE_STATISTICS_EN.md).

### What the numbers mean

Mean and median describe the central observed values; standard deviation and percentiles describe dispersion and the upper tail; minimum/maximum describe observed extremes, not guaranteed worst-case bounds. Histograms/boxplots/timelines describe the recorded distribution. Do not remove zeros or alter the original samples to obtain an appealing chart. Report actual sample counts and retained zeros. Physical RAW unit and common scale are **unverified**. The design-preview overlay assumes a common numeric RAW scale; the red reference assumes 1 RAW unit equals 1 microsecond. Neither assumption is established. The theoretical period `1000/FREQ` in milliseconds is not a certified deadline. SEMANTIC ACTIVE records may extend beyond nominal duration; compare configured, active/native windows and actual exposure/sample counts separately. Missing resource observations are not zeros. Do not infer matched-window timing, causal overhead, qualified deadlines, pooled cross-campaign statistics or real-time determinism from these descriptive reports. A functionally admitted campaign can retain an official scientific FAIL. The guide does not change numerical methods, admissions or plot semantics.

### A practical comparison checklist

Before selecting Comparative Statistics, make a note of each source's actual evidence. The following is a worksheet for the student's own notes; it is not a report field specification or a modification to any original evidence.

| Context to record | Core | Debug IDLE | Debug ACTIVE |
| --- | --- | --- | --- |
| Original campaign ID and producer | | | |
| Profile, purpose and requested run count | | | |
| Scenario parameters / fixed workload | | | |
| Frequency and configured duration | | | |
| Actual native window and recorded samples | | | |
| Active operation plan / window, if applicable | | | |
| Functional, semantic, integrity and closeout status | | | |
| Unit/scale and measurement eligibility | | | |

Use the same three admitted campaigns if viewing both Concise and Extended. A difference in profiles, run counts, actual exposure, signal selection, units or timing eligibility must remain visible. In the 12 December reference, the nominal period at 100 Hz is 10 ms, but neither the numeric RAW scale nor a qualified deadline follows from that number. The conditional Extended preview's common-scale assumption and red nominal reference must be described as assumptions, not as measured overhead. The Central Zoom, where present, is a presentation of the original distribution; it does not redefine or improve the underlying evidence. An exploratory ACTIVE result remains exploratory even if it is admitted for descriptive reporting.

A suitable lab write-up reports the observations, the context differences and the limitations. It does not infer a cause from a descriptive difference. If a source is absent or inadmissible, stop the comparison rather than substituting an unrelated campaign.

## 11. Results directory and repeat use

`RESULTS_ROOT` below denotes the absolute root registered during installation, not a literal environment variable that rewrites registration. The output path printed by the actual launcher is authoritative. Keep the source, installed suite, results and reports separate.

| Feature | Location / evidence |
| --- | --- |
| S01–S03-H4 IDLE | Registered root, timestamped launcher run directories; log, configuration, original validation, binary/CSV where applicable |
| S03-H4 ACTIVE | H4 evidence namespace (printed controller path, ordinarily sibling `<RESULTS_ROOT>-h4-active-evidence`); `h4_active_result.json` |
| S04 Core | `<RESULTS_ROOT>/.s04_academic_campaigns` (S04 IDs) and associated run dirs |
| S04 IDLE | `<RESULTS_ROOT>/.s04h4_standalone_v2` and associated run dirs |
| S04 ACTIVE | `<RESULTS_ROOT>/.s04h4_active_v2` and original session evidence at printed paths |
| S05 Core | Run dirs in central root; archived scenario definitions in installed `scenarios/S05_academic/scenarios/` |
| S05 IDLE | `<RESULTS_ROOT>/S05_DEBUG_IDLE`, dedicated producer archive in suite |
| S05 ACTIVE | `<RESULTS_ROOT>/S05_DEBUG_ACTIVE`, general experiment directory and `evidence/` as printed; plan, controller result, scope, result and logs |
| S06 Core | `<RESULTS_ROOT>/.s04_academic_campaigns` (S06_CORE IDs); uses S05 Core archives |
| S06 IDLE | `<RESULTS_ROOT>/S06_DEBUG_IDLE/.s06_idle_v1`, dedicated run and scenario data |
| S06 ACTIVE | `<RESULTS_ROOT>/S06_DEBUG_ACTIVE/.s06_active_r1`, sealed run evidence and producer archive |
| Statistics | Private report directories in HOME listed in sections 9–10; Concise comparative output is display only |

Hidden directories start with a dot. To locate current output without modifying it, from any directory in the same shell, `cat` reads the exact installed registration, and `ls -la` lists all entries (`-a` includes hidden names, `-l` shows metadata) in your originally selected results folder. If you changed the root using option 17, use the new absolute path instead of the old `$RESULTS` value. These commands read only; they do not prove integrity.

```bash
cat "$SUITE/common/runs_root.path"
ls -la "$RESULTS"
```

To inspect a report, use the file manager (including show hidden files) and the precise printed report path, or a terminal viewer. For a completed Extended comparative bundle, open a terminal **inside that exact report directory**, then `sha256sum --check` verifies listed report bytes and `less` displays the JSON (press q to quit); `&&` stops viewing if the digest check fails. These are read-only; the digest verifies recorded bytes, not a new native qualification.

```bash
sha256sum --check SHA256SUMS.txt &&
less comparison.json
```

Open `comparison.pdf` from the same directory in your existing PDF viewer. If it does not open, the report may still be valid; check publication and the saved file. Do not edit the JSON, PDF, manifests or original run folders.

### Option 17: change results root safely

Prefer setting a distinct empty results folder at installation; this avoids collisions and preserves all campaign bindings. If the current suite has no registered S05/S06 Debug IDLE or ACTIVE results yet, option 17 can select a new **existing absolute** directory. To create a fresh private destination from any directory in the same shell, the next line uses `mktemp -d` under your isolated workspace and prints its path using `printf`; `&&` stops after creation failure. It writes one empty folder; no existing data are modified. Use the printed absolute path, not a variable name, in the menu.

```bash
NEW_RESULTS=$(mktemp -d "$TEST_ROOT/Benchmark Results-XXXXXX") &&
printf '%s\n' "$NEW_RESULTS"
```

Choose main 17, enter the new path at `New results directory (existing absolute path):`. The gate requires a safe physical path, separate from suite, owned by your user, readable/writable/searchable and not group/other writable; keep it separate from source as well. If the destination contains older run directories, the program may offer to check their `results.sha256` files read-only; a `matching` result attests recorded bytes only, not ownership or scientific compatibility. Use an empty new folder instead. Type exact `yes` only at `Use results directory ...? Type yes:`. `Results directory updated. Previous runs were preserved.` confirms registration. The change is refused before publication when any of the four S05/S06 Debug producer registration files already exists. It can also refuse unsafe paths or changed registrations. No manual edit, symlink, deletion, migration or bypass is supported. If refused because a producer is already registered, preserve the old installation and results and use a **new isolated installation** with its own empty results root if authorized.

S04 campaigns from the old root stay there; the current selector is rooted at the new registration and may not list old campaigns. Do not expect automatically merged history or move/copy campaign data to simulate matching registration. The observed S05 IDLE collision was resolved in the test through a fresh root before an incompatible private registration was present; a later root change is not guaranteed to be allowed. Do not use option 17 as an automatic retry of a native STOP.

### Restarting

To continue in a later terminal, use the actual absolute installed launcher path printed by the installer. For example, if you know the original workspace, assign `SUITE` to its actual path (not a placeholder), then use the exact verification and launch commands in section 3. No reinstall is required for normal repeat usage on the same host. Exit 0 from the main menu, then run `--verify-only` again before another session. Do not move the installation, change a producer registration, or use sudo to overcome a path refusal. Reinstall the authenticated source ZIP separately for a new PC/account.

## 12. Interpret results and troubleshoot

| Symptom or marker | Correct interpretation and next action |
| --- | --- |
| Digest or suite integrity mismatch | Stop. Preserve archive/receipt, verify the correct release and source identity. Do not refresh hashes of changed evidence to force admission. |
| `HOST_CHECK_FULL_SUITE_STATIC_PREREQUISITES=NO` | Missing/unsupported prerequisites; installation may be intact. Review feature gates and obtain authorized system support. |
| Namespace/port/process ownership refusal | Do not use host-network fallback, sudo, arbitrary process termination or weaken checks. Preserve the refusal; ask an authorized operator to examine the environment. |
| `S05_START_BLOCKED=[Errno 17] File exists`, RC 3 | Existing private result namespace may conflict with a fresh installation. Preserve old evidence; select a fresh root only through the supported gate before private registration or use a fresh installation. Not evidence of the earlier PATH-001/PATH-002 space-quoting bug. |
| `REGISTERED_SUITE_ROOT_MISMATCH` | Evidence belongs to a different suite/registration. Analyse in its correct intact original installation/root if available. Do not edit metadata or copy it to satisfy admission. |
| RC 10 / `KNOWN_ANOMALY` / `PASS_WITH_KNOWN_SHUTDOWN_ANOMALY` | Original contract may accept data despite known shutdown anomalies (`pthread_mutex_destroy`, EventSem, RealTimeApplication double-stop). Not clean shutdown; read the actual validator. |
| `NOT_VALID_PRIORITY_NOT_APPLIED` or `NOT_QUALIFIED` | Functionality and timing eligibility differ. Do not use the data as qualified RT performance. |
| MONITOR CycleTime activation incomplete | Known debugger limitation (section 7); preserve result/plan. In a separately authorized new plan, TRACE + VALUE is the exercised selection for CycleTime. Do not claim overload, a debugger repair or automatic retry. |
| `TRACE: NOT REQUESTED` / `MONITOR: NOT REQUESTED` | Zero requested targets for that phase; not a failed observation or a PASS. `INCOMPLETE` on a requested phase remains incomplete. |
| Static semantic FAIL with FORCE | Read the applicable dynamic check and functional validation; preserve the original FAIL. `PASS_BOUNDED_TRANSITIONS` is not exact intra-cycle timing. |
| `Resource sampling: DEGRADED` | Read actual resource coverage and warnings; the sampler cap can be shorter than the native window. Not a scientific verdict. |
| `CLOSEOUT_UNVERIFIED`, `UNEXPECTED_MEMBER_IN_PRIVATE_SESSION` | STOP. Preserve evidence and contact authorized assistance. The narrow verified-zombie correction does not waive other ownership checks. Empty recorded process lists and cleared ports do not establish closeout. |
| `RESIDUAL_SESSION_TERMINATED` / native evidence NOT VERIFIED | Scoped termination is not normal CLEAN closeout. Missing finalized native evidence cannot establish scientific PASS; preserve it and do not retry automatically. |
| `NO_CAMPAIGNS` / report refused | Review actual registered producer, completed run set and validator. No analysis or PASS established by listing or returning to menu. |
| PDF/GUI viewer unavailable | Verify publication and inspect saved report; install optional viewer only through approved administration. Missing display is not a reason to run another simulation. |

Report a problem by providing the exact package filename/digest, reference host information, menu choices and parameters/profile, original final status/RC, and the smallest relevant excerpt from the original validator/controller log. Include whether evidence was preserved and whether an operation STOP occurred. Keep the complete evidence unchanged for authorized review; remove private path/user/address/credential details from any shared excerpt, not from originals. Never upload raw evidence or private materials publicly without authorization. Known issues and scientific limitations are listed in [R4 known issues](R4_KNOWN_ISSUES.md). No student/public availability statement establishes formal approval, licence clearance or real-time qualification.

### Student glossary

| Term | Meaning in this guide |
| --- | --- |
| MARTe2 | Runtime framework executing the configured application |
| DDB | Data pool / data source used in the configured workload |
| IOGAM | Function that copies configured inputs to outputs |
| Counter / Time / CycleTime | Recorded timing-related fields; interpret them under the producer's contract, not as automatically synchronized or qualified measurements |
| FileWriter | Component used to record the configured output fields to a binary file |
| Sentinel | Known reference value or vector used to check semantic correctness |
| SEED | Input that makes the generated wiring reproducible for the same configuration |
| Profile | MINIMAL, TEST or DIAGNOSTIC, where available; changes observability and output context, not certification |
| Scenario / run / campaign | Definition / one execution / group of serial executions |
| TRACE | Requested typed UDP observations; an ACK does not prove complete or same-cycle capture |
| VALUE | Requested value response; not automatically synchronized with TRACE or binary evidence |
| MONITOR | Requested periodic observations; a period request is not a certified real-time sampling period |
| FORCE / UNFORCE | Supported deliberate intervention and its removal; verification of effect and restoration is required |
| ACK | Acknowledgement of a command; not equivalent to verified effect or experiment PASS |
| Closeout | Verification of owned native-session termination and required final evidence |
| Admission | A source-specific read-only check that determines whether saved evidence can be analysed |
| RAW | Recorded numeric values whose physical unit and common scale must not be assumed |
| SEMANTIC | The applicable semantic evidence/assessment, including dynamic FORCE-aware checks where required; not a claim of matched-cycle timing |
| Measurement eligibility | Whether the contract allows a timing measurement to be treated as valid; not implied by functional or semantic PASS |
| RT qualification | Separate evidence of real-time performance; this documentation does not establish it |

## 13. Optional source companions and licences

The executable package already contains its runtime; the two source companions are for inspection and provenance only. No extra installation or build is required to run Benchmark+. The MARTe2 companion contains available source/build inputs for seven distinct base artifacts and maps them to 35 bundled ELF files (`provenance/MARTE2_SOURCE_AND_RUNTIME_MAP.json`). It omits upstream test trees, optional docs and auxiliary prebuilt tool/test libraries; read its `README.md`, `SOURCE_CHANGES.tsv` and `EXCLUDED_FILES.tsv`. It is not a complete upstream checkout or an independently reproduced historical build. The debugger companion contains original `base/marte-debug/` source/build material, `i12_patch/` loopback source patch and `provenance/MARTE_DEBUG_SOURCE_AND_RUNTIME_MAP.json`, mapping the ten bundled Debug libraries. Its 14 exclusions and historical build assumptions remain documented. The available mapping covers the 45 packaged ELF paths, not a new build certification.

If you downloaded and verified both companions in section 1, use the next commands **from the original Downloads folder**. `cd` returns there, the two `unzip -qn` commands extract quietly without overwriting into the separate Source Companions folder; `-d` sets the destination. The final two parenthesized subshells enter the exact extracted roots, verify the internal manifests using `sha256sum --check --quiet`, and return to the parent directory without changing its working directory. `&&` requires every check to succeed. This creates new source-review trees and reads their files; it executes no companion code and does not compile or install anything. Only use a fresh destination (never merge into an existing source tree).

```bash
cd "$TEST_ROOT/Downloads" &&
unzip -qn BenchmarkPlus_R4_MARTe2_RUNTIME_SOURCES_LICENSED_REVIEW.zip -d "$TEST_ROOT/Source Companions" &&
unzip -qn BenchmarkPlus_R4_MARTe_Debug_SOURCE_COMPANION_REVIEW.zip -d "$TEST_ROOT/Source Companions" &&
(cd "$TEST_ROOT/Source Companions/BenchmarkPlus_R4_MARTe2_Runtime_Sources" && sha256sum --check --quiet SHA256SUMS.txt) &&
(cd "$TEST_ROOT/Source Companions/BenchmarkPlus_R4_MARTe_Debug_Sources" && sha256sum --check --quiet SHA256SUMS.txt)
```

Read each companion's root README and provenance records. Do not execute historical build scripts or assume portable rebuild instructions; no verified independent rebuild is claimed. Benchmark+-specific original material is licensed under EUPL-1.2 to the extent of the licensor's authority; original third-party attributions and terms remain applicable. MARTe2 source notices refer to EUPL 1.1 or later. No new ownership, authorship or licence grant for MARTe Debug is implied. The maintainer reported on 28 November 2026 that redistribution authorization had been obtained. This does not constitute a new licence grant or independent legal verification. The existing [licence](../LICENSE) and [third-party notices](R4_NOTICES.md) govern the distribution; preserve third-party terms and access to the corresponding source companions. Public asset access, local functional validation, scientific/RT qualification and any formal approval are distinct matters.

---

**Further reading:** [Quick start](R4_STUDENT_QUICKSTART.md) · [Requirements](R4_REQUIREMENTS.md) · [Installer manual](R4_INSTALLER_MANUAL.md) · [Statistics](STATISTICS_IN_MENU.md) · [Comparative Statistics](COMPARATIVE_STATISTICS_EN.md) · [Known issues](R4_KNOWN_ISSUES.md) · [Notices](R4_NOTICES.md) · [S06 Core details](../scenarios/S06_core/README.md). Historical integration notes and the packaged S05 quick starts (including the S05 reuse copy inside S06) describe their own checkpoints and can contain obsolete consent or closeout wording; the current guide governs the ordinary student route. In particular S05 uses 1 then explicit y, while S06 retains Start benchmark? with its own gates. The S04 Core, S05 Core and S06 Core module READMEs are authenticated historical references preserved byte-for-byte: ignore the old S04 option 6/7 and S06 option 11 numbering there. The current main menu uses 7/8/9 for S04 and 10/11/12 for S05, and 13/14/15 for S06. Their development and release-status wording describes historical checkpoints, not current publication or formal clearance. If a native gate disagrees with a tutorial expectation, the gate wins.
