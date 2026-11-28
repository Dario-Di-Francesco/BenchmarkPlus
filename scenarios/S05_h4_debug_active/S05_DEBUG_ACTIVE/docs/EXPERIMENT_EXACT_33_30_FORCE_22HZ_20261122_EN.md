# S05 R0.7 private experiment — exactly 33 signals / 30 FORCE / 22 Hz

## What this is

An **exploratory, unqualified, one-scenario native MARTe2 test** explicitly
requested after the 2026-11-22 student's guided menu selection. The original
user terminal plan SHA-256 is:

`f6c0b974f9864cdefc6c37978e8a414d3842333344645a5c7913dc9d171936cf`

Authenticated input scenario: `S05_215d6522377d` with N=5, M=5, P=5,
SEED=222, FREQ=22 Hz, DURATION=20 s, CONST_VALUE=222; profile MINIMAL.

The entire catalog (33 signals) is selected. The three timing/counter entries
use TRACE+VALUE; every R_1..R_5 / S_1..S_25 uses
TRACE+VALUE+MONITOR+FORCE, with the **30 exact user-entered values** embedded
in `s05_exact33_prepare.py`. MONITOR period: 500 ms. CONCISE console output.
The source code recomputes the original plan SHA-256; it refuses any mismatch.

## Distinction: exploratory observations are NOT an official PASS

The original S05 generator, native H3 common runner, academic scientific
validator, ACTIVE native one-shot gate and official ACTIVE assessor are **left
unchanged**. The new exact-case launcher and bridge are separate file paths.
The experiment does not publish an official S05_ACTIVE_PASS / FAIL for the
30-FORCE case: the old ACTIVE validator cannot validate dependent-signal
changes from forcing intermediate/root signals.

Expect the unchanged S05 scientific validator's semantic result to be FAIL
when a forced value appears. This does not mean the controller necessarily
failed. Known upstream MARTe2 shutdown anomalies remain separate.

## Native scope and safeguards

- Run only in a *new, isolated, private Ubuntu 22.04 x86-64 copy*, no sudo.
- No REAL, CODAC, Golden, network outside loopback, PREINSTALL or system changes.
- Real application is started at most once after literal typed confirmation
  `RUN EXACT 33`. The only authorized scenario and plan are pinned.
- Original launcher still checks pinned core/component/debug ELF SHA-256 hashes,
  authenticated generated scenario, original validator, and session ownership.
- TCP 8080 / UDP 8081 must be idle. Force-capable client TCP ownership is
  re-attested for every FORCE / UNFORCE.
- Program attempts all 30 FORCE values, observes VALUE responses, enables
  TRACE for 33 signals, MONITOR for 30 signals, then disables both and attempts
  UNFORCE for every touched signal, with reverse-order cleanup.
- An error or deadline triggers best-effort cleanup. If the app exits before
  cleanup can complete, the evidence **will say this**, not claim restoration.
- The original H3 runner's 20-second timeout and process reap remain in force.
- The controller's ~15-second deadline is intended to reserve closeout time;
  successful completion under 20 seconds is **not guaranteed**.
- The result preserves `s05_output.bin`, `s05_summary.txt`, `active_session.txt`,
  `validation.txt`, `run.log`, H3 results manifest and a separate experiment log.
- An exploratory complete-observation status is **not** real-time
  qualification, scientific PASS, or a general authorization for 30 FORCE.

## User steps (human-run only)

1. Download and SHA256-check the new ZIP, extract into a fresh directory under
   `$HOME` that is separate from the S05 R0.7 Stage3.8 copy.
2. Run `python3 -B s05_exact33_prepare.py` in `S05_DEBUG_ACTIVE`.
   Expect `EXPERIMENT_PREPARED=PASS` and no MARTe2 process.
3. On Ubuntu, only with free 8080/8081 and no other MARTe2 sessions, run
   `python3 -B run_exact33_experiment.py --run` from the same directory.
4. Inspect the plan and enter literal `RUN EXACT 33` to start one native test.
5. Save the terminal output and the private `runs/` result directory.

All shell commands must be explained before the user executes them.
