# S05 Debug IDLE — Cleanup V2 A2 Integration Interface (English)

**Purpose:** Stable handoff interface; Cleanup owns installation and general
menu integration. S05 owns the standalone implementation and result semantics.
This document neither implements an installer nor authorizes a public release.

## Identity and invocation

- Product: `S05_DEBUG_IDLE`, an independent component (not Core or ACTIVE).
- ZIP root: `S05_DEBUG_IDLE/`.
- Entrypoint: `<installed-root>/S05_DEBUG_IDLE/start.py`.
- Interpreter: Python 3.10+ on Ubuntu 22.04.5 x86-64.
- Static self-check: invoke the entrypoint with `--check` (read-only).
- Interactive launch: invoke the entrypoint without arguments.
- A launcher MUST NOT call the legacy Core-only `s05.py` menu.
- Do not add S05 `--runs`, `--retry`, or a second execution-mode selector.
- Do not replace, mix or externally resolve the bundled native libraries.

## Installation placement (mandatory for this R1.2.1 candidate)

- Install a **fresh** archive at its FINAL writable, physical, ASCII-safe path.
- No symlinks, non-ASCII path components, or `..` in the physical path.
- An ASCII-safe user home is **not** assumed; if the student's home contains
  non-ASCII components, Cleanup must choose a different safe writable location
  and verify it. If none is available, fail clearly; do not silently bypass F02.
- Preserve executable file permissions for MARTeApp and shell launchers.
- The runtime requires compatible system libraries, Bash, GNU tools and `ss`.
- Ports TCP 127.0.0.1:8080 and UDP 8081 must be available in a trusted private
  environment; do not disable checks or bypass service ownership protections.
- Do not change the installation directory **after first start**. Relocation
  requires a separately reviewed, data-preserving migration; it is NOT covered
  by this R1.2.1 contract.

## Results, records and integrity

- At first normal launch, S05 itself creates `S05_DEBUG_IDLE/runs/` and
  registers its absolute path at `S05_DEBUG_IDLE/suite/common/runs_root.path`.
- The distributor must never package development `runs/`, a stale
  `runs_root.path`, or another student's data. This clean ZIP contains none.
- S05 owns archived scenarios, scientific validators, one-shot runs, and
  unique per-run evidence. Cleanup must not overwrite these modules.
- Verify the outer ZIP SHA-256 provided with the handoff; verify the internal
  `SHA256SUMS.txt` and the scenario's own separate SHA-256 manifest.
- A checked `start.py --check` does not qualify the native runtime.

## Exit/result semantics

- Treat `S05_EXIT_CODE=10` plus
  `FINAL_RESULT=FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY` as functional and
  scientific PASS **with a known shutdown anomaly**; never as clean RT PASS.
- Treat `S05_EXIT_CODE=2`, `VALIDATOR_RC=2` and scientific FAIL as failures.
- Preserve `DEBUG_IDLE_STATUS`, `FUNCTIONAL_STATUS`, `SEMANTIC_STATUS`,
  `SHUTDOWN_STATUS`, `FINAL_RESULT`, `TIMING_STATUS`, `MEASUREMENT_ELIGIBILITY`.
- `start.py` is an interactive student menu. Do not interpret the exit code
  of the menu process itself as the result of a selected scenario. Read the
  per-run summaries and validated manifests.
- No forcing, no ACTIVE support, and no timing certification.

## Acceptance by Cleanup

- Verify a clean extraction at the intended student installation path.
- Confirm `start.py --check` passes at that location.
- Confirm the independent student menu starts and exits, and registration
  points to that same install, with no developer path record copied.
- Preserve S05 as a standalone entry without a shared Core/IDLE/ACTIVE
  execution-mode selector.
- Use no installer modifications unless separately authorized by Human
  Authority. S05 R1.2.1 is a technical candidate, not student/public release.

**Known restrictions:** Unicode installation paths, post-launch relocation,
shutdown, RT performance qualification and upstream redistribution clearance
remain outside the demonstrated acceptance scope.

## R1.2 binary-path correction

The eight modified runtime ELF files have new SHA-256 identities; do not reuse
R1.1 runtime hashes or silently treat them as byte-identical to upstream A.
The scientific validator is unchanged; R1.2.1 updates the exact launcher
runtime pins and the menu launcher pin without removing their checks. Before Cleanup integration,
require a supervised Ubuntu native run of MINIMAL, TEST and DIAGNOSTIC from
this exact new candidate and inspect per-run evidence and known shutdown issues.
The new candidate is not a student release.

## R1.2.1 native gate status

R1.2 failed the native H4 identity gate due to stale upstream ELF hashes.
R1.2.1 is an offline-reviewed pin-reconciliation candidate, with no native PASS.
Do not integrate the candidate until a supervised native Ubuntu regression
verifies MINIMAL, TEST and DIAGNOSTIC and the project owner accepts the new
ELF identities. Never bypass a failed hash check.
