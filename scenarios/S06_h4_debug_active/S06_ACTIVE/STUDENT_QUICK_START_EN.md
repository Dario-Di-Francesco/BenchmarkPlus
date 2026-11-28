# S06 SEMANTIC — installation and offline checks

This delivery authorizes **offline checks only**. A subsequent explicit Human
Authority decision is required before any native benchmark. Keep the previous
S06 installation and every result unchanged.

## Requirements
Reference native host: Ubuntu 22.04 LTS x86-64, normal non-root user, local
terminal, Python 3.10+, Bash and standard GNU/Linux utilities, private writable
physical ASCII-safe path (spaces allowed, no symlinks), readable /proc and
available loopback TCP 8080/UDP 8081. Native dynamic libraries are the bundled
nine ELF objects; compatible Ubuntu system libraries and ELF interpreter are
required. No existing MARTe2 installation, network download, pip or compiler
is needed for the standalone offline check. Do not set conflicting inherited
runtime overrides (including PYTHONPATH/PYTHONHOME, LD_* or MARTe2 roots).
Resource minima and second-host native behavior are not qualified.

## Install
1. Download the ZIP and the matching `.zip.sha256` sidecar into an ordinary
   download directory. Check its checksum using `sha256sum -c` from that directory.
2. Extract into a new private physical ASCII path. Do not overwrite any
   existing installation. Preserve original executable mode bits.
3. Enter the new extracted `S06_ACTIVE/` directory. Run
   `python3 -B start.py --check` (read-only hash checks) and
   `python3 -B start.py --host-check` (read-only host admission).
4. `python3 -B tests/run_offline_checks.py` runs only offline S06 tests; no
   real subprocesses, sockets or process signals are permitted by its guard.
   From the sibling `S05_DEBUG_ACTIVE/` directory,
   `python3 -B tests/run_offline_checks.py` runs the producer's 153 checks.
5. Open the menu with `python3 -B start.py`. Choose Help, Create scenario or
   Exit for offline UI inspection. **Do not confirm Start benchmark with y
   until separate native approval is recorded.** A menu launch initializes
   private result registration, but does not start MARTe2 by itself.
6. From `S06_ACTIVE/`, `python3 -B prepare_regression_plans.py --case ALL
   --materialize` prepares seven authenticated requests and their private
   runtime copies, without native execution. This writes only new private
   archives/plans/preparation evidence in the new installation. Keep the
   printed PLAN_FILE and SCENARIO_NAME for future approved native testing.
   Use `--case S06_113` or `--case 03` for just one plan. No automatic retry.
7. A genuine installation move requires closing local sessions and an explicit
   `python3 -B start.py --relocate-results` from the moved S06 directory.
   This modifies only generated registration, not any result. If the old
   installation still exists, use a fresh install instead. Historical absolute
   native evidence paths are not rewritten or requalified by relocation.

## Future native test sequence (not authorized by this delivery)
After Human Authority review of pacing, extended windows and path constraints,
start with a private AD_HOC_TEST 1 on a prepared basic plan, then case 03 mixed
operations and the previous 113-signal regression. For every run verify the
producer's complete original and dynamic evidence, journal, ownership, restore,
closeout, clean ports and absence of unknown errors. Inspect original Counter
continuity even when all Debug operations succeeded. Preserve both successes
and failures. Stop on any nonzero result, do not retry automatically. Follow
with DEVELOPMENT 3 and ACCEPTANCE 10 only after the preceding evidence is
accepted; repeat the original six-case stability matrix as separately approved.
A later native command or menu confirmation is a separate decision, not supplied
by the prepared JSON. No performance or official ACTIVE claim.
