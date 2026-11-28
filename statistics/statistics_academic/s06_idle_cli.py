#!/usr/bin/env python3
"""S06 Statistics analysis entry point, invoked by the R5.2 student submenu.

Run with: python3 -m statistics_academic.s06_idle_cli ...
No MARTe2 execution and no writing to campaign or suite directories.
"""
import argparse
import hashlib
import os
from pathlib import Path
import sys

from .evidence_s04 import EvidenceError
from .report_io import InputBoundary, OutputError, iter_json_bytes, publish_report
from .r2_pdf_output import preflight_output, publish_pdf
from .r2_portability import require_rendering_dependencies
from .r2_plots import show_campaign, show_run
from .s04_adapter import SourceError
from .statistics_core import format_six
from . import s06_idle_adapter as s06_adapter, s06_idle_report as s06_report


def _safe_output(path, campaign):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise OutputError('ABSOLUTE_REPORT_PATH_REQUIRED')
    target = os.path.realpath(path)
    for forbidden in (campaign.runs_root, campaign.suite_root, str(Path(__file__).absolute().parents[2])):
        protected = os.path.realpath(forbidden)
        if os.path.commonpath((target, protected)) in (target, protected):
            raise OutputError('REPORT_OVERLAPS_PROTECTED_SUITE_OR_RESULTS')


def _numbers(stats):
    return (f'N={stats.count}, zeros={stats.zero_count}, mean={format_six(stats.mean)}, '
            f'median={format_six(stats.median)}, P95={format_six(dict(stats.percentiles)["P95"])}')


def execute(args):
    json_state, pdf_state = {'final_may_remain': False}, {'final_may_remain': False}
    json_saved = False
    stage = 'admission'
    try:
        verified = s06_adapter.load_campaign(args.campaign, args.s05_root)
        index = args.index if args.mode == 's06-idle-run' else None
        if index is not None and index not in {r.index for r in verified.eligible_runs}:
            raise s06_adapter.IdleEvidenceError('SELECTED_RUN_NOT_ELIGIBLE')
        report, by_index, pool, pooled = s06_report.build_report(verified, index=index)
        stage = 'source_recheck'
        s06_adapter.recheck_before_publish(verified, args.s05_root)
        stage = 'preflight'
        boundary = InputBoundary(verified.directory, 'DIRECTORY')
        _safe_output(args.json, verified)
        preflight_output(args.json, boundary)
        pdf_chain = None
        if args.pdf is not None:
            _safe_output(args.pdf, verified)
            if args.pdf == args.json:
                raise OutputError('JSON_AND_PDF_PATHS_MUST_DIFFER')
            pdf_chain = preflight_output(args.pdf, boundary)
            stage = 'rendering_preflight'
            require_rendering_dependencies()
        stage = 'json_publish'
        publish_report(report, args.json, boundary, publication=json_state)
        json_saved = True
        if args.pdf is not None:
            stage = 'pdf_publish'
            digest = hashlib.sha256()
            for block in iter_json_bytes(report):
                digest.update(block)
            def writer(stream):
                s06_report.write_campaign_pdf(stream, verified, report,
                    by_index, pool, pooled, digest.hexdigest())
            publish_pdf(args.pdf, boundary, writer, expected_chain=pdf_chain,
                        publication=pdf_state)
        print('CAMPAIGN=' + verified.campaign_id)
        print('SOURCE_VERIFICATION=' + str(verified.verification['VERIFICATION_STATUS']))
        print('RUNS_ADMITTED=' + str(len(verified.eligible_runs)))
        if index is not None:
            run = next(r for r in verified.eligible_runs if r.index == index)
            print(f'RUN={index:03d} ' + _numbers(by_index[index]))
            if not args.no_gui:
                show_run(run.samples, by_index[index], verified.campaign_id, index)
        else:
            print('POOL=' + _numbers(pooled))
            if args.pdf is None and not args.no_gui:
                shown = show_campaign([(r.index, r.samples) for r in verified.eligible_runs],
                                      pool, pooled, verified.campaign_id)
                if shown and sys.stdin.isatty():
                    allowed = {r.index: r for r in verified.eligible_runs}
                    while True:
                        try:
                            selected = input('Run index to display (Enter to finish): ').strip()
                        except (KeyboardInterrupt, EOFError):
                            break
                        if not selected:
                            break
                        if not selected.isascii() or not selected.isdecimal() or int(selected) not in allowed:
                            print('Enter an admitted run number or press Enter to finish.')
                            continue
                        run = allowed[int(selected)]
                        show_run(run.samples, by_index[run.index], verified.campaign_id, run.index)
        print('JSON_REPORT=' + args.json)
        if args.pdf is not None:
            print('PDF_REPORT=' + args.pdf)
        print('REAL_TIME_QUALIFICATION=NO')
        print('S06_IDLE_STATISTICS_STATUS=SUCCESS')
        return 0
    except (Exception, KeyboardInterrupt) as error:
        if pdf_state['final_may_remain']:
            print('S06_IDLE_STATISTICS_STATUS=PDF_FINAL_UNVERIFIED')
            return 12
        if json_saved:
            print('S06_IDLE_STATISTICS_STATUS=PDF_FAILED_JSON_PUBLISHED')
            return 12
        if json_state['final_may_remain']:
            print('S06_IDLE_STATISTICS_STATUS=JSON_FINAL_UNVERIFIED')
            return 9
        if isinstance(error, KeyboardInterrupt):
            print('S06_IDLE_STATISTICS_STATUS=INTERRUPTED')
            return 130
        if isinstance(error, s06_adapter.IdleVersionError):
            print('S06_IDLE_STATISTICS_STATUS=PRODUCER_VERSION_MISMATCH: ' + str(error))
            return 4
        if isinstance(error, (s06_adapter.IdleEvidenceError, SourceError, EvidenceError)):
            print('S06_IDLE_STATISTICS_STATUS=INCONCLUSIVE: ' + str(error))
            return 3
        if isinstance(error, (OutputError, OSError, ValueError)) and stage in (
                'preflight', 'json_publish', 'pdf_publish'):
            print('S06_IDLE_STATISTICS_STATUS=OUTPUT_FAILED: ' + str(error))
            return 8
        if stage == 'rendering_preflight':
            print('S06_IDLE_STATISTICS_STATUS=RENDERING_UNAVAILABLE: ' + str(error))
            return 6
        print('S06_IDLE_STATISTICS_STATUS=INCONCLUSIVE_INTERNAL: ' + str(error))
        return 10


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only S06 Debug IDLE descriptive Statistics (DEV_ONLY)',
                                     allow_abbrev=False)
    commands = parser.add_subparsers(dest='mode', required=True)
    for command_name in ('s06-idle-run', 's06-idle-campaign'):
        cmd = commands.add_parser(command_name, allow_abbrev=False)
        cmd.add_argument('--s05-root', required=True, help='Absolute physical S05_DEBUG_IDLE R0.4.1 root')
        cmd.add_argument('campaign', help='Absolute physical completed S06 campaign directory')
        if command_name == 's06-idle-run':
            cmd.add_argument('index', type=int, help='Positive run index (full campaign admitted first)')
        cmd.add_argument('json', help='New JSON filename in an existing safe output directory')
        cmd.add_argument('--no-gui', action='store_true', help='Skip optional interactive charts')
        if command_name == 's06-idle-campaign':
            cmd.add_argument('--pdf', help='New PDF filename, headless; reuses existing PDF infrastructure')
        else:
            cmd.set_defaults(pdf=None)
    args = parser.parse_args(argv)
    if args.mode == 's06-idle-run' and args.index < 1:
        print('S06_IDLE_STATISTICS_STATUS=RUN_INDEX_INVALID')
        return 2
    return execute(args)


if __name__ == '__main__':
    raise SystemExit(main())
