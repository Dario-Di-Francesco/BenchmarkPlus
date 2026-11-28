# S05 Debug ACTIVE R0.4 — Scenario-driven signal selection

**Offline candidate only. No MARTe2 launch, TCP/UDP operations or real FORCE/UNFORCE.**

R0.3 inherited S03-H4's ten source/signal-pair limit. That limit was a
property of H4's fixed two-source/five-signal catalog, not a demonstrated
native capability limit. R0.4 removes it from the ACTIVE student selection
menu and S05 plan builder. The menu now obtains the available signals from the
unchanged S05 `scenario.json` and generator model. The student chooses between
1 and the number of distinct signals in that authenticated scenario, then
selects one or more declared observation points per signal and the same 15
H4 command combinations. A signal selected at two points counts as one distinct
signal and two source/signal pairs. Counts are displayed separately.

**Examples (in-memory synthetic scenarios, NOT native evidence):**
- M=5, P=4: 27 distinct writer signals, 54 possible point selections in MINIMAL.
- M=20, P=10: 213 distinct writer signals, 426 possible point selections in MINIMAL.

There is no fixed ten-signal selection limit. The plan document remains bounded
at **2 MiB** to match the dormant reader and launcher, and the native DISCOVER
transport retains its own strict existing size/entry limits. A plan exceeding
these documented capacity bounds fails closed; being selectable does not imply
native runtime qualification or guaranteed monitoring throughput.

The first smoke scope still permits at most ONE candidate terminal float64
FORCE target, at its producer DDB, and no native FORCE in this build.
This is a separate safeguard from how many signals may be selected for
TRACE/VALUE/MONITOR planning. Neither the original scientific validator nor
original S05/H4 modules/binaries were modified. The H4 function bodies are
unchanged and the source reference remains byte-identical.

R0.4 changes the dynamic selection/menu, the dormant plan reader/launcher
size bound, and documentation/tests only. The archived 3-second scenario
is still insufficient for a real FORCE trial. Native stage, typed FORCE,
restoration and shutdown remain unverified.
