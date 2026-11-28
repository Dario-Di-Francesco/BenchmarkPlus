# S05 Academic — MARTe Debug IDLE — standalone integration handoff candidate R1.2.1

Ubuntu 22.04.5 LTS x86-64, Python 3.10+, Bash, standard Linux tools, iproute2 (`ss`). No sudo, installer, other S05 package, or external MARTe2 tree required. System shared-library dependencies may still be required.

**Benchmark+ external-results integration R2.2 (supersedes the historical standalone path instructions):** Open this producer from the authenticated Benchmark+ main menu (option 11); do not launch or relocate an extracted copy independently. The first module start registers a separate physical private results directory under the installer-selected central results root: `<RESULTS_ROOT>/S05_DEBUG_IDLE`. Its `suite/common/runs_root.path` file stays inside this producer as a strictly verified 0600 path registration. Existing external results and the registration must not be moved or overwritten. `python3 -B start.py --check` is static-only; never bypass identity or registration checks.

**Benchmark+ R5 DEV — readable S05 Debug IDLE scenario names:** New scenarios use `S05_DEBUG_IDLE_N5_M5_P5_SEED555_C222_F20_D20_241120261120` (example: local creation time 24 November 2026 11:20). All seven input parameters appear in the archive name. Same-minute duplicates receive `_01`, `_02`, etc., without overwriting. Existing `S05_<12 lowercase hex>` archives remain selectable and verifiable; their names and bytes are not migrated. The internal scientific digest and three profile configurations are unchanged for identical parameters. Results remain in the installer-registered external `S05_DEBUG_IDLE` directory. Native regression on the reference host remains pending.

Menu: Create S05 scenario / Run S05 scenario / S05 help / Exit. Select an archived scenario and MINIMAL, TEST or DIAGNOSTIC, then confirm one execution. There is no execution-mode selector. New scenarios remain inside this authenticated producer; per-run results are written under the registered external `<RESULTS_ROOT>/S05_DEBUG_IDLE` directory. The six scenario files and scientific validator are unchanged.

Debug IDLE uses a path-sanitized derivative of the pinned I12.R1.3 native runtime and an H4 bridge with updated runtime identity pins. The launcher sends no active Debug commands; port availability checks are not proof that no other local client connects. TCP 8080 and UDP 8081 must be available. There is no ACTIVE interface or FORCE/UNFORCE feature. Use only in a private trusted environment. The Core-only entrypoint is intentionally absent.

Historical trials demonstrated functional and semantic PASS for the relevant workloads, with a known shutdown anomaly. New standalone packaging has only offline checks; confirm on Ubuntu before promotion. Exit code 10 is functional PASS with known shutdown anomaly, not clean shutdown. Real-time measurements remain NOT QUALIFIED. No automatic retries. Check the per-run results, not only terminal exit codes.

For private review by the project owner only. Not approved for student/public release. See docs/UPSTREAM_CANDIDATE_NOTICES.md. No S04/S06, Cleanup V2 or original SPEC changes; standalone packaging is a new candidate, not a retroactive SPEC freeze.

## Integration readiness (R1.1, documentation-only)

This R1.2.1 edition preserves the R1.1 scenario and scientific
validator bytes unchanged. Eight ELF runtime files were selectively cleaned of
developer build paths in R1.2, and R1.2.1 reconciles the independent hardcoded
launcher/menu identity pins. The sole supported launch point is `start.py`; the
old Core-only helpers inside `suite/scenarios/S05_academic/s05.py` are not an
independent entry point. Do not launch that source module directly.

For students and instructors, read `docs/STUDENT_QUICK_START_EN.md`.
For the Cleanup V2 A2 menu/installer owner, read
`docs/CLEANUP_V2_A2_INTEGRATION_CONTRACT_EN.md`.
For the original R1.1 scope, read `docs/R1_1_CHANGELOG_EN.md`; for
the R1.2 binary path remediation and test limitations, read
`docs/R1_2_BINARY_PATH_CLEANING_EN.md`.

The installer must unpack this untouched archive at its FINAL, writable,
physical ASCII-safe destination before any first launch. Unpack a fresh copy;
never ship `runs/`, `suite/common/runs_root.path`, or someone else's results.
Do not relocate a package after its first start unless an independently
authorized migration procedure has been supplied. Non-ASCII user home paths
are NOT automatically supported: the installer must select a suitable
physical ASCII-safe path, otherwise decline the install clearly. This
limitation is inherited from the pinned H3 path contract, not an option for
Cleanup to silently bypass.

The R1.2 runtime requires renewed native Ubuntu qualification.
This is a technical handoff candidate, NOT an installer integration,
permission to change Cleanup, a clean shutdown result, real-time qualification,
or approval for student/public redistribution.

## R1.2.1 identity-pin correction (requires native re-test)

The R1.2 candidate failed on Ubuntu because the native launcher retained original
ELF hash pins after binary sanitation. Do not use R1.2 for native runs. This
R1.2.1 candidate updates the exact pins without bypassing authentication.
Read `docs/R1_2_1_RUNTIME_PIN_RECONCILIATION_EN.md`. Native R1.2.1 qualification
is still pending, as are student release and full redistribution approval.
