# S06 ACTIVE R1.2.0 — SEMANTIC integration report

Date: 26 November 2026. Disposition: **OFFLINE_INTEGRATED_REVIEW_REQUIRED**.
The missing-input blocker in the previous audit is closed: the directly attached
SEMANTIC archive matched the Human Authority's exact SHA-256. The current
candidate is not native qualified or promoted for academic redistribution.

## Authenticated inputs and actual changes

| Source | Verified identity |
|---|---|
| S06 R1.1.13 | `e2c394fb60ed6fd842e18b2339244a1a6df1e2b0859f3840d5b27f0d5d163ec5` |
| S05 SEMANTIC | `d860c6e18ef9a818ff0a24caddab727197cfc050ce0805fc322f1246ab98538f` |
| S05 original app manifest (88 members) | `6e758e78bb781a082120f3c6a69fed97cf4c3da43164777b38415867f4bffae8` |
| S05 integrated app manifest (88 members) | `789c034a676e82cc6bb277427c25624c93c6c0749354b4f32bc1cb8813c78d60` |
| S05 original private runtime manifest (59 members) | `6cd59d260f73fd34366477b374b6d6094ae0a8b4dc972caf5847e3e47277ba54` |

Compared actual archive members and verified all original member hashes, CRCs
and safe paths. Nine ELF objects are identical to both baselines. The new
producer has exactly two different files relative to authorized SEMANTIC:
`s05_general_run.py` and its application manifest; the other 87 files are
byte-identical. The modified module is outside the pinned runtime set. The
scientific generator, configuration templates, original/dynamic validator,
Counter journal implementation, native controller and runtime remain unchanged.
The small adapter binds an explicit local campaign consent to one exact private
request via a bounded inherited pipe, then reuses the existing worker. FULL
log mirroring is best-effort and not an acceptance input. Its runtime overhead
is not measured. Standalone S05 keeps its original confirmation.

The S06 engine, menu, display and starter were adapted to the new general route.
No second native graph controller was implemented. Removed old engine-specific
tests from the new suite because their contracts were superseded; the old
archives and prior QA are retained. The file-level comparisons and exact S05
patch are in `verification/`. Current docs supersede R1.1.x documentation.

## Authority review of behavior differences

| Aspect | R1.1.13 | R1.2.0 offline candidate |
|---|---|---|
| Client pacing | 10 ms | 30 ms, original SEMANTIC general route |
| Actual native window | Nominal DURATION | Separate nominal / active / native windows |
| Admission | Fixed prior S06 bounds | S05 prudential frontier and original plan/budget gate |
| UDP | Old sequential S06 | Original SEMANTIC continuous sequential or disjoint simultaneous |
| Binary assessment | S06 stable graph windows | S05 original plus Counter-bounded dynamic assessment |
| Names | Descriptive minute-based archive | Canonical S05 ID plus verified second-based readable alias |
| Paths | R1.1.13 offline Unicode support | Original S05 physical ASCII-safe constraint |
| Results | Relative registration | Original S05 explicit absolute local registration |

These are disclosed compatibility differences; no unilateral change to the
new producer's scientific behavior, pacing, UDP or validator was made. Human
Authority must review before new native testing. No automatic migration of old
archives or old result identities. No installer, menu-general or Statistics
changes. S06 historical result viewer stays read-only. S06 capture retains its
existing finite bound; an oversized capture is preserved at source and stops
unverified rather than being truncated and accepted.

## Test results and evidence

- Authorized S05 baseline: 153/153 PASS. Integrated S05: 153/153 PASS.
- Integrated S06: 57/57 PASS (24 retained original tests and 33 new integration
  tests), including actual plan reconstruction, real validators on independently
  constructed synthetic binary/Counter journals, one-use approval transport with
  injected child, serial synthetic DEVELOPMENT 3 and ACCEPTANCE 10, second-run
  failure stop, nonzero rejection, exact known-shutdown classification, tamper,
  missing restoration, original Counter error and dynamic value failure.
- Prior R1.1.13 audit independently reproduced 274/274 old S05 and 153/153 old
  S06 tests. An initial repeat of the old suite was interrupted by the container
  timeout. A subsequent guarded replay completed 153/153 PASS in 30.602 s.
  Both the interrupted and the completed logs are preserved. Old engine-specific tests are not falsely
  described as passing against the new engine.
- 7/7 real offline preparation workers passed, with their original S05
  preparation guard active, in a relocated physical ASCII path containing
  spaces and an alternative HOME. Six plans are exact authenticated original
  SEMANTIC requests; the S06 113-signal case retains the old selection, values
  and source configuration SHA with a new canonical plan hash.
- 61 Python 3.10 grammar checks and 7 Bash syntax-only
  checks passed; static path audit and source provenance included. All full
  native/UDP/controller success records in the integration unit tests are
  synthetic fixtures, not measured executions.

| Prepared case | TRACE / VALUE / MONITOR / FORCE | Nominal / active / native s | Commands |
|---|---|---|---|
| 01 | 1 / 1 / 0 / 0 | 2 / 20 / 95 | 4 |
| 02 | 9 / 9 / 6 / 2 | 20 / 20 / 95 | 56 |
| 03 | 23 / 33 / 20 / 10 | 20 / 24 / 99 | 200 |
| 04 | 45 / 45 / 29 / 29 | 20 / 30 / 105 | 426 |
| 05 | 45 / 45 / 37 / 37 | 20 / 33 / 108 | 506 |
| 06 | 33 / 63 / 30 / 30 | 20 / 25 / 100 | 430 |
| S06_113 | 113 / 113 / 48 / 48 | 20 / 42 / 117 | 820 |

All seven preparation results are offline PASS only. The prior 113-signal
campaign's 20-second native duration is not the new 117-second private window.
This distinction must propagate into later Statistics and comparison contracts.
The case 06 original scope is SIMULTANEOUS_DISJOINT; other prepared cases are
SEQUENTIAL_PHASES. The exact plan/scope catalogue is in `verification/`.

## Historical evidence and open items

Original LIGHT archive retained byte-for-byte, including case 03 original
Counter mismatch (expected 1599, observed 1605, record index 1598; original
functional FAIL and dynamic NOT_DEMONSTRATED). Prior audit verified the 25
available sealed members; 51 including original BIN are absent from LIGHT.
The six positive configurations / six successful executions out of seven are
Human Authority-provided historical facts; no independent full replay here.
The provided retry transcript confirms completed Debug operations only, not
an independently verified final dynamic PASS. Do not overwrite historical FAIL.

The native compatibility of the integrated wrapper, including its additional
strict S06 shutdown-marker check, remains untested. Resource sampling completeness,
Counter continuity on actual runs, UDP loss, CycleTime MONITOR, exact intra-cycle
ordering, native ELF historical paths/redistribution rights, minimum hardware,
second Ubuntu host and old/new statistical comparability remain open.
No new native run, process signalling, external target, sudo or C++ rebuild.

Next: review the documented compatibility differences, perform the offline
installation checks, then request a separate Human Authority native test mandate.
Preserve the original R1.1.13 and S05 archives. R1.2.0 is a new candidate only.

`RT_QUALIFIED=NO`  
`OFFICIAL_ACTIVE_PASS=NO`  
`NATIVE_EXECUTED=NO`
