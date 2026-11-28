# S04 Core — academic H3 repeatability

Option 6 runs the H3-based academic orchestrator. It is separate from option 7,
which runs S03-H4 DEBUG_IDLE with the V2.1.1 campaign validator. This R4 copy
adds read-only package integrity admission before the existing Core orchestrator
loads shell configuration. Scientific analyzer bytes and calculations are unchanged.

The R4 starter supplies the authenticated bundled R2 runtime. This is an A1
installer-layout candidate; its ELF files are not the original A1 runtime files.
No previous R2/R3 installation or global MARTe root is required.

| Purpose | Serial H3 launches |
| --- | --- |
| DEVELOPMENT | 3 runs, 8 seconds each |
| ACCEPTANCE | 10 runs, 8 seconds each; no official acceptance |
| AD_HOC_TEST | Explicit positive count and duration |

Profiles MINIMAL, TEST and DIAGNOSTIC remain available. Cancel at the menu's
confirmation to start nothing. The orchestrator runs as a separate process;
never source it. Its `--help` path does not start a simulation. A direct execution
requires the starter's explicit runtime environment and separately authorized scope.

Core uses the physical registered results directory. Campaigns are created
exclusively under `.s04_academic_campaigns`; attributed H3 runs remain direct
children of the results root. No previous run/campaign/archive is overwritten,
repaired or republished. F02 ASCII spaces are supported.

New Core campaigns use the readable ID
`S04_CORE_YYYYMMDDThhmmssZ_DURATIONXCOUNT_PROFILE_HEX8` (e.g.
`S04_CORE_20261119T075507Z_8X3_TEST_7ff86ec7`). It records the requested
run duration and count; it is not evidence of successful execution. Old
`S04_...` directories remain unchanged and readable. The purpose is recorded
in campaign.json and not encoded in the ID.

Managed campaign directories are 0700 and files 0600, owned by the invoking UID.
The persistent `.campaign.lock` regular file is created once or opened read-only,
with retained descriptor and advisory flock. Presence alone does not mean busy.
Unsafe metadata or a conflicting lock stops without repair/deletion. The lock
is cooperative: same-UID replacement can defeat exclusion. Independent H3 runs
are not blocked, and an orphan child can outlive an interrupted campaign.

The H3 child receives only explicit runtime roots, PATH/locale, selected results
and campaign-local TMPDIR. No global fallback or automatic retry is introduced.
The analyzer reads evidence and writes reports to stdout. Its `verify-campaign`
operation independently checks seals, manifests, archive and sidecar without
extracting or repairing evidence. Hashes are not external signatures.

| Axis | Meaning |
| --- | --- |
| REPEATABILITY_STATUS | PASS, FAIL or INCONCLUSIVE scientific aggregate |
| CAMPAIGN_LIFECYCLE_STATUS | COMPLETED, ABORTED or FINALIZATION_INCOMPLETE |
| EVIDENCE_INTEGRITY_STATUS | Independent integrity evaluation |
| ACADEMIC_QUALIFICATION_ELIGIBILITY | YES only if all required local gates pass |
| MEASUREMENT_ELIGIBILITY | NO; no qualified real-time measurement |

Proven local scientific FAIL remains FAIL when trustworthy global evidence permits
it, even on interruption. Incomplete science is INCONCLUSIVE; aborted campaigns
cannot qualify. Verification of a seal is independent of science/integrity/lifecycle.
Provisional `analysis.json` and `report.txt` are not the final terminal status.
A missing terminal/partial archive remains preserved and cannot qualify.

Analyzer return codes 0/10/20 mean scientific PASS/FAIL/INCONCLUSIVE. Orchestrator
0 means completed workflow; 20 means operational stop/incomplete/abort; argument
errors use 2. The menu preserves producer identity and does not reclassify science.

The package guard verifies on-disk bytes only; it does not observe loaded modules,
processes, scheduling priority or physical timing. Known shutdown anomalies remain
OPEN. Real-time eligibility and Human acceptance remain NO. Historical R3 local
campaigns were reported by the owner; this R4 change received offline tests only.
New live Core/scenario/interruption/concurrency tests require separate named-scope
Human Authority authorization. Student/public release is not approved.
