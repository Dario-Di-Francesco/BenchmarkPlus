# S05 student guide

**English review candidate — General private Run**

## 1. What the experiment does

The S05 generator builds a single-threaded synthetic MARTe2 application. A ConstantGAM supplies root values; M IOGAMs copy P signals each through N memory data sources (DDBs). A LinuxTimer provides timing signals, and FileWriter records application and timing data in a binary file. The seed makes the copy graph reproducible. MARTe Debug can observe and temporarily force selected signals in this isolated local application.

Use the menu described in [README.md](../README.md). This is a laboratory experiment, not a safety or real-time qualification procedure.

## 2. Create a scenario

Select **1) Create S05 scenario**. The program asks for integer parameters:

| Parameter | Meaning | Basic validation |
|---|---|---|
| N | Number of DDB memory data sources | At least 2 |
| M | Number of copy IOGAMs | At least 1 |
| P | Number of inputs and outputs per copy IOGAM | At least 2 |
| SEED | Reproducible random wiring seed | Nonnegative integer |
| FREQ | Nominal thread frequency, Hz | 1 to 1,000,000 Hz |
| DURATION | Requested scenario duration, seconds | At least 1; operation-specific minimum may apply later |
| CONST_VALUE | Base value for the generated root signals | All CONST_VALUE + j, j=1..P, must be nonzero exactly representable float64 integers within +/-2^53 |

The topology also requires M × P ≥ N − 1. The generator checks signal-name and format limits. The number of recorded signals is **S = (M + 1) × P + 3**, including Counter, Time and State1_Thread1_CycleTime. It is not the number of Debug operations.

S05 checks the approved linear prudential model before creating the scenario:

- Reference line: through (21, 200 Hz) and (399, 1 Hz).
- Prudential line: f = 189.95 − (199/378) S, obtained by scaling both reference coordinates by 0.9.
- Exact decision for valid integer coordinates: 3780 f + 1990 S ≤ 718011.

![Approved linear prudential model, English labels](S05_PRUDENTIAL_FRONTIER_REFERENCE.png)

Inside the region, your configuration is retained. Outside, the program may suggest a nearby previously tested positive configuration. The suggested parameters may include changes to topology, frequency, seed and duration. You can accept, edit, keep the original, or cancel. Keeping an outside-region scenario does not extend the original outside-region execution restrictions. A historical PASS is tied to the original plan and protocol, not to coordinates alone. A previous semantic FAIL remains a FAIL.

New student scenarios are stored in `suite/scenarios/S05_academic/student_scenarios/` with readable names, for example:

`S05_DEBUG_ACTIVE_N2_M2_P2_SEED2_C2_F2_D2_26112026165032`

The fields are N, M, P, SEED, C (CONST_VALUE), F (FREQ in Hz), D (DURATION in seconds), and a local creation timestamp (`DDMMYYYYHHMMSS`). Repeated creations in the same second add `_001`, `_002`, and so on without overwriting existing folders. The six archive files are identical to the verified canonical archive in `scenarios/S05_<id>/`. The original scientific ID remains the identity used by the generator, plan, validator and historical catalog. Bundled or legacy scenarios show their archive timestamp, not an asserted creation date. If exceptionally long integers exceed the filesystem filename limit, the folder uses `S05_DEBUG_ACTIVE_ID<12-digit-hex-ID>_DDMMYYYYHHMMSS` instead; all original parameters remain in `scenario.json` and the scientific input domain is unchanged. Do not edit either archive. Create a new scenario instead.

## 3. Run a saved scenario

Select **2) Run S05 scenario**, choose the scenario and an execution profile. MINIMAL is the default. TEST adds diagnostic output and remains exploratory; neither profile confers real-time qualification.

If the scenario has matching historically tested Debug settings, you may choose those settings without re-entering every FORCE value, or choose manual selection. A valid inside-region scenario may use the generalized private route even if it is not in the historical catalog.

For manual selection, choose the number and identity of the signals to inspect. When all signals are requested in the inside-region flow, the menu selects them together. You can select a common operation if it is available for every selected signal, or choose operations individually. The menu retains all requested operations and only changes them with your explicit choice.

| Debug operation | What it means |
|---|---|
| VALUE | Read a signal through the control connection and check the returned typed value. |
| TRACE | Enable signal tracing and observe typed UDP data; an ACK alone is not proof of observed data. |
| MONITOR | Observe typed UDP data at the selected polling period (100, 250, 500 or 1000 ms). |
| FORCE | Temporarily override a selected eligible R_* or S_* float64 value at its producing DDB. The controller checks the command acknowledgement, the observed effect, UNFORCE and restoration. Timing signals cannot be forced. |

For FORCE, enter an explicit allowed integer value, different from the baseline (zero is valid). The displayed suggested value is not selected automatically. `q` cancels before launching. A forced value can affect downstream copy outputs. In the generalized route, the controller computes the expected stable values from the authenticated wiring (DAG) and all requested FORCE values. A direct FORCE takes precedence over a propagated value, and its effect flows to subsequent copy outputs. Unselected intermediate signals are included in this calculation. The baseline and original scientific validator remain independent.

Select the display mode: CONCISE retains the full native log while showing the main results; VERBOSE shows the more detailed control events. The exact native log is stored on disk. The controller uses a common TRACE/MONITOR observation window when their selected sets are disjoint; overlapping sets use sequential observation phases. A single UDP receiver stays active during subscription enable, observation, all OFF acknowledgements and a bounded local quiet check. This preserves received residual packets without purging the native buffer or the socket. No same-cycle or loss-free acquisition claim is made.

The review displays your operation counts, exact FORCE values, the monitor period, nominal scenario duration, estimated TCP budget, and the private native/active windows. The native window can be longer than the requested scenario duration because startup, discovery, Debug operations and closeout need time. If the original minimum scenario duration is not met, S05 asks whether to create a new scenario with that minimum; declining cancels. No parameter is silently changed.

At `Run this private experiment? [y/N; p = prepare offline]:`:

- `p`: regenerate and authenticate the configuration and plan in a private workspace, without launching MARTe2 or connecting to DebugService.
- `y`: proceed to the technical preflight. A local normal-user Ubuntu terminal and the final typed confirmation `RUN S05 PRIVATE ONCE` are required for the generalized route. Do not confirm a native run unless it is permitted in your laboratory.
- `n` or Enter: cancel. No native run.

Technical prerequisites include intact files, valid paths, available executable/library files, adequate storage, a bounded control window, available loopback ports, no foreign MARTe process, complete discovery/mapping and positive private TCP ownership. No automatic retry or reconnect is performed after failure. Do not bypass a preflight or a STOP.

## 4. Two exercises (offline preparation first)

### Exercise A — A new inside-region scenario

Use N=5, M=5, P=5, SEED=55, FREQ=150, DURATION=22, CONST_VALUE=222. The generator records 33 signals. The prudential limit is 172.58 Hz, so the request is inside the region. Create it and return to the menu.

Select Run, the newly created scenario and MINIMAL. Select all 33 signals, confirm, choose the same operation for all, and select `5 - TRACE + VALUE`. Confirm the operations and select CONCISE. Choose `p` at the final review. Expected: a private preparation directory, `GENERAL_PLAN_IDENTITY=PASS`, `GENERAL_PREPARATION=PASS; NATIVE_EXECUTION=NO`. This verifies preparation only, not native results.

### Exercise B — Outside-region recommendation

Use N=20, M=21, P=9, SEED=222, FREQ=200, DURATION=20, CONST_VALUE=222. The request records 201 signals and is outside the region (84.13 Hz limit). In the supplied catalog the nearby recommendation is N=20, M=20, P=8, SEED=222, FREQ=77, DURATION=20, CONST_VALUE=222 (171 signals). It has a historical functional PASS and semantic FAIL under its original protocol.

Accept the recommended configuration and select it from Run. Choose MINIMAL. You can select the previously tested Debug plan (TRACE=33, MONITOR=30, FORCE=30, monitor 500 ms) or manual settings. Choosing `p` at the final review prepares your selected plan without a native run. The general private route uses the selected plan and its own ordinary TCP pacing, not a replay of the original experiment.

## 5. Find and interpret the results

Private experiment directories for the generalized route are created under `runs/S05_DEBUG_ACTIVE_N..._M..._P..._SEED..._C..._F..._D..._DDMMYYYYHHMMSS/`, with the timestamp of experiment preparation and a collision suffix only when needed. The request, scope and final result retain both the descriptive scenario/run names and the original scientific ID. The original inner native runner directory and raw evidence format are unchanged. Existing legacy directories are not renamed. Use the directory printed by the menu; do not assume a fixed user name or drive location. The `evidence/` subdirectory contains the selected `plan.json`, `scope.json`, generated scenario information, derived configuration, the independently computed `dag_observation_oracle.json` (stable expected values, original baselines, parents and FORCE origins), and, after a native attempt, discovery/controller results, resource information, native log and `result.json` when available. Binary files and the runner's original manifest are in `native_runs/` if a run has produced them. An evidence manifest is produced when the runner reaches finalization. Offline preparation does not produce a native result or a binary output.

| Output field or status | How to read it |
|---|---|
| GENERAL_PREPARATION=PASS | Configuration and plan authenticated; no native experiment in prepare mode. |
| GENERAL_RESULT=EXPLORATORY_COMPLETE | Requested observation/control workflow completed. Read the separate scientific validation and closeout statuses. |
| EXPLORATORY_FAILED, TRIAL_ERROR or INTERRUPTED | Experimental workflow did not complete; preserve evidence. |
| FUNCTIONAL_BINARY_STATUS=PASS / FAIL | Original scientific validator's structural, counter and timing-sequence checks. |
| SEMANTIC_BINARY_STATUS=PASS / FAIL | Original scientific validator's signal-value checks against the unforced scientific model. A deliberate FORCE can produce a semantic mismatch; do not relabel the result. |
| DYNAMIC_SEMANTIC_BINARY_STATUS=PASS_BOUNDED_TRANSITIONS | Separate DAG-based compatibility of all binary signal values, including exact stable values and explicitly bounded transition alternatives. Not an exact intra-cycle reconstruction. |
| DYNAMIC_SEMANTIC_BINARY_STATUS=FAIL / NOT_DEMONSTRATED | Actual incompatible value / missing prerequisites, respectively. The original semantic status is still shown separately. |
| DYNAMIC_SEMANTIC_BINARY_STATUS=NOT_APPLICABLE_NO_FORCE | No FORCE was requested; the original static semantic validator applies. |
| NOT_DEMONSTRATED | The corresponding claim could not be established. It is not automatically a measured FAIL. |
| CLOSEOUT_UNVERIFIED | Private-session closeout was not positively established. Do not start another trial until the issue is understood. |
| RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO | No real-time or official ACTIVE qualification was issued. |

Examine `result.json` and `controller_result.json` together; the controller events distinguish acknowledgements from successful observations. The generalized controller distinguishes `NOT_REQUESTED`, `NOT_ATTEMPTED`, `ACTIVATION_INCOMPLETE`, `ACKED_AWAITING_UDP`, `UDP_REJECTED`, `SHARED_UDP_REJECTED`, `UDP_NOT_FULLY_OBSERVED`, and `TYPED_UDP_OBSERVED_ONLY`. The continuous sequential receiver additionally reports `UDP_TRANSITION_UNVERIFIED`, `UDP_CAPTURE_INCOMPLETE` or `UDP_RECEIVER_INCOMPLETE` if quiet, evidence retention or receiver completion cannot be demonstrated. If a sequential UDP datagram is rejected, `udp_rejected.json` records the first rejected packet and reason; the simultaneous receiver retains its first rejected datagram in the controller result. A value mismatch includes the source, signal, expected and received values, runtime ID and timestamps. Never infer a PASS from an ACK count alone.

## 6. Known native limitations

A prior local trial of 45 recorded signals at 120 Hz with overlapping TRACE/MONITOR and 29 FORCE targets successfully acknowledged and verified all 29 effects and restorations, and activated all 45 TRACE targets, but its UDP observation failed with `Wrong UDP value for selected phase/target`. A downstream value changing due to FORCE propagation is a plausible explanation; the rejected identity/value was not captured, so the exact cause is not confirmed. That run also reported `CLOSEOUT_UNVERIFIED` with `UNEXPECTED_MEMBER_IN_PRIVATE_SESSION`. The generalized observation oracle now models downstream propagation, and synthetic tests reproduce the suspected mismatch and confirm the corrected expectation. This is not a native confirmation of the historical cause. The original FORCE settling delay and strict typed UDP checks remain in place; transitional, stale, or genuinely incorrect samples can still fail. The separate session closeout issue remains open. Other native failures and original semantic mismatches remain possible. Do not retry automatically or relax scientific checks to obtain a PASS.

### Sequential UDP transition and evidence

In a later local trial (45 recorded signals, 120 Hz, 42 FORCE and MONITOR targets, 45 TRACE targets), all 42 FORCE effects and restorations were verified and TRACE observation completed. The controller rejected a datagram during MONITOR because it contained Counter (runtime ID 6) and Time (ID 7), both requested only for TRACE. This establishes a phase-membership mismatch; the exact native/socket queue of origin is not proven.

The new sequential receiver starts before the first TRACE or MONITOR enable, accepts observations only in the window after all corresponding enable acknowledgements, and continues receiving while OFF commands are sent. Following the last OFF acknowledgement, it requires a locally observed quiet interval of 200 ms, with actual receive timeouts and a maximum transition budget of 2 s per requested sequential phase. This is not a fixed 2-second delay. The next phase cannot start before the quiet check succeeds. Both transitions are included in the reported active-window estimate. The disjoint simultaneous UDP receiver and legacy private/historical controllers are unchanged; the generalized simultaneous route also uses the new Counter probes when FORCE is selected.

- `udp_received.jsonl` retains received datagrams as hexadecimal bytes, with sender, receiver state, phase and local receive offset. A state label is not proof of the packet's native acquisition phase. Residual packets are not counted as MONITOR observations. All packets in the old phase are still subject to its typed ID and DAG value checks. No buffer is cleared. The capture has a 64 MiB limit; a capacity or storage failure makes the result incomplete rather than silently truncating a successful result.
- `controller_result.json` includes `continuous_udp`, per-phase observed and residual datagram counts, quiet-check outcomes and receiver join status. The first rejected datagram is retained in `udp_rejected.json` when storage permits. On rejection or unverified quiet the controller stops progression and applies the existing ownership-checked recovery and FORCE restoration. It does not automatically retry.
- The native packet has no TRACE/MONITOR origin tag. Quiet at the receiver is not proof that all upstream packets are delivered or that a late overlapping-ID packet belongs to the new subscription. UDP loss, late delivery and scheduling effects remain possible. The added receiver and evidence writing can consume host resources; no performance measurement or native qualification is claimed. The separate closeout issue remains open.


### Additional binary semantic assessment (generalized route)

The original validator is never modified or relabeled. When a FORCE is requested, the same authenticated paced TCP connection reads `DDB_0/Counter` before and after each successful FORCE and UNFORCE. Counter is a read-only auxiliary probe even if not selected for student observations. Each FORCE target therefore adds four VALUE probes over the whole experiment; these are included in the TCP budget and do not change the requested scenario duration, frequency or selected operations. The original minimum 30 ms pacing remains. Failed or unavailable optional recovery probes must not suppress ownership-checked UNFORCE attempts. Native probe overhead and Counter-to-record correspondence are not newly qualified by the offline tests.

The additional `force_counter_journal.json` binds the ordered ACKed mutation brackets to the authenticated plan and configuration. After finalized native output authentication and the original validator's functional PASS, `validation_dynamic.json` checks every recorded scalar against the original copy DAG. A direct override has precedence; a copy inherits the expected value of its upstream signal. Records strictly outside measured mutation brackets have a unique stable expectation; within a bracket, only the values compatible with that command and the DAG are allowed. Other values, including nonfinite data, fail even in transition records. Independent per-cell alternatives inside an ambiguous cycle do not prove exact ordering, cross-signal coherence, exact mutation time, or loss-free data. An assessment reports the number of checked records and values, ambiguous values, transition records, stable pre-FORCE/all-forced/restored records, mismatch count and first mismatch. Counter wrap, missing or inconsistent brackets, insufficient stable-phase evidence, failed restoration or missing functional PASS prevent a dynamic PASS. The journal and report are sealed with the other experiment evidence.

The old static semantic FAIL can coexist with `PASS_BOUNDED_TRANSITIONS`; it remains a genuine comparison against the unforced baseline, not an amended historical result. Previous experiments without the Counter journal cannot receive a retrospective dynamic PASS. `GENERAL_RESULT=EXPLORATORY_COMPLETE` describes completion of the requested Debug operations, not an official qualification. Exit code 0 now additionally requires semantic compatibility for forced plans, or static semantic PASS for unforced plans. A dynamic mismatch or unproven compatibility gives exit code 4, without any automatic retry. The legacy native paths and original validator retain their own original semantics. No real-time qualification is implied.

## 7. Moving the installation and troubleshooting

Use a physical ASCII directory with the inner name `S05_DEBUG_ACTIVE`. Spaces are supported. If your home path contains accented or non-Latin characters, use a suitable owner-writable physical ASCII location; do not use a symbolic link to bypass the native path contract. A fresh extraction in a different such directory needs no reconfiguration of paths. Startup registers its own `runs/` directory using an owner-only (0600) registration file, independent of the ordinary Linux umask.

If you move the entire already-used `S05_DEBUG_ACTIVE` directory, first stop all its sessions, and ensure the old installation no longer exists. Open a terminal in the moved directory. The following maintenance command runs Python without cache files and explicitly updates **only** the generated results registration after integrity, ownership and path checks. It preserves existing results and does not run MARTe2:

```sh
python3 -B start.py --relocate-results
```

Expected: `RESULTS_REGISTRATION=RELOCATED; existing results preserved`. If it reports `ALREADY_CURRENT`, nothing changed. A copied installation while the old one still exists is intentionally refused; use a fresh extraction for a second installation. Historical logs keep their original recorded paths, which are evidence rather than current runtime dependencies. Do not delete or edit the registration or run manifests to overcome an error.

For missing executable permissions, use a fresh ZIP extraction that preserves the supplied Unix modes rather than editing permissions blindly. For missing runtime libraries, platform mismatches, ownership failures, UDP mismatches or closeout errors, preserve the output and consult the laboratory maintainer. The original binaries are bundled unchanged and have not been newly qualified on different computers by this cleanup.

## 8. Package contents and provenance

The student edition retains the same scientific generator, validator, nine native binaries, native command protocol, exact plan catalog, and linear model. The generalized observation oracle and diagnostic reporting are updated in Python. It uses a reduced pinned static runtime copy rather than reconstructing the entire original research campaign. Only the three original English diagnostic modules are needed by the generalized adapter; their byte hashes are retained. Research-only campaign launchers, raw histories and obsolete instructions are not distributed in this student copy. Original research packages remain separately preserved by the maintainer. Developer-only internal files may retain legacy identifiers in English; they are not additional student menu entries.

The attribution and redistribution notice in this package still applies. This is a private review candidate, not clearance to distribute third-party binaries.
