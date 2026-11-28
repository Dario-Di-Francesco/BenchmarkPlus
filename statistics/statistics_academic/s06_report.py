"""S06 identity wrapper over frozen Statistics math/plots/PDF table helpers.

No new estimator or native scientific judgement is implemented here.
"""
import hashlib
from pathlib import Path
import textwrap
from .s06_diagram import block_diagram

from .r2_engine import _numeric_stats_only
from .r2_plots import build_campaign_figure, build_run_figure, describe_series
from .r2_pdf import _interpretation, _plain, _stats_rows, COMPARISON_RUNS_PER_PAGE
from .statistics_core import compute_statistics
from .s06_adapter import CORE_SHA, CYCLE_NAME

VERSION = 'S06-STATISTICS-DEV-R1'
WARNING = (
    'Raw UINT32 CycleTime values only; physical unit and real-time performance NOT QUALIFIED.',
    'S04/S05 functional and semantic results are not independent real-time certification.',
    'Every observed zero is included; the cause of zeros is not established.',
    'Known shutdown anomalies remain visible, not treated as clean termination.',
    'Requested duration is a preset; measured interval and warmup boundary are not proven.',
    'A local authenticated-source check is not independent external origin certification.',
)


def series(values, label):
    stat = compute_statistics(values)
    return dict(series_id='S06_S05_CYCLE_TIME', sample_selection=label,
                numeric_kind='UINT32', sample_count=stat.count,
                zero_count=stat.zero_count, nonzero_count=stat.nonzero_count,
                unit_state='UNKNOWN', measured_interval_state='UNKNOWN',
                warmup_policy='NONE_PROVEN'), stat


def _row(run):
    ser, stat = series(run.samples, 'COMPLETE_OBSERVED_SERIES')
    return dict(index=run.index, run_id=f'run_{run.index:03d}', eligible=True,
                run_verdict=run.run_verdict, scientific_verdict=run.scientific_verdict,
                shutdown_status=run.shutdown_status, timing_status=run.timing_status,
                bin_sha256=run.bin_sha256, validation_sha256=run.validation_sha256,
                series=ser, statistics=_numeric_stats_only(stat),
                visualization=describe_series(run.samples, stat))


def build_report(campaign, *, index=None):
    by_index = {run.index: run for run in campaign.eligible_runs}
    if index is not None and index not in by_index:
        raise ValueError('SELECTED_RUN_NOT_ELIGIBLE')
    rows = []
    for entry in campaign.run_entries:
        number = entry['INDEX']
        if number in by_index:
            row = _row(by_index[number])
        else:
            row = dict(index=number, run_id=f'run_{number:03d}', eligible=False,
                       run_verdict=entry['RUN_VERDICT'],
                       scientific_verdict=entry.get('S05_SCIENTIFIC_VERDICT', 'UNKNOWN'),
                       shutdown_status=entry.get('S05_SHUTDOWN_STATUS', 'UNKNOWN'),
                       reason=entry.get('REASON', 'UNKNOWN'))
        rows.append(row)
    if index is None and not by_index:
        raise ValueError('NO_ELIGIBLE_PASS_RUNS')
    report = {
        'schema': 'statistics-academic-s06-' + ('run' if index is not None else 'campaign') + '-v1',
        'tool': dict(name='Statistics Academic', version=VERSION,
                     statistics_core_sha256=CORE_SHA),
        'source': dict(kind='S06_CORE_S05', campaign_id=campaign.campaign_id,
                       scenario_id=campaign.scenario, profile=campaign.profile,
                       producer_purpose=campaign.purpose,
                       requested_duration_seconds_per_run=campaign.duration,
                       cycle_time_column=CYCLE_NAME,
                       analyzer_sha256=campaign.analyzer_sha256,
                       scenario_config_sha256=campaign.scenario_config_sha256,
                       manifest_sha256=campaign.manifest_sha256,
                       verification_status=campaign.verification.get('VERIFICATION_STATUS'),
                       campaign_lifecycle_status=campaign.verification.get('CAMPAIGN_LIFECYCLE_STATUS'),
                       evidence_integrity_status=campaign.verification.get('EVIDENCE_INTEGRITY_STATUS'),
                       repeatability_status=campaign.verification.get('REPEATABILITY_STATUS', 'UNKNOWN'),
                       measurement_eligibility=campaign.verification.get('MEASUREMENT_ELIGIBILITY', 'NO'),
                       verification_scope='LOCAL_PINNED_SOURCES_NOT_EXTERNAL_CERTIFICATION'),
        'admission': dict(runs_requested=len(campaign.run_entries),
                          runs_included=len(by_index),
                          runs_excluded=len(campaign.run_entries)-len(by_index),
                          included_indices=sorted(by_index),
                          excluded_indices=[r['index'] for r in rows if not r['eligible']]),
        'runs': rows,
        'interpretation': dict(performance_interpretation_allowed=False,
                               analysis_scope='DESCRIPTIVE_SELECTED_RUN_ONLY' if index is not None
                               else 'DESCRIPTIVE_POOLED_SAMPLES_NOT_INDEPENDENT_RUNS',
                               warnings=list(WARNING)),
    }
    if index is not None:
        row = next(r for r in rows if r['index'] == index)
        report.update(selected_run=row, series=row['series'],
                      statistics=row['statistics'], visualization=row['visualization'])
        return report, {index: compute_statistics(by_index[index].samples)}, None, None
    pool = tuple(value for run in campaign.eligible_runs for value in run.samples)
    s, pooled = series(pool, 'CONCATENATED_ELIGIBLE_RUNS_IN_INDEX_ORDER')
    report.update(series=s, statistics=_numeric_stats_only(pooled),
                  visualization=describe_series(pool, pooled))
    run_stats = {r.index: compute_statistics(r.samples) for r in campaign.eligible_runs}
    return report, run_stats, pool, pooled


class _S06Pages:
    """Small S06 heading wrapper around existing R2 table and plot builders."""
    def __init__(self, pdf):
        self.pdf, self.count = pdf, 0

    def save(self, fig):
        self.count += 1
        fig.text(.95, .015, f'Page {self.count}', ha='right', fontsize=8)
        try:
            self.pdf.savefig(fig)
        finally:
            fig.clear()

    def text(self, title, rows):
        from matplotlib.figure import Figure
        lines = []
        for line in rows:
            lines.extend(textwrap.wrap(_plain(line), width=88,
                                      break_long_words=True, break_on_hyphens=False) or [''])
        for start in range(0, max(len(lines), 1), 42):
            fig = Figure(figsize=(8.27, 11.69))
            fig.text(.075, .95, 'STATISTICS / S06 CORE', fontsize=10, fontweight='bold')
            fig.text(.075, .90, _plain(title) + (' (continued)' if start else ''), fontsize=15, va='top')
            fig.text(.075, .835, '\n'.join(lines[start:start+42]), fontsize=8.5,
                     linespacing=1.45, va='top', fontfamily='DejaVu Sans Mono')
            self.save(fig)

    def chart(self, fig, title):
        fig.suptitle(textwrap.fill(_plain(title), 106), fontsize=12)
        self.save(fig)


def write_campaign_pdf(stream, campaign, report, run_stats, pooled_samples, pooled_stats, json_digest):
    """Reuse R2 statistics, R2 panels and protected PdfPages output plumbing."""
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages
    source, admission = report['source'], report['admission']
    with matplotlib.rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={
                'Title': 'S06 Core descriptive Statistics - ' + campaign.campaign_id,
                'Author': 'Statistics Academic', 'Creator': VERSION,
                'Subject': 'Descriptive raw CycleTime; NOT REAL-TIME QUALIFIED',
                'CreationDate': None, 'ModDate': None}) as pdf:
            pages = _S06Pages(pdf)
            identity = [
                'S06 CORE - ACADEMIC STATISTICS (DEV_ONLY)',
                'Campaign ID: ' + campaign.campaign_id,
                'Scenario: ' + campaign.scenario,
                'Profile: ' + campaign.profile,
                'Purpose: ' + campaign.purpose,
                'Requested duration per run (not an observed interval): ' + str(campaign.duration),
                'Verification status: ' + str(source['verification_status']),
                'Lifecycle status: ' + str(source['campaign_lifecycle_status']),
                'Evidence integrity: ' + str(source['evidence_integrity_status']),
                'Source repeatability status: ' + str(source['repeatability_status']),
                'Real-time measurement eligibility: ' + str(source['measurement_eligibility']),
                f"Requested runs: {admission['runs_requested']}; included: {admission['runs_included']}; excluded: {admission['runs_excluded']}",
                'JSON SHA-256 (exact published bytes): ' + json_digest,
                'Captured S04 analyzer SHA-256: ' + source['analyzer_sha256'],
                'S05 archived selected configuration SHA-256: ' + source['scenario_config_sha256'],
                'Manifest SHA-256: ' + source['manifest_sha256'],
                'Statistics Core SHA-256: ' + report['tool']['statistics_core_sha256'],
                'Warnings:', *WARNING,
            ]
            pages.text('Campaign identity and local provenance', identity)
            pages.save(block_diagram(campaign.simulation_context, campaign.profile, 'S06 CORE'))
            rows = ['Run inclusion / native S05 scientific result / shutdown', '-' * 70]
            for row in report['runs']:
                rows.append(f"Run {row['index']:03d} | included={row['eligible']} | {row['run_verdict']} | science={row['scientific_verdict']} | shutdown={row['shutdown_status']}")
                if row.get('reason'):
                    rows.append('Reason: ' + row['reason'])
            pages.text('Run admission and shutdown', rows)
            pages.text('Pooled descriptive statistics', _stats_rows(report['series'], report['statistics']))
            pages.text('Pooled interpretation', _interpretation(
                report['series'], report['statistics'], report['visualization']) +
                ['Pool weights observations, not unweighted run means.'])
            runs = [(r.index, r.samples) for r in campaign.eligible_runs]
            for start in range(0, len(runs), COMPARISON_RUNS_PER_PAGE):
                batch = runs[start:start + COMPARISON_RUNS_PER_PAGE]
                fig, _ = build_campaign_figure(batch, pooled_samples, pooled_stats, campaign.campaign_id)
                pages.chart(fig, f'S06 comparison rows {start+1}-{start+len(batch)} of {len(runs)}; pool uses ALL admitted runs')
            for run in campaign.eligible_runs:
                row = next(row for row in report['runs'] if row['index'] == run.index)
                pages.text(f'Run {run.index:03d} descriptive statistics',
                           _stats_rows(row['series'], row['statistics']))
                pages.text(f'Run {run.index:03d} provenance and interpretation', [
                    'Binary SHA-256: ' + row['bin_sha256'],
                    'Validation SHA-256: ' + row['validation_sha256'],
                    'Shutdown: ' + row['shutdown_status'],
                    'Scientific verdict: ' + row['scientific_verdict'],
                    'Timing: ' + row['timing_status'],
                    *_interpretation(row['series'], row['statistics'], row['visualization'])])
                fig, _ = build_run_figure(run.samples, run_stats[run.index], campaign.campaign_id, run.index)
                pages.chart(fig, f'S06 Run {run.index:03d}; N={len(run.samples)}; unit UNKNOWN / NOT QUALIFIED')
            return pages.count
