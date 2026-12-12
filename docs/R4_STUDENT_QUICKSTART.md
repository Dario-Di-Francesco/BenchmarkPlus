# Benchmark+ — Student quick start (R4 Licensed, consolidated technical revision)

**Start with the [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md)** for downloads, exact command explanations, and every scenario. This supplementary quick start describes authorized local academic use, not formal release or RT qualification.
It targets Ubuntu 22.04.5 LTS x86-64/amd64. Read `R4_REQUIREMENTS.md` for the
full host prerequisites. The archive includes MARTe2 and Statistics, but
**NumPy/Matplotlib and the optional PDF viewer are supplied by the PC**, not
by the installer.

## Install once per computer

1. Verify the original distribution ZIP against its separately provided SHA-256
   and extract to a new, physical folder. The supported F02 path policy is
   described in `R4_REQUIREMENTS.md`.
2. Open a terminal in the extracted `benchmark-plus-r4` folder. Read-only source
   verification: `sha256sum --check SHA256SUMS.txt`.
3. Run `bash ./install.sh` from that same folder. You may also select a fresh
   prefix with `--prefix "ABSOLUTE_PATH"`. By default the installer uses
   `~/Benchmark Suite` and `~/Benchmark Results`. The installer authenticates its source,
   proposes a user-owned results directory; explicitly enter a distinct new empty results path for this installation, review all destinations, then provide
   the exact word `yes`. **It never overwrites an existing populated prefix.**
4. The installer automatically checks reference OS/architecture, required tools,
   installed NumPy/Matplotlib, bundled ELF library lookup, and optional PDF
   viewer availability. It neither installs missing packages nor opens a network.
   Read any `HOST_CHECK_*` warnings before using affected capabilities.
5. At the end, choose `y` to open Benchmark+ immediately, or press Enter to
   leave the installation complete and start it later using the exact path
   printed for `run-benchmark.sh`. Opening the menu never starts MARTe2 itself.

For example, from the authenticated extracted source, `bash` runs the installer and `--prefix` sets a fresh user-owned destination. This writes an installation only after consent; never use an existing populated prefix. The complete guide explains how to prepare separate empty results and enter the actual absolute path at the prompt:

```bash
bash ./install.sh --prefix "$HOME/Benchmark Suite Student"
```

After installation, from any directory, the first quoted launcher with `--verify-only` checks suite integrity without MARTe2; the second with `--check-host` checks prerequisites without installing software or starting MARTe2; the third opens the main menu, not a simulation. Replace the prefix with the actual installed destination. Stop on integrity or relevant feature-check failure before the next command. Simulations later need their own confirmation:

```bash
"$HOME/Benchmark Suite Student/run-benchmark.sh" --verify-only
"$HOME/Benchmark Suite Student/run-benchmark.sh" --check-host
"$HOME/Benchmark Suite Student/run-benchmark.sh"
```

`--verify-only` verifies the installed files without MARTe2; `--check-host`
rechecks prerequisites after system packages are updated; the third command
opens the menu. Scripts automatically use the installed suite location and the
locally registered results directory. No edits to Python files, shell scripts,
external MARTe paths, or Statistics configuration are needed.

**Important:** the prebuilt suite is currently tested against Ubuntu 22.04
amd64 and F02 ASCII paths. Paths containing non-ASCII characters (including a
non-ASCII home directory) are not supported by the preserved scenario and
validator code. Do not bypass safety checks or create symbolic-link aliases to
work around this limit. See `R4_REQUIREMENTS.md`.

## Benchmark+ menu

| Selection | Function |
| --- | --- |
| 1 / 2 / 3 | S01 / S02 / S03 |
| 4 | S03-H3 |
| 5 | S03-H4 DEBUG_IDLE |
| 6 | S03-H4 MARTe Debug ACTIVE R4.2-B — isolated single session (DEV) |
| 7 | S04 Core |
| 8 | S04 MARTe Debug Idle V2.1.1 |
| **9** | **S04 MARTe Debug ACTIVE — isolated campaigns (DEV)** |
| **10** | **S05 Core — generate and run a single academic scenario** |
| **11** | **S05 MARTe Debug IDLE R1.2.1 — independent standalone (DEV)** |
| 12 | S05 MARTe Debug ACTIVE (experimental) |
| 13 | S06 Core |
| 14 | S06 MARTe Debug IDLE |
| 15 | S06 MARTe Debug ACTIVE (private DEV) |
| 16 | Statistics — six single-source entries and Comparative Statistics |
| 17 | Change registered results directory |
| 0 | Exit |

A simulation does not begin until its independent confirmation. S04 Core and IDLE purposes:
DEVELOPMENT (3 runs, 8 seconds), ACCEPTANCE (10 runs, 8 seconds) and AD_HOC_TEST
(explicit positive run count and duration). The word **ACCEPTANCE** is only a
menu preset, not an independent scientific or release authorization. Core and IDLE support MINIMAL/TEST/DIAGNOSTIC; H4 ACTIVE uses MINIMAL/TEST with a separately selected duration and different purpose numbering in option 9. See the complete guide. Use `0` to exit the main menu.

## Choose the right feature — short student guide

- **S01–S03 (1–3):** Learn the basic timing, file recording and signal checks.
- **S03-H3 and S03-H4 (4–6):** Explore execution profiles and Debug IDLE/ACTIVE.
  S03-H4 ACTIVE reuses the S04 R4.2-B controller in a mandatory unprivileged
  network namespace. One integrated session passed locally on 7 December;
  do not mistake a VALUE-only PASS for FORCE validation.
- **S04 Core / Debug IDLE / Debug ACTIVE (7–9):** Run a batch of the same
  benchmark, using either Core, passive Debug or isolated interactive Debug.
  The S04 ACTIVE launch requires a permitted, unprivileged network namespace.
- **S05 Core / Debug IDLE (10–11):** Create **one parameterized scenario**
  with N, M, P, SEED, frequency, duration and constant value. S05 IDLE has
  its **own** authenticated runtime and does not share data with S06 IDLE.
- **S06 Core / Debug IDLE (13–14):** Repeat an S05-derived scenario in a
  multi-run campaign. The S06 IDLE producer is independently pinned.
- **Statistics (16):** Analyze existing, eligible campaigns. Use the
  submenu **1 S04 Core; 2 S04 Debug IDLE; 3 S04 Debug ACTIVE; 4 S06 Core;
  5 S06 Debug IDLE; 6 S06 Debug ACTIVE; 7 Comparative Statistics; 0 Back**. Statistics cannot create missing campaigns.
- **Change results directory (17):** Choose the central results directory
  before any S05/S06 Debug IDLE or ACTIVE producer registers its own results.
  Existing results and archives stay at their original paths.
- **Exit (0):** Leave the main menu. The legacy S06 submenus still use
  **4) Exit**; their code and lifecycle contract remain unchanged.

### Profile and result glossary

| Term | Student-friendly meaning |
| --- | --- |
| MINIMAL | Small, low-overhead benchmark output; not an RT certification |
| TEST | Additional checks or recorded data for testing |
| DIAGNOSTIC | More detail for investigating behavior; shutdown warnings are possible |
| AD_HOC_TEST | An explicitly selected number of runs |
| DEVELOPMENT | A preset three-run campaign |
| ACCEPTANCE | A preset ten-run campaign; **not** acceptance of a student release |
| PASS / H4_ACTIVE_PASS | Positive verdict for the specifically validated contract only |
| FAIL / NO_PASS | A contract was not met; review the actual verifier and logs |
| CANCELLED | The student returned before the operation; **not a PASS** |
| NOT_QUALIFIED | No verified real-time performance conclusion |

### Where your work is stored

| Feature | Where to look |
| --- | --- |
| S04 Core | Central registered results root: `.s04_academic_campaigns/` |
| S04 Debug IDLE | Central registered results root: `.s04h4_standalone_v2/` |
| S04 Debug ACTIVE | Central registered results root: `.s04h4_active_v2/` |
| S05 Core (10) | Runs in the central results directory. Scenario archives in installed `scenarios/S05_academic/scenarios/` |
| S05 Debug IDLE (11) | External `<RESULTS_ROOT>/S05_DEBUG_IDLE/` |
| S05 Debug ACTIVE (12) | External `<RESULTS_ROOT>/S05_DEBUG_ACTIVE/` |
| S06 Core (13) | Central results directory: `.s04_academic_campaigns/` |
| S06 Debug IDLE (14) | External `<RESULTS_ROOT>/S06_DEBUG_IDLE/`, with campaigns in `.s06_idle_v1/` |
| S06 Debug ACTIVE (15) | External `<RESULTS_ROOT>/S06_DEBUG_ACTIVE/`, with campaigns in `.s06_active_r1/` |
| Statistics (16) | Separate private report directories in HOME. Comparative Concise displays only. |

`<RESULTS_ROOT>` is the central results directory registered at installation.
S05 Core and S05 Debug routes support descriptive scenario names. Supported
legacy `S05_<hash12>` names retain their original identifiers. S04 campaign folders include timestamp and profile, while S06
campaign names also identify their S05 scenario and purpose. See
`STATISTICS_IN_MENU.md` for report details. Never edit or move authenticated
campaign files; reinstall the **source ZIP** separately on another computer.

Before using S04 ACTIVE or PDFs, run the quoted launcher with `--check-host` as shown above and
review **feature-specific readiness**. A failed host check can mean the
installation is intact but one or more required OS capabilities are missing.
The optional PDF viewer is not guaranteed to keep the menu waiting until its
window closes; PDF creation and viewer behavior are separate checks.

## Use S06 Core (option 13)

Option **13** opens the autonomous S06 menu with **1) Create scenario**, **2) Run simulation**, **3) Help**, and **4) Exit**. Select an archived S05 scenario, verify its parameters, then choose **DEVELOPMENT (3 serial runs)**, **ACCEPTANCE (10)** or **AD_HOC_TEST (positive custom run count)**, followed by one of MINIMAL/TEST/DIAGNOSTIC. Each run uses the same unchanged scenario and profile; confirm explicitly before any execution. Enter **4** to exit the S06 submenu; the general Benchmark+ menu uses **0** for exit.

S06 reuses the version-pinned S04 orchestrator and analyzer together with S05's scientific runner and validator. Campaign results are recorded under the student's locally registered results root; shutdown anomalies are retained separately from scientific outcomes. The historical DEV candidate had local evidence for 16 S06 runs. The 7 December R4 Licensed DEVELOPMENT/MINIMAL campaign recorded 3/3 scientific PASS with three known shutdown anomalies, repeatability and integrity PASS, RT not qualified. Read the included S06 guide and the complete guide for parameters and precise markers.

## Use S06 MARTe Debug IDLE (option 14)

Option **14** opens the authenticated, separate S06 Debug IDLE R0.4.1
student menu (Create scenario / Run simulation / Help / Exit). Its S05 Debug
IDLE producer, dedicated MARTe2 runtime, verifier and original campaign engine
remain separately authenticated from S06 Core. An explicit confirmation is
required for native execution. Its authenticated scenario definitions stay in the installed S06
bundle; run/campaign data are redirected to the registered external results
root. Choose the results directory before registering an IDLE producer. For authenticated access and
scientific limitations, see `S06_DEBUG_IDLE_R041_INTEGRATION.md`.

## Analyze with Statistics (option 16)

For a three-mode comparison, choose **7**, select **S04** or **S06**, then
choose **Concise** for a summary on screen or in the terminal, or **Extended**
for the PDF/JSON bundle. Both require an admitted campaign for every mode.
See [Comparative Statistics](COMPARATIVE_STATISTICS_EN.md). The steps below
cover single-source Statistics.

1. Enter **16**. Select **1) S04 Core**, **2) S04 MARTe Debug Idle**,
   **3) S04 MARTe Debug ACTIVE**, **4) S06 Core**, **5) S06 MARTe Debug Idle**, **6) S06 MARTe Debug ACTIVE**,
   or **0) Back**. Use **7) Comparative Statistics** for the separate
   comparison workflow above.
   The original Core path is unchanged, including its informational
   NumPy/Matplotlib dependency checks; missing imports never install anything.
2. Choose a completed local campaign. S04 and S06 Core use their central
   registration. S06 Debug IDLE and ACTIVE each use the separately authenticated
   external results registration of their installed producer. New
   names include scenario, UTC start time, seconds per run, run count, and
   profile: `S04_CORE_20261119T075507Z_8X3_TEST_7ff86ec7` or
   `S04_DEBUG_IDLE_20261119T075600Z_8X10_TEST_e5a44728`.
   `8X3` means three runs of eight seconds each. The purpose (DEVELOPMENT,
   ACCEPTANCE, AD_HOC_TEST) is recorded in metadata, not in the name.
   Previously created campaign folders retain their original names.

   S04 Core and S04 Debug Idle campaigns appear after their execution, without
   private copies or any environment configuration. Debug Idle accepts only
   Standalone V2 campaigns recorded for this installation, and its native
   validator decides admission after confirmation. Imported/historical data are
   excluded from this student workflow. S06 Core and S06 Debug IDLE retain
   their own independently authenticated scientific admissions. Optionally set `STATISTICS_H4_PYTHON`
   for an existing Python interpreter with Statistics dependencies.
3. Choose `1` for one RUN (JSON and chart when supported), `2` for a whole
   CAMPAIGN (JSON and chart when supported), or **`3` for a whole CAMPAIGN
   (JSON + PDF)**. Confirm with `y`, or cancel with `0`/`n`.
4. Report locations depend on the selected source. See
   [Statistics in Benchmark+](STATISTICS_IN_MENU.md) for the report directories.
   In S04 Debug Idle mode 2, if Poppler, desktop and TTY are available, the
   unmodified H4 PDF supplies one campaign image and one run image at a time;
   close the image and press Enter before selecting another run. In mode 3 a
   successful PDF can request opening through `/usr/bin/xdg-open`.
5. Benchmark+ returns to its menu regardless of the Statistics CLI outcome;
   check the actual `STATISTICS_CLI_RC` and PDF status in the output.

NumPy and Matplotlib are required for charts and PDFs, but are **not installed
by this candidate**. Debug Idle chart previews optionally require Poppler
(`pdftotext`, `pdftoppm`), `xdg-open`, desktop and an interactive terminal. The preflight is only an import check, not full machine
qualification. JSON-only analysis can use Python's standard library.

## Safety and scope

The results directory must be physically separate from the extracted source and
installation. Option 17 can register an existing safe folder for central
Core/S04 results; it does not migrate
or modify old runs. Do not edit the registration file manually.

Known MARTe2 `pthread_mutex_destroy`/EventSem/RealTimeApplication shutdown
warnings remain open. A successful functional analysis does **not** certify
real-time performance. No REAL/CODAC/Golden target is involved or authorized.
GitHub access was observed on 7 December; Gitea access and formal redistribution/licensing clearance are separate. Clean-machine and real-time qualification remain open.

## S05 Core student-readable scenario names (local integration)

New S05 scenarios are saved as `S05_CORE_N3_M2_P2_SEED222_C1000_F333_D2_211120261345` (DDMMYYYYHHMM local creation time). The seven actual inputs are always shown. If created again in the same minute, a suffix such as `_01` prevents overwrites. Historical `S05_` hash-named archives remain accessible and are not renamed; the original internal digest continues to identify reproducible scientific parameters. S06 uses the same verified S05 archives.

## Use S05 MARTe Debug IDLE (option 11)

Choose **11** from the main Benchmark+ menu. The authenticated standalone S05
menu offers **1) Create S05 scenario**, **2) Run S05 scenario**,
**3) S05 help** and **0) Exit**. Creating a scenario uses the seven parameters
N, M, P, SEED, FREQ, DURATION and CONST_VALUE, and requires confirmation.
Running a scenario requires a separate explicit confirmation and a profile:
MINIMAL, TEST or DIAGNOSTIC. The original R1.2.1 validator evaluates every
run; an exit code by itself does not prove scientific success.

This is **not** S05 Core (option 10) and **not** S06 Debug IDLE (option 14).
S05 R1.2.1 uses a private bundled runtime and writes to its own external `S05_DEBUG_IDLE` directory under the registered central results root. Option 17 refuses changes after private results registration. Do not relocate the installed suite after the
first use. Use the original menu for help and inspect
`docs/S05_DEBUG_IDLE_R121_INTEGRATION.md` for host restrictions and evidence
limits. R1.2.1 DIAGNOSTIC has a previous standalone Ubuntu scientific PASS,
with a known shutdown anomaly. The 7 December integrated DIAGNOSTIC run also passed data verification with a known shutdown anomaly after an existing results namespace collision was resolved with a fresh root. MINIMAL/TEST are not demonstrated by this new observation. Real-time performance is NOT QUALIFIED.

For option **16 → 3**, the three original modes (one run/whole campaign JSON
plus charts, or whole campaign JSON plus PDF), native R4.2-B authentication,
RAW BIN/CSV checks and desktop viewer limits are documented in
`STATISTICS_IN_MENU.md`. Later local integrated tests exercised all six sources and both comparative formats; the 7 December logs alone did not establish those tests. No measurement eligibility or RT qualification.

## S06 MARTe Debug ACTIVE (15)

Exploratory SEMANTIC route, original four-option console. Results are external under `S06_DEBUG_ACTIVE`. See the [complete guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) and `S06_DEBUG_ACTIVE_R13_INTEGRATION.md`. The later local S06 ACTIVE campaign accepted three of three exploratory runs with zero official S05 passes and three known shutdown anomalies; see the exact example in the complete guide. CycleTime MONITOR remains a known debugger limitation: choose TRACE + VALUE on CycleTime in that exercised plan. The targeted owned-zombie closeout correction does not waive ownership or evidence checks. S06 retains `Start benchmark? [y/N]:`.

## Current ordinary S05 Debug ACTIVE (option 12)

After the plan review select `1` for technical checks, `p` to prepare offline or `0` to cancel. Only explicit `y` at `Start simulation? [y/N]:` after checks authorizes one local run. Historical restricted routes retain separate confirmations. Read the complete guide for the CycleTime limitation, applicable FORCE-aware validation, `NOT REQUESTED` versus `INCOMPLETE`, resource coverage and STOP/closeout rules. Do not retry automatically.
