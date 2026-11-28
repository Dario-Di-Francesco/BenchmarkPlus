# S05 Debug ACTIVE R0.7 Stage 3.6 — Unified S05/H4 student journey

**Scope:** UI/handoff implementation, isolated offline candidate. No live MARTe2 run in the authoring environment. The previous Ubuntu 20 and 100 Hz private evidence is not a validation of this new menu build.

## Approved student journey

1. Start S05. Choose **Create a new S05 scenario**, **Run an existing S05 scenario**, **View previous results**, or **Help**.
2. A just-created scenario can be taken directly into execution setup. Alternatively select any verified archived S05 scenario. The displayed frequency, duration and number of signals come from its authenticated metadata.
3. Choose **MINIMAL** or **TEST**. **DIAGNOSTIC is absent from the ACTIVE user interface**, without changing the original S05 generator or immutable profile files used by other editions.
4. Select between 1 and all signals in the chosen S05 scenario (dynamic count). Select actual available source points per signal (recommended source by default; optional FileWriter/Display). Then select among all **15 exact S03-H4 I11 operation combinations**, as permitted for the point and signal. At most one eligible terminal float64 GAM output can be marked for FORCE in the current proof scope. Choose H4 MONITOR period if requested.
5. A single review shows scenario, profile, frequency, duration, source/operation, FORCE value and limitations. Plans are technical artifacts managed internally and never appear as a separate student menu. The final **`y`** is the only native execution confirmation.
6. The existing private launcher performs its own authenticated-plan check, process ownership, port isolation, name/type/size mapping, evidence capture, and official verdict. The student's results display does not rewrite or reinterpret the official verdict. Known shutdown anomaly remains visible.

## Honest native availability

General multi-signal selection and 15 operation combinations are present in the *menu*. They have **not all been natively qualified**. The current native runtime authority remains unchanged, `require_private_smoke()`:

- MINIMAL, N=2 M=1 P=2, SEED=12345, CONST_VALUE=1000, frequency 100 Hz or a 20 Hz/20 s comparison, duration 12..30 s;
- only points `DDB_0/R_1`, `DDB_1/S_1` and exactly one FORCE for `S_1=2001` (other operations only inside this scope);
- TEST and all other scenario/target/operation combinations are **selection/preview only** and cannot launch MARTe2 from this menu until separately verified and authorized.

The existing `native_execution_authorized=False`, `force_authorized=False` and original execution guards remain enforced. The automatic plan file is saved only *after* the single explicit confirmation and is revalidated by the existing runtime. No native writes, sudo, network, real MARTe2, or FORCE were performed while creating this candidate.

## Deliberately unchanged

Generator `s05.py`, immutable profiles, scientific binary validator, common runner, launcher, MARTe2 ELF runtime, dynamic ACTIVE validation, H4 I12 reuse helpers and existing native protocol/safety policy. No installer or Debug IDLE/Core changes. All available signals are shown; not all signals are FORCE eligible.

## Validation

Offline unit tests include: S05-first menu, non-DIAGNOSTIC profile choice, nine-signal dynamic catalog, all 15 H4 combinations, TEST fail-closed, rejection of Timer FORCE, no native launch on cancellation, no native launch for unqualified selections, auto handoff only after explicit confirmation (mocked), and preserved official FAIL. Fresh extracted ZIP is rechecked for SHA-256 and executable bits. No native menu test on the user's Ubuntu yet.
