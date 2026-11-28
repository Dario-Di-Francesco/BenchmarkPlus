"""S06 IDLE identity and provenance over unchanged S06 Core statistics/plot primitives."""
import textwrap
from .s06_diagram import block_diagram
from . import s06_report
from .r2_pdf import _interpretation, _plain, _stats_rows, COMPARISON_RUNS_PER_PAGE
from .r2_plots import build_campaign_figure, build_run_figure

VERSION = 'S06-IDLE-STATISTICS-REUSE-FIRST-R1'
WARNINGS = (
    'MARTe2 + MARTe Debug IDLE; original S05 binary science is separately verified.',
    'Debug IDLE marker PASS is based on captured H4 log markers, not a network proof.',
    'Scientific FAIL runs are listed and excluded from descriptive sample aggregation.',
    'Shutdown RC10 / KNOWN_ANOMALY is retained without overturning S05 scientific PASS.',
    'Raw UINT32 CycleTime units UNKNOWN; zero samples retained; no RT qualification.',
)


def build_report(campaign, *, index=None):
    report, run_stats, pool, pooled = s06_report.build_report(campaign, index=index)
    report['schema'] = report['schema'].replace('statistics-academic-s06-', 'statistics-academic-s06-debug-idle-')
    report['tool']['version'] = VERSION
    report['source']['kind'] = 'S06_MARTE_DEBUG_IDLE_S05'
    report['source']['debug_idle_status'] = 'CAPTURED_LOG_MARKER_WITNESS'
    report['source']['native_scientific_authority'] = 'ORIGINAL_S05_R041_VALIDATOR_RECHECK'
    report['source']['producer_mode'] = 'DEBUG_IDLE'
    # Keep common unit/zero/shutdown warnings but drop Core-specific S04 wording.
    report['interpretation']['warnings'] = [
        warning for warning in report['interpretation']['warnings']
        if not warning.startswith('S04/S05 functional and semantic results')
    ] + list(WARNINGS)
    for row in report['runs']:
        original = next(e for e in campaign.run_entries if e['INDEX'] == row['index'])
        row['debug_idle_status'] = original['DEBUG_IDLE_STATUS']
        row['s05_exit_code'] = original['S05_EXIT_CODE']
        if row['run_verdict'] == 'FAIL':
            row['reason'] = original['REASON']
    return report, run_stats, pool, pooled


class IdlePages(s06_report._S06Pages):
    """Only the page heading differs from the existing Core PDF layout."""
    def text(self, heading, rows):
        from matplotlib.figure import Figure
        lines = []
        for line in rows:
            lines.extend(textwrap.wrap(_plain(line), width=88,
                                      break_long_words=True, break_on_hyphens=False) or [''])
        for start in range(0, max(len(lines), 1), 42):
            fig = Figure(figsize=(8.27, 11.69))
            fig.text(.075, .95, 'STATISTICS / S06 MARTe DEBUG IDLE', fontsize=10, fontweight='bold')
            fig.text(.075, .90, _plain(heading) + (' (continued)' if start else ''), fontsize=15, va='top')
            fig.text(.075, .835, '\n'.join(lines[start:start+42]), fontsize=8.5,
                     linespacing=1.45, va='top', fontfamily='DejaVu Sans Mono')
            self.save(fig)


def write_campaign_pdf(stream, campaign, report, run_stats, pooled_samples, pooled_stats, json_digest):
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages
    src, adm = report['source'], report['admission']
    with matplotlib.rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
        with PdfPages(stream, metadata={'Title': 'S06 MARTe Debug IDLE descriptive Statistics - '+campaign.campaign_id,
                                       'Author': 'Statistics Academic', 'Creator': VERSION,
                                       'Subject': 'Raw CycleTime, unit UNKNOWN; NOT REAL-TIME QUALIFIED',
                                       'CreationDate': None, 'ModDate': None}) as pdf:
            pages = IdlePages(pdf)
            pages.text('Campaign identity and local provenance', [
                'S06 MARTe DEBUG IDLE - ACADEMIC STATISTICS (DEV_ONLY)',
                'Campaign: '+campaign.campaign_id,
                'Scenario: '+campaign.scenario, 'Profile: '+campaign.profile,
                'Purpose: '+campaign.purpose, 'Mode: DEBUG_IDLE',
                'Requested duration per run: '+str(campaign.duration),
                'Verification: '+str(src['verification_status']),
                'Lifecycle: '+str(src['campaign_lifecycle_status']),
                'Evidence: '+str(src['evidence_integrity_status']),
                'Scientific repeatability status: '+str(src['repeatability_status']),
                'Timing: NOT_QUALIFIED / measurement eligibility: NO',
                f"Requested: {adm['runs_requested']}; included: {adm['runs_included']}; excluded: {adm['runs_excluded']}",
                'S05 original scientific validator: '+src['analyzer_sha256'],
                'S05 config SHA-256: '+src['scenario_config_sha256'],
                'S06 manifest SHA-256: '+src['manifest_sha256'],
                'Statistics Core SHA-256: '+report['tool']['statistics_core_sha256'],
                'Published JSON SHA-256: '+json_digest,
                *report['interpretation']['warnings']])
            pages.save(block_diagram(campaign.simulation_context, campaign.profile, 'S06 MARTe DEBUG IDLE'))
            rows = ['Native scientific result / shutdown / Debug marker / inclusion', '-'*70]
            for row in report['runs']:
                rows.append(f"Run {row['index']:03d} | eligible={row['eligible']} | S05={row['scientific_verdict']} | shutdown={row['shutdown_status']} | debug={row['debug_idle_status']} | rc={row['s05_exit_code']}")
                if row.get('reason'): rows.append('Reason: '+row['reason'])
            pages.text('Run admission and shutdown', rows)
            pages.text('Pooled descriptive statistics', _stats_rows(report['series'], report['statistics']))
            pages.text('Pooled interpretation', _interpretation(report['series'], report['statistics'], report['visualization'])
                       + ['Pooled observations, not averages of run means.'])
            runs = [(r.index, r.samples) for r in campaign.eligible_runs]
            for start in range(0, len(runs), COMPARISON_RUNS_PER_PAGE):
                batch = runs[start:start+COMPARISON_RUNS_PER_PAGE]
                fig, _ = build_campaign_figure(batch, pooled_samples, pooled_stats, campaign.campaign_id)
                pages.chart(fig, f'S06 Debug IDLE comparison {start+1}-{start+len(batch)} of {len(runs)}; raw units UNKNOWN')
            for run in campaign.eligible_runs:
                row = next(r for r in report['runs'] if r['index'] == run.index)
                pages.text(f'Run {run.index:03d} descriptive statistics', _stats_rows(row['series'], row['statistics']))
                pages.text(f'Run {run.index:03d} provenance and interpretation', [
                    'Binary SHA-256: '+row['bin_sha256'],
                    'Original validation SHA-256: '+row['validation_sha256'],
                    'S05 scientific verdict: '+row['scientific_verdict'],
                    'Shutdown: '+row['shutdown_status'],
                    'Debug markers: '+row['debug_idle_status'],
                    'CycleTime UINT32; unit UNKNOWN; NOT_QUALIFIED',
                    *_interpretation(row['series'], row['statistics'], row['visualization'])])
                fig, _ = build_run_figure(run.samples, run_stats[run.index], campaign.campaign_id, run.index)
                pages.chart(fig, f'S06 Debug IDLE run {run.index:03d}; N={len(run.samples)}; NOT QUALIFIED')
            return pages.count
