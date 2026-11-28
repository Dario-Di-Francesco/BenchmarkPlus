"""Presentation-only pages for the approved comparative layout.

Uses R6's display metadata, computed statistics, and the captured grouped
configuration projection. No source-file reads, admission or RAW conversion.
"""
from fractions import Fraction
import os
import textwrap

from statistics_academic import r2_pdf, r2_plots
from sources import NA, is_semantic_campaign

NAVY = '#102b4c'
PALE = '#edf5fa'
BORDER = '#b8cedd'
RED = '#c5222c'
COLORS = {'S04 Core': '#11798b', 'S04 Debug Idle': '#7049a1',
          'S04 Debug ACTIVE': '#bb561e', 'S06 Core': '#11798b', 'S06 Debug Idle': '#7049a1',
          'S06 Debug ACTIVE': '#bb561e'}


def short_label(source):
    return source['label'].split(' ', 1)[1]


def page(title, subtitle, footer):
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle
    fig = Figure(figsize=(15.6, 8.8), facecolor='white')
    fig.add_artist(Rectangle((0, .945), 1, .055, transform=fig.transFigure, color=NAVY))
    fig.text(.027, .972, 'MARTe2 / BENCHMARK+ / STATISTICS', color='white', size=12, weight='bold', va='center')
    fig.text(.973, .972, 'COMPARATIVE ANALYSIS REPORT', color='white', size=10, ha='right', va='center')
    fig.text(.027, .914, r2_pdf._plain(title), color=NAVY, size=22, weight='bold', va='top')
    fig.text(.027, .862, r2_pdf._plain(subtitle), color='#465d71', size=10, va='top')
    fig.text(.027, .025, footer, color='#465d71', size=8)
    return fig


def summary_rows(campaigns):
    """Use exactly the frozen report statistics, never compute from display bins."""
    def compact(v):
        if v == NA:
            return v
        return f'{float(v):,.2f}'
    records = []
    for c in campaigns:
        s, n, p = c['statistics'], c['nominal'], c['parameters']
        records.append([c['campaign_id'].rsplit('_', 1)[-1], c['profile'], c['purpose'],
                        '/'.join(str(c[k]) for k in ('requested_runs', 'observed_runs', 'eligible_runs')),
                        str(c['duration_seconds']), n['frequency_hz'], compact(n['theoretical_period_ms']),
                        '/'.join(str(p.get(k, '-')) for k in ('N', 'M', 'P')),
                        str(p.get('SEED', '-')), str(p.get('CONST_VALUE', '-')),
                        str(s['count']), str(s['zero_count']),
                        *[compact(s[k]) for k in ('mean', 'median', 'population_std', 'q1', 'q3')],
                        compact(s['percentiles']['P95']), compact(s['percentiles']['P99']),
                        str(s['min']), str(s['max'])])
    keys = ['Campaign ID suffix', 'Profile', 'Purpose', 'Runs (req/obs/eligible)', 'Duration / run (s)',
            'Frequency (Hz)', 'Nominal period (ms)', 'N / M / P', 'SEED', 'CONST_VALUE',
            'Samples', 'Zeros (retained)', 'Mean RAW', 'Median RAW', 'Population std RAW',
            'Q1 RAW', 'Q3 RAW', 'P95 RAW', 'P99 RAW', 'Minimum RAW', 'Maximum RAW']
    if any(is_semantic_campaign(c) for c in campaigns):
        keys[4] = 'Configured duration (s)'
    rows = [[key, *values] for key, values in zip(keys, zip(*records))]
    if any(c['label'] == 'S06 Debug ACTIVE' for c in campaigns):
        for title, key in [('ACTIVE functional accepted', 'functional_accepted_runs'),
                           ('ACTIVE official S05 passes', 'official_s05_passes'),
                           ('ACTIVE known shutdowns', 'known_shutdown_anomalies')]:
            rows.append([title, *[str(c['native'].get(key, '-')) for c in campaigns]])
    return rows


def draw_table(fig, campaigns, *, bounds=(.615, .17, .358, .615), font_size=None):
    ax = fig.add_axes(bounds); ax.axis('off')
    fig.text(bounds[0], bounds[1]+bounds[3]+.020, 'Comparative Statistics', color=NAVY, size=12, weight='bold')
    labels = [short_label(c) for c in campaigns]
    table = ax.table(cellText=summary_rows(campaigns), colLabels=['Metric', *labels],
                     colWidths=[.34, *([.66/len(labels)]*len(labels))],
                     cellLoc='center', colLoc='center', bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False); table.set_fontsize(font_size if font_size is not None else (8 if len(labels) == 3 else 9))
    for (row, col), cell in table.get_celld().items():
        cell.PAD = .035; cell.set_edgecolor('#d7e3eb'); cell.set_linewidth(.5)
        cell.set_facecolor((NAVY if col == 0 else COLORS[campaigns[col-1]['label']]) if row == 0 else ('#edf5fa' if row % 2 else 'white'))
        if row == 0:
            cell.set_text_props(color='white', weight='bold')
        elif col == 0:
            cell.set_text_props(ha='left', color=NAVY)
    return table


SUMMARY_CAVEATS = (
    'Native RAW unit and common scale are unverified. Descriptive statistics only.',
    'SEMANTIC capture exposure may differ from configured duration. No matched-window or causal inference.',
    'Real-time qualification: NO.',
)


def show_summary(campaigns, check_inputs):
    """Use the existing table in a desktop window, or print the same rows."""
    if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'):
        plt = fig = None
        try:
            try:
                import matplotlib.pyplot as plt
                fig = plt.figure(figsize=(10, 7.4), facecolor='white')
                if not fig.canvas.required_interactive_framework:
                    raise RuntimeError('No interactive Matplotlib backend')
                fig.canvas.manager.set_window_title('Benchmark+ Comparative Statistics')
                draw_table(fig, campaigns, bounds=(.035, .16, .93, .76), font_size=9)
                fig.text(.035, .04, '\n'.join(SUMMARY_CAVEATS), color=NAVY, size=8.5)
                fig.canvas.draw()
            except Exception:
                # GUI imports, backend selection and rendering can fail independently.
                pass
            else:
                check_inputs()
                try:
                    plt.show(block=True)
                    return
                except Exception:
                    pass
        finally:
            if fig is not None:
                try:
                    plt.close(fig)
                except Exception:
                    # The GUI can already be gone after a failed display.
                    pass

    rows = [['Metric', *[short_label(c) for c in campaigns]], *summary_rows(campaigns)]
    widths = [max(len(str(value)) for value in col) for col in zip(*rows)]
    check_inputs()
    print('Interactive graphics unavailable. Showing the summary in the terminal.')
    for row in rows:
        print(' | '.join(str(value).ljust(width) for value, width in zip(row, widths)).rstrip())
    print(*SUMMARY_CAVEATS, sep='\n')


def draw_pair(hist, box, campaigns, pools, summaries, view, *, conditional=False, synthetic=False):
    from matplotlib.cbook import boxplot_stats
    from matplotlib.ticker import MaxNLocator, ScalarFormatter
    labels = [short_label(c) for c in campaigns]
    colors = [COLORS[c['label']] for c in campaigns]
    low, high = (float(Fraction(x)) for x in view['bounds'])
    edges = [float(Fraction(x)) for x in view['bin_edges_exact']]
    for label, color, data in zip(labels, colors, view['series']):
        counts = [100 * n / data['relative_frequency_denominator'] for n in data['counts']]
        hist.stairs(counts, edges, fill=True, color=color, alpha=.23)
        hist.stairs(counts, edges, color=color, linewidth=1.55, label=label)
    boxes = [boxplot_stats(pool)[0] for pool in pools]
    for b, s in zip(boxes, summaries):
        b.update(q1=float(s.q1), med=float(s.median), q3=float(s.q3))
    artists = box.bxp(boxes, showfliers=True, patch_artist=True)
    for patch, med, flier, color in zip(artists['boxes'], artists['medians'], artists['fliers'], colors):
        patch.set(facecolor=color, edgecolor=color, alpha=.35)
        med.set(color=color, linewidth=1.8)
        flier.set(markeredgecolor=color, markersize=2.5)
    box.set_xticks(range(1, len(labels)+1), [s.replace('Debug ', 'Debug\n') for s in labels])
    r2_plots._grid(hist)
    hist.yaxis.set_major_locator(MaxNLocator(nbins=5)); hist.xaxis.set_major_locator(MaxNLocator(nbins=4))
    box.yaxis.set_major_locator(MaxNLocator(nbins=5)); box.grid(axis='y', alpha=.25)
    hist.set_xlim(low, high); box.set_ylim(low, high)
    for axis in (hist.xaxis, box.yaxis):
        fmt = ScalarFormatter(useOffset=False); fmt.set_scientific(False); axis.set_major_formatter(fmt)
    for ax in (hist, box):
        ax.tick_params(labelsize=8)
        for spine in ax.spines.values(): spine.set_color(BORDER)
    hist.set_ylabel('Relative frequency (% of full N)', fontsize=8)
    hist.set_xlabel('Raw CycleTime' if not synthetic else 'Fixture CycleTime (us)', fontsize=8)
    box.set_ylabel('Raw CycleTime' if not synthetic else 'Fixture CycleTime (us)', fontsize=8)
    outside = []
    for item in view['references']:
        raw = item['raw']; value = float(Fraction(raw))
        tag = ('Conditional nominal*' if conditional else 'Nominal (fixture)') + f' {value:,.6g}'
        if item['visible']:
            hist.axvline(value, color=RED, linestyle='--', linewidth=1.45, label=tag)
            box.axhline(value, color=RED, linestyle='--', linewidth=1.45, label=tag)
        else:
            outside.append(tag)
    if outside:
        for ax in (hist, box):
            ax.text(.02, .98, '\n'.join(outside)+' outside view', transform=ax.transAxes,
                    va='top', color=RED, fontsize=7, wrap=True)
    hist.legend(loc='best', fontsize=7, framealpha=.92)
    if box.get_legend_handles_labels()[0]: box.legend(loc='best', fontsize=7, framealpha=.92)


def draw_zoom_windows(fig, campaigns, pools, summaries, zoom):
    """Two coordinated figures, each with a true RAW axis per central window."""
    import matplotlib
    from matplotlib.cbook import boxplot_stats
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator, ScalarFormatter
    labels = [short_label(c) for c in campaigns]
    colors = [COLORS[c['label']] for c in campaigns]
    windows = zoom['windows']
    count = len(windows)
    boxes = [boxplot_stats(pool)[0] for pool in pools]
    for box, stats in zip(boxes, summaries):
        box.update(q1=float(stats.q1), med=float(stats.median), q3=float(stats.q3))
    orientation = ({'orientation': 'horizontal'} if tuple(map(int, matplotlib.__version__.split('.')[:2])) >= (3, 10)
                   else {'vert': False})
    ymax = max((n / d['relative_frequency_denominator'] for w in windows
                for d in w['series'] for n in d['counts']), default=0)
    # Same y-scale in every histogram pane. Widths are equal by design, not
    # proportional to the omitted RAW gaps. Tick labels remain actual RAW values.
    def panes(left, width):
        gap = .020 if count > 1 else 0
        panel_width = (width-gap*(count-1))/count
        return [fig.add_axes([left+i*(panel_width+gap), .535, panel_width, .225])
                for i in range(count)]
    hist_axes, box_axes = panes(.063, .410), panes(.584, .382)
    def breaks(axes):
        for i in range(len(axes)-1):
            for ax, edge in ((axes[i], 1), (axes[i+1], 0)):
                ax.spines['right' if edge else 'left'].set_visible(False)
                # Two diagonal marks at each broken horizontal axis boundary.
                for y in (0, 1):
                    ax.plot([edge-.018, edge+.018], [y-.025, y+.025],
                            transform=ax.transAxes, color=NAVY, linewidth=1.1, clip_on=False)
    for i, (w, hist, box) in enumerate(zip(windows, hist_axes, box_axes)):
        low, high = [float(Fraction(v)) for v in w['bounds']]
        edges = [float(Fraction(v)) for v in w['bin_edges_exact']]
        for color, data in zip(colors, w['series']):
            if data['visible_samples']:
                values = [n / data['relative_frequency_denominator'] for n in data['counts']]
                hist.stairs(values, edges, color=color, alpha=.22, fill=True)
                hist.stairs(values, edges, color=color, linewidth=1.45)
        artists = box.bxp(boxes, showfliers=True, patch_artist=True,
                          manage_ticks=False, **orientation)
        for patch, med, flier, color in zip(artists['boxes'], artists['medians'], artists['fliers'], colors):
            patch.set(facecolor=color, edgecolor=color, alpha=.30)
            med.set(color=color, linewidth=1.8)
            flier.set(markeredgecolor=color, markersize=2.4, clip_on=True)
        box.set_yticks(range(1, len(labels)+1), labels if i == 0 else ['']*len(labels))
        box.set_ylim(len(labels)+.5, .5)
        r2_plots._grid(hist); r2_plots._box_grid(box, zoom=True)
        hist.yaxis.set_major_locator(MaxNLocator(nbins=5)); hist.set_ylim(0, max(ymax*1.12, .01))
        if i:
            hist.tick_params(axis='y', left=False, labelleft=False)
            box.tick_params(axis='y', left=False, labelleft=False)
        for axis in (hist, box):
            axis.set_xlim(low, high)
            axis.xaxis.set_major_locator(MaxNLocator(nbins=3 if count >= 3 else 4))
            fmt = ScalarFormatter(useOffset=False); fmt.set_scientific(False)
            axis.xaxis.set_major_formatter(fmt)
            axis.tick_params(labelsize=8)
            for spine in axis.spines.values(): spine.set_color(BORDER)
            for ref in w['references']:
                axis.axvline(float(Fraction(ref)), color=RED, linestyle='--', linewidth=1.25)
    breaks(hist_axes); breaks(box_axes)
    hist_axes[0].set_ylabel('Relative frequency (full N)', fontsize=9)
    fig.text(.268, .500, 'Raw CycleTime (unit unknown)', ha='center', size=9)
    fig.text(.775, .500, 'Raw CycleTime (unit unknown)', ha='center', size=9)
    handles = [Line2D([0], [0], color=c, lw=2, label=l) for c, l in zip(colors, labels)]
    for ref in sorted({Fraction(v) for w in windows for v in w['references']}):
        tag = f'{float(ref):,.1f}' if ref.denominator != 1 else f'{int(ref):,}'
        handles.append(Line2D([0], [0], color=RED, linestyle='--', lw=1.4,
                              label='Conditional nominal* '+tag))
    fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5,.806),
               ncol=len(handles), fontsize=8, frameon=False)
    return hist_axes, box_axes


def central_zoom_page(report, pools, summaries, json_sha=''):
    campaigns = report['campaigns']; zoom = report['design_preview']['central_zoom']
    count = len(zoom['windows'])
    fig = page('Benchmark+ Comparative Statistics - '+report['family'],
               'Central zoom | Full-pool statistics | DESIGN PREVIEW - conditional numeric overlay, not a qualified comparison',
               ('SEMANTIC: unequal / unverified capture exposure; no matched-window comparison | ' if 'exposure_comparison' in report else '') +
               'No new MARTe2 execution | Descriptive RAW only')
    fig.set_size_inches(15.6, 10.7)
    fig.text(.027,.822,' | '.join(short_label(c) for c in campaigns),size=13,color=NAVY,weight='bold')
    fig.text(.063,.775,'Central zoom | overlaid histogram',size=12,color=NAVY,weight='bold')
    fig.text(.584,.775,'Central zoom | pooled box plot',size=12,color=NAVY,weight='bold')
    draw_zoom_windows(fig, campaigns, pools, summaries, zoom)
    coverage = '   |   '.join(f"{short_label(c)}: {d['visible_samples']:,}/{d['total_samples']:,} visible; {d['outside_samples']:,} outside"
                              for c,d in zip(campaigns,zoom['coverage']))
    fig.text(.027,.474,coverage,size=8.5,color='#465d71')
    explanation = ('Disjoint windows have independent horizontal scales; gaps omitted. ' if count>1 else 'Overlapping central windows share one RAW axis. ')
    fig.text(.027,.456,explanation+'20 display bins per window; each frequency uses full N.',size=8,color='#465d71')
    draw_table(fig,campaigns,bounds=(.027,.119,.946,.296),font_size=8.5)
    if zoom['references_outside']:
        text=', '.join(f'{float(Fraction(v)):,.3f}'.rstrip('0').rstrip('.') for v in zoom['references_outside'])
        fig.text(.027,.102,'Conditional nominal outside all central windows: '+text,size=8,color=RED)
    fig.text(.027,.082,'* Conditional only: assumes equal numeric scales and 1 RAW unit = 1 microsecond. Neither is established.',color=RED,size=9,weight='bold')
    fig.text(.027,.061,'Zoom changes display only. Full-pool statistics retain every zero and outlier. No causal overhead or real-time qualification.',size=8.5,color='#465d71')
    if json_sha: fig.text(.973,.043,'JSON SHA-256: '+json_sha,ha='right',size=6.5,color='#465d71')
    return fig


def comparison_page(report, pools, summaries, *, name='zoom', json_sha=''):
    if name == 'zoom' and 'design_preview' in report:
        if 'central_zoom' not in report['design_preview']:
            raise ValueError('CENTRAL_ZOOM_METADATA_REQUIRED')
        return central_zoom_page(report, pools, summaries, json_sha)
    conditional = 'design_preview' in report
    shared = conditional or report['comparison'] == 'SHARED_AXIS_SYNTHETIC'
    synthetic = report['data_kind'] == 'SYNTHETIC_FIXTURE_ONLY'
    campaigns = report['campaigns']; family = report['family']
    subtitle = ('Central zoom | Full-pool statistics and display-only zoom' if name == 'zoom' else
                'Full range | Every observation, including zeros and outliers')
    mode = ('DESIGN PREVIEW - conditional numeric overlay, not a qualified comparison' if conditional else
            'SYNTHETIC FIXTURE ONLY' if synthetic else 'Native admitted RAW - separate numerical scales')
    fig = page(f'Benchmark+ Comparative Statistics - {family}', subtitle + '  |  ' + mode,
               mode + (' | SEMANTIC: unequal / unverified capture exposure; no matched-window comparison'
                       if 'exposure_comparison' in report else '') + '  |  No new MARTe2 execution')
    fig.text(.027, .817, ' | '.join(short_label(c) for c in campaigns), size=13, color=NAVY, weight='bold')
    fig.text(.052, .785, 'CycleTime Distribution', size=11, color=NAVY, weight='bold')
    fig.text(.356, .785, 'CycleTime Comparison', size=11, color=NAVY, weight='bold')
    if shared:
        group = report['design_preview']['views'] if conditional else report['views'][0]
        view = group[name]
        hist = fig.add_axes([.067, .235, .253, .48]); box = fig.add_axes([.395, .235, .183, .48])
        draw_pair(hist, box, campaigns, pools, summaries, view, conditional=conditional, synthetic=synthetic)
        counts = [f"{short_label(c)}: {d['visible_samples']}/{d['total_samples']} visible; {d['outside_samples']} outside"
                  for c, d in zip(campaigns, view['series'])]
        fig.text(.052, .161, '\n'.join(counts), size=8, color='#465d71', va='top')
    else:
        # Keep each producer on its own axis while placing every plot on one page.
        height = .50 / len(campaigns)
        for i, (c, pool, stats, group) in enumerate(zip(campaigns, pools, summaries, report['views'])):
            bottom = .24 + (len(campaigns)-1-i)*height
            hist = fig.add_axes([.067, bottom, .253, height*.66]); box = fig.add_axes([.395, bottom, .183, height*.66])
            draw_pair(hist, box, [c], [pool], [stats], group[name])
            hist.set_title(short_label(c), fontsize=8, color=COLORS[c['label']], loc='left')
            box.set_xticks([])
            hist.set_xlabel(''); box.set_ylabel('')
        fig.text(.052, .16, 'Independent RAW axes; no shared scale or nominal RAW marker.', size=8, color='#465d71')
    if name == 'zoom':
        draw_table(fig, campaigns)
    else:
        fig.text(.63,.71,'Full-range audit',size=12,weight='bold',color=NAVY)
        fig.text(.63,.66,'All observations remain in the frozen statistics.\nDetailed official histograms and counts follow in the appendix.',size=10,va='top',linespacing=1.5)
    note = ('* Conditional only: assumes equal numeric scales and 1 RAW unit = 1 microsecond. Neither is established.' if conditional else
            'RAW unit UNKNOWN. Common RAW scale is unverified; physical markers are withheld.' if not synthetic else
            'Declared synthetic fixture unit only. Not experimental evidence.')
    fig.text(.027, .086, note, color=RED if conditional else NAVY, size=9, weight='bold')
    fig.text(.027, .062, 'No causal overhead, physical conversion or real-time qualification. Full precision and full campaign IDs in appendix / JSON.', size=8, color='#465d71')
    if json_sha: fig.text(.973, .048, 'JSON SHA-256: '+json_sha, ha='right', size=6.5, color='#465d71')
    return fig


def diagram_page(campaign, *, footer):
    """Grouped arrows from the captured config projection, not profile guesses."""
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
    fig = page(campaign['label']+' | Simulation block diagram',
               f"Profile: {campaign['profile']} | Purpose: {campaign['purpose']} | Configuration-derived functional overview", footer)
    ax = fig.add_axes([.035,.20,.93,.57]); ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off')
    configs = campaign['configs']
    graphs = [c.get('diagram', {}) for c in configs]
    def note(message):
        ax.text(.03,.67,message,fontsize=12,color=NAVY,va='top',wrap=True)
    if not graphs or any(g.get('status') != 'CONFIGURATION_DERIVED_GROUPED_VIEW' for g in graphs):
        note('DIAGRAM_UNAVAILABLE - unsupported or unbound effective configuration. See original execution context and wiring appendix.')
    elif any(g != graphs[0] for g in graphs[1:]):
        note('DIAGRAM_UNAVAILABLE - grouped topology differs across eligible runs. No single campaign topology is asserted.')
    else:
        g = graphs[0]
        def node(x,y,w,h,title,sub=''):
            ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=.005,rounding_size=.008',fc=PALE,ec='#416984',lw=1.1))
            ax.text(x,y+.024 if sub else y,title,ha='center',va='center',fontsize=11,color=NAVY,weight='bold')
            if sub: ax.text(x,y-.035,sub,ha='center',va='center',fontsize=9,color=NAVY)
        def arrow(a,b):
            ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,lw=1.2,color='#416984'))
        node(.105,.88,.17,.15,'LinuxTimer','Counter / Time');node(.31,.88,.17,.15,'GAMTimer','IOGAM')
        node(.105,.58,.17,.16,g['constant'],f"{g['constant_signals']} output signals")
        pool_title='DDB pool' if len(g['ddbs'])>1 else g['ddbs'][0]
        node(.53,.70,.21,.20,pool_title,f"N={len(g['ddbs'])} | Counter / Time / data")
        node(.77,.70,.17,.17,'IOGAM_Writer','IOGAM');node(.93,.70,.11,.17,'FileWriter',f"BIN | {g['writer_signals']} signals")
        arrow((.19,.88),(.225,.88));arrow((.395,.88),(.475,.805));arrow((.19,.58),(.425,.67));arrow((.635,.70),(.68,.70));arrow((.855,.70),(.875,.70))
        if g['copy_gams']:
            outputs=g['copy_outputs']; p=str(outputs[0]) if len(set(outputs))==1 else f'{min(outputs)}-{max(outputs)}'
            node(.53,.37,.21,.16,'Copy IOGAMs',f"M={len(g['copy_gams'])}, outputs/GAM={p}")
            arrow((.49,.60),(.49,.45));arrow((.57,.45),(.57,.60))
        node(.105,.12,.17,.15,'TimingDataSource','Timings / CycleTime')
        ax.plot([.19,.665,.665],[.12,.12,.64],color='#416984',lw=1.2);arrow((.665,.64),(.68,.64))
        if g['display']:
            node(.77,.37,.17,.15,'GAMDisplay','IOGAM');node(.93,.37,.11,.15,'Display',g.get('display_sink','LoggerDataSource'))
            ax.plot([.635,.65,.65],[.70,.70,.37],color='#416984',lw=1.2);arrow((.65,.37),(.685,.37));arrow((.855,.37),(.875,.37))
            if g['display_timing']: arrow((.665,.32),(.685,.32))
        if g['debug_service']:
            node(.84,.12,.25,.14,'DebugService','Configured; separate control service')
    p=campaign['parameters']; n=campaign['nominal']
    parameters=' | '.join(f'{k}={p[k]}' for k in ('N','M','P','SEED','CONST_VALUE') if k in p)
    fig.text(.035,.169,'Configured parameters (not measured)',size=11,weight='bold',color=NAVY)
    fig.text(.035,.144,(parameters+' | ' if parameters else '')+f"FREQ={n['frequency_hz']} Hz | DURATION={campaign['duration_seconds']} s | Theoretical period={n['theoretical_period_ms']} ms",size=10,color=NAVY)
    fig.text(.035,.105,'Campaign: '+r2_pdf._plain(campaign['campaign_id']),size=8,color='#465d71')
    fig.text(.035,.075,'Grouped data-flow overview; not per-signal wiring, execution-order proof or timing qualification. Full configuration context follows.',size=8,color='#465d71')
    return fig
