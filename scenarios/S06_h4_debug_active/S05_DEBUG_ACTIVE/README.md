# MARTe2 Benchmark Suite — S05 Core

**Academic private experimental edition — English review candidate, 26 November 2026**

S05 generates reproducible data-copy workloads, runs the bundled MARTe2 v1.10.4 and MARTe Debug runtime on a private local target, and validates recorded binary data. It is intended for laboratory exercises, not for a plant or a real-time-qualified system. The existing four-choice student menu is unchanged.

## Requirements

- Ubuntu 22.04 LTS, x86-64, a normal local user (not root), and a local interactive terminal for native experiments.
- Python 3.10 (the Ubuntu 22.04 system Python), Bash, standard GNU/Linux utilities, and the system shared libraries required by the bundled ELF runtime (glibc, libstdc++ and libgcc_s; the static inspection also found libm and the bundled MARTe2.so). No Python packages need to be downloaded.
- An owner-writable **physical ASCII path** on a local Linux filesystem. ASCII letters, digits, spaces, dots, underscores and hyphens are supported; symbolic links and non-ASCII path components are not supported by the inherited native path contract. A user's name need not match the developer's name. Choose a neutral ASCII directory if your home path is unsuitable.
- Free local storage for the package, per-run private runtime copies, and binary results. The launcher checks its disk budget before execution. Loopback TCP 8080 and UDP 8081 must be available. Do not run another MARTe2/Debug session at the same time.

No installation into system directories, `sudo`, external network service or separate Benchmark+ installation is required. Do not inherit runtime overrides from another project. Use a fresh terminal.

## Install and start

1. Extract the ZIP into a new owner-private directory. Preserve the executable bits and the inner directory name `S05_DEBUG_ACTIVE`. Keep existing installations and results separate.
2. Open a terminal **inside `S05_DEBUG_ACTIVE`**. The following command reads every static file named in the manifest and checks its SHA-256. It does not execute MARTe2 or change files:

   ```sh
   sha256sum --quiet -c SHA256SUMS.txt
   ```

   `--quiet` suppresses individual successful checks; `-c` checks the listed hashes. Silence and exit status zero indicate success.
3. In that same directory, the following command starts Python in no-bytecode mode (`-B`) and performs S05's read-only startup integrity check (`--check`). Expected: `S05_STATIC_INTEGRITY=PASS`.

   ```sh
   python3 -B start.py --check
   ```

4. Optionally run the supplied offline checks. The following command executes the offline test harness, which uses temporary fixtures, simulated wire operations and shell syntax checks, but does not start MARTe2 or open network sockets. Expected: the test suite reports `OK`.

   ```sh
   python3 -B tests/run_offline_checks.py
   ```

5. Start the menu in the same directory. `-B` suppresses Python cache files. The first startup creates a private local `runs/` directory and its registration; no native experiment starts until you explicitly select Run and confirm.

   ```sh
   python3 -B start.py
   ```

```text
MARTe2 Benchmark Suite — S05 Core
1) Create S05 scenario
2) Run S05 scenario
3) S05 help
0) Back to main menu
```

New student scenarios and generalized experiment directories use readable `S05_DEBUG_ACTIVE_N2_M2_P2_SEED2_C2_F2_D2_26112026165032`-style names. The original scientific ID and authenticated files remain unchanged. In this standalone edition, option 0 exits S05. Read [the current student guide](docs/STUDENT_QUICK_START_EN.md) for examples, operation selection, result interpretation and moving an installation. The [English frontier plot](docs/S05_PRUDENTIAL_FRONTIER_REFERENCE.png) shows the approved linear model.

## Important limitations

- The prudential region permits an exploratory attempt; it does not guarantee a successful result. Technical admission, local confirmation, ownership, acknowledgements and restoration checks still apply.
- The generalized route now checks stable downstream FORCE propagation using the authenticated scenario DAG, and reports UDP rejections more precisely. The previous native mismatch has not been reproduced natively with this fix. The separate session closeout issue remains open; see the student guide. No new native run was performed.
- For sequential observation, one UDP receiver now stays active during enable, observation, OFF acknowledgements and a bounded local quiet check. Raw received datagrams are retained; neither the native ring nor the socket queue is purged. No loss-free delivery, same-cycle attribution or real-time performance claim is made. The simultaneous disjoint route remains unchanged.
- The generalized route additionally assesses binary values with the original DAG and authenticated Counter reads before and after each FORCE/UNFORCE. Stable records require exact expected values; measured transition records are checked against bounded compatible values, not an exact intra-cycle history. `validation_original.json` remains unchanged and `validation_dynamic.json` is separate. An incomplete journal cannot establish semantic compatibility. The original generator, validator, runtime binaries, native control protocol and recommendation catalog are unchanged. The full original research history is maintained separately and is not part of the student package.
- **Redistribution is not yet cleared.** Review [third-party attribution and redistribution status](docs/UPSTREAM_CANDIDATE_NOTICES.md) before handing this package to students or publishing it. Some unchanged binary debug metadata contains original build-machine paths. These are not required loader paths in the static inspection; removing them would require a separately verified binary build or sanitization decision.
