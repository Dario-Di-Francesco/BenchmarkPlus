# S06 ACTIVE R1.1.2 — Existing Known-Shutdown Compatibility

Changes **only** `S06_ACTIVE/s06_active_engine.py` and its menu/packaging/tests; S05 ACTIVE, MARTe2, binary/runtime, original S05 scientific validator, and FORCE permissions are byte-for-byte unchanged.

Existing source reference: `S06_ACTIVE/reference_s06/s06_idle_engine.py` is byte-identical to the established S06 IDLE R0.4.1 engine. Its `FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY` / exit-10 classification is the *precedent*, not a replacement for the official S05 ACTIVE verdict.

On each run, the original sealed `s05_active_result.json` is re-evaluated using the unchanged S05 assessor, including sealed-manifest and binary/protocol checks. R1.1.2 accepts a known-shutdown result *functionally only* if all conditions match: exactly the two pre-existing S05 shutdown verdict reasons, original launcher RC=1, S05 official FAIL, H3 runner+controller RC=0, verified FORCE/UNFORCE/restore of only `S_1` from 1001 to 2001 and back, no unknown runtime errors, known shutdown count exactly three, log stop/termination and exact known error markers, runner reaped, TCP/UDP ports clear both in S05 evidence and at assessment time. Any discrepancy stops serial execution without retry or auto-repair. Real-time is always unqualified.

New per-run `s06_functional_classification.json` keeps `official_s05_verdict`, `classification`, and the measurement limitation distinct. Final campaign summary tracks `functional_accepted_runs`, `official_s05_passes`, `known_shutdown_anomalies` separately and never upgrades official FAIL to PASS. An official clean S05 PASS remains admissible as before.

No native S06 R1.1.2 trial has been run in this development environment. All test fixtures are offline; run a **single AD_HOC_TEST=1 native test first**, inspect evidence, then consider serial campaigns only if all ACTIVE closeout conditions were proven.
