# S05 R0.7 Stage 3.4 — narrow bounded live VALUE transition check

Observed on user Ubuntu, **20 Hz**: baseline `[1001,1001]`, first two FORCE
VALUE readings `[1001,2001]`, first two UNFORCE readings `[2001,1001]`.
Both commands ACKed; S05 binary contained two continuous 2001 records and
restored baseline; overall ACTIVE failed for live VALUE and known shutdown.
The trace is consistent with a delayed phase transition, not proof of its
underlying scheduling mechanism. DO NOT claim a native PASS yet.

Only S05 private FORCE and UNFORCE VALUE observations use at most four
reads with the existing 50 ms bounded gap. Two **consecutive** exact new
phase values remain required; an old-phase value is admitted only *before*
the first new-phase observation. Unexpected intermediate values, regression,
missing second match, malformed response and loss of private process abort.
All actual reads (including stale) remain in value_probe_evidence; the
returned forced/restored observations contain only the final strict pair.
Ordinary baseline and VALUE queries remain exactly two reads; no extra
commands beyond the bounded probes, no general-purpose FORCE authority.

All original scientific files, runtime binaries, H4 I12, runner, launcher,
plan validation, policy and verdict criteria stay unchanged. Experiment
remains non-RT-qualified, no runtime measurement or clean-shutdown claim.
