# S05 ACTIVE R0.7 Stage 3.5 — Thin student menu native handoff

## Purpose

Make the saved-plan experience useful without changing H3/H4 runner code or
silently broadening the tested native security contract. Option 4 is a
separate, explicitly confirmed native operation, not a side effect of saving
an offline plan.

## Exact patch scope

- `start.py`: add option 4, clarify option 2 is offline planning, and expose
  existing scoped native trial as a deliberate separate action.
- `s05_student_private_launch.py`: private registration/plan checks, existing
  runtime plan revalidation and `require_private_smoke`, controlled menu
  selection and explicit confirmation, session-isolated subprocess of the
  **unmodified** `suite/launcher/s05_h4_debug_active_entry.sh`.
- `prepare_100hz_student_trial.py`: optional deterministic setup of the
  previously proven 100 Hz / 20 s private S05 scenario and saved plan; no
  runtime effects and no authority escalation.
- New tests/documentation; original scientific and runtime components
  unchanged.

## Exact native gate retained

MINIMAL, N=2 M=1 P=2, SEED=12345, CONST_VALUE=1000, 100 Hz and
12–30 seconds, or 20 Hz exactly 20 seconds. Only DDB_0/R_1 and DDB_1/S_1,
exactly one force on DDB_1/S_1 with exact integer float64 2001. An offline
saved plan always includes `native_execution_authorized=false` and
`force_authorized=false`; the runtime authority is controlled by the narrow
independent `require_private_smoke` gate, session ownership and pinned native
launcher.

Unsupported saved plans remain usable for offline academic planning, but
cannot start MARTe2 from option 4. The menu cannot activate generic
`--execute` and cannot change the fixed FORCE target or value.

## Exit interpretation and remaining work

The shell launcher may return code 1 / official `S05_ACTIVE_FAIL` solely for
`SHUTDOWN_NOT_CLEAN;KNOWN_SHUTDOWN_ERROR_PRESENT` despite a verified
functional result. The menu MUST show the official verdict and reasons, not
substitute `PASS_KNOWN_SHUTDOWN_ANOMALY` or mask a true error. Whether to
introduce a separate human-governed functional classification is a policy
question, not part of this implementation.

Full dynamic arbitrary signal native execution, wider operations, independent
student release, RT timing qualification, third-party installs, system-wide
ports, Core/IDLE modifications, sudo/REAL/CODAC/Golden are **not** authorized
or implemented here.
