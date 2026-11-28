# S06 MARTe Debug IDLE R0.4.1 — readable scenario names

Same S06 Core R16 interface: Create scenario / Run simulation / Help / Exit.

New archives use `S05_DEBUG_IDLE_N..._M..._P..._SEED..._C..._F..._D..._DDMMYYYYHHMM` with a same-minute numeric suffix if necessary. Legacy `S05_<12 hex>` archives remain unchanged and usable. The scientific scenario/configuration data are identical to the R0.3 generator. Only the physical archive identity, its metadata, references, and authenticated pins have changed.

`S06_IDLE_CORE_PARITY_R0_4_1_20261121/s06_idle_standalone.py` uses its sibling `S05_DEBUG_IDLE` source tree, in a NEW private isolated folder; do not overwrite any old trial files.

This is a developer candidate. Run menu/help and offline tests first. MARTe2 native test on Ubuntu is NOT yet performed for R0.4. Previous R0.2/R0.3 native evidence must not be relabelled as R0.4.

Avoid sudo and any real/CODAC/Golden target. Original R0.3 and S06 Core are unchanged.

R0.4.1 hotfix: the S06 serial engine's initial scenario-ID guard now admits the same strict readable-name syntax as the S05 generator. All actual scenario SHA/metadata and origin checks remain mandatory. The original R0.4 menu's named scenarios did not reach this engine preflight. This revision is not natively qualified.
