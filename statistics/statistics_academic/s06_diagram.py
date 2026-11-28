"""One PDF-only S05 overview, adapted from S06 ACTIVE R1.1 _block_diagram.

Consume the already verified S05 metadata; no filesystem access, validation,
scenario regeneration, sample selection, or changes to the Statistics engine.
"""
from textwrap import fill


PARAMETERS = ('N', 'M', 'P', 'SEED', 'CONST_VALUE', 'FREQ', 'DURATION')


def simulation_context(info):
    """Retain only the display data from the original producer's verify result."""
    return dict(params={key: info['params'][key] for key in PARAMETERS},
                root_count=len(info['roots']), copy_count=len(info['copies']),
                writer_count=len(info['writer_signals']),
                nominal_period_us=info['nominal_period_us'])


def block_diagram(model, profile, title):
    """Render one dynamic overview using the existing ACTIVE drawing style."""
    if model is None:
        raise ValueError('VERIFIED_SIMULATION_CONTEXT_REQUIRED')
    if profile not in ('MINIMAL', 'TEST', 'DIAGNOSTIC'):
        raise ValueError('UNSUPPORTED_SIMULATION_PROFILE')
    from matplotlib.figure import Figure
    from matplotlib.patches import FancyBboxPatch

    params = model['params']
    fig = Figure(figsize=(11.69, 8.27))
    ax = fig.add_axes([.035, .25, .93, .65])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis('off')

    def node(x, y, w, h, label, size=9):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=.05',
                                   facecolor='#e9f1f8', edgecolor='#315b80'))
        ax.text(x+w/2, y+h/2, label, ha='center', va='center', fontsize=size)

    def arrow(a, b):
        ax.annotate('', xy=b, xytext=a,
                    arrowprops={'arrowstyle': '->', 'color': '#315b80', 'lw': 1.5})

    # Same functional blocks as ACTIVE, with routes kept outside the boxes.
    node(.15, 5.65, 1.65, .75, 'LinuxTimer')
    node(2.2, 5.65, 1.65, .75, 'GAMTimer')
    node(.15, 3.85, 2.05, .85, f"ConstantGAM\n{model['root_count']} roots")
    node(4.15, 4.05, 2.0, 1.25, f"DDB pool\nN={params['N']}\nCounter / Time / data")
    node(4.15, 2.0, 2.0, 1.0, f"Copy IOGAMs\nM={model['copy_count']}, P={params['P']}")
    node(.15, .55, 2.05, .9, 'TimingDataSource\nCycleTime')
    node(7.25, 3.95, 1.3, 1.0, 'IOGAM_Writer', 8.5)
    node(8.95, 3.95, .9, 1.0, f"FileWriter\nBIN\n{model['writer_count']} signals", 8)
    for a, b in [((1.85, 6.025), (2.15, 6.025)),
                 ((3.9, 6.025), (4.7, 5.35)),
                 ((2.25, 4.275), (4.1, 4.55)),
                 ((4.75, 4.0), (4.75, 3.05)),
                 ((5.55, 3.05), (5.55, 4.0)),
                 ((6.2, 4.6), (7.2, 4.6)),
                 ((8.6, 4.45), (8.9, 4.45))]:
        arrow(a, b)
    # Timing bus and the DDB fan-out feed both optional display and writer.
    ax.plot([2.25, 6.8, 6.8], [1, 1, 4.2], color='#315b80', lw=1.5)
    arrow((6.8, 4.2), (7.2, 4.2))
    if profile != 'MINIMAL':
        node(7.25, 1.95, 1.3, 1.0, 'GAMDisplay', 8.5)
        display_class = 'GAMDataSource' if profile == 'TEST' else 'LoggerDataSource'
        node(8.95, 1.95, .9, 1.0, 'Display\n'+display_class, 7)
        ax.plot([6.4, 6.4], [4.6, 2.7], color='#315b80', lw=1.5)
        arrow((6.4, 2.7), (7.2, 2.7))
        arrow((6.8, 2.2), (7.2, 2.2))
        arrow((8.6, 2.45), (8.9, 2.45))

    fig.suptitle(f'{title} | Simulation block diagram', fontsize=16, y=.965)
    fig.text(.5, .905, f'Profile: {profile} | S05 configured workload overview',
             ha='center', fontsize=10)
    fig.text(.05, .205, 'S05 generation parameters (configured, not measured)',
             fontsize=11, fontweight='bold')
    lines = [f"N={params['N']}     M={params['M']}     P={params['P']}     "
             f"CONST_VALUE={params['CONST_VALUE']}",
             f"FREQ={params['FREQ']} Hz     DURATION={params['DURATION']} s     "
             f"Nominal period={model['nominal_period_us']} us",
             fill(f"SEED={params['SEED']}", width=115)]
    text = '\n'.join(lines)
    fig.text(.05, .18, text, va='top', fontsize=min(9, 32/max(3, len(text.splitlines()))),
             fontfamily='DejaVu Sans Mono', linespacing=1.3)
    debug = (' DebugService configured; captured IDLE markers are reported separately.'
             if title == 'S06 MARTe DEBUG IDLE' else '')
    fig.text(.05, .035, 'Authenticated S05 model overview; not per-signal wiring or a timing measurement.'+debug,
             fontsize=8)
    return fig
