"""D3.2 optional display-only histogram; never writes another artifact."""
import os


def bars_for(histogram):
    """Convert the already computed bins into visible bar geometry only."""
    result = []
    for b in histogram:
        low, high = float(b.lower), float(b.upper)
        width = (high - low) if high > low else 1.0  # one equal-valued bin
        result.append((low, width, b.count, low == high))
    return result


def show_histogram(stats, campaign_id, run_index, *, environ=None):
    """Best effort GUI; False means no display. Call after JSON publication."""
    env = os.environ if environ is None else environ
    if not (env.get('DISPLAY') or env.get('WAYLAND_DISPLAY')):
        print('Warning: histogram not displayed (no graphical session available).')
        return False
    try:
        import matplotlib
        import matplotlib.pyplot as plt
        backend = matplotlib.get_backend().lower()
        if backend in ('agg', 'pdf', 'svg', 'ps', 'cairo', 'template') or 'inline' in backend:
            print('Warning: histogram not displayed (non-interactive Matplotlib backend).')
            return False
        fig, ax = plt.subplots()
        for x, width, count, single in bars_for(stats.histogram):
            ax.bar(x, count, width=width, align='edge', edgecolor='black', alpha=0.8)
            if single:
                ax.annotate(f'Value {x:g} · N={count}', (x + width / 2, count),
                            xytext=(0, 5), textcoords='offset points', ha='center')
        ax.set_xlabel('Raw CycleTime value (unit not qualified)')
        ax.set_ylabel('Sample count')
        ax.set_title(f'{campaign_id} — Run {run_index:03d}')
        fig.text(0.5, 0.01, 'Real-time measurements NOT qualified', ha='center')
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        plt.show()  # blocking until the student closes the window
        return True
    except Exception as exc:
        print('Warning: cannot display histogram: ' + str(exc))
        return False
