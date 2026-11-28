#!/usr/bin/env python3
"""S04 MARTe Debug Idle — Statistics P4-compatible STUDENT SUBMENU ONLY.

Same human selection sequence and three modes as the original S04 Core P4 menu.
Reads completed, locally registered V2 campaigns directly, without any copies.
Delegates to Statistics H4 with the unchanged native H4 V2 validator.
Displays H4 figures through published PDF chart pages. Source evidence is
read-only; reports are written only to an independent private folder.
No MARTe, historical-root discovery, or source modification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

VALIDATOR_SHA256 = '9f3180c09ddb09bb09df961705eb1275d2d27d4e829938995479eabb2c7fc007'
CAMPAIGN_RE = re.compile(
    r'(?:S04H4_STANDALONE_V2_\d{8}T\d{6}Z_[0-9a-f]{8}|'
    r'S04_DEBUG_IDLE_\d{8}T\d{6}Z_[1-9][0-9]*X[1-9][0-9]*_'
    r'(?:MINIMAL|TEST|DIAGNOSTIC)_[0-9a-f]{8})', re.ASCII)
REPORTS_NAME = 'Benchmark Statistics Reports Debug Idle'
EXPECTED_CAMPAIGN_SCHEMA = 'statistics-h4-standalone-v2-campaign-v1'
EXPECTED_RUN_SCHEMA = 'statistics-h4-standalone-v2-run-v1'


def quit_or_number(label: str, upper: int) -> int | None:
    """Exactly the S04 Core P4 choice / cancellation behavior."""
    while True:
        try:
            value = input(label).strip()
        except (EOFError, KeyboardInterrupt):
            print('\nStatistics cancelled; no analysis launched.')
            return None
        if value == '0' or not value:
            return None
        if value.isascii() and value.isdecimal() and 1 <= int(value) <= upper:
            return int(value)
        print(f'Choose a number from 1 to {upper}, or 0 to return.')


def confirm() -> bool:
    try:
        return input('Start Statistics analysis? [y/N]: ').strip().lower() == 'y'
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def overlaps(left: Path, right: Path) -> bool:
    return left == right or left in right.parents or right in left.parents


def physical_local_directory(path: Path, *, private: bool = False) -> bool:
    """Accept ordinary user-owned Ubuntu result paths; reject aliases and unsafe writers."""
    try:
        if not path.is_absolute() or path.is_symlink() or path.resolve(strict=True) != path:
            return False
        info = path.stat()
        mode = stat.S_IMODE(info.st_mode)
        return (stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and (mode == 0o700 if private else not (mode & 0o022)))
    except (OSError, ValueError, RuntimeError):
        return False


def require_registered_root(text: str, suite: Path) -> Path:
    """Read only the existing Benchmark+ results root; never discover elsewhere."""
    if not text or not text.startswith('/'):
        raise ValueError('An absolute registered results root is required.')
    root = Path(text)
    if not physical_local_directory(root):
        raise ValueError('Registered results root must be a physical user-owned directory without group/other write access.')
    if overlaps(root, suite):
        raise ValueError('Registered results root overlaps the Benchmark+ suite.')
    return root


def available_campaigns(results_root: Path) -> list[Path]:
    """List local H4 campaigns, including completed campaigns produced after startup."""
    parent = results_root / '.s04h4_standalone_v2'
    if not physical_local_directory(parent):
        return []
    found = []
    for candidate in sorted(parent.iterdir(), key=lambda p: p.name):
        if not CAMPAIGN_RE.fullmatch(candidate.name) or not physical_local_directory(candidate):
            continue
        meta = candidate / 'campaign.json'
        try:
            mi = meta.lstat()
            if not stat.S_ISREG(mi.st_mode) or mi.st_uid != os.geteuid() or mi.st_nlink != 1:
                continue
        except OSError:
            continue
        found.append(candidate)
    return found


def authenticated_validator(path: Path, results_root: Path) -> Path:
    if not path.is_absolute() or path.is_symlink() or overlaps(path, results_root):
        raise ValueError('The pinned validator must be a separate physical absolute file.')
    if path.resolve(strict=True) != path:
        raise ValueError('The validator path contains a symlink.')
    if not path.is_file():
        raise ValueError('Pinned validator is missing.')
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    if h != VALIDATOR_SHA256:
        raise ValueError('The pinned H4 validator has the wrong SHA-256.')
    return path


def report_directory(home: Path, results_root: Path, suite: Path) -> Path:
    if not home.is_absolute() or home.is_symlink() or not home.is_dir() or home.resolve(strict=True) != home:
        raise ValueError('HOME must be a physical absolute directory.')
    target = home / REPORTS_NAME
    if any(overlaps(target, directory) for directory in (results_root, suite)):
        raise ValueError('Report directory overlaps a protected source or application.')
    if target.is_symlink():
        raise ValueError('Report directory must not be a symlink.')
    previous_mask = os.umask(0o077)
    try:
        try:
            target.mkdir(mode=0o700)
            # Clear inherited setgid from a setgid parent on freshly created dirs only.
            target.chmod(0o700)
        except FileExistsError:
            pass
    finally:
        os.umask(previous_mask)
    if not physical_local_directory(target, private=True):
        raise ValueError('Report directory must be a physical, user-owned 0700 directory.')
    return target


def published_regular(path: Path, parent: Path) -> bool:
    try:
        info = path.lstat()
        return (path.parent == parent and stat.S_ISREG(info.st_mode)
                and info.st_uid == os.geteuid() and info.st_nlink == 1
                and not (stat.S_IMODE(info.st_mode) & 0o077))
    except OSError:
        return False


def view_pdf(pdf: Path, reports: Path) -> None:
    """Best-effort Core P4 PDF request, after successful native PDF publication."""
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_NO_GRAPHICAL_SESSION')
        return
    opener = Path('/usr/bin/xdg-open')
    if not opener.is_file() or not os.access(opener, os.X_OK):
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_XDG_OPEN_NOT_AVAILABLE')
        return
    if not published_regular(pdf, reports):
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_UNSAFE_REPORT')
        return
    try:
        with pdf.open('rb') as stream:
            if stream.read(5) != b'%PDF-':
                print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_INVALID_PDF')
                return
        subprocess.Popen([str(opener), str(pdf)], cwd=reports, env=os.environ.copy(),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        print('STATISTICS_PDF_AUTO_OPEN=REQUESTED')
        print('PDF viewer launch requested; the desktop decides whether to show it.')
    except OSError as error:
        print('STATISTICS_PDF_AUTO_OPEN=FAILED_TO_REQUEST: ' + str(error))


def show_json_summary(path: Path, reports: Path, expected_mode: int) -> dict:
    """Presentation-only. No recomputation of scientific statistics."""
    if not published_regular(path, reports):
        raise ValueError('New JSON report is not a private regular file.')
    if path.stat().st_size > 5_000_000:
        raise ValueError('The new JSON report exceeds the presentation-only limit.')
    report = json.loads(path.read_text(encoding='utf-8'))
    expected_schema = EXPECTED_RUN_SCHEMA if expected_mode == 1 else EXPECTED_CAMPAIGN_SCHEMA
    if report.get('schema') != expected_schema:
        raise ValueError('Unexpected H4 report schema; no success summary shown.')
    source = report['source']
    admission = report['admission']
    if source.get('verification_scope') != 'LOCAL_ONLY_NOT_EXTERNAL_CERTIFICATION':
        raise ValueError('The report does not identify its local verification scope.')
    row = report['selected_run'] if expected_mode == 1 else report
    stats = row['statistics']
    series = row['series']
    if series.get('unit_state') != 'UNKNOWN':
        raise ValueError('Unexpected series unit; do not interpret measurements.')
    print('\n' + ('=' * 62))
    print('S04 MARTe Debug Idle — descriptive Statistics results')
    print('Campaign: ' + source['campaign_id'])
    print('Profile: ' + source['profile'] + ' | Mode: ' + source['mode'])
    if expected_mode == 1:
        print(f"Run: {row['run_index']:03d} | {row['run_name']}")
    print('Native status: ' + admission['native_campaign_status'])
    print('Runs validated: ' + str(admission['runs_validated']) + '/' + str(admission['runs_requested']))
    print(f"Samples: {series['sample_count']} | Zeros included: {series['zero_count']}")
    for key, value in [('Min',stats['min']),('Max',stats['max']),('Mean',stats['mean']),
                       ('Median',stats['median']),('Q1',stats['q1']),('Q3',stats['q3']),
                       ('IQR',stats['iqr']),('Population std',stats['population_std']),
                       ('P95',stats['percentiles']['P95']),('P99',stats['percentiles']['P99'])]:
        print(f'  {key:<16} {value}')
    print('Physical unit: UNKNOWN | Timing: NOT VALID | Real-time measurements: NOT QUALIFIED')
    print('Shutdown anomalies and observed zeros are retained, not explained away.')
    print('No human acceptance or real-time qualification is implied.')
    print('=' * 62)
    print('JSON report: ' + str(path))
    return report


def show_json_charts(report: dict, *, enabled: bool) -> None:
    """Optional display-only histograms from native published JSON bins; no input reread.

    The Core version may show richer box-plots; the H4 R1.2 API supplies display
    histograms, and this wrapper never fabricates missing raw observations.
    """
    if not enabled:
        print('STATISTICS_CHARTS=SKIPPED_BY_OPTION')
        return
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('STATISTICS_CHARTS=SKIPPED_NO_GRAPHICAL_SESSION')
        return
    try:
        import matplotlib
        if matplotlib.get_backend().lower().endswith('agg'):
            print('STATISTICS_CHARTS=SKIPPED_NONINTERACTIVE_BACKEND')
            return
        import matplotlib.pyplot as plt
        row = report.get('selected_run', report)
        chart = row['visualization']
        fig, axs = plt.subplots(1, 2, figsize=(13, 5))
        for ax, name in zip(axs, ('full', 'zoom')):
            meta = chart[name]
            edges = [float(x) for x in meta['bin_edges']]
            counts = meta['counts']
            if len(edges) != len(counts)+1:
                raise ValueError('Invalid display-only histogram metadata.')
            ax.bar(edges[:-1], counts, width=[b-a for a,b in zip(edges[:-1],edges[1:])],
                   align='edge', edgecolor='black', linewidth=0.5)
            ax.set_title(name.capitalize() + ' range (display-only)')
            ax.set_xlabel('Raw CycleTime (unit UNKNOWN)')
            ax.set_ylabel('Samples')
            ax.grid(True, alpha=0.3)
            ax.text(0.02, 0.94, f"Visible {meta['visible_samples']}/{meta['total_samples']}"
                    + f"; outside view {meta['outside_samples']}", transform=ax.transAxes,
                    va='top', fontsize=9)
        fig.suptitle('S04 MARTe Debug Idle — real-time measurements NOT QUALIFIED')
        fig.tight_layout()
        plt.show()
        plt.close(fig)
        print('STATISTICS_CHARTS=DISPLAY_REQUESTED')
    except Exception as exc:
        print('STATISTICS_CHARTS=UNAVAILABLE: ' + str(exc))



# UX R1.1: use exactly the four-panel figures that unchanged H4 already publishes
# inside its complete PDF. This avoids inventing Tukey whiskers or reading source
# CSV/BIN a second time. Poppler turns only the requested chart page into a PNG.
PDFTOTEXT = Path('/usr/bin/pdftotext')
PDFTOPPM = Path('/usr/bin/pdftoppm')
PNG_VIEWER = Path('/usr/bin/xdg-open')


def graphical_chart_tools_available() -> bool:
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        return False
    return all(path.is_file() and os.access(path, os.X_OK)
               for path in (PDFTOTEXT, PDFTOPPM, PNG_VIEWER))


def chart_page_map(pdf: Path, json_file: Path, reports: Path, report: dict) -> tuple[list[int], dict[int, int]]:
    """Identify *actual* native H4 PDF figure pages; never assume fixed offsets.

    H4 may emit multiple provenance pages and multiple comparison pages.
    Check the published JSON SHA embedded in the PDF before presenting it.
    """
    if not published_regular(pdf, reports) or not published_regular(json_file, reports):
        raise ValueError('Preview requires the private, newly published JSON and PDF.')
    if pdf.stat().st_size > 30_000_000 or json_file.stat().st_size > 5_000_000:
        raise ValueError('Preview report exceeds the document-only size limit.')
    with pdf.open('rb') as stream:
        if stream.read(5) != b'%PDF-':
            raise ValueError('The published chart document is not a PDF.')
    result = subprocess.run([str(PDFTOTEXT), '-layout', str(pdf), '-'], cwd=reports,
                            capture_output=True, text=True, timeout=45, check=False)
    if result.returncode != 0 or len(result.stdout) > 8_000_000:
        raise ValueError('Could not extract the native H4 PDF page headings.')
    pages = result.stdout.split('\f')
    if not pages or not pages[0].strip():
        raise ValueError('The native H4 PDF has no readable pages.')
    sha = hashlib.sha256(json_file.read_bytes()).hexdigest()
    if sha not in pages[0] or report['source']['campaign_id'] not in pages[0]:
        raise ValueError('The PDF provenance does not match the published JSON.')
    expected = {row['run_index']: row['sample_count'] for row in report['runs']}
    campaign_pages, run_pages = [], {}
    for page_num, page in enumerate(pages, 1):
        header = next((line.strip() for line in page.splitlines() if line.strip()), '')
        if re.fullmatch(r'S04-H4 comparison rows \d+-\d+ of \d+; pool uses ALL runs', header):
            campaign_pages.append(page_num)
        match = re.fullmatch(r'S04-H4 Run (\d+); N=(\d+); unit UNKNOWN / NOT QUALIFIED', header)
        if match:
            index, count = int(match.group(1)), int(match.group(2))
            if index not in expected or count != expected[index] or index in run_pages:
                raise ValueError('Unexpected run identity or count in the H4 chart pages.')
            run_pages[index] = page_num
    if not campaign_pages or set(run_pages) != set(expected):
        raise ValueError('The H4 PDF is missing campaign or individual-run chart pages.')
    return campaign_pages, run_pages


def open_exact_chart_page(pdf: Path, reports: Path, page: int, description: str) -> bool:
    """Render a single native four-panel PDF chart page, then open its private PNG.

    A newly randomized name prevents overwrite; never opens the full PDF when
    the student selected a single run. No source data is read by this wrapper.
    """
    if page <= 0 or not published_regular(pdf, reports):
        return False
    prefix = reports / f'{pdf.stem}_chart_{page:03d}_{secrets.token_hex(6)}'
    png = Path(str(prefix) + '.png')
    if png.exists() or png.is_symlink():
        return False
    previous_mask = os.umask(0o077)
    try:
        result = subprocess.run([str(PDFTOPPM), '-f', str(page), '-l', str(page),
                                 '-singlefile', '-r', '120', '-png', str(pdf), str(prefix)],
                                cwd=reports, capture_output=True, timeout=70, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print('STATISTICS_CHART_IMAGE=UNAVAILABLE: ' + str(exc))
        return False
    finally:
        os.umask(previous_mask)
    if result.returncode != 0 or not published_regular(png, reports):
        print('STATISTICS_CHART_IMAGE=FAILED_TO_RENDER')
        return False
    try:
        with png.open('rb') as stream:
            if stream.read(8) != b'\x89PNG\r\n\x1a\n':
                print('STATISTICS_CHART_IMAGE=INVALID_PNG')
                return False
        subprocess.Popen([str(PNG_VIEWER), str(png)], cwd=reports,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=os.environ.copy(),
                         start_new_session=True, close_fds=True)
        print('STATISTICS_CHART_IMAGE=OPEN_REQUESTED: ' + description)
        print('Chart PNG: ' + str(png))
        print('The desktop decides whether to display the image.')
        return True
    except OSError as exc:
        print('STATISTICS_CHART_IMAGE=FAILED_TO_REQUEST: ' + str(exc))
        return False


def show_campaign_and_run_charts(pdf: Path, json_file: Path, reports: Path, report: dict,
                                 *, interactive: bool | None = None) -> bool:
    """Core-like sequence: whole campaign, then chosen runs, one image at a time.

    The GUI launcher may return before the image viewer closes; an explicit
    Enter acknowledgment prevents overlapping navigation. In non-TTY contexts
    only the first chart opens and no input is requested.
    """
    if not graphical_chart_tools_available():
        print('STATISTICS_CHARTS=SKIPPED_NO_DESKTOP_OR_POPPLER')
        return False
    try:
        campaign_pages, run_pages = chart_page_map(pdf, json_file, reports, report)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print('STATISTICS_CHARTS=UNAVAILABLE: ' + str(exc))
        return False
    if interactive is None:
        interactive = sys.stdin.isatty()
    print('Opening campaign charts (native H4 boxplots and histograms)...')
    for n, page in enumerate(campaign_pages, 1):
        if not open_exact_chart_page(pdf, reports, page, f'campaign chart {n}/{len(campaign_pages)}'):
            return False
        if interactive:
            try:
                input('Close the image viewer, then press Enter to continue: ')
            except (EOFError, KeyboardInterrupt):
                print('\nStatistics chart selection finished.')
                return True
    if not interactive:
        print('STATISTICS_RUN_SELECTOR=SKIPPED_NONINTERACTIVE_STDIN')
        return True
    allowed = set(run_pages)
    print('Available runs: ' + ', '.join(f'{number:03d}' for number in sorted(allowed)))
    while True:
        try:
            response = input('Run index to display (Enter to finish): ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nStatistics chart selection finished.')
            break
        if not response:
            break
        if not response.isascii() or not response.isdecimal() or int(response) not in allowed:
            print('Enter an eligible run index, or press Enter to finish.')
            continue
        number = int(response)
        if not open_exact_chart_page(pdf, reports, run_pages[number], f'Run {number:03d}'):
            print('Unable to open this run image; the validated JSON remains available.')
            continue
        try:
            input('Close the run image, then press Enter to choose another run: ')
        except (EOFError, KeyboardInterrupt):
            print('\nStatistics chart selection finished.')
            break
    print('STATISTICS_RUN_SELECTOR=FINISHED')
    return True


def _cli_env(statistics_root: Path, reports: Path, *, pdf_mode: bool) -> dict:
    env = os.environ.copy()
    env.update(PYTHONPATH=str(statistics_root), PYTHONNOUSERSITE='1',
               MARTE_P4_SUITE_ROOT=str(statistics_root.parent),
               PYTHONDONTWRITEBYTECODE='1', MPLCONFIGDIR=str(reports),
               XDG_CACHE_HOME=str(reports))
    if pdf_mode:
        env['MPLBACKEND'] = 'Agg'
    return env


def process_selection(suite: Path, root: Path, campaign: Path, mode: int,
                      run_index: int | None, validator: Path, python: Path,
                      home: Path, *, charts: bool) -> bool:
    """One selection; the native H4 validator controls evidence admission."""
    print(f'\nSelected: {campaign.name}')
    print(f'Outputs (if confirmed): ~/{REPORTS_NAME}/')
    print('Statistics will verify the complete LOCAL S04 Debug Idle campaign before publishing reports.')
    if not confirm():
        print('Statistics cancelled; no analysis launched.')
        return False
    if campaign not in available_campaigns(root):
        raise ValueError('The local campaign is no longer available.')
    # Campaign provenance and all scientific gates are verified by the H4 CLI.
    validator = authenticated_validator(validator, root)
    reports = report_directory(home, root, suite)
    # In graphical mode 2, the unchanged H4 PDF producer supplies the *exact*
    # four-panel charts already used by Core. Poppler renders individual pages;
    # no additional scientific plotting/statistics are implemented here.
    preview_pdf = mode == 2 and charts and sys.stdin.isatty() and graphical_chart_tools_available()
    if mode == 2 and charts and not preview_pdf:
        print('STATISTICS_CHARTS=NATIVE_PDF_PREVIEW_UNAVAILABLE; JSON analysis will continue.')
    token = secrets.token_hex(6)
    kind = 'run' if mode == 1 else 'campaign'
    json_file = reports / f'{campaign.name}_{kind}_{token}.json'
    pdf_file = reports / f'{campaign.name}_{kind}_{token}.pdf'
    argv = [str(python), '-B', '-m', 'statistics_academic.h4_cli']
    if mode == 1:
        argv += ['h4-run', str(campaign), str(run_index), str(json_file)]
    else:
        argv += ['h4-campaign', str(campaign), str(json_file)]
        if mode == 3 or preview_pdf:
            argv += ['--pdf', str(pdf_file)]
    argv += ['--validator', str(validator)]
    old_umask = os.umask(0o077)
    try:
        print('\nStarting S04 MARTe Debug Idle verification and descriptive Statistics analysis...', flush=True)
        result = subprocess.run(argv, cwd=suite, env=_cli_env(suite/'statistics', reports, pdf_mode=mode == 3 or preview_pdf),
                                check=False)
    finally:
        os.umask(old_umask)
    print('STATISTICS_CLI_RC=' + str(result.returncode))
    print('STATISTICS_REALTIME_QUALIFICATION=NO')
    if result.returncode != 0:
        print('Statistics did not report complete success; review the diagnostic above.')
        return False
    try:
        report = show_json_summary(json_file, reports, mode)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Statistics output could not be presented safely: ' + str(error))
        return False
    if mode == 2 and preview_pdf:
        if published_regular(pdf_file, reports):
            print('Native H4 PDF chart source: ' + str(pdf_file))
            if not show_campaign_and_run_charts(pdf_file, json_file, reports, report):
                print('Charts unavailable; the validated JSON/PDF reports remain available.')
        else:
            print('STATISTICS_CHARTS=PDF_PREVIEW_NOT_PUBLISHED')
    elif mode in (1, 2):
        show_json_charts(report, enabled=charts)
    if mode == 3:
        if published_regular(pdf_file, reports):
            print('PDF report: ' + str(pdf_file))
            view_pdf(pdf_file, reports)
        else:
            print('PDF export is not confirmed; use the published JSON only.')
            return False
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='S04 Debug Idle-only Statistics submenu, following Core P4 UX.')
    parser.add_argument('--suite-root', default=str(Path(__file__).resolve().parent.parent),
                        help='Existing Benchmark+ suite with the unmodified H4 science modules')
    parser.add_argument('--results-root', default=os.environ.get('MARTE_P4_RUNS_ROOT',''),
                        help='Absolute locally registered Benchmark+ results root; read-only input')
    parser.add_argument('--validator', default='',help='Optional pinned validator path; defaults to suite V2 validator')
    parser.add_argument('--python', default=os.environ.get('STATISTICS_H4_PYTHON', sys.executable),
                        help='Python 3.10+ with Statistics dependencies (may be an existing venv)')
    parser.add_argument('--no-charts',action='store_true',help='Disable optional GUI charts (headless or tests)')
    args = parser.parse_args(argv)
    try:
        suite = Path(args.suite_root)
        if not suite.is_absolute() or suite.is_symlink() or suite.resolve(strict=True) != suite or not suite.is_dir():
            raise ValueError('The Statistics suite root must be a physical absolute directory.')
        if not (suite/'statistics/statistics_academic/h4_cli.py').is_file():
            raise ValueError('Statistics H4 modules are unavailable from this suite.')
        registered = os.environ.get('MARTE_P4_RUNS_ROOT','')
        if not registered or args.results_root != registered:
            raise ValueError('Debug Idle Statistics requires the registered Benchmark+ results root.')
        root = require_registered_root(args.results_root, suite)
        validator = (Path(args.validator) if args.validator else
                     suite/'scenarios/S04_h4_debug_idle/s04h4_validator_v2.py')
        validator = authenticated_validator(validator, root)
        python = Path(args.python)
        if not python.is_absolute() or not python.is_file() or not os.access(python, os.X_OK):
            raise ValueError('The chosen Python executable is unavailable.')
        home = Path(os.environ.get('HOME',''))
        print('\nStatistics — S04 MARTe Debug Idle Academic')
        print('Analysis is offline and descriptive; real-time performance is NOT qualified.')
        campaigns = available_campaigns(root)
        if not campaigns:
            print('No S04 MARTe Debug Idle campaign directories found in the registered results root.')
            print('No analysis launched. Returning to Statistics menu.')
            return 0
        print('\nAvailable campaign directories (not yet verified):')
        for index, campaign in enumerate(campaigns, 1):
            print(f'  {index}) {campaign.name}')
        selected = quit_or_number('Choose campaign (0 to return): ', len(campaigns))
        if selected is None:
            print('Statistics cancelled; no analysis launched.')
            return 0
        campaign = campaigns[selected-1]
        print('\n1) One run — JSON + charts where supported')
        print('2) Whole campaign — JSON + charts where supported')
        print('3) Whole campaign — JSON + PDF (headless)')
        mode = quit_or_number('Statistics mode (0 to return): ', 3)
        if mode is None:
            print('Statistics cancelled; no analysis launched.')
            return 0
        run_index = None
        if mode == 1:
            run_index = quit_or_number('Run number (0 to return): ', 1000000)
            if run_index is None:
                print('Statistics cancelled; no analysis launched.')
                return 0
        process_selection(suite, root, campaign, mode, run_index,
                          validator, python, home, charts=not args.no_charts)
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print('Statistics stopped: ' + str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
