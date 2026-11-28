"""R2 display-only figures; no changes to the R1.2 official histogram.

Pure Figure builders never call pyplot or show() and work on Agg. Their
metadata is computed from every verified observation. GUI is an optional
post-publication wrapper. No PDF export is implemented in Phase 1.
"""
from fractions import Fraction
import os

from .statistics_core import format_six

DISPLAY_BINS = 20
ZOOM_RULE = 'TUKEY_Q1_Q3_1_5_IQR_WITH_5_PERCENT_PAD'


def _f(value):
    if isinstance(value, Fraction):
        return value
    return Fraction(value)


def _display_bins(samples, low, high):
    """Exactly assign each in-range UINT32 to 20 half-open bins, last closed."""
    low, high = _f(low), _f(high)
    if high <= low:
        raise ValueError('DISPLAY_BIN_INTERVAL_INVALID')
    counts = [0] * DISPLAY_BINS
    visible = 0
    for value in samples:
        if low <= value <= high:
            index = min(DISPLAY_BINS - 1, int(DISPLAY_BINS * (value-low) // (high-low)))
            counts[index] += 1
            visible += 1
    return {
        'range_low': format_six(low), 'range_high': format_six(high),
        'counts': counts, 'visible_samples': visible,
        'outside_samples': len(samples)-visible, 'total_samples': len(samples),
        'bin_count': DISPLAY_BINS,
        'bin_edges': [format_six(low + (high-low)*i/DISPLAY_BINS)
                      for i in range(DISPLAY_BINS+1)],
        'last_bin_upper_inclusive': True,
    }


def describe_series(samples, stats):
    """Return deterministic full/zoom metadata independently of Matplotlib."""
    samples = tuple(samples)
    if len(samples) != stats.count:
        raise ValueError('SAMPLE_COUNT_DOES_NOT_MATCH_STATISTICS')
    if stats.min == stats.max:
        # Nominal *display* width, never a claim about instrument precision.
        half_width = max(Fraction(1,2), Fraction(stats.min,1000))
        full_low = Fraction(stats.min)-half_width
        full_high = Fraction(stats.max)+half_width
    else:
        full_low, full_high = Fraction(stats.min), Fraction(stats.max)
    full = _display_bins(samples, full_low, full_high)
    if stats.iqr == 0:
        zoom_half = max(Fraction(1), abs(stats.median)/1000)
        zoom_low, zoom_high = stats.median-zoom_half, stats.median+zoom_half
    else:
        # A robust central view; zeros/outliers outside are counted, not erased.
        low_fence = stats.q1 - Fraction(3,2)*stats.iqr
        high_fence = stats.q3 + Fraction(3,2)*stats.iqr
        padding = (high_fence-low_fence)/20
        zoom_low, zoom_high = low_fence-padding, high_fence+padding
    zoom = _display_bins(samples, zoom_low, zoom_high)
    assert sum(full['counts']) == stats.count, 'all samples must appear in full plot'
    assert sum(zoom['counts']) + zoom['outside_samples'] == stats.count
    return {
        'display_bins': DISPLAY_BINS,
        'grid': 'MAJOR_AND_MINOR',
        'zoom_policy': ZOOM_RULE,
        'description': 'Display-only histogram bins; official statistics.histogram remains unchanged.',
        'full': full, 'zoom': zoom,
    }


def _grid(ax):
    from matplotlib.ticker import AutoMinorLocator, MaxNLocator
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=7))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
    ax.xaxis.set_minor_locator(AutoMinorLocator(4))
    ax.yaxis.set_minor_locator(AutoMinorLocator(2))
    ax.grid(which='major', alpha=0.45, linewidth=0.7)
    ax.grid(which='minor', alpha=0.22, linewidth=0.4, linestyle=':')
    ax.ticklabel_format(style='plain', axis='x', useOffset=False)


def _box_grid(ax, *, zoom=False):
    # Category labels are semantically important. Never replace their y-axis locator.
    from matplotlib.ticker import AutoMinorLocator, MaxNLocator
    ax.set_axisbelow(True)
    # Keep dense minor grid lines but prevent long numeric labels from overlapping.
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4 if zoom else 8))
    ax.tick_params(axis='x', labelsize=9)
    ax.xaxis.set_minor_locator(AutoMinorLocator(5))
    ax.ticklabel_format(style='plain', axis='x', useOffset=False)
    ax.grid(axis='x', which='major', alpha=0.50, linewidth=0.75)
    ax.grid(axis='x', which='minor', alpha=0.28, linewidth=0.45, linestyle=':')


def _histogram(ax, meta, title, *, zoom=False):
    low, high = float(meta['range_low']), float(meta['range_high'])
    edges = [float(v) for v in meta['bin_edges']]
    widths = [edges[i+1]-edges[i] for i in range(DISPLAY_BINS)]
    ax.bar(edges[:-1], meta['counts'], width=widths, align='edge',
           edgecolor='black', linewidth=0.55, alpha=0.80)
    ax.set_title(title)
    ax.set_xlabel('Raw CycleTime value (unit not qualified)')
    ax.set_ylabel('Sample count')
    ax.set_xlim(low, high)
    label = 'Outside zoom' if zoom else 'Outside full range'
    ax.text(0.01, 0.97,
            f"Visible samples: {meta['visible_samples']} / {meta['total_samples']}  |  "
            f"{label}: {meta['outside_samples']}",
            transform=ax.transAxes, ha='left', va='top', fontsize=8,
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.75))
    if len({i for i, n in enumerate(meta['counts']) if n}) == 1:
        for i, count in enumerate(meta['counts']):
            if count:
                ax.annotate(f'N={count}', (edges[i] + widths[i]/2, count),
                            xytext=(0, 4), textcoords='offset points', ha='center', fontsize=9)
    _grid(ax)


def _decorate(fig, caption):
    fig.text(0.5, 0.012, 'Descriptive raw values only; real-time measurements NOT qualified.',
             ha='center', fontsize=9)
    fig.suptitle(caption, fontsize=12, y=0.99)
    fig.tight_layout(rect=(0.03, 0.045, 0.98, 0.965), h_pad=2.6)


def _boxplot(ax, values, labels):
    """Use supported parameter names on both Ubuntu Matplotlib 3.5 and newer releases."""
    import matplotlib
    # Matplotlib 3.5 (Ubuntu 22.04) uses vert/labels; 3.10 renamed both.
    parts = matplotlib.__version__.split('.')
    modern = (int(parts[0]), int(parts[1])) >= (3, 10)
    kwargs = {'showfliers': True}
    if modern:
        kwargs.update(orientation='horizontal', tick_labels=labels)
    else:
        kwargs.update(vert=False, labels=labels)
    ax.boxplot(values, **kwargs)


def _fill_run(fig, samples, stats, campaign_id, run_index, metadata=None):
    metadata = metadata or describe_series(samples, stats)
    box_full = fig.add_subplot(2, 2, 1)
    _boxplot(box_full, [samples], [f'Run {run_index:03d}'])
    box_full.set_title('Run box plot (full range, all samples)')
    box_full.set_xlabel('Raw CycleTime value (unit not qualified)')
    _box_grid(box_full)

    box_zoom = fig.add_subplot(2, 2, 2)
    _boxplot(box_zoom, [samples], [f'Run {run_index:03d}'])
    box_zoom.set_title('Run box plot (central zoom)')
    box_zoom.set_xlabel('Raw CycleTime value (unit not qualified)')
    box_zoom.set_xlim(float(metadata['zoom']['range_low']), float(metadata['zoom']['range_high']))
    _box_grid(box_zoom, zoom=True)
    box_zoom.text(0.01, 0.97,
                  f"Outside zoom: {metadata['zoom']['outside_samples']} / {metadata['zoom']['total_samples']}",
                  transform=box_zoom.transAxes, ha='left', va='top', fontsize=8,
                  bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.75))

    _histogram(fig.add_subplot(2, 2, 3), metadata['full'],
               'Detailed full-range histogram (20 display bins)')
    _histogram(fig.add_subplot(2, 2, 4), metadata['zoom'],
               'Detailed central zoom histogram (20 display bins)', zoom=True)
    _decorate(fig, f'{campaign_id} | Run {run_index:03d} | N={stats.count}')
    return metadata


def _fill_campaign(fig, runs, pooled_samples, stats, campaign_id, metadata=None):
    metadata = metadata or describe_series(pooled_samples, stats)
    series = [samples for _, samples in runs] + [pooled_samples]
    labels = [f'Run {index:03d}' for index, _ in runs] + ['Pooled samples']

    box_full = fig.add_subplot(2, 2, 1)
    _boxplot(box_full, series, labels)
    box_full.set_title('Comparative per-run and pooled\nbox plots (full range)')
    box_full.set_xlabel('Raw CycleTime value (unit not qualified)')
    _box_grid(box_full)

    box_zoom = fig.add_subplot(2, 2, 2)
    _boxplot(box_zoom, series, labels)
    box_zoom.set_title('Comparative per-run and pooled\nbox plots (central zoom)')
    box_zoom.set_xlabel('Raw CycleTime value (unit not qualified)')
    box_zoom.set_xlim(float(metadata['zoom']['range_low']), float(metadata['zoom']['range_high']))
    _box_grid(box_zoom, zoom=True)
    box_zoom.text(0.01, 0.97,
                  f"Outside zoom: {metadata['zoom']['outside_samples']} / {metadata['zoom']['total_samples']}",
                  transform=box_zoom.transAxes, ha='left', va='top', fontsize=8,
                  bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.75))

    _histogram(fig.add_subplot(2, 2, 3), metadata['full'],
               'Pooled full-range histogram (20 display bins)')
    _histogram(fig.add_subplot(2, 2, 4), metadata['zoom'],
               'Pooled central zoom histogram (20 display bins)', zoom=True)
    _decorate(fig, f'{campaign_id} | Eligible runs={len(runs)} | Pooled N={stats.count}')
    return metadata


def build_run_figure(samples, stats, campaign_id, run_index):
    """Headless-testable Figure builder; never creates a GUI window."""
    from matplotlib.figure import Figure
    fig = Figure(figsize=(13, 10), dpi=100)
    metadata = _fill_run(fig, samples, stats, campaign_id, run_index)
    return fig, metadata


def build_campaign_figure(runs, pooled_samples, stats, campaign_id):
    """Headless-testable Figure builder; runs = [(run_index, samples), ...]."""
    from matplotlib.figure import Figure
    fig = Figure(figsize=(13, 10), dpi=100)
    metadata = _fill_campaign(fig, runs, pooled_samples, stats, campaign_id)
    return fig, metadata


def _show(renderer, environ=None):
    env = os.environ if environ is None else environ
    if not (env.get('DISPLAY') or env.get('WAYLAND_DISPLAY')):
        print('Warning: charts not displayed (no graphical session available).')
        return False
    try:
        import matplotlib
        import matplotlib.pyplot as plt
        backend = str(matplotlib.get_backend()).lower()
        if backend in ('agg', 'pdf', 'svg', 'ps', 'cairo', 'template') or 'inline' in backend:
            print('Warning: charts not displayed (non-interactive Matplotlib backend).')
            return False
        fig = plt.figure(figsize=(11, 10), dpi=100)
        try:
            renderer(fig)
            plt.show()  # one grouped window; closes before optional run selection
        finally:
            plt.close(fig)
        return True
    except Exception as exc:
        print('Warning: unable to display charts: ' + str(exc))
        return False


def show_run(samples, stats, campaign_id, run_index, environ=None):
    return _show(lambda fig: _fill_run(fig, samples, stats, campaign_id, run_index), environ)


def show_campaign(runs, pooled_samples, stats, campaign_id, environ=None):
    return _show(lambda fig: _fill_campaign(fig, runs, pooled_samples, stats, campaign_id), environ)
