"""H4 provenance around unchanged mathematical/plotting helpers."""
from collections import Counter
import hashlib
from pathlib import Path
import textwrap

from .h4_adapter import VALIDATOR_SHA256
from .r2_engine import _numeric_stats_only
from .r2_plots import describe_series, build_run_figure, build_campaign_figure
from .r2_pdf import _stats_rows, _interpretation, _plain, COMPARISON_RUNS_PER_PAGE
from .statistics_core import compute_statistics

VERSION = 'Statistics H4 R1.3 local-input integration candidate 2026-11-19'
CORE_SHA256 = '4a8780267ac6afae255ad0a9fb2e9d1e57236bc70a29f0d8f522b24a70ceb64f'
WARNINGS = [
    'Local functional/semantic evidence only; real-time measurements are NOT QUALIFIED.',
    'Raw UINT32 CycleTime physical unit is UNKNOWN. All zeros are retained; their cause is not established.',
    'ACCEPTANCE is a producer count/duration preset, not Human approval.',
    'Local functional/semantic repeatability is not statistical independent-run repeatability.',
    'Run binding uses recorded paths/status and self-referential run integrity, not an external origin seal.',
    'Retained campaign metadata is the local Statistics read, not a separate native manifest-byte attestation.',
    'Local source is revalidated after acquisition; hostile same-UID concurrent writers remain outside this guarantee.',
]


def _series(samples, selection):
    return dict(series_id='S04H4_S03H4_STATE1_THREAD1_CYCLE_TIME', numeric_kind='UINT32',
                sample_selection=selection, sample_count=len(samples), zero_count=samples.count(0),
                unit_state='UNKNOWN', measured_interval_state='UNKNOWN', warmup_policy='NONE_PROVEN')


def build_report(campaign, root, meta, metadata_sha, native, samples, selected_index=None):
    """Return report and calculation objects, shared with the campaign PDF."""
    stats = {index: compute_statistics(values) for index, values in samples.items()}
    native_rows = []
    rows = []
    for run in native['runs']:
        row = {key: run[key] for key in ('run_index', 'run_name', 'binary_sha256', 'csv_sha256',
                                       'shutdown', 'timing', 'functional', 'semantic', 'debug_idle', 'profile')}
        row['sample_count'] = run['samples']
        native_rows.append(dict(row))
        if run['run_index'] in samples:
            values = samples[run['run_index']]
            row.update(series=_series(values, 'COMPLETE_OBSERVED_SERIES_V1'),
                       statistics=_numeric_stats_only(stats[run['run_index']]),
                       visualization=describe_series(values, stats[run['run_index']]))
            rows.append(row)
    sources = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
               for name in ('h4_adapter.py', 'h4_report.py', 'h4_cli.py')}
    report = {
        'schema': 'statistics-h4-standalone-v2-' + ('run' if selected_index is not None else 'campaign') + '-v1',
        'tool': dict(name='Statistics H4', version=VERSION, statistics_core_sha256=CORE_SHA256,
                     h4_module_sha256=sources),
        'source': dict(family='S04_H4_STANDALONE_V2', scenario='S03H4', mode='DEBUG_IDLE',
                       campaign_id=meta['campaign_id'], profile=meta['profile'],
                       producer_purpose_preset=meta['purpose'],
                       requested_duration_seconds_per_run=meta['duration_seconds'],
                       campaign_dir=str(campaign), results_root=str(root),
                       input_mode='LOCAL_REGISTERED_READ_ONLY',
                       recorded_results_root=meta['results_root'], recorded_suite_root=meta['suite_root'],
                       campaign_json_sha256=metadata_sha, validator_sha256=VALIDATOR_SHA256,
                       verification_scope='LOCAL_ONLY_NOT_EXTERNAL_CERTIFICATION'),
        'admission': dict(native_campaign_status=native['campaign_status'],
                          runs_requested=native['runs_requested'], runs_validated=native['runs_validated'],
                          total_samples=native['total_samples'],
                          shutdown_counts=dict(Counter(r['shutdown'] for r in native['runs']))),
        'attestations': {},
        'interpretation': dict(performance_interpretation_allowed=False,
                               analysis_scope=('DESCRIPTIVE_SELECTED_RUN_ONLY' if selected_index is not None else
                                               'DESCRIPTIVE_POOLED_SAMPLES_NOT_INDEPENDENT_RUNS'),
                               warnings=list(WARNINGS)),
    }
    for key in ('measurement_eligibility', 'timing_valid', 'historical_human_acceptance',
                'source_origin_independently_attested', 'external_suite_hashes_reauthenticated_from_archive'):
        report['attestations'][key] = dict(value=native[key], origin='VALIDATOR_REPORT')
    report['attestations'].update(
        academic_qualification_eligibility=dict(value='NO', origin='STATISTICS_POLICY'),
        campaign_human_acceptance=dict(value='NO', origin='CAMPAIGN_METADATA_READ_BY_STATISTICS'),
        run_directory_binding=dict(value='RECORDED_PATH_AND_STATUS_MATCH;RUN_INTEGRITY_SELF_REFERENTIAL;'
                                         'NOT_ANCHORED_IN_CAMPAIGN_MANIFEST', origin='STATISTICS_POLICY'))
    if selected_index is not None:
        report['admission']['runs'] = native_rows
        report['selected_run'] = rows[0]
        report['series'] = _series(samples[selected_index], 'SELECTED_RUN_ONLY')
        return report, stats, None, None
    pool = tuple(value for index in sorted(samples) for value in samples[index])
    pooled = compute_statistics(pool)
    report.update(runs=rows, series=_series(pool, 'CONCATENATED_ALL_ADMITTED_RUNS_IN_INDEX_ORDER'),
                  statistics=_numeric_stats_only(pooled), visualization=describe_series(pool, pooled))
    return report, stats, pool, pooled


def identity_rows(report, json_sha):
    """Simple literal page rows, also inspectable without a PDF parser."""
    source = report['source']
    rows = ['S04-H4 / S03H4 DEBUG_IDLE', 'Campaign: ' + source['campaign_id'],
            'Schema: ' + report['schema'], 'Tool: ' + report['tool']['version'],
            'Profile: ' + source['profile'], 'Producer purpose preset: ' + source['producer_purpose_preset'],
            'Requested duration per run (not effective measured interval): ' +
            str(source['requested_duration_seconds_per_run']) + ' seconds',
            'Verification scope: ' + source['verification_scope'],
            'Native local status: ' + report['admission']['native_campaign_status'],
            'JSON SHA-256 (exact published bytes): ' + json_sha,
            'Validator SHA-256: ' + source['validator_sha256'],
            'Campaign metadata SHA-256 (local read only): ' + source['campaign_json_sha256'],
            'Statistics core SHA-256: ' + report['tool']['statistics_core_sha256'],
            'Analyzed local results root: ' + source['results_root'],
            'Input mode: ' + source['input_mode'],
            'Recorded results root: ' + source['recorded_results_root'],
            'Recorded suite root (not accessed): ' + source['recorded_suite_root']]
    rows += [name + ' SHA-256: ' + digest for name, digest in report['tool']['h4_module_sha256'].items()]
    rows += [name + '=' + str(item['value']) + ' | origin=' + item['origin']
             for name, item in report['attestations'].items()]
    rows += ['Warnings:'] + report['interpretation']['warnings']
    return rows


class _H4Pages:
    """A tiny H4 pager; never calls the Core-identity PDF composer."""
    def __init__(self, pdf):
        self.pdf, self.count = pdf, 0

    def chart(self, figure, title):
        self.count += 1
        figure.suptitle(textwrap.fill(_plain(title), 105), fontsize=12)
        figure.text(.94, .012, 'Page ' + str(self.count), ha='right', fontsize=8)
        try:
            self.pdf.savefig(figure)
        finally:
            figure.clear()

    def text(self, title, rows):
        from matplotlib.figure import Figure
        lines = []
        for row in rows:
            lines.extend(textwrap.wrap(_plain(row), 88, break_long_words=True, break_on_hyphens=False) or [''])
        for start in range(0, max(1, len(lines)), 42):
            figure = Figure(figsize=(8.27, 11.69))
            figure.text(.075, .95, 'STATISTICS / S04-H4 - S03H4 DEBUG_IDLE', fontsize=10, color='#2563eb')
            figure.text(.075, .90, _plain(title) + (' (continued)' if start else ''), fontsize=15, va='top')
            figure.text(.075, .84, '\n'.join(lines[start:start + 42]), fontsize=8.5, va='top',
                        linespacing=1.45, fontfamily='DejaVu Sans Mono')
            self.count += 1
            figure.text(.94, .025, 'Page ' + str(self.count), ha='right', fontsize=8)
            try:
                self.pdf.savefig(figure)
            finally:
                figure.clear()


def write_pdf(stream, report, samples, stats, pool, pooled, json_sha):
    """Stream a complete campaign report to the existing protected temp writer."""
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages
    with matplotlib.rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={'Title': 'S04-H4 campaign - ' + report['source']['campaign_id'],
                                       'Author': 'Statistics H4', 'Creator': VERSION,
                                       'Subject': 'Raw descriptive values; real-time NOT QUALIFIED',
                                       'CreationDate': None, 'ModDate': None}) as pdf:
            pages = _H4Pages(pdf)
            pages.text('Campaign identity and provenance', identity_rows(report, json_sha))
            rows = ['Every requested run was locally admitted; no excluded-run partial pool.']
            for run in report['runs']:
                rows.append(f"Run {run['run_index']:03d} | N={run['sample_count']} | {run['shutdown']}")
                rows.append('Timing: ' + run['timing'])
            pages.text('Run admission and shutdown', rows)
            pages.text('Pooled descriptive statistics', _stats_rows(report['series'], report['statistics']))
            pages.text('Pooled interpretation', _interpretation(report['series'], report['statistics'],
                                                               report['visualization']) + [
                       'Pool weights individual observations, not an unweighted average of run means.'])
            runs = sorted(samples.items())
            for start in range(0, len(runs), COMPARISON_RUNS_PER_PAGE):
                batch = runs[start:start + COMPARISON_RUNS_PER_PAGE]
                figure, _ = build_campaign_figure(batch, pool, pooled, report['source']['campaign_id'])
                pages.chart(figure, f'S04-H4 comparison rows {start + 1}-{start + len(batch)} of {len(runs)}; pool uses ALL runs')
            for run in report['runs']:
                index = run['run_index']
                pages.text(f'Run {index:03d} descriptive statistics', _stats_rows(run['series'], run['statistics']))
                provenance = [key + ': ' + str(run[key]) for key in (
                    'run_name', 'sample_count', 'binary_sha256', 'csv_sha256', 'shutdown',
                    'functional', 'semantic', 'debug_idle', 'timing')]
                pages.text(f'Run {index:03d} provenance and interpretation', provenance +
                           _interpretation(run['series'], run['statistics'], run['visualization']))
                figure, _ = build_run_figure(samples[index], stats[index], report['source']['campaign_id'], index)
                pages.chart(figure, f'S04-H4 Run {index:03d}; N={len(samples[index])}; unit UNKNOWN / NOT QUALIFIED')
            return pages.count
