# S05 Academic — MARTe Debug IDLE — standalone integration handoff candidate R1.1

Ubuntu 22.04.5 LTS x86-64, Python 3.10+, Bash, standard Linux tools, iproute2 (`ss`). No sudo, installer, other S05 package, or external MARTe2 tree required. System shared-library dependencies may still be required.

**Benchmark+ external-results integration R2.2 (supersedes the historical standalone path instructions):** Open this producer from the authenticated Benchmark+ main menu (option 13); do not launch or relocate an extracted copy independently. The first module start registers a separate physical private results directory under the installer-selected central results root: `<RESULTS_ROOT>/S06_DEBUG_IDLE`. Its `suite/common/runs_root.path` file stays inside this producer as a strictly verified 0600 path registration. Existing external results and the registration must not be moved or overwritten. `python3 -B start.py --check` is static-only; never bypass identity or registration checks.

Menu: Create S05 scenario / Run S05 scenario / S05 help / Exit. Select an archived scenario and MINIMAL, TEST or DIAGNOSTIC, then confirm one execution. There is no execution-mode selector. New scenarios remain inside this authenticated producer; per-run results are written under the registered external `<RESULTS_ROOT>/S06_DEBUG_IDLE` directory. The six scenario files and scientific validator are unchanged.

Debug IDLE uses the pinned I12.R1.3 native runtime and H4 bridge. The launcher sends no active Debug commands; port availability checks are not proof that no other local client connects. TCP 8080 and UDP 8081 must be available. There is no ACTIVE interface or FORCE/UNFORCE feature. Use only in a private trusted environment. The Core-only entrypoint is intentionally absent.

Historical trials demonstrated functional and semantic PASS for the relevant workloads, with a known shutdown anomaly. New standalone packaging has only offline checks; confirm on Ubuntu before promotion. Exit code 10 is functional PASS with known shutdown anomaly, not clean shutdown. Real-time measurements remain NOT QUALIFIED. No automatic retries. Check the per-run results, not only terminal exit codes.

For private review by the project owner only. Not approved for student/public release. See docs/UPSTREAM_CANDIDATE_NOTICES.md. No S04/S06, Cleanup V2 or original SPEC changes; standalone packaging is a new candidate, not a retroactive SPEC freeze.

## Integration readiness (R1.1, documentation-only)

This edition preserves all R1 Python, shell, native ELF, scenario and scientific
validator bytes unchanged. The sole supported launch point is `start.py`; the
old Core-only helpers inside `suite/scenarios/S05_academic/s05.py` are not an
independent entry point. Do not launch that source module directly.

For students and instructors, read `docs/STUDENT_QUICK_START_EN.md`.
For the Cleanup V2 A2 menu/installer owner, read
`docs/CLEANUP_V2_A2_INTEGRATION_CONTRACT_EN.md`.
For the R1.1 scope and source-byte continuity, read `docs/R1_1_CHANGELOG_EN.md`.

The installer must unpack this untouched archive at its FINAL, writable,
physical ASCII-safe destination before any first launch. Unpack a fresh copy;
never ship `runs/`, `suite/common/runs_root.path`, or someone else's results.
Do not relocate a package after its first start unless an independently
authorized migration procedure has been supplied. Non-ASCII user home paths
are NOT automatically supported: the installer must select a suitable
physical ASCII-safe path, otherwise decline the install clearly. This
limitation is inherited from the pinned H3 path contract, not an option for
Cleanup to silently bypass.

This is a technical handoff candidate, NOT an installer integration,
permission to change Cleanup, a clean shutdown result, real-time qualification,
or approval for student/public redistribution.
