"""Comparative composition of R6 statistics, display helpers and publishers."""
import ctypes
from fractions import Fraction
import hashlib
import math
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import textwrap

from statistics_academic import r2_pdf, r2_plots
from statistics_academic.report_io import (InputBoundary, OutputError, _check_parent,
                                            _identity, _open_directory, iter_json_bytes,
                                            publish_report)
from statistics_academic.r2_pdf_output import preflight_output, publish_pdf
from statistics_academic.statistics_core import compute_statistics, format_six

from sources import NA, is_semantic_campaign
import layout

COLORS = {'S04 Core': '#11798b', 'S04 Debug Idle': '#7049a1',
          'S04 Debug ACTIVE': '#bb561e', 'S06 Core': '#11798b', 'S06 Debug Idle': '#7049a1',
          'S06 Debug ACTIVE': '#bb561e'}
RED = '#c5222c'
PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def nominal(configs, *, synthetic=False):
    reasons = [c['timing_binding'] for c in configs if c['frequency'] == NA]
    base = dict(frequency_hz=NA, theoretical_period_seconds=NA, theoretical_period_ms=NA,
                raw_reference=NA)
    if reasons or not configs:
        return dict(base, status='FREQUENCY_UNVERIFIED', reason=sorted(set(reasons)) or [NA])
    try:
        frequencies = {Fraction(config['frequency']) for config in configs}
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return dict(base, status='FREQUENCY_INVALID', reason=['Frequency must be positive and finite.'])
    if any(f <= 0 for f in frequencies):
        return dict(base, status='FREQUENCY_INVALID', reason=['Frequency must be positive and finite.'])
    if len(frequencies) != 1:
        return dict(base, status='FREQUENCY_MIXED', reason=[str(f) for f in sorted(frequencies)])
    f, = frequencies
    return dict(frequency_hz=str(f), theoretical_period_seconds=str(1 / f),
                theoretical_period_ms=format_six(1000 / f),
                raw_reference=str(1000000 / f) if synthetic else NA,
                status='SYNTHETIC_KNOWN_MICROSECONDS' if synthetic else 'NOMINAL_RAW_REFERENCE_UNVERIFIED',
                reason=['Declared fixture unit'] if synthetic else
                ['Source-to-runtime-to-recorded-signal microsecond mapping is unverified.'])


def statistics(stats):
    fields = ('count', 'min', 'max', 'range', 'zero_count', 'nonzero_count', 'distinct_count',
              'population_std', 'sample_std', 'sample_std_availability')
    result = {key: getattr(stats, key) for key in fields}
    result['sample_std'] = result['sample_std'] or NA
    result.update({key: format_six(getattr(stats, key))
                   for key in ('mean', 'median', 'q1', 'q3', 'iqr', 'mad_from_median')})
    result['percentiles'] = {k: format_six(v) for k, v in stats.percentiles}
    result['official_histogram'] = [
        dict(index=b.index, count=b.count, lower=format_six(b.lower), upper=format_six(b.upper),
             lower_inclusive=b.lower_inclusive, upper_inclusive=b.upper_inclusive) for b in stats.histogram]
    return result


def common_views(pools, summaries, references):
    per_series = [r2_plots.describe_series(pool, stats) for pool, stats in zip(pools, summaries)]
    views = {}
    for view in ('full', 'zoom'):
        low = min(Fraction(meta[view]['range_low']) for meta in per_series)
        high = max(Fraction(meta[view]['range_high']) for meta in per_series)
        if view == 'full' and references:
            low, high = min(low, *references), max(high, *references)
        series = [r2_plots._display_bins(pool, low, high) for pool in pools]
        edges = [str(low + (high - low) * i / r2_plots.DISPLAY_BINS)
                 for i in range(r2_plots.DISPLAY_BINS + 1)]
        views[view] = dict(bounds=[str(low), str(high)], bin_edges_exact=edges,
                           series=series, references=[dict(raw=str(x), visible=low <= x <= high)
                                                     for x in references])
    return views


def central_zoom_windows(pools, summaries, sources, references):
    """Merge only overlapping R6 zoom windows; retain every full-pool denominator.

    A disjoint window has its own common bin edges. No sample can be counted
    twice because touching intervals are merged. The legacy continuous view
    remains in JSON for backward-compatible audit, not for the new zoom page.
    """
    intervals = sorted((Fraction(meta['range_low']), Fraction(meta['range_high']))
                       for pool, stats in zip(pools, summaries)
                       for meta in [r2_plots.describe_series(pool, stats)['zoom']])
    merged = []
    for low, high in intervals:
        if merged and low <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(high, merged[-1][1]))
        else:
            merged.append((low, high))
    windows = []
    for low, high in merged:
        series = []
        for pool, source in zip(pools, sources):
            item = r2_plots._display_bins(pool, low, high)
            item.update(campaign_id=source['campaign_id'], zero_count=source['statistics']['zero_count'],
                        relative_frequency_denominator=source['statistics']['count'])
            series.append(item)
        windows.append(dict(bounds=[str(low), str(high)],
                            bin_edges_exact=[str(low + (high-low)*i/r2_plots.DISPLAY_BINS)
                                             for i in range(r2_plots.DISPLAY_BINS+1)],
                            series=series,
                            references=[str(ref) for ref in references if low <= ref <= high]))
    coverage = []
    for index, source in enumerate(sources):
        total = source['statistics']['count']
        visible = sum(w['series'][index]['visible_samples'] for w in windows)
        if not 0 <= visible <= total:
            raise ValueError('CENTRAL_ZOOM_COVERAGE_INVALID')
        coverage.append(dict(campaign_id=source['campaign_id'], total_samples=total,
                             visible_samples=visible, outside_samples=total-visible))
    return dict(policy='MERGE_OVERLAPPING_R6_CENTRAL_WINDOWS',
                histogram_policy='20 common display bins per window; fraction of full admitted N',
                axis_policy='Independent window scales; gaps omitted; not a continuous axis',
                legacy_continuous_zoom='RETAINED_FOR_AUDIT_NOT_RENDERED_ON_CENTRAL_PAGE',
                windows=windows, coverage=coverage,
                references_outside=[str(ref) for ref in references
                                    if not any(low <= ref <= high for low, high in merged)])


def report_value(value):
    # R6's exact JSON writer accepts integer and string scalars. Preserve a
    # native decimal as text and strip host-absolute paths from reports.
    if isinstance(value, dict):
        return {key: report_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [report_value(item) for item in value]
    if isinstance(value, float):
        return repr(value) if math.isfinite(value) else NA
    if isinstance(value, str) and value.startswith('/'):
        return 'LOCAL_PATH_OMITTED'
    return NA if value is None else value


def project_campaigns(campaigns, *, synthetic=False, shared_axis=False):
    """Compute the full-pool statistics and common report rows once."""
    expected = 'SYNTHETIC_FIXTURE_ONLY' if synthetic else 'ADMITTED_NATIVE_RAW_DESCRIPTIVE'
    if not campaigns or any(c['admission'] != expected for c in campaigns):
        raise ValueError('CAMPAIGN_ADMISSION_KIND_MISMATCH')
    pools = [tuple(v for run in c['samples'].values() for v in run) for c in campaigns]
    summaries = [compute_statistics(pool) for pool in pools]
    nominals = [nominal(c['configs'], synthetic=shared_axis) for c in campaigns]
    sources = []
    for c, stats, ref in zip(campaigns, summaries, nominals):
        keys = ('label', 'campaign_id', 'profile', 'purpose', 'duration_seconds', 'native',
                'admission', 'configs', 'parameters', 'wiring', 'lineage')
        source = {key: c[key] for key in keys}
        source.update(nominal=ref, statistics=statistics(stats), requested_runs=c['requested'],
                      observed_runs=c['observed'], eligible_runs=len(c['samples']))
        source['runs'] = []
        for row in c['rows']:
            index = row.get('INDEX', row.get('index', row.get('run_index')))
            count = len(c['samples'][index]) if index in c['samples'] else 0
            reason = row.get('REASON', row.get('reason')) or NA
            source['runs'].append(dict(index=index, eligible=index in c['samples'], samples=count,
                                       rejection_reason=NA if count else reason, native=row))
            if c['label'] == 'S06 Debug ACTIVE' and count:
                source['runs'][-1]['statistics'] = statistics(compute_statistics(c['samples'][index]))
        sources.append(source)
    return sources, pools, summaries


def prepare(family, campaigns, *, synthetic=False, known_fixture_unit=True, design_preview=False):
    """Only tests may select the declared synthetic rendering path."""
    shared_axis = synthetic and known_fixture_unit
    sources, pools, summaries = project_campaigns(campaigns, synthetic=synthetic, shared_axis=shared_axis)
    references = sorted({Fraction(s['nominal']['raw_reference']) for s in sources if s['nominal']['raw_reference'] != NA})
    if shared_axis:
        view_groups = [common_views(pools, summaries, references)]
    else:
        view_groups = [common_views([pool], [stats], [])
                       for pool, stats in zip(pools, summaries)]
    for group, source_group in zip(view_groups, [sources] if shared_axis else [[s] for s in sources]):
        for view in group.values():
            for item, source in zip(view['series'], source_group):
                item.update(campaign_id=source['campaign_id'], zero_count=source['statistics']['zero_count'],
                            relative_frequency_denominator=source['statistics']['count'])
    conditions = ('profile', 'purpose', 'duration_seconds', 'parameters', 'wiring')
    differing = [key for key in conditions if any(s[key] != sources[0][key] for s in sources[1:])]
    for key in ('frequency', 'functions', 'thread_cpus', 'recorded_runtime_sha256'):
        known = [{str(c.get(key, NA)) for c in s['configs']} - {NA} for s in sources]
        if all(known) and any(item != known[0] for item in known[1:]):
            differing.append(key)
    metadata = dict(schema='comparative-statistics-r2-dev', family=family,
                data_kind='SYNTHETIC_FIXTURE_ONLY' if synthetic else 'NATIVE_ADMITTED_RAW',
                raw_scale='VERIFIED_SYNTHETIC_MICROSECONDS' if shared_axis else 'NOT_ESTABLISHED',
                physical_unit='microseconds (synthetic fixture only)' if shared_axis else 'UNKNOWN',
                comparison='SHARED_AXIS_SYNTHETIC' if shared_axis else 'SEPARATE_AXES_DESCRIPTIVE_ONLY',
                limitations=['Sample-weighted pooled descriptive estimates. Repeats are not treated as independent.',
                             'No causal overhead, qualified jitter, deadline or real-time inference.',
                             'Native source status tokens are preserved. Publication is operational only.',
                             ('Synthetic fixture unit and marker mechanics only.' if shared_axis else
                              'Common RAW scale is unverified across producers. Shared axes and combined quantitative interpretation are withheld.')],
                conditions_differ=differing,
                signal='State1.Thread1_CycleTime', representation='Unsigned 32-bit little-endian FileWriter field',
                zoom_policy='Union of R6 central display windows for each plotted group',
                histogram_policy='R6 display bins, relative frequency divided by full admitted N',
                rt_qualification='NO', campaigns=sources, views=view_groups)
    if any(is_semantic_campaign(s) for s in sources):
        metadata['conditions_differ'].extend(['capture_exposure_and_operation_scope_not_equated'])
        metadata['exposure_comparison'] = 'DESCRIPTIVE_PER_CAMPAIGN_ONLY_NO_EQUAL_EXPOSURE_CLAIM'
        metadata['limitations'].insert(-1, 'SEMANTIC extended native windows differ from nominal scenario duration and legacy captures. Each campaign retains its own complete observations; no cross-campaign pooling, matched-window or causal timing/resource comparison.')
        metadata['limitations'].insert(-1, 'Resource sampling is capped at 90 s and may be partial or unavailable; native alignment is unknown. UDP loss-free and exact intra-cycle order are not claimed.')
    if design_preview:
        if synthetic:
            raise ValueError('DESIGN_PREVIEW_REQUIRES_NATIVE_ADMITTED_RAW')
        # Explicit visual prototype only. The native admission, physical unit,
        # independent views and nominal status above remain unchanged.
        ref_by_campaign = {}
        for source in sources:
            n = source['nominal']
            if (n['status'] == 'NOMINAL_RAW_REFERENCE_UNVERIFIED' and
                    all(c['timing_binding'] == 'VERIFIED_CONFIGURATION_PATH' for c in source['configs'])):
                ref_by_campaign[source['campaign_id']] = str(1000000 / Fraction(n['frequency_hz']))
        conditional = common_views(pools, summaries, sorted({Fraction(v) for v in ref_by_campaign.values()}))
        for view in conditional.values():
            for item, source in zip(view['series'], sources):
                item.update(campaign_id=source['campaign_id'], zero_count=source['statistics']['zero_count'],
                            relative_frequency_denominator=source['statistics']['count'])
        metadata['design_preview'] = dict(
            status='CONDITIONAL_VISUAL_DESIGN_ONLY_NOT_NATIVE_COMPARISON',
            common_scale='ASSUMED_FOR_LAYOUT_ONLY_NOT_ESTABLISHED',
            nominal_assumption='IF_1_RAW_UNIT_EQUALS_1_MICROSECOND_UNVERIFIED',
            conditional_nominal_raw=ref_by_campaign, views=conditional,
            central_zoom=central_zoom_windows(pools, summaries, sources,
                                             sorted({Fraction(v) for v in ref_by_campaign.values()})))
    return report_value(metadata), pools, summaries


def figure(sources, views, pools, summaries, *, synthetic=False, fixture=False):
    from matplotlib import __version__
    from matplotlib.cbook import boxplot_stats
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator, ScalarFormatter

    fig = Figure(figsize=(12, 8))
    labels = [s['label'] for s in sources]
    colors = [COLORS[label] for label in labels]
    boxes = [boxplot_stats(pool)[0] for pool in pools]
    for box, summary in zip(boxes, summaries):
        box.update(q1=float(summary.q1), med=float(summary.median), q3=float(summary.q3))
    orientation = ({'orientation': 'horizontal'} if tuple(map(int, __version__.split('.')[:2])) >= (3, 10)
                   else {'vert': False})
    for column, name in enumerate(('full', 'zoom')):
        view = views[name]
        low, high = map(lambda x: float(Fraction(x)), view['bounds'])
        box = fig.add_subplot(2, 2, column + 1)
        hist = fig.add_subplot(2, 2, column + 3)
        artists = box.bxp(boxes, showfliers=True, patch_artist=True, **orientation)
        for patch, median, flier, color in zip(artists['boxes'], artists['medians'], artists['fliers'], colors):
            patch.set(facecolor=color, edgecolor=color, alpha=0.25)
            median.set(color=color, linewidth=1.8)
            flier.set(markeredgecolor=color, markersize=3, clip_on=name == 'zoom')
        box.set_yticks(range(1, len(labels) + 1), labels)
        box.tick_params(axis='y', labelsize=9)
        box.invert_yaxis()
        r2_plots._box_grid(box, zoom=name == 'zoom')
        edges = [float(Fraction(x)) for x in view['bin_edges_exact']]
        for label, color, data in zip(labels, colors, view['series']):
            n = data['relative_frequency_denominator']
            hist.stairs([count / n for count in data['counts']], edges, color=color,
                        linewidth=1.65, label=label, fill=True, alpha=0.20)
            hist.stairs([count / n for count in data['counts']], edges, color=color, linewidth=1.35)
        r2_plots._grid(hist)
        hist.yaxis.set_major_locator(MaxNLocator(nbins=5))
        hist.set_ylabel('Relative frequency (full N)')
        span = 'Full range' if name == 'full' else 'Central zoom'
        hist.set_title(span + ' | histogram')
        box.set_title(span + ' | pooled box plot')
        for axis in (box, hist):
            axis.set_xlim(low, high)
            formatter = ScalarFormatter(useOffset=False, useMathText=True)
            formatter.set_powerlimits((-4, 7))
            axis.xaxis.set_major_formatter(formatter)
            if axis is hist:
                axis.set_xlabel('Synthetic CycleTime (microseconds)' if synthetic else 'Raw CycleTime (unit unknown)')
            for ref_index, reference in enumerate(view['references']):
                raw = reference['raw']
                match = next(s['nominal'] for s in sources if s['nominal']['raw_reference'] == raw)
                label = (f"Nominal CycleTime: {raw} ({match['frequency_hz']} Hz / "
                         f"{match['theoretical_period_ms'].rstrip('0').rstrip('.')} ms)")
                if reference['visible']:
                    axis.axvline(float(Fraction(raw)), color=RED, linestyle='--', linewidth=1.5, label=label)
                else:
                    axis.text(0.01, 0.96 - ref_index * 0.09, label + ' outside view', color=RED,
                              fontsize=7, transform=axis.transAxes, va='top')
            if axis.get_legend_handles_labels()[0]:
                axis.legend(loc='best', fontsize=7, framealpha=0.92)
    title = 'SYNTHETIC FIXTURE ONLY' if synthetic or fixture else labels[0] + ' | separate axes'
    r2_plots._decorate(fig, title)
    fig.subplots_adjust(hspace=0.38, wspace=0.35)
    return fig


def rows_for_pdf(values, prefix=''):
    """Flatten native status and evidence records for the R6 page wrapper."""
    rows = []
    for key, value in values.items():
        label = prefix + key
        if isinstance(value, dict):
            rows.extend(rows_for_pdf(value, label + '.'))
        else:
            rows.append(f'{label} = {NA if value is None else value}')
    return rows


def run_rows_for_pdf(run, *, semantic_campaign=False):
    """Use authenticated campaign lineage, not a shared native field name."""
    row = run['native']
    prefix = f"Run {run['index']} / "
    if not semantic_campaign:
        return rows_for_pdf(run, prefix)
    # SEMANTIC-only fields remain mandatory for the admitted R1.2.0 path.
    # S04 Idle also carries a scalar semantic verdict; it is not this schema.
    sem = row['semantic']
    dynamic = row['dynamic_validation']
    native = {k: v for k, v in row.items()
              if k not in ('dag_oracle', 'counter_journal', 'dynamic_validation', 'semantic', 'force_targets')}
    native['semantic'] = sem
    if isinstance(dynamic, dict):
        native['dynamic_validation'] = {k: dynamic[k] for k in (
            'stable_baseline_records', 'stable_all_forced_records', 'stable_restored_records',
            'transition_records', 'ambiguous_float_values', 'checked_float_values', 'mismatch_count',
            'mutation_windows') if k in dynamic}
    else:
        native['dynamic_validation'] = dynamic
    native['force_targets'] = row['force_targets']
    return [*rows_for_pdf(dict(run, native=native), prefix),
            'Authenticated DAG oracle and Counter journal retained in comparison.json; brackets are not exact mutation times.']


class ComparisonPages(r2_pdf._Pages):
    def __init__(self, pdf, family, synthetic):
        super().__init__(pdf)
        self.heading = f'COMPARATIVE STATISTICS / {family}'
        if synthetic:
            self.heading += ' / SYNTHETIC FIXTURE'

    def page(self, title):
        from matplotlib.figure import Figure

        fig = Figure(figsize=(8.27, 11.69))
        fig.text(0.075, 0.94, self.heading, fontsize=10, fontweight='bold', color='#11798b')
        fig.text(0.075, 0.90, textwrap.fill(r2_pdf._plain(title), 62), fontsize=16,
                 fontweight='bold', va='top', color='#0f172a')
        return fig

    def text(self, title, rows):
        lines = [line for row in rows for line in textwrap.wrap(r2_pdf._plain(row), 90) or ['']]
        for start in range(0, max(1, len(lines)), 43):
            fig = self.page(title + (' (continued)' if start else ''))
            fig.text(0.075, 0.835, '\n'.join(lines[start:start+43]), fontsize=9,
                     linespacing=1.45, va='top', fontfamily='DejaVu Sans Mono', color='#0f172a')
            self.save(fig)

    def overview(self, report, json_sha):
        campaigns = report['campaigns']
        fig = self.page(f"{report['family']} Comparative Statistics")
        fig.text(0.075, 0.846, f"RAW scale: {report['raw_scale']}",
                 fontsize=10, fontweight='bold', color='#0f172a')
        caveat = f"Unit: {report['physical_unit']}\n" + textwrap.fill(report['limitations'][-1], 90)
        fig.text(0.075, 0.824, caveat, fontsize=9, linespacing=1.35, va='top', color='#0f172a')
        labels = [c['label'].split(' ', 1)[1].removeprefix('Debug ') for c in campaigns]
        width = 25 if len(labels) == 3 else 34
        cells = [[row[0], *(textwrap.fill(r2_pdf._plain(value), width + 2 if i == 0 else width,
                                        break_on_hyphens=False) for value in row[1:])]
                 for i, row in enumerate(comparison_rows(campaigns))]
        heights = [1, *(max(value.count('\n') + 1 for value in row) for row in cells)]
        height = sum(heights) * 0.024
        table_axis = fig.add_axes([0.075, 0.767 - height, 0.85, height])
        table_axis.set_axis_off()
        table = table_axis.table(cellText=cells, colLabels=['Per campaign', *labels],
                                 cellLoc='left', colLoc='left', bbox=[0, 0, 1, 1],
                                 colWidths=[0.25, *([0.75 / len(labels)] * len(labels))])
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        for (row, _), cell in table.get_celld().items():
            cell.PAD = 0.05
            cell.set_height(heights[row] / sum(heights))
            cell.set_edgecolor('#d8e3e9')
            cell.set_facecolor('#11798b' if row == 0 else ('#eff5f7' if row % 2 else 'white'))
            if row == 0:
                cell.set_text_props(color='white', weight='bold')
            elif row == 1:
                cell.set_text_props(fontfamily='DejaVu Sans Mono', fontsize=7)
        details = [
            report['data_kind'] + '  |  ' + report['comparison'],
            'Signal: ' + report['signal'] + '  |  ' + report['representation'],
            *report['limitations'][:-1],
            'Condition fields with known differences: ' + (', '.join(report['conditions_differ']) or NA),
            report['zoom_policy'],
            report['histogram_policy'],
            'JSON SHA-256: ' + json_sha,
        ]
        fig.text(0.075, 0.74 - height, '\n'.join(textwrap.fill(row, 103) for row in details),
                 fontsize=8, linespacing=1.45, va='top', color='#0f172a')
        self.save(fig)


def comparison_rows(campaigns):
    """Build PDF table cells from the report values already calculated."""
    records = []
    for campaign in campaigns:
        timing = campaign['nominal']
        stats = campaign['statistics']
        run_counts = ' / '.join(str(campaign[name])
                                for name in ('requested_runs', 'observed_runs', 'eligible_runs'))
        records.append((
            campaign['campaign_id'], timing['frequency_hz'], timing['theoretical_period_ms'],
            run_counts, stats['count'], stats['zero_count'], stats['mean'], stats['median'],
            stats['population_std'], f"{stats['q1']} / {stats['q3']}",
            stats['percentiles']['P95'], f"{stats['min']} / {stats['max']}",
        ))
    labels = (
        'Campaign ID', 'Configured frequency (Hz)', 'Nominal period (ms)', 'Runs (req. / obs. / eligible)',
        'Samples', 'Zeros', 'Mean', 'Median', 'Population std', 'Q1 / Q3', 'P95', 'Min / Max',
    )
    return [(label, *map(str, values)) for label, values in zip(labels, zip(*records))]


def write_pdf(stream, report, pools, summaries, json_sha):
    from matplotlib import rc_context
    from matplotlib.backends.backend_pdf import PdfPages

    family = report['family']
    campaigns = report['campaigns']
    synthetic = report['data_kind'] == 'SYNTHETIC_FIXTURE_ONLY'
    shared_axis = report['comparison'] == 'SHARED_AXIS_SYNTHETIC'
    with rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={'Title': f'Comparative Statistics - {family}',
                                       'CreationDate': None, 'ModDate': None}) as pdf:
            pages = ComparisonPages(pdf, family, synthetic)
            # Compact landscape comparison first, then one grouped diagram per
            # campaign, full range, and the existing detailed audit appendix.
            pages.save(layout.comparison_page(report, pools, summaries, json_sha=json_sha), chart=True)
            footer = ('DESIGN PREVIEW - scientific limits unchanged' if 'design_preview' in report else
                      'SYNTHETIC FIXTURE ONLY' if synthetic else 'Native admitted RAW - descriptive only')
            for source in campaigns:
                pages.save(layout.diagram_page(source, footer=footer), chart=True)
            pages.save(layout.comparison_page(report, pools, summaries, name='full'), chart=True)
            pages.text(f'{family} | interpretation and limits', [
                'RAW scale: ' + report['raw_scale'], 'Physical unit: ' + report['physical_unit'],
                'Official comparison: ' + report['comparison'], 'Signal: ' + report['signal'],
                'Representation: ' + report['representation'], *report['limitations'],
                'Differing conditions: ' + (', '.join(report['conditions_differ']) or NA),
                report['zoom_policy'], report['histogram_policy'], 'JSON SHA-256: ' + json_sha,
                *(['A separate conditional layout preview is included. It does not establish common RAW scale or physical unit.',
                   'Conditional central view merges overlapping R6 zoom windows and omits gaps. Exact window counts and edges are in JSON.',
                   'Conditional nominal references by campaign:', *rows_for_pdf(report['design_preview']['conditional_nominal_raw'])]
                  if 'design_preview' in report else [])])
            for s in campaigns:
                pages.text(s['label'] + ' | campaign', [
                    s['campaign_id'],
                    f"Family {family} | Mode {s['label']} | Purpose {s['purpose']} | Profile {s['profile']}",
                    f"Requested / observed / eligible runs: {s['requested_runs']} / {s['observed_runs']} / {s['eligible_runs']}",
                    f"Requested duration per run: {s['duration_seconds']} seconds",
                    'Admission: ' + s['admission'],
                    'Theoretical period is an ideal cycle-period reference.',
                    *rows_for_pdf(s['nominal']), '', 'PRODUCER PARAMETERS AND WIRING',
                    *rows_for_pdf(s['parameters']), *(s['wiring'] if isinstance(s['wiring'], list) else [s['wiring']]),
                    '', 'SOURCE AND EVIDENCE LINEAGE', *rows_for_pdf(s['lineage'])])
                rows = r2_pdf._stats_rows({'sample_count': s['statistics']['count']}, s['statistics'])
                if synthetic:
                    rows = [r for r in rows if not r.startswith('Physical unit:')]
                pages.text(s['label'] + ' | pooled statistics', rows)
                pages.text(s['label'] + ' | native campaign status', rows_for_pdf(s['native']))
                semantic_campaign = (family == 'S06' and is_semantic_campaign(s))
                pages.text(s['label'] + ' | runs and anomalies', [
                    line for r in s['runs'] for line in
                    ['', *run_rows_for_pdf(r, semantic_campaign=semantic_campaign)]])
                pages.text(s['label'] + ' | effective execution context', [
                    line for c in s['configs'] for line in ['', *rows_for_pdf(c, f"Run {c['index']} / ")]])
            groups = [(campaigns, pools, summaries)] if shared_axis else [
                ([s], [p], [t]) for s, p, t in zip(campaigns, pools, summaries)]
            for (sources, series, stats), view in zip(groups, report['views']):
                pages.save(figure(sources, view, series, stats, synthetic=shared_axis, fixture=synthetic), chart=True)
                pages.text(f'{family} | histogram display audit', [
                    line for label, panel in view.items() for line in [
                        label.upper(), 'Display bounds: ' + ' to '.join(panel['bounds']),
                        'Exact bin edges: ' + ', '.join(panel['bin_edges_exact']),
                        *[f"{i['campaign_id']} | N={i['total_samples']} | zeros={i['zero_count']} | "
                          f"visible={i['visible_samples']} | outside={i['outside_samples']} | counts={i['counts']}"
                          for i in panel['series']], '']])


class Boundaries:
    """Compose the existing one-input guard and retain all protected directories."""

    def __init__(self, paths, output=None):
        self.inputs = [InputBoundary(str(path), 'DIRECTORY')
                       for path in dict.fromkeys((*paths, PACKAGE_ROOT))]
        self.protected = self.inputs[0].protected
        self.protected_identity = self.inputs[0].protected_identity
        if output is not None:
            self.check_output(output)

    def check_output(self, output):
        for boundary in self.inputs:
            target, protected = str(output), boundary.protected
            if os.path.commonpath((target, protected)) in (target, protected):
                raise OutputError('COMPARATIVE_OUTPUT_OVERLAPS_INPUT: ' + protected)

    def check(self):
        for boundary in self.inputs:
            boundary.check()


def atomic_rename(parent_fd, stage, name):
    """Linux directory publication with an atomic no-replace guarantee."""
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    rename.restype = ctypes.c_int
    if rename(parent_fd, os.fsencode(stage), parent_fd, os.fsencode(name), 1) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno), name)


def publish(output, boundaries, prepared, recheck):
    report, pools, stats = prepared
    boundaries.check_output(output)
    fd, chain = _open_directory(str(output))
    try:
        for original in boundaries.inputs:
            if original.protected_identity in chain:
                raise OutputError('COMPARATIVE_OUTPUT_ALIASES_INPUT')
        with TemporaryDirectory(prefix='.comparative-', dir=output) as stage:
            stage = Path(stage)
            stage_identity = _identity(stage.lstat())
            pdf = str(stage / 'comparison.pdf')
            payload = str(stage / 'comparison.json')
            pdf_chain = preflight_output(pdf, boundaries)
            preflight_output(payload, boundaries)
            publish_report(report, payload, boundaries)
            sha = hashlib.sha256()
            for block in iter_json_bytes(report):
                sha.update(block)
            publish_pdf(pdf, boundaries, lambda stream: write_pdf(stream, report, pools, stats, sha.hexdigest()),
                        expected_chain=pdf_chain, publication={})
            with open(stage / 'SHA256SUMS.txt', 'x', encoding='ascii',
                      opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW, 0o600)) as manifest:
                for name in ('comparison.pdf', 'comparison.json'):
                    checksum = hashlib.sha256()
                    with (stage / name).open('rb') as stream:
                        for block in iter(lambda: stream.read(128 * 1024), b''):
                            checksum.update(block)
                    manifest.write(f'{checksum.hexdigest()}  {name}\n')
                manifest.flush()
                os.fsync(manifest.fileno())
            stage_fd = os.open(stage.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                if _identity(os.fstat(stage_fd)) != stage_identity:
                    raise OutputError('COMPARATIVE_STAGING_DIRECTORY_CHANGED')
                os.fsync(stage_fd)
                recheck()
                boundaries.check()
                _check_parent(str(output), chain, fd)
                if _identity(os.stat(stage.name, dir_fd=fd, follow_symlinks=False)) != stage_identity:
                    raise OutputError('COMPARATIVE_STAGING_DIRECTORY_CHANGED')
                name = report['family'] + ('-design-preview-' if 'design_preview' in report else '-comparison-') + secrets.token_hex(8)
                atomic_rename(fd, stage.name, name)
                try:
                    os.fsync(fd)
                except OSError as exc:
                    raise OutputError(f'Complete bundle saved at {output / name}; directory sync failed: {exc}') from exc
                return output / name
            finally:
                os.close(stage_fd)
    finally:
        os.close(fd)
