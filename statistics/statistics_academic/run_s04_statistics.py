"""R2 backward-compatible D3 command: CAMPAIGN_DIR RUN_INDEX REPORT_JSON.

The original D3 R1 candidate remains immutable elsewhere. This interface
preserves its positional invocation and exit statuses, now with R2 English
output and grouped charts. The new R2 CLI is statistics_academic.r2_cli.
"""
import argparse
from .r2_engine import run_mode


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def run(campaign_dir, run_index, report_file):
    return run_mode(campaign_dir, run_index, report_file)


def main(argv=None):
    parser = _Parser(description='Offline analysis of one verified S04 run; input files are read-only.')
    parser.add_argument('campaign_dir', help='Absolute physical path to a completed S04 campaign')
    parser.add_argument('run_index', type=int, help='Positive run index')
    parser.add_argument('report_file', help='New JSON outside RUNS_ROOT (existing output directory)')
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    except ValueError as exc:
        print('Error (2): invalid arguments: ' + str(exc))
        return 2
    return run(args.campaign_dir, args.run_index, args.report_file)


if __name__ == '__main__':
    raise SystemExit(main())
