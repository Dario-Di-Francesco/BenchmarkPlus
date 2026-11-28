# S05 MARTe Debug ACTIVE — Benchmark+ R3 DEV integration

This historical R3 integration record describes the independently authenticated S05 DEBUG ACTIVE English
portability package (23 November 2026) to the Benchmark+ main menu **at 12**.
It retains the exact original ACTIVE controller, scientific validators, native
ELFs, bounded private FORCE policies, manual confirmations and experiment gates.

For current S05 Debug ACTIVE controls, use
[the R12 guide](S05_DEBUG_ACTIVE_INTEGRATION_R12.md). The current main menu opens
S05 Debug ACTIVE at **12**, Statistics at **16** and Change results directory at
**17**.

At the first S05 ACTIVE launch, the external results folder is derived from the
installed Benchmark+ `common/runs_root.path`, as
`<BENCHMARK_RESULTS_ROOT>/S05_DEBUG_ACTIVE`. The embedded producer keeps an
owner-only `suite/common/runs_root.path` record; the Benchmark+ verifier
permits that single, precisely bound data file and known dynamic S05 scenario
archives, but no run logs or binaries inside the authenticated program tree.
Choose the central results root with main menu option **17** before any
S05/S06 Debug IDLE or ACTIVE producer registers its own results. Later changes
are refused without migration.

The R3 standalone private/native operations required explicit user consent.
For the current four-choice student interface, use the R12 guide. No ACTIVE experiments were executed during this integration;
no scientific ACTIVE PASS, controlled RT timing qualification, or clean
shutdown is claimed. The standalone package retained its 274 offline tests.
S05 Core, S05 IDLE, S06 engines, S04 and Statistics were not rewritten.
