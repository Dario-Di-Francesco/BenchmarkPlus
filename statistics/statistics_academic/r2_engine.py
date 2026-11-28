"""R2 standalone offline RUN/CAMPAIGN analysis over controlled S04 evidence.

No MARTe2 execution, network, or installer integration. Verify before
calculating; optional campaign PDF reuses verified results after JSON publication.
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

from .evidence_s04 import EvidenceError
from .report_io import InputBoundary, OutputError, build_report, publish_report
from .s04_adapter import (AnalyzerVersionMismatch, CORE_SHA256, SourceError,
                          load_verified_run, load_verified_campaign)
from .r2_plots import describe_series, show_run, show_campaign
from .statistics_core import compute_statistics, format_six

WARNINGS = [
    'Descriptive statistics of raw CycleTime values; physical unit and real-time performance are NOT qualified.',
    'Local S04 verification is not external authentication or certification.',
    'All observed samples, including zero values, are included in the statistics.',
]


def _check_report_location(report_file, runs_root, campaign_dir):
    if not isinstance(report_file, str) or not report_file:
        raise OutputError('REPORT_FILENAME_REQUIRED')
    target = os.path.realpath(report_file)
    # The original and relocated roots are both excluded, even if the
    # captured original root is no longer physically present.
    actual_root = str(Path(campaign_dir).parent.parent)
    for forbidden in (runs_root, actual_root):
        physical = os.path.realpath(forbidden)
        if os.path.commonpath((target, physical)) == physical:
            raise OutputError('REPORT_INSIDE_RUNS_ROOT_FORBIDDEN')


def _run_report(run, stats):
    status = {name: run.validation.get(name, 'UNKNOWN') for name in (
        'FUNCTIONAL_STATUS', 'SEMANTIC_STATUS', 'TIMING_STATUS',
        'MEASUREMENT_ELIGIBILITY', 'PERFORMANCE_MEASUREMENT_AUTHORIZED')}
    source = SimpleNamespace(
        kind='DIRECTORY', supplied_path=run.campaign_dir,
        source_identity_sha256=run.bin_sha256,
        checksum_manifest_sha256=run.manifest_sha256,
        acceptance='S04_LOCAL_VERIFIED', missing_witnesses=(),
        campaign_id=run.campaign_id, run_id=f'run_{run.run_index:03d}',
        profile_or_mode=run.profile, scenario_id='S04_academic',
        requested_duration_seconds=run.duration, source_status=status)
    report = build_report(source, stats)  # frozen R1.2 math/formatting path
    details = run.verification
    report['schema'] = 'statistics-academic-s04-run-v0'
    report['source'] = {
        'kind': 'S04_LOCAL_CAMPAIGN', 'campaign_dir': run.campaign_dir,
        'campaign_id': run.campaign_id, 'run_index': run.run_index,
        'run_id': f'run_{run.run_index:03d}', 'profile': run.profile,
        'requested_duration_seconds': run.duration,
        'cycle_time_column': 'State1_Thread1_CycleTime',
        'analyzer_sha256': run.analyzer_sha256,
        'statistics_core_sha256': CORE_SHA256,
        'manifest_sha256': run.manifest_sha256,
        'bin_sha256': run.bin_sha256,
        'validation_sha256': run.validation_sha256,
        'verification_status': details['VERIFICATION_STATUS'],
        'campaign_lifecycle_status': details['CAMPAIGN_LIFECYCLE_STATUS'],
        'evidence_integrity_status': details['EVIDENCE_INTEGRITY_STATUS'],
        'run_verdict': 'PASS',
        'repeatability_status': details.get('REPEATABILITY_STATUS', 'UNKNOWN'),
        'exact_run_set': details.get('EXACT_RUN_SET', 'UNKNOWN'),
        'measurement_eligibility': details.get('MEASUREMENT_ELIGIBILITY', 'UNKNOWN'),
        'timing_status': run.validation['TIMING_STATUS'],
        'verification_scope': 'LOCAL_ONLY_NOT_AN_EXTERNAL_SEAL',
    }
    report['interpretation']['performance_interpretation_allowed'] = False
    report['interpretation']['warnings'] = list(WARNINGS)
    report['visualization'] = describe_series(run.samples, stats)
    return report


def _numeric_stats_only(stats):
    """Same R1.2 decimal formatting, no single-run source status borrowed."""
    values = {name: getattr(stats, name) for name in (
        'min', 'max', 'population_std', 'sample_std',
        'sample_std_availability', 'range', 'zero_count', 'nonzero_count',
        'distinct_count')}
    values.update({name: format_six(getattr(stats, name)) for name in (
        'mean', 'median', 'q1', 'q3', 'iqr', 'mad_from_median')})
    values['percentiles'] = {name: format_six(number) for name, number in stats.percentiles}
    values['histogram'] = [dict(index=b.index, count=b.count,
                    lower=format_six(b.lower), upper=format_six(b.upper),
                    lower_inclusive=b.lower_inclusive,
                    upper_inclusive=b.upper_inclusive)
              for b in stats.histogram]
    return values


def _publish(report, path, runs_root, campaign_dir):
    _check_report_location(path, runs_root, campaign_dir)
    publication = {'final_may_remain': False}
    publish_report(report, path, InputBoundary(campaign_dir, 'DIRECTORY'),
                   publication=publication)


def _summary(stats):
    return (f'N={stats.count}; min={stats.min}; max={stats.max}; '
            f'mean={format_six(stats.mean)}; median={format_six(stats.median)}; '
            f'P95={format_six(dict(stats.percentiles)["P95"])}')


def run_mode(campaign_dir, run_index, report_file):
    try:
        verified = load_verified_run(campaign_dir, run_index)
    except AnalyzerVersionMismatch as exc:
        print('Error (4): ' + str(exc)); return 4
    except SourceError as exc:
        print('Error (3): ' + str(exc)); return 3
    try:
        stats = compute_statistics(verified.samples)
        report = _run_report(verified, stats)
        _publish(report, report_file, verified.runs_root, verified.campaign_dir)
    except EvidenceError as exc:
        print('Error (3): source evidence changed or unsafe: ' + str(exc)); return 3
    except (OutputError, OSError, ValueError) as exc:
        print('Error (8): report was not published: ' + str(exc)); return 8
    except Exception as exc:
        print('Error (10): internal error: ' + str(exc)); return 10
    print(f'Campaign: {verified.campaign_id}; Run: {verified.run_index:03d}; {_summary(stats)}')
    print('Campaign repeatability:', verified.verification.get('REPEATABILITY_STATUS', 'UNKNOWN'))
    print('Descriptive raw values; physical unit and real-time performance NOT qualified.')
    print('JSON report:', report_file)
    show_run(verified.samples, stats, verified.campaign_id, verified.run_index)
    return 0


def _entries(verified, *, statistics_by_index=None):
    run_by_index = {run.run_index: run for run in verified.eligible_runs}
    output = []
    for record in verified.run_entries:
        index = record['INDEX']
        verdict = record['RUN_VERDICT']
        reason = record.get('REASON') or 'UNKNOWN'
        row = dict(index=index, run_id=f'run_{index:03d}',
                   run_verdict=verdict, reason=reason,
                   eligible=index in run_by_index)
        if index in run_by_index:
            run = run_by_index[index]
            stats = compute_statistics(run.samples)
            if statistics_by_index is not None:
                statistics_by_index[index] = stats
            report = _run_report(run, stats)
            row.update(source=report['source'], series=report['series'],
                       statistics=report['statistics'],
                       visualization=report['visualization'])
        output.append(row)
    return output


def _campaign_report(verified, entries, pooled_stats, pooled_samples):
    details = verified.verification
    included = [row['index'] for row in entries if row['eligible']]
    excluded = [{'index': row['index'], 'run_verdict':row['run_verdict'],
                 'reason':row['reason']} for row in entries if not row['eligible']]
    return {
        'schema': 'statistics-academic-s04-campaign-v0',
        'tool_version': 'R2-PHASE1-CANDIDATE',
        'source': {
            'kind': 'S04_LOCAL_CAMPAIGN', 'campaign_dir': verified.campaign_dir,
            'campaign_id': verified.campaign_id, 'profile': verified.profile,
            'requested_duration_seconds_per_run': verified.duration,
            'cycle_time_column': 'State1_Thread1_CycleTime',
            'statistics_core_sha256': CORE_SHA256,
            'analyzer_sha256': verified.analyzer_sha256,
            'manifest_sha256': verified.manifest_sha256,
            'verification_status': details['VERIFICATION_STATUS'],
            'campaign_lifecycle_status': details['CAMPAIGN_LIFECYCLE_STATUS'],
            'evidence_integrity_status': details['EVIDENCE_INTEGRITY_STATUS'],
            'repeatability_status': details.get('REPEATABILITY_STATUS','UNKNOWN'),
            'measurement_eligibility': details.get('MEASUREMENT_ELIGIBILITY','UNKNOWN'),
            'verification_scope': 'LOCAL_ONLY_NOT_AN_EXTERNAL_SEAL',
        },
        'eligibility': {
            'runs_requested': details['RUNS_REQUESTED'],
            'runs_included': len(included), 'runs_excluded': len(excluded),
            'included_indices': included, 'excluded': excluded,
        },
        'runs': entries,
        'series': {
            'series_id': 'S04_STATE1_THREAD1_CYCLE_TIME',
            'sample_selection': 'CONCATENATED_ELIGIBLE_RUNS_IN_INDEX_ORDER',
            'numeric_kind': 'UINT32', 'sample_count': len(pooled_samples),
            'zero_count': pooled_stats.zero_count,
            'nonzero_count': pooled_stats.nonzero_count,
            'unit_state': 'UNKNOWN', 'measured_interval_state': 'UNKNOWN',
            'warmup_policy': 'NONE_PROVEN',
        },
        'statistics': _numeric_stats_only(pooled_stats),
        'visualization': describe_series(pooled_samples, pooled_stats),
        'interpretation': {
            'performance_interpretation_allowed': False,
            'analysis_scope': 'DESCRIPTIVE_POOLED_SAMPLES_NOT_INDEPENDENT_RUNS',
            'warnings': WARNINGS + [
                'Pooled estimates are weighted by sample count and do not measure independent-run repeatability.',
                'Excluded runs are listed; the pooled result includes only admitted PASS runs.',
            ],
        },
    }


def _show_selector(verified):
    eligible = {run.run_index: run for run in verified.eligible_runs}
    while True:
        try:
            response = input('Run index to display (Enter to finish): ').strip()
        except (EOFError, KeyboardInterrupt):
            print(); return
        if not response:
            return
        if not response.isdecimal() or int(response) not in eligible:
            print('Enter an eligible run index, or press Enter to finish.')
            continue
        run = eligible[int(response)]
        show_run(run.samples, compute_statistics(run.samples),
                 run.campaign_id, run.run_index)


def campaign_mode(campaign_dir, report_file, *, pdf_file=None):
    try:
        verified = load_verified_campaign(campaign_dir)
    except AnalyzerVersionMismatch as exc:
        print('Error (4): ' + str(exc)); return 4
    except SourceError as exc:
        print('Error (3): ' + str(exc)); return 3
    print(f'Campaign: {verified.campaign_id}; requested runs: {len(verified.run_entries)}')
    for record in verified.run_entries:
        print(f"  Run {record['INDEX']:03d}: {record['RUN_VERDICT']} "
              f"(reason: {record.get('REASON') or 'UNKNOWN'})")
    if not verified.eligible_runs:
        print('Error (3): no eligible PASS runs; no JSON report published.')
        return 3
    try:
        samples = tuple(x for run in verified.eligible_runs for x in run.samples)
        pooled = compute_statistics(samples)
        statistics_by_index = {}
        entries = _entries(verified, statistics_by_index=statistics_by_index)
        report = _campaign_report(verified, entries, pooled, samples)
        if pdf_file is not None:
            from .r2_pdf_output import preflight_output
            boundary = InputBoundary(verified.campaign_dir, 'DIRECTORY')
            for target in (report_file, pdf_file):
                _check_report_location(target, verified.runs_root, verified.campaign_dir)
            if os.path.abspath(report_file) == os.path.abspath(pdf_file):
                raise OutputError('JSON_AND_PDF_DESTINATIONS_MUST_DIFFER')
            preflight_output(report_file, boundary)
            pdf_chain = preflight_output(pdf_file, boundary)
        _publish(report, report_file, verified.runs_root, verified.campaign_dir)
    except EvidenceError as exc:
        print('Error (3): source evidence changed or unsafe: ' + str(exc)); return 3
    except (OutputError, OSError, ValueError) as exc:
        print('Error (8): report was not published: ' + str(exc)); return 8
    except Exception as exc:
        print('Error (10): internal error: ' + str(exc)); return 10
    print(f"Eligible: {len(verified.eligible_runs)}; excluded: "
          f"{len(verified.run_entries)-len(verified.eligible_runs)}; pooled {_summary(pooled)}")
    print('Descriptive pooled samples; real-time performance NOT qualified.')
    print('JSON report:', report_file)
    if pdf_file is not None:
        publication = {'final_may_remain': False}
        try:
            import hashlib
            from .report_io import iter_json_bytes
            from .r2_portability import require_rendering_dependencies
            require_rendering_dependencies()
            from .r2_pdf import write_campaign_pdf
            from .r2_pdf_output import publish_pdf
            digest = hashlib.sha256()
            for block in iter_json_bytes(report):
                digest.update(block)
            page_count = []
            def render(stream):
                page_count.append(write_campaign_pdf(
                    stream, verified, report, samples, pooled, statistics_by_index,
                    report_json_sha256=digest.hexdigest()))
            publish_pdf(pdf_file, boundary, render, expected_chain=pdf_chain,
                        publication=publication)
        except Exception as exc:
            print('Error (12): PDF_FAILURE / PDF_INCOMPLETE; JSON remains published: ' + str(exc))
            print('PDF_FINAL_MAY_REMAIN=' + ('YES_COMPLETE_FILE_REQUIRES_REVIEW' if publication['final_may_remain'] else 'NO'))
            return 12
        print(f'PDF report: {pdf_file}; pages={page_count[0]}; PDF_STATUS=SUCCESS')
        # Explicit PDF mode never opens GUI windows or prompts on stdin.
        return 0
    displayed = show_campaign([(run.run_index, run.samples) for run in verified.eligible_runs],
                              samples, pooled, verified.campaign_id)
    if displayed and sys.stdin.isatty():
        _show_selector(verified)
    return 0
