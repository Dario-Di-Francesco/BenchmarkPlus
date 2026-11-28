# S06 Core — Student Guide (development candidate)

**Status:** locally validated on Ubuntu 22.04; not yet an approved student/public release. This guide describes the S06 module itself, not changes to the Benchmark+ installer or main menu.

## Where to start

On a packaged build that includes the S06 menu entry, choose **S06 Core** in the suite's main menu, then use the four S06 choices below. The S06 submenu's **Exit** option is **4**; the suite's parent menu uses **0**. If menu wiring is not present, use the installer owner's authorized launcher with the matching S04/S05 runtime environment. A bare invocation of `s06.py` without that environment is not a supported student installation method. Do not copy a tested installation from another person's computer.

## What S06 does

S06 runs an **unchanged, archived S05 scenario** repeatedly using the existing S04 serial orchestrator and analyzer. S05 remains responsible for scenario generation, each individual MARTe2 execution and independent scientific validation. S06 does not perform parameter sweeps, parallel execution or automatic retries.

## Standalone S06 menu

| Menu choice | Meaning |
| --- | --- |
| 1 — Create scenario | Call the original S05 generator to create a new immutable scenario archive. |
| 2 — Run simulation | Select and verify an archived S05 scenario, then select a purpose and a profile. |
| 3 — Help | Explain the module's workflow and limitations. |
| 4 — Exit | Close the S06 menu; no data are deleted. |

In **Run simulation**, first choose an available archived scenario and confirm its parameters. Then choose one of:

| Purpose | Number of sequential runs |
| --- | --- |
| DEVELOPMENT | Exactly 3 |
| ACCEPTANCE | Exactly 10 |
| AD_HOC_TEST | A user-entered positive integer; no explicit upper bound is enforced by the current menu. |

Select one profile — **MINIMAL**, **TEST** or **DIAGNOSTIC** — and review the immutable source configuration SHA-256 and duration before confirming the campaign. The same verified scenario and selected profile are used in every run. Choose **Back** or answer **n** at a confirmation to cancel before launch; **y** authorizes real MARTe2 executions and new evidence files. Creating a new scenario starts the existing S05 generator and is separate from choosing an already archived scenario. **ACCEPTANCE is a campaign preset, not release approval.**

## What is preserved

Each campaign is written under the **locally registered results directory**. It records separate run evidence, configuration digests and validation outcomes, together with the S04 campaign analysis, integrity manifest, archive and final lifecycle status. The S06 menu reports `S06_ORCHESTRATOR_RC`. A zero orchestration result is not, by itself, proof of a clean MARTe2 shutdown or real-time qualification: inspect the individual scientific verdicts and campaign report.

An attributed scientific FAIL must remain visible in the campaign outcome. Operational errors or evidence/provenance inconsistencies stop the campaign, retaining the available evidence. Do not automatically rerun or delete incomplete campaigns.

## Reading the outcome and troubleshooting

- `S06_ORCHESTRATOR_RC=0` means the orchestration workflow completed; verify the **scientific**, **repeatability**, **integrity**, and **lifecycle** verdicts separately. Do not interpret it as proof of a clean MARTe2 exit.
- A scientific FAIL is not equivalent to a corrupt or missing archive; preserve the run's original validator and analyzer results.
- `S06_ORCHESTRATOR_RC=20`, `UNEXPECTED_SUITE_FILE`, an unexpected runtime error, or an incomplete campaign means **stop and preserve the files**. Do not retry automatically, modify an installed script, remove `__pycache__` files, or bypass SHA verification. Ask the module or installer owner to review the evidence.
- A known MARTe2 shutdown anomaly may coexist with valid samples and scientific PASS; a clean shutdown and qualified real-time measurements are **not** established.
- Avoid setting an excessively large AD_HOC_TEST count: this version does **not** enforce a separate maximum. The student is responsible for checking available space and obtaining permission for the requested campaign size.

## Supported environment and dependencies

S06 requires the **matching** S04/S05 modules, common runner and bundled MARTe2 components delivered with the authenticated candidate. The S06 entry point resolves its S04 and S05 siblings relative to its own location; it does not contain the developer's HOME path. Results directories are registered by the installer on **each student PC**; copying an already-installed tree to another PC is unsupported.

The current candidate requires a physical, user-owned, symlink-free and **ASCII-only** path for the extraction folder, installation prefix, results root and full physical HOME path. Supported path components are documented in `docs/R4_REQUIREMENTS.md`. Students with non-ASCII HOME paths are not supported by this candidate, even when the hardware meets the other stated requirements. Do not bypass this path rule or the suite integrity checks.

The S06 child-execution branch must preserve `PYTHONDONTWRITEBYTECODE=1` so Python's bytecode cache does not create unexpected files in the installed suite. The installer must keep all pinned S04/S05/shared file versions consistent; the S06 script is **not** a stand-alone drop-in file.

## Verified results and limitations

The development candidate was exercised on one Ubuntu 22.04 host (according to the recorded local terminal outputs): **DEVELOPMENT 3/3 (MINIMAL), ACCEPTANCE 10/10 (TEST), AD_HOC_TEST 3/3 (TEST)**; all 16 observed runs passed scientific validation, campaign repeatability and evidence verification in the observed local records. A post-DEVELOPMENT suite-integrity check and a later post-campaign integrity check passed. No clean second-host installation or execution is certified by these records.

The known MARTe2 shutdown anomaly remains. `FUNCTIONAL_STATUS=PASS` and `SEMANTIC_STATUS=PASS` do **not** mean the MARTe2 process stopped cleanly; **real-time measurement remains NOT_QUALIFIED**. Exceptional abort paths and an upper limit for custom run counts have not been fully qualified.

Redistribution permission and corresponding runtime sources remain unresolved in `docs/R4_NOTICES.md`. The bundled runtime also retains build-source diagnostic strings from the development computer; these are **not** ELF loader RPATH/RUNPATH dependencies but require runtime-owner review before unrestricted distribution.

**Release status:** `STUDENT_RELEASE_APPROVED=NO`. For integration, use the separately provided S06 installer interface contract and the exact verified candidate digest.

## S05 Core student-readable scenario names (local integration)

New S05 scenarios are saved as `S05_CORE_N3_M2_P2_SEED222_C1000_F333_D2_211120261345` (DDMMYYYYHHMM local creation time). The seven actual inputs are always shown. If created again in the same minute, a suffix such as `_01` prevents overwrites. Historical `S05_` hash-named archives remain accessible and are not renamed; the original internal digest continues to identify reproducible scientific parameters. S06 uses the same verified S05 archives.
