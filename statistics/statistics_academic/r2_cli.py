"""R2 offline CLI: run CAMPAIGN_DIR INDEX REPORT_JSON | campaign DIR JSON."""
import argparse
from .r2_portability import VERSION, check_dependencies, python_status


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    parser = _Parser(description='Offline S04 descriptive statistics and charts. No input modifications.')
    parser.add_argument('--version', action='version', version=VERSION)
    parser.add_argument('--check-dependencies', action='store_true',
                        help='Check Python and rendering imports without analysis or installation (exit 6 if rendering is unavailable)')
    commands = parser.add_subparsers(dest='mode', parser_class=_Parser)
    run = commands.add_parser('run', help='Analyze one verified S04 run')
    run.add_argument('campaign_dir', help='Absolute physical path to an S04 campaign')
    run.add_argument('run_index', type=int, help='Positive run index')
    run.add_argument('report_json', help='Fresh JSON path outside protected RUNS_ROOT')
    campaign = commands.add_parser('campaign', help='Analyze and compare all eligible runs')
    campaign.add_argument('campaign_dir', help='Absolute physical path to an S04 campaign')
    campaign.add_argument('report_json', help='Fresh JSON path outside protected RUNS_ROOT')
    campaign.add_argument('--pdf', metavar='REPORT_PDF',
                          help='Write one complete English PDF to a fresh absolute path; exit 12 on PDF failure after JSON success')
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    except ValueError as exc:
        print('Error (2): invalid arguments: ' + str(exc))
        return 2
    if args.check_dependencies:
        if args.mode is not None:
            print('Error (2): --check-dependencies must be used without an analysis command.')
            return 2
        return check_dependencies()
    if args.mode is None:
        print('Error (2): select run, campaign, --help, --version or --check-dependencies.')
        return 2
    if not python_status():
        print('Error (2): Python is below the declared candidate baseline; use Python 3.10 or newer.')
        return 2
    from .r2_engine import campaign_mode, run_mode
    if args.mode == 'run':
        return run_mode(args.campaign_dir, args.run_index, args.report_json)
    return campaign_mode(args.campaign_dir, args.report_json, pdf_file=args.pdf)


if __name__ == '__main__':
    raise SystemExit(main())
