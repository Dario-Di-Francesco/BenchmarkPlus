S05 ACADEMIC / MARTe DEBUG ACTIVE — D30P100 HOMOGENEOUS PRIVATE TRIAL
2026-11-23 — ISOLATED EXPERIMENT (not qualified; not a student release)

PURPOSE AND HYPOTHESIS
A controlled comparison with the earlier 33 TRACE / 30 MONITOR case:
- Original scientific scenario S05_215d6522377d (N=5, M=5, P=5,
  SEED=222, CONST_VALUE=222, 22 Hz, 20 s, MINIMAL profile).
- The scientific model records 33 signals, but the ACTIVE selection is
  exactly 30 R/S signals: R_1..R_5 and S_1..S_25.
- Every selected signal requests TRACE + VALUE + MONITOR + FORCE.
- TRACE=30, MONITOR=30 with requested period 100 ms; FORCE=30, VALUE=30.
- Counter, Time and State1_Thread1_CycleTime are NOT selected for ACTIVE,
  although they remain in the unchanged scientific configuration.
- TRACE and MONITOR are run in SEPARATE phases, not simultaneous commands.
- The 30 FORCE values come from the original SEED=222 plan;
  s05_exact33_prepare.py remains unchanged.

COMPARABILITY AND LIMITATIONS
- From the earlier 33-TRACE case, the principal selection change is the
  reduction to the same 30 signals for both TRACE and MONITOR. The UDP
  decoder, protocol, 30-ms pacing, DebugService, MARTe2 Core, runtime and
  scientific validator are not changed for this experimental comparison.
- Positive observations cannot by themselves establish that MONITOR-phase
  datagrams are exclusively MONITOR data; delayed TRACE packets with the
  same signal IDs might also be accepted. This limitation remains open.
- The UDP-volume/heterogeneous-selection hypothesis is not fully resolved
  by the D30P100 native observation.
- Native execution is locked to one exact scenario and plan; there is no
  general-purpose permission for arbitrary Debug selections.
- Typed DISCOVER and local process/socket ownership are checked before FORCE.
- UNFORCE and value restoration are mandatory best-effort closeout duties;
  if uncertain, do not retry without inspecting the complete logs.
- Every outcome remains EXPERIMENTAL, not an official S05 ACTIVE PASS.
- The known MARTe2 shutdown anomaly and absence of RT qualification remain.
- Launcher RC=10 is an experimental diagnostic outcome, not an official PASS.
- Identical RUN_DIR messages from the H3 runner and wrapper are accepted;
  differing RUN_DIR values fail closed.

UBUNTU x86-64 PRIVATE TEST PROCEDURE
1. Verify the supplied archive SHA-256; extract into a NEW private physical
   ASCII-safe directory, with no symlinks. Do not overwrite another candidate.
2. From S05_DEBUG_ACTIVE, run `python3 -B run_s05_d30p100.py --check`.
   This is read-only and does NOT start MARTe2 or issue FORCE.
3. Confirm that local TCP 8080 / UDP 8081 and other MARTe2 processes are idle;
   the launcher checks the same conditions immediately before execution.
4. From S05_DEBUG_ACTIVE, run `python3 -B run_s05_d30p100.py` only when a
   deliberate controlled native trial is permitted. This launches a real
   process and can issue local FORCE/UNFORCE after explicit confirmation.
5. Review all 30 displayed FORCE values. Type exactly `RUN S05 D30P100` to
   execute ONE local trial. There is no automatic retry. New writes are
   confined to the private run results location.
6. Preserve the complete run directory, launcher log, active_session.txt,
   run.log, runner_summary.txt, validation.txt, s05_summary.txt and hashes.

RECORDED PLAN IDENTIFIERS
- Earlier D30 homogeneous comparison candidate plan SHA-256:
  dd93bd77da7e4316f9f6173796fa5ab797efe305c3f8562256ee342416d601b0
- Later D30P100 revision (MONITOR requested 500 -> 100 ms) plan SHA-256:
  d94f11c644a02a757154d13497938b9a0d7fd2391927902fc07f9117a2f8e6fa
  Use the exact pinned plan and gate in the packaged implementation as the
  authoritative runtime identity; do not edit stored plan manifests.

No native MARTe2 execution was performed to prepare this documentation
translation. Previous Ubuntu evidence remains historical, not a new test.
