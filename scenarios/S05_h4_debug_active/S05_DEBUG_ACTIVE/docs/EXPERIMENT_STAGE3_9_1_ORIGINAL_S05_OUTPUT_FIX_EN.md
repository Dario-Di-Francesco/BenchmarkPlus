# Stage 3.9.1 — Original S05 report after exploratory 33/30 run

Stage 3.9 used EXPERIMENT_* counters as the only console summary and could print `RUN_DIR=NOT_AVAILABLE` even after the H3 runner created a results directory, because it required exactly one `RUN_DIR=` in the launcher log. Both `_marte_runner_execute` and the experiment launcher write the same path, producing two identical lines.

The revised driver uses the unique *value* of `RUN_DIR=`, not the number of occurrences. It authenticates the directory as a physical private `S05_DEBUG_ACTIVE/runs` child and reads original files only. A mismatched/missing directory is reported without inventing results.

The terminal now prints original S05 `runner_summary.txt` and `validation.txt`, plus the existing `debug_idle_validation.txt`, `s05_summary.txt` and a tail of the original MARTe2 `run.log`. It shows exploration-only 30-FORCE findings in a clearly separated final section. No scientific or official ACTIVE verdict is changed. Missing outputs are explicit. `--full-runtime-log` shows every runtime line.

For previously run Stage 3.9:

`python3 -B run_exact33_experiment.py --show-log /path/to/your/private/S05_DEBUG_ACTIVE/runs/s05_exact33_experiment_example.log`

The `--show-log` mode is read-only and does not start MARTe2, perform network operations, write to any results, or send any commands. Native trial `--run` remains an explicit, private experimental operation with its own typed confirmation and its original incomplete/partial status rules. It must never be presented as qualified PASS.
