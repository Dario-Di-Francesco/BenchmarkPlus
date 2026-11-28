# S06 MARTe Debug IDLE R0.4.1 — Benchmark+ integration (development candidate)

In the current Benchmark+ menu, option **14** opens the authenticated S06
Debug IDLE interface (Create scenario / Run simulation / Help / Exit).
To analyze its campaigns, choose **16 Statistics → 5 S06 Debug IDLE**
or select the S06 comparison under **16 → 7 Comparative Statistics**.
Option **17** changes the central results directory only before any S05/S06
Debug IDLE or ACTIVE producer has registered its own results. The authenticated
producer README under `scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE/`
preserves the R2.2 checkpoint reference to option 13. In this candidate
S06 Debug IDLE is option 14. Follow this guide for current menu and result paths.

The installed S06 Debug IDLE module is independent of S06 Core and all ACTIVE
modules. Its MARTe2 runtime, generator, and scientific validator preserve the
upstream scientific behavior. Integrated startup, producer manifests, the S06
engine and one-shot path checks have been updated for authenticated external
results directories; they are not byte-for-byte unchanged. The Benchmark+
entry checks the pinned S05 bootstrap before creating its private external
results registration. Execution requires an explicit user confirmation.
No FORCE or ACTIVE command is issued by S06 Debug IDLE.

S06 Debug IDLE writes run and campaign evidence to the separately registered
private external directory `<RESULTS_ROOT>/S06_DEBUG_IDLE` (0700). Its exact
path is pinned in a 0600 registration file within the installed producer.
Statistics reads that authenticated registration rather than assuming an
internal `runs/` folder; Core and S04 retain their results contracts. No
automatic migration of old runs is supported.

The menu distinguishes cancellation and child errors from scientific campaign
results. Exit status zero from the interactive menu alone is never a scientific
PASS. The original S05 scientific validator and per-run/campaign evidence own
scientific outcomes; known MARTe2 shutdown anomalies remain visible. Real-time
performance is not qualified.

**R2 supplement status:** The separately identified
`S06_STATISTICS_CONTEXT_DYNAMIC_REUSE_FIRST_R2_DEV_20261122.zip` was NOT
available as authenticated bytes. The current Statistics submenu and the
separately integrated Comparative Statistics feature are described in
[Statistics in Benchmark+](STATISTICS_IN_MENU.md). The R2 supplement must be
reconciled independently before a release claim.

Ubuntu native qualification of this INSTALLED candidate and its integrated
Statistics paths remains outstanding. This is not an approved student release.
