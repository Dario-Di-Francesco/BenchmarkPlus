# S05 Academic — Student Module

S05 creates reproducible, parameterized MARTe2 Core copy-workload scenarios.
It uses **MARTe2 Core and MARTe2 Components v1.10.4**, without MARTe Debug.

## What is included

- `s05.py`: scenario creation, immutable archive verification, S05 student submenu, and one-run interface.
- `validate_s05_binary.py`: S05 variable-width binary validator (unchanged from the tested V0.7.1 baseline).
- `scenarios/S05_18fec52d77c2/`: reference scenario with three stored profiles.
- The S05 launcher retains the H3 runner interface; only its scenario-name precheck now accepts both historical and readable archives.

The student submenu contains only **Create S05 scenario**, **Run S05 scenario**, **S05 help**, and **Back to main menu**. It does not manage the suite's global results directory, installation, repetitions, or historical results.

## Prerequisites

This module is designed for deployment *inside* an installed Benchmark+ suite, at:

`<SUITE_ROOT>/scenarios/S05_academic/`

The matching launcher must be located at:

`<SUITE_ROOT>/launcher/s05_h3_core_entry.sh`

The existing Benchmark+ suite supplies its **unchanged** `common/marte_runner.sh`, `common/paths.sh`, installed `runtime/MARTe2` and `runtime/MARTe2-components`, and the installer-owned `common/runs_root.path` registration. The menu does **not** accept or set an arbitrary results directory. Missing or conflicting installer registration blocks execution.

The host suite's installed root, scenario files, runtime and results paths must satisfy the existing H3 F02 ASCII and physical-path restrictions. A path with unsupported Unicode characters or symlink aliases may be rejected. The suite installation must permit the student to create new scenarios under the module's `scenarios/` directory; only the original archived scenarios remain immutable.

## Using the menu

In the R4-derived development candidate, the suite main menu offers S05 Core as option 10, and S06 Core as option 11. S05 remains a separate single-run submenu. The distribution owner is responsible for final menu packaging and version reconciliation; the Benchmark+ integrator owns the updated menu and launcher.

To create a scenario, select option 1 and enter the seven integer controls: `N`, `M`, `P`, `SEED`, `FREQ`, `DURATION`, `CONST_VALUE`. Confirm to save exactly six source files. The immutable profiles are:

- **MINIMAL**: computation and binary recording only.
- **TEST**: same computation plus a `GAMDisplay` with `GAMDataSource`.
- **DIAGNOSTIC**: same computation plus a `GAMDisplay` with `LoggerDataSource`; signal values are visible in the live log.

Choose option 2 to select an archived scenario, profile and explicit one-run confirmation. The archived duration is used; the user is **not** asked for a second runtime duration. MARTe2 output, including diagnostic messages and shutdown anomalies, is streamed to the terminal. A separate validator checks the binary output and returns a status summary. Results are written by the existing shared runner under the **installer-registered** results directory.

No automatic retry is performed, and this module does not run multi-repeat campaigns. `FUNCTIONAL_STATUS=PASS` and `SEMANTIC_STATUS=PASS` do not establish a clean shutdown or real-time performance qualification. A previously observed H3 shutdown anomaly may yield return code 10 and `FINAL_RESULT=FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY`.

## Integration boundary

Integration into the general Benchmark+ menu and modifications to Cleanup V2 or its installer are **not included** in this module. The integration owner receives a non-interactive single-run interface and the minimal deployment contract in `INTEGRATION_INTERFACE.md` at the handoff root. Do not alter the frozen H3 common runner or duplicate it in the module.

## Platform and qualification

Target: Ubuntu 22.04.5 x86_64. The standalone **S05 module** does not include its own MARTe2 runtime; it requires the matching Core runtime and shared helpers supplied by the hosting Benchmark+ installation. The R4-derived development candidate **does** bundle those runtime components. Local Ubuntu scientific validation was observed for an S05 MINIMAL single run and a DIAGNOSTIC single run, as well as S05 TEST executions through S06 ACCEPTANCE and AD_HOC_TEST campaigns. The known MARTe2 shutdown anomaly remains; no real-time qualification or clean separate-student-host installation is claimed. Public/student release is not approved.

## S05 Core student-readable scenario names (local integration)

New S05 scenarios are saved as `S05_CORE_N3_M2_P2_SEED222_C1000_F333_D2_211120261345` (DDMMYYYYHHMM local creation time). The seven actual inputs are always shown. If created again in the same minute, a suffix such as `_01` prevents overwrites. Historical `S05_` hash-named archives remain accessible and are not renamed; the original internal digest continues to identify reproducible scientific parameters. S06 uses the same verified S05 archives.
