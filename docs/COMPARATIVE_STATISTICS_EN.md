# Comparative Statistics — student reference (R4 Licensed, consolidated technical revision)

See the [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) for the end-to-end workflow. Later local testing exercised Concise and Extended for both S04 and S06. The final display-only correction did not republish those native reports. Extended was a conditional design preview; S04 profiles/durations and S06 native exposure differ across modes. No causal overhead conclusion or real-time qualification follows. Keep the original registered evidence and use exact supported producer lineage; do not migrate or edit evidence.

Comparative Statistics analyses existing, locally registered benchmark campaigns. It does not launch a benchmark or change debugger operations. Open the installed Benchmark+ main menu, choose 16 (Statistics), then 7 (Comparative Statistics). The submenu is:

```text
1) S04 - Core vs Debug Idle vs Debug ACTIVE
2) S06 - Core vs Debug Idle vs Debug ACTIVE
0) Back
```

Choose a family, then choose the report format before selecting campaigns.

```text
Select report format
1) Concise - On-screen summary table
2) Extended - Full PDF report
0) Back
```

Choose one existing campaign for each mode. The program checks original evidence, displays actual configuration and native verdicts, and asks for confirmation before displaying or publishing the results. A listed campaign is not yet admitted. If a required campaign is missing or invalid, return to the authorized producer workflow; never edit the campaign evidence or its registration to make a report pass.

**Concise** displays the same descriptive summary rows as the PDF. Close the
Matplotlib window to return to Benchmark+. If interactive graphics are
unavailable, the table appears in the terminal. Concise creates no report
files or dedicated reports directory. The native RAW unit and common scale
are unverified. SEMANTIC capture exposure may differ from the configured
duration. The summary supports descriptive use only, with no matched-window
comparison, causal inference or real-time qualification.

**Extended.** After successful publication, the report directory is printed and contains `comparison.pdf`, `comparison.json` and `SHA256SUMS.txt`. The PDF viewer is requested automatically on supported desktop systems. If unavailable, the files remain saved. The report includes distributions, box plots, parameters, diagrams, exact statistics and an audit appendix.

Read the report's scientific limits before interpreting it. The reports are descriptive, not real-time qualification or causal debugger overhead. Extended in the normal menu requests the approved conditional design preview. It assumes a common numeric RAW scale; its red nominal reference additionally assumes one RAW unit equals one microsecond. Neither assumption is verified. The nominal theoretical cycle period is not a certified deadline. A functionally admitted campaign may retain an official scientific FAIL.

Use your actual installed suite and registered results. No personal path or manually edited registration is required in the completed integrated workflow. The declared host and physical F02 path requirements remain in the Benchmark+ requirements guide. All runtime messages and documentation are in English except possible operating-system or third-party diagnostic text controlled by the host locale.


Extended reports are saved under `~/Benchmark Comparative Statistics Reports` in a private
unique directory. The direct viewer process is awaited when supported; a delegated
viewer may return before its window closes. A missing viewer does not invalidate
a successfully published bundle. The explicit advanced CLI flags `--s06-two-way`
and `--no-viewer` are diagnostic only; the ordinary menu never falls back to two
modes. Omitting `--design-preview` at the diagnostic CLI preserves descriptive
separate-axis presentation. Do not change registrations or relocate original runs.

R2.5.1 reuses the authenticated shared S06 ACTIVE Statistics R1.2 adapter.
The SEMANTIC appendix distinguishes the configured duration, planned ACTIVE
and native windows, observed exposure and recorded samples. Whole-run RAW
statistics are not matched-window comparisons. Static FAIL and bounded dynamic
PASS remain distinct; missing resource observations are not treated as zeros.
The Central Zoom remains a presentation of the original sample distribution.
