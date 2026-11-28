# R1.2.0 S05–S06 interface contract

Scope: offline integration candidate, new SEMANTIC producer authoritative.

| Layer | Reuse / adaptation |
|---|---|
| Scientific source | Original `suite/scenarios/S05_academic/s05.py`, profiles and validator, byte-identical |
| Admission | `s05_general_run.eligibility`, exact reconstructed plan, `s05_prudential.scenario_geometry`, producer timing budget |
| Selection | Existing `_select_operations(quick=False)`, `_choose_force_value`, fixed monitor-period selector; S06 four-option and campaign navigation |
| Names | `s05_student_names.create`, `verify_archive`, canonical plan ID plus verified descriptive alias |
| Preparation | `s05_general_run.launch(..., prepare_only=True)` and original isolated `_worker` guard |
| Native handoff | S06 consent bound to plan hash, campaign/index/count, private request hash; inherited bounded one-use pipe consumed by local worker |
| Native controller | Original S05 general route and pinned 59-member private runtime; no S06 duplicate graph controller |
| UDP | Original continuous sequential receiver, or disjoint simultaneous receiver as determined by producer |
| Semantic validator | Original `validate_s05_binary.validate` plus `s05_binary_dag.validate_dynamic`; S06 calls these same functions to reassess sealed outputs |
| Completion | Exact S05 rc0, original functional binary PASS, dynamic PASS/PASS_BOUNDED_TRANSITIONS for FORCE or original static semantic PASS for no FORCE; independently authenticated evidence, clean closeout and runtime log policy |
| Evidence | Original request, scope, native output manifest, evidence manifest and all sealed members copied without rewriting; S06 own manifest and summary |

The original S05 plan schema `S05-H4-SELECTION-PREVIEW-1` is unchanged. S06
campaign schema is now `S06_SEMANTIC_CAMPAIGN_1`; original S05 evidence schema
`S05_GENERAL_PRIVATE_EXPLORATORY_1` / `S05_GENERAL_RESULT_1` is preserved.
`authenticated_active_verdict.json` now contains `S06_SEMANTIC_REASSESSMENT_1`
with separate `original`, `dynamic`, `dynamic_semantic_status` and
`shutdown_status`. `s06_functional_classification.json` keeps the S06 result
separate; official S05 PASS count is always zero, since SEMANTIC is exploratory.
The summary retains `functional_accepted_runs` and `official_s05_passes` as
separate fields. Do not interpret `authenticated_passes` (historical official
count, zero) as functional acceptance. All new results have RT qualification NO.

Original evidence lives at `runs/<descriptive run>/evidence/` and
`native_runs/<canonical native run>/`. The S06 captured copy is
`run_NNN/original_s05_evidence/evidence/...` and `native_runs/...`; validate
native configuration against the original path before relocation, not a
rewritten copy. Original paths and sealed results are not changed. The existing
S06 capture bound is 500 members/256 MiB per run; oversized results are preserved
at their original location and the campaign stops unverified. Historical capture
compatibility is retained for read-only display, not new scientific acceptance.

The pipe is a local consent transport, not a privilege boundary or cryptographic
proof of human identity. No stored plan grants execution. The worker still runs
its original local terminal, environment, isolation, plan, port and ownership
checks, and uses the original closeout. The standalone S05 still asks its own
literal confirmation when invoked directly. The S06 wrapper does not authorize
REAL/CODAC/Golden or network targets. Any implementation/contract incompatibility
requiring a scientific change is deferred to Human Authority review.

## Statistics handoff (future, no implementation in this candidate)
Use the native scope, not nominal DURATION, for denominators and exposure.
Original static status, dynamic status, actual records, Counter windows,
observed phase mode, restoration and resource sampling completeness are distinct.
Retain raw old schema support, use explicit schema dispatch and do not turn
bounded compatibility into a same-cycle or official ACTIVE PASS. Do not compare
old 20-second native captures directly against new 95–117-second windows without
an explicit comparability policy. Installer and Benchmark+ menu changes belong
to Clean Up V2 A2 and are outside this integration.
