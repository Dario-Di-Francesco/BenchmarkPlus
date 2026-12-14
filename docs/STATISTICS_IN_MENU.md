# Statistics in Benchmark+ — local Core, Debug IDLE and Debug ACTIVE

For the complete current student workflow see [Complete student user guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md). Later local integrated S04/S06 tests exercised all six sources and both comparative formats. Earlier observations retain their original scope; the final display-only correction did not rerun native campaigns or republish comparative reports. Admission requires exact authenticated local producer evidence.

Select **16) Statistics**, then **1) S04 Core**, **2) S04 MARTe Debug Idle**,
**3) S04 MARTe Debug ACTIVE**, **4) S06 Core**, **5) S06 MARTe Debug Idle** or **6) S06 MARTe Debug ACTIVE**. Select **7) Comparative Statistics** for a three-mode comparison. S04 and S06 Core Statistics
read their locally registered campaign results. S06 Debug IDLE Statistics
automatically locates the separate S05 Debug IDLE producer installed with
Benchmark+ (Statistics option **5**), not an arbitrary external/private path.
The installer-selected central results root also anchors the externally
registered S06 Debug IDLE producer. Main-menu option **17** can change the
central results root only before any S05/S06 Debug IDLE or ACTIVE producer
has registered its own external results directory. Each branch
retains its own admission, reporting, explicit consent and return-to-menu
contract. No campaign is accepted simply because it is listed.

The detailed S04 Core/H4 Debug Idle behavior below is historical to those
branches. It must not be interpreted as a description of the distinct S06
Core or S06 Debug IDLE Statistics algorithms.

Debug Idle accepts only **S04-H4 Standalone V2** campaigns (old IDs and new
`S04_DEBUG_IDLE_YYYYMMDDThhmmssZ_DURATIONXCOUNT_PROFILE_HEX8` IDs) whose `campaign.json`
records that same physical registered results root and installed suite. It never
searches arbitrary historical/Golden/REAL/CODAC directories. Campaigns must be
finished and unchanged. **Listing is not validation**: after confirmation,
Statistics invokes the pinned H4 V2 native validator (scientific checks unchanged;
new IDs are additionally checked against recorded duration, count and profile), verifies the
selected BINs, and revalidates all native evidence before report publication.
Incomplete, changed, foreign, or malformed campaigns fail closed. Reports are
stored outside the source, under `~/Benchmark Statistics Reports Debug Idle`
(private directory, unique filenames). Original campaign inputs are never
written, cleaned up or repaired by Statistics.

Core also lists new IDs of the form
`S04_CORE_YYYYMMDDThhmmssZ_DURATIONXCOUNT_PROFILE_HEX8` alongside historical
`S04_...` names. The duration and count identify the *requested* scope,
not a claim that all runs passed. Purpose (DEVELOPMENT, ACCEPTANCE or
AD_HOC_TEST) is retained in campaign metadata. Neither scenario renames old
campaign directories.

Single-source and comparative outputs use the following private locations.

| Statistics entry | Report location |
| --- | --- |
| 1 S04 Core, 3 S04 Debug ACTIVE, 6 S06 Debug ACTIVE | `~/Benchmark Statistics Reports P4` |
| 2 S04 Debug IDLE | `~/Benchmark Statistics Reports Debug Idle` |
| 4 S06 Core | `~/Benchmark Statistics Reports S06` |
| 5 S06 Debug IDLE | `~/Benchmark Statistics Reports S06 Debug Idle` |
| 7 Comparative Extended | `~/Benchmark Comparative Statistics Reports` |
| 7 Comparative Concise | On-screen or terminal table |

S04 Debug Idle scientific computations use the same descriptive methods as
the previous H4 integration. The report identifies
`LOCAL_REGISTERED_READ_ONLY` input and no longer claims a private copied root.

Optional `STATISTICS_H4_PYTHON` chooses an existing compatible Python. For
visual charts, NumPy/Matplotlib and a graphical backend must be installed. The
Debug Idle four-panel PDF previews additionally use `/usr/bin/pdftotext`,
`/usr/bin/pdftoppm` and `/usr/bin/xdg-open` where available. Mode 3 generates
PDF and requests the desktop viewer; a request is not a proof that it opened.

**Limitations:** This student-oriented local flow deliberately does not admit
imported/historical campaigns, which retain separate governance. No hostile
same-UID concurrent writer is assumed; unexpected ordinary changes are checked
at the file and native-validator layers. Raw timing units remain UNKNOWN and
real-time measurements NOT QUALIFIED. Known shutdown anomalies and unresolved formal redistribution conditions remain. This guide does not establish public-release clearance or RT qualification.

The installer deploys both Statistics implementations as part of the same
authenticated suite; no separate Statistics installation or configuration is
needed. Use the quoted launcher with `--check-host` from the [quick start](R4_STUDENT_QUICKSTART.md) to check prerequisites, including
NumPy/Matplotlib for charts/PDFs and an optional desktop viewer. The host
check installs nothing and does not qualify real-time performance.

## S06 Debug IDLE and later R2 supplements

Statistics option 5 is connected to the authenticated
S06 Debug IDLE R0.4.1 producer in the installed prefix and reads the
separately registered external results directory. Campaign
publication and native S05 scientific evidence remain governed by that original
producer and validator. The separately identified dynamic context/diagram R2
Statistics supplement was **not** included because its authenticated source
archive was unavailable during this integration. Do not claim its new R2
functions until it is provided, independently reviewed and qualified.

## Option 3 — S04 MARTe Debug ACTIVE (R2.3-style integration)

This Statistics entry is separate from the main menu **9)**
S04 Debug ACTIVE campaign producer. The entry dynamically lists actual
`S04_DEBUG_ACTIVE_YYYYMMDDThhmmssZ_HEX10` campaign directories located
under the locally registered results root in `.s04h4_active_v2`.
**Listing is not acceptance.** Selecting a campaign re-runs the unmodified,
SHA-pinned R4.2-B native validator; the program refuses synthetic, incomplete,
foreign, changed or inconsistent input and compares genuine FileWriter BIN/CSV
records field by field. No historical RAW fixture is installed or used for
admitting new local student campaigns.

**R4.2 S04 ACTIVE Statistics:** a valid plan without FORCE does not produce `h4_i12_force_result.json`. The adapter requires consistency with the saved plan and native verdict, and rejects unexpected FORCE evidence; it reads baseline MONITOR/TRACE/closeout results and shows restoration as `NOT_REQUESTED`. For a FORCE plan, the original FORCE evidence remains mandatory and verified. Do not create a dummy journal, move a campaign or weaken an admission gate. Produce and analyse campaigns using their matching registered installation. The same admission applies when these S04 ACTIVE results are used by Comparative Statistics.

The three original Statistics modes are preserved:

1. **One run — JSON + four-panel charts**, including a descriptive raw timeline.
2. **Whole campaign — JSON + four-panel charts** for all eligible runs.
3. **Whole campaign — JSON + PDF** using the existing R5.2 Statistics maths,
   four-panel charts and pagination. After successful PDF generation, a local
   direct PDF viewer is opened where available, and the menu waits for its
   process to exit before listing saved campaigns again. The viewer's process
   exit is not proof of a particular desktop window closing; where only
   `xdg-open` is available, the program merely requests display and returns
   without claiming a verified window lifecycle. Headless hosts keep the PDF.

Reports are written to private, non-overlapping unique subfolders of
`~/Benchmark Statistics Reports P4`, never into original campaigns or the
installed suite. Runtime status is **H4_ACTIVE_PASS functional only**, the
original H4 scientific diagnostic is preserved (including `NO_PASS`), campaign
scientific PASS is **NOT_CLAIMED**, RT is **NOT QUALIFIED**, SAME_CYCLE is
**NOT_VERIFIED**, and raw CycleTime UINT32 physical units remain **UNKNOWN**.
Zeros are retained. There is no execution of MARTe2 or FORCE from Statistics.

The integrated route requires Ubuntu 22.04.5 amd64, Python 3.10+, and
NumPy/Matplotlib for chart/PDF modes; a compatible graphical desktop and PDF
viewer are optional. Later local S04 ACTIVE Statistics was exercised; the exact current producer pin is required. Earlier R4 campaigns remain in their corresponding installations, not migrated into the current one. No blanket compatibility, formal or real-time release approval is implied.

## Statistics selector outcomes and safe automation (current candidate)

The current route is **main menu 16**, then **1 S04 Core; 2 S04 Debug
IDLE; 3 S04 Debug ACTIVE; 4 S06 Core; 5 S06 Debug IDLE; 6 S06 Debug ACTIVE; 7 Comparative Statistics; 0 Back**.

The parent selector prints `STATISTICS_SELECTION_STATUS` and returns the
operational child return code when a child actually fails. The main
Benchmark+ menu remains open and prints `STATISTICS_PARENT_CHILD_RC` and
`STATISTICS_PARENT_STATUS`. `CANCELLED` (selection 0) means no analysis was
launched; `NO_CAMPAIGNS` can mean the expected S06 Debug IDLE or ACTIVE input is missing;
`CHILD_ERROR` means a child reported a failure or was refused. A value
`RETURNED_RESULT_NOT_SCIENTIFIC_PASS` is **not** a scientific PASS:
some older child menus return zero when no campaign was selected or when
an internal analysis did not complete. Only the original evidence validator,
report receipt and native result status can establish a functional or
scientific outcome. No underlying Statistics engine or verifier was changed.

S04 Debug ACTIVE mode 3 publishes a PDF and requests a viewer where one is
available. When a supported directly launched viewer remains attached,
return can follow viewer process exit. A generic `xdg-open` request may
return before the PDF window is closed; this **cannot** guarantee the same
wait behavior on every desktop. The PDF location is shown even when no
viewer opens. Viewer behavior on other desktops is not qualified.

All report destinations must remain separate from the installed suite and
original evidence directories. Do not move S05/S06 producer installations or external results after
their paths have been registered. Central option 17 refuses subsequent
results-root changes rather than silently migrating those paths.

## Option 6 — S06 MARTe Debug ACTIVE (R1.2 integration)

Reads the authenticated integrated SEMANTIC R1.2.0 producer and its registered external
`S06_DEBUG_ACTIVE/.s06_active_r1` campaigns; lists names before admission. Both registration
records and producer pins are checked. Reports and caches remain outside the suite and
registered results tree, under `~/Benchmark Statistics Reports P4`. Three existing modes
(one run JSON/charts, campaign JSON/charts, campaign JSON/PDF) are retained. A direct
viewer process is awaited where available; headless hosts retain the PDF. No MARTe2 or
FORCE is executed. Original S05 verdicts and distinct S06 functional classifications
remain unchanged; measurement eligibility NO, timing not qualified. Later local S06 ACTIVE Statistics admitted three exploratory runs, 31,490 ACTIVE samples, three known shutdown anomalies and zero official S05 passes. Specific historical campaign readmission was also checked offline; other campaigns still require admission. Original static FAIL and bounded dynamic PASS are
reported separately; historical evidence retains its original bindings.


## Option 7 — Comparative Statistics (R2.5.1 integration)

Choose S04 or S06, then **Concise** for the summary table or **Extended** for
the PDF/JSON bundle. Both formats use the same authenticated campaigns, native
admission and complete per-campaign sample pools. Neither starts a simulation.
Concise shows the table in an interactive Matplotlib window when available, or
in the terminal. Extended saves the complete report and requests the PDF viewer
on a supported desktop. See [Comparative Statistics](COMPARATIVE_STATISTICS_EN.md).
