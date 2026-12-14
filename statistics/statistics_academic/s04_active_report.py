"""R2.3-style RAW Statistics presentation using the installed R5.2 engine.

Unlike the historical standalone this module never imports a fixed RAW archive.
Math, four-panel charts, JSON publication and PDF page framing are reused from
existing Statistics. H4_ACTIVE_PASS is functional, NOT a scientific or RT PASS.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from .statistics_core import compute_statistics, format_six
from .r2_plots import build_run_figure, build_campaign_figure
from .r2_pdf import _Pages

VERSION = 'S04 ACTIVE Statistics R2.3 A2 DEV - genuine local RAW'
WARNINGS = (
    'H4_ACTIVE_PASS is the official functional verdict only; it does not overwrite historical H4 scientific diagnostics.',
    'Scientific campaign PASS = NOT_CLAIMED. Measurement eligibility = NO.',
    'Raw CycleTime is UINT32, physical unit UNKNOWN; zeros are retained without explanation.',
    'Real-time qualification is OUT_OF_SCOPE_NOT_VALIDATED; SAME_CYCLE is NOT_VERIFIED.',
    'MONITOR/TRACE message counts are observations, never rates or latency measurements.',
    'The unchanged native R4.2-B validator authenticates local input; external origin is not independently attested.',
)


def _sums(values):
    stat = compute_statistics(values)
    ps = dict(stat.percentiles)
    return {'count': stat.count, 'zero_count': stat.zero_count,
            'minimum_raw': stat.min, 'maximum_raw': stat.max,
            'mean_raw_6dp': format_six(stat.mean),
            'median_raw_6dp': format_six(stat.median),
            'p95_raw_6dp': format_six(ps['P95']),
            'population_std_raw_6dp': stat.population_std,
            'sample_std_raw_6dp': stat.sample_std,
            'unit': 'UNKNOWN'}


def build_report(context, raw):
    meta = context['meta']
    by_index = {row['index']: row for row in context['rows']}
    selected = []
    for item in raw:
        verified = by_index[item['index']]
        selected.append({
            'index': item['index'],
            'raw': _sums(item['values']),
            'binary_sha256': item['binary_sha256'],
            'csv_sha256': item['csv_sha256'],
            'active_verdict': verified['active_verdict'],
            'legacy_h4_scientific_status': verified['legacy_scientific_status'],
            'force_requested': verified['force_requested'],
            'restoration_status': verified['restoration_status'],
            'restoration_verified': verified['restoration_verified'],
            'closeout_status': verified['closeout_status'],
            'monitor_counts': verified['monitor_samples_by_signal'],
            'trace_counts': verified['trace_observations_by_signal'],
            'trace_count_basis': verified['trace_count_basis'],
            'monitor_period_ms_configured': verified['monitor_period_ms'],
            'force_values': verified['force_values'],
            'force_values_verified_in_file': verified['verified_force_values_in_file'],
            'force_phases_in_file': item['force_phases'],
        })
    all_values = [v for item in raw for v in item['values']]
    return {
        'schema': 'statistics-s04-active-genuine-raw-v1',
        'tool_version': VERSION,
        'source': {'campaign_id': meta['campaign_id'], 'purpose': meta['purpose'],
                   'scenario': 'S03H4', 'mode': 'DEBUG_ACTIVE',
                   'native_validation': context['native']['status'],
                   'manifest_sha256': context['manifest_sha256'],
                   'producer_manifest_sha256':
                   '3b2e0c04d8ed6b4555e0be032c8e827bd9f9dffde172d85ba975f76c95e3b6a3',
                   'origin_independently_attested': 'NO'},
        'scope': {'runs_requested': context['native']['runs_requested'],
                  'runs_validated': context['native']['runs_validated'],
                  'runs_presented': len(selected),
                  'run_indices': [x['index'] for x in selected],
                  'scientific_campaign_pass': context['summary']['scientific_campaign_pass'],
                  'measurement_eligibility': 'NO',
                  'real_time_qualification': 'OUT_OF_SCOPE_NOT_VALIDATED',
                  'same_cycle': 'NOT_VERIFIED',
                  'raw_cycle_time_unit': 'UNKNOWN'},
        'pooled_raw': _sums(all_values),
        'runs': selected,
        'verdicts_all_admitted_runs': dict(Counter(r['active_verdict'] for r in context['rows'])),
        'legacy_h4_statuses_all_admitted_runs':
            dict(Counter(r['legacy_scientific_status'] for r in context['rows'])),
        'interpretation': {'scope': 'DESCRIPTIVE_AUTHENTICATED_RAW_ONLY',
                           'scientific_pass_claimed': False,
                           'warnings': list(WARNINGS)},
    }


def _cycle_timeline(run, campaign_id):
    from matplotlib.figure import Figure
    from matplotlib.ticker import ScalarFormatter
    rows = run['rows']
    counter = [r[0] for r in rows]
    figure = Figure(figsize=(11.69, 8.27), facecolor='white')
    figure.suptitle('S04 ACTIVE | ' + campaign_id + ' | run ' + str(run['index']).zfill(3),
                    fontsize=13, color='#142b45')
    axes = figure.subplots(3, 1)
    for ax, (signal, col) in zip(axes[:2], (('SentinelScalarA', 3), ('SentinelScalarB', 4))):
        ax.step(counter, [r[col] for r in rows], where='mid', lw=1.15)
        phase = run['force_phases'].get(signal)
        if isinstance(phase, dict):
            forced = phase.get('during')
            if (isinstance(forced, list) and len(forced) == 2 and
                    all(type(x) is int for x in forced)):
                ax.axvspan(forced[0]-.5, forced[1]+.5, alpha=.20,
                           label='Recorded FORCE phase')
        ax.set_ylabel(signal + ' (UINT32)', fontsize=8)
        ax.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
        ax.grid(alpha=.25)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=7)
    axes[2].plot(counter, [r[2] for r in rows], lw=.9)
    zeros = [(r[0], r[2]) for r in rows if r[2] == 0]
    if zeros:
        axes[2].scatter([p[0] for p in zeros], [0]*len(zeros), s=15, label='Raw zeros retained')
        axes[2].legend(fontsize=7)
    axes[2].set_xlabel('FileWriter Counter (record index, NOT physical time)')
    axes[2].set_ylabel('CycleTime (UNKNOWN unit)', fontsize=8)
    axes[2].grid(alpha=.25)
    figure.subplots_adjust(left=.11, right=.95, top=.88, bottom=.115, hspace=.35)
    figure.text(.5,.02,'Genuine raw BIN/CSV UINT32; ACTIVE functional PASS only; RT NOT QUALIFIED',
                ha='center', fontsize=9, color='#41576b')
    return figure


def images(raw, report):
    """Yield the installed R5.2 four-panel graphics and ACTIVE raw timelines."""
    cid = report['source']['campaign_id']
    if len(raw) > 1:
        pooled = [v for r in raw for v in r['values']]
        stats = compute_statistics(pooled)
        for start in range(0, len(raw), 8):
            batch = raw[start:start+8]
            figure, _ = build_campaign_figure([(r['index'],r['values']) for r in batch],
                                             pooled, stats, cid)
            yield 'CAMPAIGN_CHART_' + str(start//8+1).zfill(3) + '.png', figure
    for run in raw:
        figure, _ = build_run_figure(run['values'], compute_statistics(run['values']), cid,
                                     run['index'])
        yield 'RUN_CHART_' + str(run['index']).zfill(3) + '.png', figure
        yield 'RUN_TIMELINE_' + str(run['index']).zfill(3) + '.png', _cycle_timeline(run, cid)


def write_pdf(stream, report, raw, json_sha256):
    """PDF uses original Statistics R5.2 paginated writer and chart functions."""
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib import rc_context
    with rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={
                'Title': 'S04 Debug ACTIVE Statistics | ' + report['source']['campaign_id'],
                'Author': 'MARTe2 Benchmark+ Statistics', 'Creator': VERSION,
                'Subject': 'Authenticated RAW data, descriptive statistics only',
                'CreationDate': None, 'ModDate': None}) as pdf:
            pages = _Pages(pdf)
            source = report['source']; scope = report['scope']
            pages.text('S04 MARTe Debug ACTIVE | authenticated RAW data', [
                'Campaign: ' + source['campaign_id'],
                'Purpose: ' + source['purpose'],
                'Native campaign admission: ' + source['native_validation'],
                'Runs requested / validated / displayed: ' +
                    f"{scope['runs_requested']} / {scope['runs_validated']} / {scope['runs_presented']}",
                'Source campaign manifest SHA-256: ' + source['manifest_sha256'],
                'Trusted producer source manifest SHA-256: ' + source['producer_manifest_sha256'],
                'Published JSON SHA-256: ' + json_sha256,
                'Scientific campaign PASS: ' + scope['scientific_campaign_pass'],
                'Measurement eligibility: ' + scope['measurement_eligibility'],
                'Real time: ' + scope['real_time_qualification'],
                'Same cycle: ' + scope['same_cycle'],
                'Raw CycleTime physical unit: UNKNOWN',
                'Raw zeros retained (no outlier deletion).',
            ] + list(WARNINGS))
            pooled = report['pooled_raw']
            pages.text('Pooled RAW CycleTime Statistics',
                       [f'{k}: {v}' for k, v in pooled.items()])
            lines = ['Run / N / Zeros / Mean / Median / P95 / ACTIVE / Historical H4']
            for run in report['runs']:
                s = run['raw']
                lines.append(f"{run['index']:03d} / {s['count']} / {s['zero_count']} / "
                             f"{s['mean_raw_6dp']} / {s['median_raw_6dp']} / "
                             f"{s['p95_raw_6dp']} / {run['active_verdict']} / "
                             f"{run['legacy_h4_scientific_status']}")
            pages.text('Per-run comparison', lines)
            if len(raw) > 1:
                all_values = [v for r in raw for v in r['values']]
                for start in range(0, len(raw), 8):
                    batch = raw[start:start+8]
                    fig, _ = build_campaign_figure(
                        [(item['index'], item['values']) for item in batch],
                        all_values, compute_statistics(all_values), source['campaign_id'])
                    pages.chart(fig, 'R5.2 four-panel campaign visualization; all raw zeros included')
            for run, info in zip(raw, report['runs']):
                pages.text('Run ' + str(info['index']).zfill(3) + ' | RAW + ACTIVE evidence', [
                    'Original H4 scientific diagnostic: ' + info['legacy_h4_scientific_status'],
                    'Authoritative ACTIVE functional verdict: ' + info['active_verdict'],
                    'Restoration verified: ' + (str(info['restoration_verified']) if
                         info['force_requested'] else 'NOT_REQUESTED'),
                    'Closeout: ' + info['closeout_status'],
                    'Monitor configured period (accuracy NOT verified): ' +
                         str(info['monitor_period_ms_configured']) + ' ms',
                    'MONITOR observations: ' + str(info['monitor_counts']),
                    'TRACE observations: ' + str(info['trace_counts']),
                    'TRACE count basis: ' + info['trace_count_basis'],
                    'FORCE requested: ' + str(info['force_values']),
                    'FORCE verified in file: ' + str(info['force_values_verified_in_file']),
                    'FileWriter BIN SHA-256: ' + info['binary_sha256'],
                    'FileWriter CSV SHA-256: ' + info['csv_sha256'],
                ] + [f'{k}: {v}' for k, v in info['raw'].items()])
                figure, _ = build_run_figure(run['values'], compute_statistics(run['values']),
                                             source['campaign_id'], run['index'])
                pages.chart(figure, 'R5.2 four-panel raw run chart, zeros included')
                pages.chart(_cycle_timeline(run, source['campaign_id']),
                            'Recorded scalar values and FORCE phase (not physical time)')
            pages.text('Interpretation and limits', list(WARNINGS))
