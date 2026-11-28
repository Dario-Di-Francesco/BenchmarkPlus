# MARTe2 Benchmark Suite — S05 MARTe Debug ACTIVE

**Academic private experimental edition — English review candidate, 26 November 2026**

S05 generates reproducible data-copy workloads, runs the bundled MARTe2 v1.10.4 and MARTe Debug runtime on a private local target, and validates recorded binary data. It is intended for laboratory exercises, not for a plant or a real-time-qualified system. The approved four-choice student menu is integrated at Benchmark+ option 12.

## Requirements

- Ubuntu 22.04 LTS, x86-64, a normal local user (not root), and a local interactive terminal for native experiments.
- Python 3.10 (the Ubuntu 22.04 system Python), Bash, standard GNU/Linux utilities, and the system shared libraries required by the bundled ELF runtime (glibc, libstdc++ and libgcc_s; the static inspection also found libm and the bundled MARTe2.so). No Python packages need to be downloaded.
- An owner-writable **physical ASCII path** on a local Linux filesystem. ASCII letters, digits, spaces, dots, underscores and hyphens are supported; symbolic links and non-ASCII path components are not supported by the inherited native path contract. A user's name need not match the developer's name. Choose a neutral ASCII directory if your home path is unsuitable.
- Free local storage for the package, per-run private runtime copies, and binary results. The launcher checks its disk budget before execution. Loopback TCP 8080 and UDP 8081 must be available. Do not run another MARTe2/Debug session at the same time.

No installation into system directories, `sudo` or external network service is required. Do not inherit runtime overrides from another project. Use a fresh terminal.

## Start within Benchmark+

Install Benchmark+ using its single authenticated installer. Launch the suite and
select **12) S05 — MARTe Debug ACTIVE**. The main menu number and all other
scenarios are unchanged. The first entry registers the external private
`<Benchmark results root>/S05_DEBUG_ACTIVE` directory. The central installer
registration is authoritative; the embedded module has no standalone results
fallback or relocation command. Select the central results directory before
starting any of the registered producer modules.

```text
MARTe2 Benchmark Suite — S05 MARTe Debug ACTIVE
1) Create S05 scenario
2) Run S05 scenario
3) S05 help
0) Back to main menu
```

New scenarios and experiment directories use the existing R10 naming format
`S05_DEBUG_ACTIVE_N2_M2_P2_SEED2_C2_F2_D2_261120261650` (local minute timestamp),
with a collision suffix as needed. The original scientific ID and authenticated
files remain distinct from the descriptive name. Legacy names display verified
parameters and the actual original identity; no creation date is inferred.
See [the current student guide](docs/STUDENT_QUICK_START_EN.md) for the private
experiment, offline preparation and separate original/dynamic verdicts. The
fixed experimental routes remain available through their original gated CLI
helpers, not as additional entries in the student menu. The old R11 installation
and evidence are not migrated.

## Important limitations

- The prudential region permits an exploratory attempt; it does not guarantee a successful result. Technical admission, local confirmation, ownership, acknowledgements and restoration checks still apply.
- The generalized route now checks stable downstream FORCE propagation using the authenticated scenario DAG, and reports UDP rejections more precisely. The previous native mismatch has not been reproduced natively with this fix. The separate session closeout issue remains open; see the student guide. No new native run was performed.
- For sequential observation, one UDP receiver now stays active during enable, observation, OFF acknowledgements and a bounded local quiet check. Raw received datagrams are retained; neither the native ring nor the socket queue is purged. No loss-free delivery, same-cycle attribution or real-time performance claim is made. The simultaneous disjoint route remains unchanged.
- The generalized route additionally assesses binary values with the original DAG and authenticated Counter reads before and after each FORCE/UNFORCE. Stable records require exact expected values; measured transition records are checked against bounded compatible values, not an exact intra-cycle history. `validation_original.json` remains unchanged and `validation_dynamic.json` is separate. An incomplete journal cannot establish semantic compatibility. The original validator, runtime binaries, native control protocol and recommendation catalog are unchanged. The R10 naming-capable generator and its pinned derivation adapter are retained. The full original research history is maintained separately and is not part of the student package.
- **Redistribution is not yet cleared.** Review [third-party attribution and redistribution status](docs/UPSTREAM_CANDIDATE_NOTICES.md) before handing this package to students or publishing it. Some unchanged binary debug metadata contains original build-machine paths. These are not required loader paths in the static inspection; removing them would require a separately verified binary build or sanitization decision.
