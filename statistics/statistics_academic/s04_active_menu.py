"""S04 MARTe Debug ACTIVE Statistics: local authenticated campaign UI.

REUSE-FIRST: R1 pinned native validator, original R5.2 math/plots/atomic
publication, and R2.3 three-mode UX. Never starts MARTe2 or FORCE.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys

from . import s04_active_adapter as gate
from . import s04_active_raw as raw_adapter
from . import s04_active_report as reports
from .report_io import InputBoundary, iter_json_bytes, publish_report
from .r2_pdf_output import preflight_output, publish_pdf

_ID = re.compile(r'S04_DEBUG_ACTIVE_\d{8}T\d{6}Z_[0-9a-f]{10}\Z', re.ASCII)


def _number(prompt, upper):
    while True:
        try:
            answer = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print('\nStatistics cancelled.')
            return 0
        if answer in ('', '0'):
            return 0
        if answer.isascii() and answer.isdecimal() and 1 <= int(answer) <= upper:
            return int(answer)
        print(f'Choose 1 to {upper}, or 0 to return.')


def _confirm():
    try:
        return input('Generate selected Statistics? [y/N]: ').strip().lower() == 'y'
    except (EOFError, KeyboardInterrupt):
        print('\nStatistics cancelled.')
        return False


def _physical_f02_directory(directory):
    path = Path(directory)
    if (not path.is_absolute() or '..' in path.parts or
            any(not re.fullmatch(r'[A-Za-z0-9._ -]+', part, re.ASCII)
                for part in path.parts[1:])):
        raise gate.ActiveError('ACTIVE_F02_PHYSICAL_ASCII_DIRECTORY_REQUIRED')
    return gate.physical_dir(path)


def _check_reports_root(directory, results, producer, suite):
    root = _physical_f02_directory(directory)
    info = root.lstat()
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise gate.ActiveError('ACTIVE_REPORT_ROOT_NOT_PRIVATE')
    for forbidden in (results, producer, suite,
                      results.parent / (results.name + '-h4-active-evidence')):
        if os.path.commonpath((str(root), str(forbidden))) in (str(root), str(forbidden)):
            raise gate.ActiveError('ACTIVE_REPORT_OVERLAPS_PROTECTED_INPUT')
    return root


def _candidates(root):
    base = root / '.s04h4_active_v2'
    if not base.is_dir() or base.is_symlink():
        return []
    return [x.name for x in sorted(base.iterdir(), key=lambda item: item.name)
            if _ID.fullmatch(x.name) and x.is_dir() and not x.is_symlink()]


def _publish_png(path, figure):
    # Report folder is a new private O_EXCL directory; no in-place overwrite.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            fd = -1  # fdopen now owns and closes the descriptor even on error.
            figure.savefig(stream, format='png', dpi=115)
            stream.flush()
            os.fchmod(stream.fileno(), 0o600)
            os.fsync(stream.fileno())
        fd = -1
    finally:
        if fd != -1:
            os.close(fd)
        figure.clear()
    with path.open('rb') as stream:
        if stream.read(8) != b'\x89PNG\r\n\x1a\n':
            raise gate.ActiveError('ACTIVE_PUBLISHED_CHART_INVALID')


def _pdf_viewer(pdf, folder):
    """R2.3 direct viewer/wait, with optional xdg-open request fallback.

    Process exit is not an independent proof that the desktop window closed.
    """
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('PDF_VIEWER=NO_GRAPHICAL_SESSION; saved PDF:', pdf)
        return
    info = pdf.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o077 or pdf.parent != folder):
        print('PDF_VIEWER=UNSAFE_OUTPUT_REFUSED; saved PDF:', pdf)
        return
    with pdf.open('rb') as stream:
        if stream.read(5) != b'%PDF-':
            print('PDF_VIEWER=INVALID_PDF; saved PDF:', pdf)
            return
    for name in ('evince', 'atril', 'okular', 'xpdf', 'zathura', 'mupdf'):
        program = shutil.which(name)
        if not program or not os.path.isabs(program):
            continue
        print('Opening saved Statistics PDF:', pdf, flush=True)
        print('Close the PDF viewer to return to the saved campaign list.', flush=True)
        try:
            child = subprocess.Popen([program, str(pdf)], cwd=folder,
                                     stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, close_fds=True)
            rc = child.wait()
            print('PDF_VIEWER_PROCESS_EXIT=' + str(rc) + '; window closure not independently verified')
            return
        except OSError:
            continue
        except KeyboardInterrupt:
            print('PDF_VIEWER_WAIT_INTERRUPTED; PDF preserved:', pdf)
            return
    # Preserve the existing xdg-open OPTIONAL minimum. Its lifecycle is not
    # observable as a per-PDF-window close; never claim a synchronous return.
    opener = shutil.which('xdg-open')
    if opener:
        try:
            subprocess.Popen([opener, str(pdf)], cwd=folder,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True,
                             start_new_session=True)
            print('PDF_VIEWER=XDG_OPEN_REQUESTED_WINDOW_NOT_VERIFIED')
            return
        except OSError:
            pass
    print('PDF_VIEWER=NOT_AVAILABLE; PDF preserved:', pdf)


def _report(context, mode, run_index, output_root):
    selected = run_index if mode == 1 else None
    raw = raw_adapter.load_raw(context, selected)
    document = reports.build_report(context, raw)
    # Perform all native & input rechecks BEFORE reserving an output directory.
    raw_adapter.recheck_raw(context, raw)
    suffix = secrets.token_hex(6)
    name = 'S04_ACTIVE_STATISTICS_' + context['meta']['campaign_id'] + '_' + suffix
    destination = output_root / name
    destination.mkdir(mode=0o700)
    if destination.is_symlink() or destination.stat().st_mode & 0o077:
        raise gate.ActiveError('ACTIVE_OUTPUT_DIRECTORY_INVALID')
    boundary = InputBoundary(str(context['campaign']), 'DIRECTORY')
    report_path = destination / 'STATISTICS_REPORT_EN.json'
    raw_adapter.recheck_raw(context, raw)
    publish_report(document, str(report_path), boundary)
    print('Statistics JSON:', report_path)
    if mode in (1, 2):
        from matplotlib import rc_context
        with rc_context({'text.usetex': False, 'font.family': 'DejaVu Sans'}):
            for filename, figure in reports.images(raw, document):
                raw_adapter.recheck_raw(context, raw)
                _publish_png(destination / filename, figure)
                print('Four-panel / RAW chart:', destination / filename)
        print('CHARTS_GENERATED=YES; GUI display is optional')
    else:
        from .r2_portability import require_rendering_dependencies
        require_rendering_dependencies()
        pdf = destination / 'S04_ACTIVE_STATISTICS_RAW.pdf'
        digest = hashlib.sha256()
        for blob in iter_json_bytes(document):
            digest.update(blob)
        chain = preflight_output(str(pdf), boundary)
        raw_adapter.recheck_raw(context, raw)
        pdf_state = {'final_may_remain': False}
        publish_pdf(str(pdf), boundary,
                    lambda stream: reports.write_pdf(stream, document, raw, digest.hexdigest()),
                    expected_chain=chain, publication=pdf_state)
        print('Statistics PDF:', pdf)
        print('RT_QUALIFICATION=NO; HISTORICAL_SCIENCE_STATUS_RETAINED')
        _pdf_viewer(pdf, destination)
    print('STATISTICS_S04_ACTIVE_PUBLICATION=PASS; native data admitted')
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--results-root', required=True,
                        help='Registered installed Benchmark+ results root')
    parser.add_argument('--reports-root', required=True,
                        help='Existing private report directory outside source and suite')
    parser.add_argument('--suite-root', required=True,
                        help='Installed authenticated Benchmark+ suite root')
    args = parser.parse_args(argv)
    try:
        results = _physical_f02_directory(args.results_root)
        suite = _physical_f02_directory(args.suite_root)
        producer = suite / 'scenarios' / 'S04_h4_debug_active' / 'S04_R42B_TCP_WILDCARD_ISOLATED_CANDIDATE_20261122'
        gate.verify_producer(producer)
        report_root = _check_reports_root(args.reports_root, results, producer, suite)
    except (OSError, gate.ActiveError, ValueError) as exc:
        print('STATISTICS_S04_ACTIVE_REFUSED=' + str(exc))
        return 3
    while True:
        choices = _candidates(results)
        print('\nS04 MARTe Debug ACTIVE — saved campaigns')
        if not choices:
            print('No local S04 Debug ACTIVE campaigns are available.')
            print('0) Back')
            return 0
        for n, campaign in enumerate(choices, 1):
            print(f'{n}) {campaign}')
        print('0) Back')
        number = _number('Saved campaign (0 to return): ', len(choices))
        if number == 0:
            print('Returning to Statistics.')
            return 0
        cid = choices[number-1]
        try:
            context = gate.acquire(results, cid, producer)
        except (gate.ActiveError, OSError, ValueError) as exc:
            print('Campaign refused by native authentication: ' + str(exc))
            continue
        print('\nAuthenticated campaign:', cid)
        print('1) One run - JSON + charts')
        print('2) Whole campaign - JSON + charts')
        print('3) Whole campaign - JSON + PDF (opens automatically when possible)')
        print('0) Back')
        mode = _number('Statistics mode (0 to return): ', 3)
        if mode == 0:
            continue
        run_index = None
        if mode == 1:
            run_index = _number('Run number (0 to return): ', len(context['rows']))
            if run_index == 0:
                continue
        print('SCOPE: descriptive RAW UINT32, zeros retained; no RT or scientific PASS claim.')
        if not _confirm():
            print('Statistics cancelled; no report generated.')
            continue
        try:
            _report(context, mode, run_index, report_root)
        except (OSError, ValueError, ImportError, gate.ActiveError, RuntimeError) as exc:
            print('STATISTICS_S04_ACTIVE_REPORT_FAILED=' + str(exc))
            print('Any previously published partial report remains for inspection; no input changed.')
        # R2.3 UX: a successfully opened mode-3 PDF returns directly to
        # saved campaigns after its viewer process exits, without a submenu.
        if mode != 3 and sys.stdin.isatty():
            try:
                input('Press Enter to return to saved campaigns: ')
            except (EOFError, KeyboardInterrupt):
                return 0
        # Refresh the candidate list to include newly generated campaigns.


if __name__ == '__main__':
    raise SystemExit(main())
