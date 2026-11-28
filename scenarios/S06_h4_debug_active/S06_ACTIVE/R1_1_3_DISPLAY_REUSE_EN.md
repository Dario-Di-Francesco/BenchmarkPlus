# S06 ACTIVE R1.1.3 — Original S05 log and ACTIVE evidence display reuse

Scope: terminal/menu presentation only. R1.1.2 remains the native orchestration,
S05 official validation, known-shutdown separation and FORCE/UNFORCE authority.

- FULL (default) replays SHA-captured original `run.log` using S06 IDLE-style
  START/END delimiters and captured `active_session.txt` for each execution.
- CONCISE retains summaries and active data. VERBOSE also displays the S05
  native launcher log. Mode can be selected in student menu or CLI `--display`.
- Both original S05 verdict and independent S06 functional classification remain
  visible and never merged. Known shutdown is not called a clean S05 PASS.
- The final campaign summary includes counts, stop reason and artifact location.
- After ABORT, only available captured data are labelled PARTIAL / UNVERIFIED.
- The previous-campaign viewer is read-only and rejects SHA manifest tampering,
  unexpected extra files, links and unsafe paths before rendering.
- The viewer is scoped to the package's S06 ACTIVE namespace; previous S05 or
  S06 Core/IDLE extractions are never modified or scanned implicitly.

No changes: S05 files, compiled MARTe2, one-S_1 force profile, validators,
port checks, no-retry policy, qualified status or campaign manifest semantics.
All new tests use temporary synthetic fixtures; no native MARTe2 or FORCE run.
