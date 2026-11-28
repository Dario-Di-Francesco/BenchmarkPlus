# S05 English / portability packaging correction — change log

Date: 2026-11-23. Separate private copy of the original 100-Hz single-FORCE
baseline, not an ACTIVE qualification or a modification of a prior archive.

- Replaced outdated `docs/STUDENT_QUICK_START_EN.md` with current menu,
  runtime prerequisites, path limitations, experiment confirmations,
  evidence locations and interpretation of ACTIVE/IDLE/semantic status.
- Translated `README_D30P100_IT.txt` and `README_TCP_PREFLIGHT_IT.txt`
  into `README_D30P100_EN.txt` and `README_TCP_PREFLIGHT_EN.txt`.
- Renamed the already-English `README_STUDENT_FIXED_DEMO_IT.txt` to
  `README_STUDENT_FIXED_DEMO_EN.txt` without changing its contents.
- Replaced cumulative root `README.md` with a short current introduction;
  archived its old contents verbatim in `docs/HISTORY_README_PRIOR_CANDIDATES_EN.md`.
- Replaced one hardcoded personal directory in a historical documentation
  example with a neutral placeholder; no execution script was affected.
- Removed five CPython 3.13 `.pyc` cache files. S05 uses original Python
  source and disables bytecode generation at the supported entry point.
- Added portability limitations and a language/package regression test;
  regenerated `SHA256SUMS.txt` for the new immutable payload.
- Preserved native ELF, DebugService, scientific generator, runner, all
  Debug controllers and gating policies byte-for-byte. Native tests and
  second-PC portability were NOT performed during this change.

**Open by design:** the inherited H3 F02 ASCII/no-symlink path policy remains
unchanged; arbitrary Unicode installation paths remain unsupported. Historical
paths embedded in compiled ELF debugging strings remain and are not known to
be runtime requirements. Both require separate scope and qualification if
removal becomes mandatory.
