# R0.7 Stage 3.2 — Exact S05 DISCOVER / same-storage alias correction

**Purpose:** remedy the false DISCOVER rejection seen on Ubuntu 22.04.5 on
2026-11-22.  The authentic private session returned 40 names and a verified
owned loopback socket, but previously rejected `DDB_0.R_1` because its runtime
ID 0 also belongs to `G_1.In.R_1`, `IOGAM_Writer.In.R_1`, and
`ConstantGAM.Out.R_1`.  Similarly `DDB_1.S_1` ID 4 shares expected S05 GAM/
writer broker aliases. All observed selected aliases were `float64`, 1 element.

MARTe Debug's original `DebugServiceBase::RegisterSignal()` groups signals by
`memoryAddress` and registers separate names as aliases of the same signal ID.
Therefore global uniqueness of a runtime ID **across aliases** is not a valid
S05 contract.  Uniqueness is still required **between separately selected
DataSource targets**, and the exact canonical selected DataSource name is still
required.

## Minimal delta

- Only `s05_active_bridge.resolve_discovery()` and its private helper changed.
- The selected canonical DataSource, type, elements and valid `uint32` ID are
  mandatory. Other names with the same ID must be recognizable S05 broker
  aliases for **that same signal**, with the exact same type and element count.
- Other DataSource names, cross-signal names, unrecognized functions, duplicate
  canonical names, invalid IDs, and selected-ID collisions still fail closed.
- `s05_active_runtime.interpret_discovery()` and the private native controller
  already call this function; they need no code changes.
- H4 reuse, S05 source model, scientific generator and validator, H3 runner,
  wrapper, launcher, original ELF binaries, menus and official sealed verdict
  are **byte-identical** to the Stage 3.1 parent.

## Evidence and scope

- Parent SHA-256: `55ed68849082986666f7a8f2451a7ca485c74d5fe3f1c81936d9b8bc936841c9`.
- 104 existing offline tests + 15 new = **119/119 PASS** in the authoring
  container with no MARTe2 process, network, UDP or live FORCE.
- Representative real 11-row alias subset from the Ubuntu DISCOVER output was
  used for positive tests; all 40 original records were not provided.
- Synthetic protocol with alias IDs checks that FORCE/UNFORCE logic can pass
  after mapping; negative synthetic case verifies an invalid alias prevents FORCE.
- Runtime suitability, live FORCE/UNFORCE and shutdown **remain unverified**;
  historical shutdown anomaly remains open. A synthetic PASS is not an official
  native PASS. `--execute` stays blocked and the private one-shot boundaries
  remain intact. No repeated real trial was run in the authoring environment.
