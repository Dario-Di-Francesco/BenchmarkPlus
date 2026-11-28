# S05 R0.7 Stage 3.9.2 — Targeted GAMTimer producer-alias fix

Scope: isolated private experimental 33-signal / 30-FORCE native trial only.
No change to the S05 generator, original scientific validator, native runner,
MARTe2 binaries, H4 transport, or the default S_1 active gate.

## Evidence and limitation

The 2026-11-22 Ubuntu 22 Hz / 20s experiment produced 440 records and the
original scientific validator returned BINARY_STATUS=PASS. However, the ACTIVE
controller exited 3 at DISCOVER with:

    DISCOVER incompatible/ambiguous shared ID: HelloWorldApp.Data.DDB_0.Counter

No FORCE/UNFORCE was attempted during this run. The real raw DISCOVER catalog
was not persisted in the previous trial: a GAMTimer output alias is a SOURCE-
BASED HYPOTHESIS, not a proven identification of the actual offending record.

The archived S05 generator wires GAMTimer.Out.Counter and GAMTimer.Out.Time
into DDB_0, and DebugService can register producer aliases against the same
memory ID. The former whitelist omitted exactly these two producer aliases.

## Minimal correction

Allow `HelloWorldApp.Functions.GAMTimer.Out.Counter` and `.Time` as SAME-ID
aliases only when the plan selects the matching `uint32` Counter or Time
canonical at `DDB_0`. Other aliases remain fail-closed; type, count, exact
names, unique IDs, plan integrity, protocol ownership and execution gating
remain unchanged. R/S FORCE permissions are not broadened by this change.

## Verification

The new synthetic test exercises both allowed cases plus type, size, ID,
source, producer direction, cross-signal and missing-canonical negative cases.
The full offline suite should pass. No native result is claimed for this fix.

## Native test caution

One controlled private retest with the exact, transcript-locked plan may
progress past DISCOVER; there is NO guarantee. Do not remove checks or retry
continuously on failure. If DISCOVER still fails, collect bounded raw catalog
in a *future separate* read-only diagnostic step (no FORCE) before changing
additional alias policies. No official S05 ACTIVE PASS is issued.
