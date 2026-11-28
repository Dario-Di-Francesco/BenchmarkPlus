# S06 MARTe Debug ACTIVE — Fast Track R1.1 change log

**Status:** native menu integration candidate. Offline testing only; native campaigns have not been qualified.

## Purpose

Connect the existing R1 student menu to the already implemented serial ACTIVE orchestrator, and make the one S05 native-scope plan easy to select without creating unrestricted FORCE permissions.

## Changes (S06 only)

1. Option 2 offers the unchanged S05 authenticated fixed 100 Hz / 20 s plan (MINIMAL; R_1 observed; S_1 FORCE=2001 and UNFORCE), with the S05-pinned SHA-256 verified before saving.
2. Option 2 retains advanced H4 planning, clearly indicating when the request is **OFFLINE ONLY**. An unqualified advanced plan does not become a native campaign plan.
3. Option 3 lists authenticated saved plans, previews DEVELOPMENT (3), ACCEPTANCE (10), and AD_HOC_TEST (1-10), and optionally dispatches to the pre-existing S06 serial engine **only** when both `S06_ACTIVE_NATIVE_GO=YES` has been separately set and the exact interactive phrase `RUN S06 ACTIVE CAMPAIGN` is entered.
4. Every iteration still passes all unchanged S05 native-scope checks, pin checks, one-shot launcher, official S05 ACTIVE verdict, UNFORCE evidence, shutdown and port closeout. Fail-closed without retry or automatic cleanup.

## Non-changes

- No S05 runtime, scientific logic, debug protocol, native binary, or original launcher was modified.
- No general FORCE permission, arbitrary scenario support, TEST-native profile, Exact33 or D30P100 promotion.
- No native MARTe2 run or TCP/UDP FORCE was performed during preparation.
- No student-public release, realtime timing or independent second-PC portability qualification.

## Native qualification needed

Perform a **separately approved** single native AD_HOC_TEST=1 on compatible isolated Ubuntu, review the original S05 ACTIVE result and complete lifecycle, then consider DEVELOPMENT=3 and ACCEPTANCE=10. Known shutdown anomaly may abort; do not bypass or auto-retry.
