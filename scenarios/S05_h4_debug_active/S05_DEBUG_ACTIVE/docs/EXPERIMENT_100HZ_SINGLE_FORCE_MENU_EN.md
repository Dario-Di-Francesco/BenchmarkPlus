# S05 Academic — 100 Hz private single-FORCE reuse candidate

Date: 2026-11-23. Private experimental candidate only; not a release.

## Goal

Increase the nominal S05 cycle frequency from the 22 Hz D30P100 exploratory case
using **only one FORCE** and the already implemented 100 Hz private protocol.
100 Hz is a previously exercised native scope, **not a validated hardware ceiling**.
Determining a true maximum requires independent native timing measurements.

## Fixed case

- Scenario: `S05_1e72ed7d3419` (bundled with its original six-file manifest).
- MINIMAL / 100 Hz / 20 s; N=2, M=1, P=2, seed=12345, constant=1000.
- R_1: TRACE, VALUE, MONITOR. S_1: TRACE, VALUE, MONITOR, FORCE=2001.
- MONITOR request period: 500 ms. It is distinct from the 100 Hz MARTe2 clock.
- One human confirmation `RUN PRIVATE ACTIVE`; all existing launcher gates retained.
- Known shutdown anomalies and official ACTIVE verdicts must be preserved.

## Code delta

Only `s05_student_flow.py` adds menu option 6 and a thin delegate to the
pre-existing private single-FORCE runtime. No controller, DebugService, MARTe2
Core, native binary, TCP/UDP implementation, runner, or launcher is changed.
The pre-existing menu option 5 D30P100 remains unchanged.

## Offline checks

Inspect ZIP and SHA256SUMS.txt; run the entire offline unittest suite;
verify `python3 -B start.py --check`, use a mock-only run through menu option 6,
and verify `s05_active_runtime.require_private_smoke` and TCP budget.
No native MARTe2 run or real FORCE has been performed by the packaging step.

## Scientific scope

The S05 generator permits higher frequency *input values*, but those are not
native speed validations. Do not infer actual cycle-time precision, maximum
attainable frequency, UDP sample rates, or RT performance from this candidate.
Official ACTIVE PASS is not issued by menu option 6.
