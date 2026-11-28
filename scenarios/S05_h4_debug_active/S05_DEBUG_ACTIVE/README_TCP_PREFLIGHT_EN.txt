S05 ACADEMIC — TCP RATE/PACING PREFLIGHT — PRIVATE BASELINE (2026-11-23)

STATUS: offline/exploratory, not qualified, not a student public release.
This check does not authorize unrestricted native, REAL or CODAC execution.

PURPOSE
Provide a simple, readable TCP preflight for the previously tested D30P100
case (30 FORCE, 30 TRACE, 30 MONITOR at 100 ms), the 33/30 experimental
path and the existing tightly guarded single-S_1 private ACTIVE trial.
The preflight does not modify the scientific plan or the FORCE values.

PREFLIGHT RULES
- Existing pacing policy: at least 30 ms between consecutive TCP sends.
  The observed DebugService rate-limit threshold is 100 TCP commands/s
  per client; 30 ms is our conservative S05 policy, not an MARTe2 Core rate.
- Count DISCOVER, initial VALUE, FORCE, TRACE enable/disable,
  MONITOR enable/disable, UNFORCE and verification/restoration VALUE requests.
  Include the planned cleanup operations in the estimate.
- D30P100 (30/30/30): 271 TCP commands, minimum pacing time ~8.10 s.
- Experimental controller window: 15 s; reserve 4 s for scheduling,
  acknowledgments, UDP samples and other overhead. The theoretical margin
  is 2.90 s after the minimum 8.10 s of pacing.
- Reject a configuration when the theoretical minimum pacing alone exceeds
  the 11 s remaining after the reserve. The preflight is checked by the
  CLI launcher and again by the native controller before FORCE.
- MONITOR periods of 100 and 500 ms do NOT multiply TCP requests;
  recurring samples are transferred separately through UDP.
- A passing budget is NOT a guarantee of completion, real-time scheduling,
  MONITOR interval accuracy, UDP phase attribution or FORCE correctness.

SCOPE OF THE EARLIER CHANGE
- s05_tcp_preflight.py: pure module for the budget estimate (no I/O).
- run_s05_d30p100.py: display preflight and block before confirmation.
- s05_d30p100_native.py and s05_exact33_native.py: repeat the exact-plan
  budget check before any FORCE.
- s05_active_runtime.py: apply the same PacedH4Wire 30-ms transport and
  check the private single-S_1 budget.
- s05_student_flow.py and debug_active_menu.py: display review summaries;
  offline preview alone grants no native permission.
- Offline regression tests: test_s05_tcp_preflight_offline.py.

UNCHANGED BY THE PREFLIGHT / THIS DOCUMENTATION REVISION
- MARTe2 Core, DebugService, TCPLogger, LoggerDataSource, binary libraries
  and the scientific S05 runtime and validator.
- UDP decoding, protocol semantics and scientific scenario configuration.
- Original H4 process/socket ownership and native gating policies.
- H3 runner timeouts and scientific binary validation.
- No REAL/CODAC/sudo/install or external-network access is introduced.

HISTORICAL CHECKPOINT
The TCP preflight originally passed 256/256 offline tests, with static plan
and archive-manifest checks, and no new native MARTe2 run during its
preparation. That test count describes the earlier checkpoint only; consult
TEST_REPORT.md for later developments and current qualification limits.

On a target Ubuntu machine, first check the package hash, extract into a
new isolated physical ASCII-safe directory and run the read-only
`python3 -B run_s05_d30p100.py --check` from S05_DEBUG_ACTIVE. Inspect the
`TCP_PREFLIGHT_*` fields before approving any separate live trial.

GOVERNANCE: PREFLIGHT_OFFLINE=TESTED; OPEN_NATIVE_VALIDATION=YES;
OFFICIAL_S05_ACTIVE_PASS=NOT_ISSUED; REALTIME=NOT_QUALIFIED.
