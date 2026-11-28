# S05 Debug ACTIVE R0.7 Stage 3 — One sealed native-session verdict

Date: 2026-11-22. Development state: **OFFLINE CODE / SYNTHETIC TESTS ONLY**.
The native S05 float64 FORCE/UNFORCE trial has not been demonstrated by this package.

## Minimal implementation (REUSE FIRST)

Parent: authenticated S05 R0.7 Stage 2 (91/91 offline tests). S03-H4 ACTIVE
R4.2 SHA256 `23574aaf0a90b0fef55db300d2601416d8270dde3b8da5930e600e0753342ca8`
informs the single-verdict policy. The unchanged S05 scientific validator
remains independent and can deliberately report a semantic mismatch under FORCE.

Only the following ACTIVE-owned files were changed/added:

- `s05_active_verdict.py`: **new** read-only post-finalization evaluation and
  opt-in exclusive publication of `s05_active_result.json`. Reads the exact
  H3 `results.sha256` manifest and checks all listed files, excludes the
  unchanged H3 `configuration.marte` exception, requires a single controller
  evidence JSON, compares session identifiers with the authenticated S05 plan,
  invokes the Stage 2 dynamic S05 binary/protocol validator, and binds the
  resulting verdict to the SHA256 of the original H3 manifest.
- `suite/launcher/s05_h4_debug_active_entry.sh`: targeted post-run checks for
  reaped runner and clear TCP/UDP ports, using the *existing* I12 passive
  helper. For private ACTIVE only, invokes the new verdict **after H3 finalize**;
  discovery-only behavior is unchanged. No native execution mode was added.
- `tests/test_s05_r07_single_verdict.py`: 12 offline positive/negative cases;
  the embedded-Python syntax test was updated to include the one new snippet.

All S05 Core, Debug IDLE, scientific generator, scientific validator, runner,
wrapper, MARTe2 Core, Components, and DebugService ELF binaries are unchanged.
No installation, sudo, network access, or native FORCE was performed.

## Official contract

- Output basename: `s05_active_result.json` in that run's directory.
- Schema: `S05_ACTIVE_SINGLE_VERDICT_V1`.
- Only public evaluated verdicts: `S05_ACTIVE_PASS` and `S05_ACTIVE_FAIL`.
- Evaluated PASS returns exit code 0; evaluated FAIL returns 1.
- Invalid/missing/unsealed evidence, wrong mode or duplicate report: **no new
  official verdict**, exit code 3, with a clear `S05_ACTIVE_ASSESSMENT_BLOCKED`.
- The previous `FINAL_RESULT` in the original runner summary remains a *legacy
  diagnostic only*; it is never a second official verdict.
- RT qualification remains `OUT_OF_SCOPE_NOT_VALIDATED`; same-cycle TCP/UDP
  alignment is NOT VERIFIED.

A PASS requires exact plan/scenario provenance, a complete and unchanged H3
manifest, original S05 structural/counter/time checks, unmodified signals,
a contiguous authorized force interval with baseline before and after,
verified VALUE / TRACE / MONITOR evidence as selected, FORCE and UNFORCE
observations, owned TCP session, runtime markers, an explicitly reaped runner,
cleared 8080/8081 ports, and **clean** MARTe2 shutdown (including a
planned SIGINT on GNU `timeout` exit 124 with complete stop markers and no
known/unknown runtime errors). A protocol ACK alone
never establishes success.

A previously observed `KNOWN_ANOMALY` shutdown yields **S05_ACTIVE_FAIL** for
this strict end-to-end contract, even if FORCE effects are observed. The report
preserves individual component PASS statuses and the specific failure reason.
This is intentionally stricter than the earlier diagnostic-only R0.6 labels.

## Evidence-integrity boundary

The original H3 runner always finalizes `results.sha256` *before* this official
report is created. Modifying that runner to include a post-finalization report
would violate its immutable responsibilities and make self-reference awkward.
Instead, this report is created with exclusive file creation (`O_EXCL` and
`O_NOFOLLOW`) and contains the SHA256 of the **unchanged original manifest**.
The report itself is therefore **not an entry in the original H3 manifest**.
A downstream consumer must verify the referenced manifest digest and its
contents; the report is not a cryptographic signature.

The CLI can also review an existing finalized run without writing by omitting
`--publish`. It does **not** start MARTe2 or issue debugger commands. The
existing launcher invokes it only after a private session, following H3
finalization. No native simulation is authorized by this documentation.

## Test evidence and limits

104/104 offline tests PASS, including 13 new sealed-run tests (clean synthetic
PASS, known shutdown anomaly FAIL, missing port proof FAIL, ACK-only FAIL,
planned clean timeout 124 PASS, manifest absent/corrupt BLOCKED, DISCOVER-only BLOCKED, unlisted evidence
BLOCKED, duplicate report refusal, symlink refusal and closeout marker
rejection). No actual S05 native ACTIVE session was tested in this stage.

Remaining integration obligations: qualify float64 FORCE/UNFORCE using native
Ubuntu S05 data; verify actual TRACE and MONITOR UDP evidence; investigate
known MARTe2 shutdown anomalies; and only then broaden one-shot to dynamic
student-selected scenarios. Installer and Benchmark+ menu are out of scope.
