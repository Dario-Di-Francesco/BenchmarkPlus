"""English academic PdfPages report from one verified in-memory R2 analysis.

No evidence re-reads, independent statistics engine, pyplot or new dependency.
"""
import hashlib
from pathlib import Path
import textwrap

from .r2_plots import build_campaign_figure, build_run_figure

PDF_VERSION = 'R2-PHASE2-PDF-CANDIDATE'
COMPARISON_RUNS_PER_PAGE = 8  # pagination only; no campaign/run-count limit


def _plain(value):
    # Treat source text as literal text rather than TeX/MathText commands.
    return ''.join(c if c.isprintable() else ' ' for c in str(value)).replace('$', r'\$')


class _Pages:
    def __init__(self, pdf):
        self.pdf = pdf
        self.count = 0

    def save(self, fig, *, chart=False):
        self.count += 1
        fig.text(0.95, 0.025 if not chart else 0.012,
                 'Page ' + str(self.count), ha='right', fontsize=8,
                 fontfamily='DejaVu Sans', color='#475569')
        try:
            self.pdf.savefig(fig)
        finally:
            fig.clear()

    def text(self, title, rows):
        """Paginated text tables; wrap every field, hash and source reason."""
        from matplotlib.figure import Figure
        lines = []
        for row in rows:
            lines.extend(textwrap.wrap(_plain(row), width=90,
                         break_long_words=True, break_on_hyphens=False) or [''])
        for start in range(0, max(1, len(lines)), 43):
            fig = Figure(figsize=(8.27, 11.69))
            fig.text(0.075, 0.94, 'STATISTICS / S04', fontsize=10,
                     fontweight='bold', color='#2563eb')
            header = _plain(title) + (' (continued)' if start else '')
            fig.text(0.075, 0.90, textwrap.fill(header, 62),
                     fontsize=16, fontweight='bold', va='top', color='#0f172a')
            fig.text(0.075, 0.835, '\n'.join(lines[start:start+43]),
                     fontsize=9, linespacing=1.45, va='top',
                     fontfamily='DejaVu Sans Mono', color='#0f172a')
            self.save(fig)

    def chart(self, fig, title):
        fig.suptitle(textwrap.fill(_plain(title), width=108),
                     fontsize=13, fontweight='bold')
        self.save(fig, chart=True)


def _stats_rows(series, stats):
    rows = ['Metric                              Value', '-' * 75]
    fields = [('Sample count (N)', series['sample_count']),
              ('Zeros (included)', stats['zero_count']),
              ('Nonzero samples', stats['nonzero_count']),
              ('Distinct values', stats['distinct_count'])]
    fields += [(label, stats[key]) for label, key in (
        ('Minimum', 'min'), ('Maximum', 'max'), ('Range', 'range'),
        ('Mean', 'mean'), ('Median / P50', 'median'),
        ('Population std (denominator N)', 'population_std'),
        ('Sample std (denominator N-1)', 'sample_std'),
        ('Sample std availability', 'sample_std_availability'),
        ('First quartile Q1', 'q1'), ('Third quartile Q3', 'q3'),
        ('Interquartile range (IQR)', 'iqr'),
        ('MAD from median (unscaled)', 'mad_from_median'))]
    fields += [(name, value) for name, value in stats['percentiles'].items()]
    rows += [f'{label:<35} {value if value is not None else "Unavailable"}'
             for label, value in fields]
    rows += ['', 'Percentiles use the frozen core Type 7 interpolation.',
             'Decimal estimators: six places, nearest/ties-to-even rounding.',
             'Physical unit: UNKNOWN; no conversion to seconds or nanoseconds.',
             'Official histogram: 10 core bins (one collapsed bin if constant).',
             'Figures: 20 display-only bins; zoom never filters statistics.']
    return rows


def _interpretation(series, stats, visualization):
    return [
        f"Observed N={series['sample_count']}; zeros={stats['zero_count']}. All zeros are retained; their cause is not established by this analysis.",
        f"Observed median={stats['median']}; Q1={stats['q1']}; Q3={stats['q3']}; IQR={stats['iqr']}; MAD={stats['mad_from_median']}.",
        f"Full-range display contains {visualization['full']['visible_samples']} observations; the central zoom omits {visualization['zoom']['outside_samples']} observations from view only.",
        'Box plots show quartiles, median, Tukey whiskers and fliers; fliers are descriptive observations, not established errors.',
        'Zoom policy: ' + visualization['zoom_policy'],
        'No warmup boundary or effective measured interval has been proven.',
        'No causal inference, hypothesis test or real-time qualification is made.',
    ]


def write_campaign_pdf(stream, verified, report, pooled_samples, pooled_stats,
                       run_stats, *, report_json_sha256):
    """Write exactly the campaign/entries already used to publish the JSON.

    run_stats maps index -> the SAME Statistics object used for that JSON row.
    PdfPages uses vector Figure objects and does not require a graphical session.
    """
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages

    # Context-local settings do not switch the user's GUI backend.
    with matplotlib.rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={
                'Title': 'S04 campaign descriptive statistics - ' + verified.campaign_id,
                'Author': 'Statistics Academic', 'Subject': 'Descriptive raw CycleTime; real-time performance NOT qualified',
                'Creator': PDF_VERSION, 'Keywords': 'S04, descriptive, offline, CycleTime',
                'CreationDate': None, 'ModDate': None}) as pdf:
            pages = _Pages(pdf)
            source, eligibility = report['source'], report['eligibility']
            rows = [
                'S04 CAMPAIGN / ACADEMIC DESCRIPTIVE REPORT',
                'Campaign ID: ' + verified.campaign_id,
                'Report implementation: ' + PDF_VERSION,
                'Analysis schema: ' + report['schema'],
                'Profile / mode: ' + str(source['profile']),
                'Requested duration per run (source metadata only): ' +
                str(source['requested_duration_seconds_per_run']) + ' seconds',
                '',
                'Verification: ' + source['verification_status'],
                'Lifecycle: ' + source['campaign_lifecycle_status'],
                'Evidence integrity: ' + source['evidence_integrity_status'],
                'Repeatability (source-declared): ' + source['repeatability_status'],
                'MEASUREMENT_ELIGIBILITY=' + source['measurement_eligibility'],
                'Physical timing unit: UNKNOWN / NOT QUALIFIED',
                f"Runs requested: {eligibility['runs_requested']}; included: {eligibility['runs_included']}; excluded: {eligibility['runs_excluded']}",
                '', 'Warnings:',
            ] + report['interpretation']['warnings'] + [
                '', 'Reading order / section headings:',
                '1. Campaign identity and local provenance',
                '2. Every requested run: inclusion, verdict and reason',
                '3. Pooled campaign descriptive statistics and comparison',
                '4. Each included run: statistics, provenance and four panels',
                '5. Interpretation, glossary and limitations',
            ]
            pages.text('Campaign identity and scope', rows)
            identities = ['Campaign directory (provenance only): ' + source['campaign_dir'],
                          'Local verification scope: ' + source['verification_scope'],
                          'JSON SHA-256 (exact published bytes): ' + report_json_sha256]
            identities += [key + ': ' + str(source[key]) for key in (
                'analyzer_sha256', 'manifest_sha256', 'statistics_core_sha256')]
            # Identify renderer source too; do not infer MARTe lineage not present in evidence.
            for filename in ('r2_engine.py', 'r2_plots.py', 'r2_pdf.py', 'r2_pdf_output.py'):
                digest = hashlib.sha256(Path(__file__).with_name(filename).read_bytes()).hexdigest()
                identities.append(filename + ' SHA-256: ' + digest)
            identities += [
                'MARTe2 version lineage: not independently established by available report metadata.',
                'Hashes prove local identity relative to captured evidence, not external authentication.',
            ]
            pages.text('Local provenance and SHA-256 references', identities)
            rows = ['Run        Included   Verdict / Reason', '-' * 75]
            for entry in report['runs']:
                rows += [f"Run {entry['index']:03d}    {'YES' if entry['eligible'] else 'NO'}        {entry['run_verdict']}",
                         'Reason (literal source value): ' + str(entry['reason']), '']
            pages.text('All requested runs: inclusion and exclusions', rows)
            pages.text('Pooled campaign statistics',
                       _stats_rows(report['series'], report['statistics']))
            rows = ['Run      N        Mean           Median         P95            Zeros', '-' * 78]
            for entry in report['runs']:
                if entry['eligible']:
                    st = entry['statistics']
                    rows.append(f"{entry['index']:03d}      {entry['series']['sample_count']:<8} {st['mean']:<14} {st['median']:<14} {st['percentiles']['P95']:<14} {st['zero_count']}")
            rows += ['', 'Rows are individual-run estimates. The pool weights observations by sample count; it is never an unweighted average of run means.']
            pages.text('Per-run comparison table', rows)
            runs = [(r.run_index, r.samples) for r in verified.eligible_runs]
            for start in range(0, len(runs), COMPARISON_RUNS_PER_PAGE):
                batch = runs[start:start+COMPARISON_RUNS_PER_PAGE]
                fig, _ = build_campaign_figure(batch, pooled_samples, pooled_stats, verified.campaign_id)
                pages.chart(fig, f'Campaign four-panel figure | Comparison rows {start+1}-{start+len(batch)} of {len(runs)} | Pool uses ALL {len(runs)} included runs')
            by_index = {r.run_index: r for r in verified.eligible_runs}
            for entry in report['runs']:
                if not entry['eligible']:
                    continue
                index = entry['index']
                run = by_index[index]
                pages.text(f'Run {index:03d} descriptive statistics',
                           _stats_rows(entry['series'], entry['statistics']))
                provenance = [key + ': ' + str(value) for key, value in entry['source'].items()]
                provenance += ['', 'Observed distribution:'] + _interpretation(
                    entry['series'], entry['statistics'], entry['visualization'])
                pages.text(f'Run {index:03d} provenance and notes', provenance)
                fig, _ = build_run_figure(run.samples, run_stats[index], verified.campaign_id, index)
                pages.chart(fig, f'Run {index:03d} four-panel figure | N={entry["series"]["sample_count"]} | Unit not qualified')
            rows = _interpretation(report['series'], report['statistics'], report['visualization'])
            rows += [
                '', 'Glossary and interpretation limits:',
                'Raw CycleTime: observed UINT32 values from State1_Thread1_CycleTime; no physical time unit is inferred.',
                'Pooled: concatenated raw samples from admitted PASS runs in index order, including zeros.',
                'Population standard deviation uses N; sample standard deviation uses N-1 when available.',
                'IQR: Q3 minus Q1. MAD: median absolute deviation from the median, without scaling.',
                'Comparison: per-run estimates and distributions can differ; the pool does not establish independent-run repeatability.',
                'Exclusions: only explicitly eligible PASS runs contribute to the pool; all requested runs are listed above.',
                'Central zoom: Tukey fences plus padding, or a nominal interval for zero IQR; outside observations remain in all numerical results.',
                'Constant values: a nominal-width display bar is not instrument precision.',
                'Local integrity is not external certification. Source-declared timing/eligibility does not authorize performance interpretation.',
                'MEASUREMENT_ELIGIBILITY=' + source['measurement_eligibility'],
                'REAL-TIME PERFORMANCE: NOT QUALIFIED. No causal explanation for zeros is established.',
            ]
            pages.text('Interpretation, glossary and limitations', rows)
            return pages.count
