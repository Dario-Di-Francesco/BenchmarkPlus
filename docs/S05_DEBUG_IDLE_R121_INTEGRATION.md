# S05 MARTe Debug IDLE R1.2.1 — independent integration (DEV)

**Scope:** Menu option 11 is the standalone S05 Debug IDLE R1.2.1 producer.
It is independent of option 10 S05 Core, option 13 S06 Core, option 14 S06
Debug IDLE R0.4.1. Main menu option 16 opens Statistics. The S06 Debug IDLE
producer keeps its own pinned runtime and engine.

**Original authenticated source:**
`S05_DEBUG_IDLE_STANDALONE_R1_2_1_PATH_CLEAN_PIN_RECONCILED_20261123.zip`
SHA-256:
`c51a1191a9a7dc4dbfc655cbb4fbc171308a866ce6fe24bd133982b708002056`.
Original internal manifest: 35/35 SHA-256 PASS at upstream intake;
the runtime and scientific validator are preserved, while the integrated
startup, output permissions, path registration and manifests are updated. Its dedicated MARTe2 native identities
and launcher hashes are distinct from the S06 R0.4.1 embedded producer.

**Usage:** Enter 11; choose Create scenario / Run scenario / Help / Exit.
The student entry is solely `S05_DEBUG_IDLE/start.py` with Python 3.10+.
Do not enter the nested legacy Core `s05.py` directly. The original R1.2.1
Scientific validator, profile semantics and runtime integrity pins remain
active and unchanged. The parent menu does not infer PASS from child exit 0.

**Benchmark+ R5 DEV — readable S05 Debug IDLE scenario names:** New scenarios use `S05_DEBUG_IDLE_N5_M5_P5_SEED555_C222_F20_D20_241120261120` (example: local creation time 24 November 2026 11:20). All seven input parameters appear in the archive name. Same-minute duplicates receive `_01`, `_02`, etc., without overwriting. Existing `S05_<12 lowercase hex>` archives remain selectable and verifiable; their names and bytes are not migrated. The internal scientific digest and three profile configurations are unchanged for identical parameters. Results remain in the installer-registered external `S05_DEBUG_IDLE` directory. Native regression on the reference host remains pending.

**Installation:** A fresh, writable, physical ASCII-safe prefix, with no
symlink components or `..`, is required; executable bits must remain intact.
At first normal start S05 registers `<RESULTS_ROOT>/S05_DEBUG_IDLE` as a
physical private external results directory (0700), with its authenticated
0600 `suite/common/runs_root.path` stored inside the bundle. The central
results directory must be chosen before any S05/S06 Debug IDLE or ACTIVE
registration. Afterward, main menu option 17 refuses a central root change. Do not relocate an installation or
registered results after first use; no existing-run migration is authorized. The suite's static
integrity verifier permits only tightly scoped user-owned scenario/evidence
data and one exact-format path registration for S05 and S06 separately.

**Observed prior native evidence (different standalone installation):**
R1.2.1 DIAGNOSTIC `FUNCTIONAL_STATUS=PASS`, `SEMANTIC_STATUS=PASS`,
`DEBUG_IDLE_STATUS=PASS`, `FINAL_RESULT=FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY`,
`S05_EXIT_CODE=10`. Only log excerpts were provided, not per-run binary files.
R1.2.1 MINIMAL/TEST and post-integration native Ubuntu remain NOT DEMONSTRATED.
`TIMING_STATUS=NOT_QUALIFIED`; `MEASUREMENT_ELIGIBILITY=NO`.

**Safety:** No native MARTe2, Debug FORCE, CODAC, REAL, Golden, privileged
installation, network changes or student release is performed or authorized
by the offline integration. TCP/UDP port availability is checked at native
use; do not bypass launcher identity checks. Redistribution/licensing and a
second reference host remain open gates.
