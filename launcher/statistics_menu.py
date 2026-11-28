#!/usr/bin/env python3
"""Small, optional S04 Core Statistics menu adapter (P4 candidate).

Does not run MARTe, alter evidence or compute its own scientific statistics.
It merely selects a campaign and delegates to the unchanged Statistics R2 CLI.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys


def quit_or_number(label: str, upper: int) -> int | None:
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


def private_reports_directory(home: Path, runs_root: Path, suite_root: Path) -> Path:
    """A separate, explicit sibling of runs root; never create in the input tree."""
    target = home / 'Benchmark Statistics Reports P4'
    target_path = os.fspath(target)
    if not home.is_absolute() or home.is_symlink() or home.resolve() != home:
        raise ValueError('HOME is not an absolute physical directory')
    if target_path == os.fspath(runs_root) or runs_root in target.parents or target in runs_root.parents:
        raise ValueError('Reports directory overlaps the registered results root')
    if target == suite_root or suite_root in target.parents or target in suite_root.parents:
        raise ValueError('Reports directory overlaps the Benchmark+ installation')
    if target.is_symlink():
        raise ValueError('Reports directory must not be a symbolic link')
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = target.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o022 or target.resolve() != target):
        raise ValueError('Reports directory must be physical, owned and private')
    return target


def list_campaigns(runs_root: Path) -> list[Path]:
    parent = runs_root / '.s04_academic_campaigns'
    if not parent.is_dir() or parent.is_symlink():
        return []
    found = []
    for entry in sorted(parent.iterdir(), key=lambda p: p.name):
        if entry.is_symlink() or not entry.is_dir():
            continue
        # List names only. The original captured S04 verifier decides eligibility.
        if not re.fullmatch(r'S04_[A-Za-z0-9_-]+', entry.name, re.ASCII):
            continue
        found.append(entry)
    return found


def request_pdf_auto_open(pdf_path: Path, reports: Path) -> None:
    """Best-effort GUI open after successful PDF export; never blocks analysis.

    The operation launches the OS's default PDF viewer without a shell.
    A spawned opener is a request, not proof that a window has appeared.
    """
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_NO_GRAPHICAL_SESSION')
        return
    opener = Path('/usr/bin/xdg-open')
    if not opener.is_file() or not os.access(opener, os.X_OK):
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_XDG_OPEN_NOT_AVAILABLE')
        return
    try:
        # Only the newly generated, private regular report is a viewer candidate.
        info = pdf_path.lstat()
        if (pdf_path.parent != reports or not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid() or info.st_mode & 0o022):
            print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_UNSAFE_REPORT')
            return
        with pdf_path.open('rb') as stream:
            if stream.read(5) != b'%PDF-':
                print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_INVALID_PDF')
                return
        subprocess.Popen([os.fspath(opener), os.fspath(pdf_path)],
                         cwd=reports, env=os.environ.copy(),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True,
                         close_fds=True)
        print('STATISTICS_PDF_AUTO_OPEN=REQUESTED')
        print('PDF viewer launch requested; the desktop decides whether to show it.')
    except FileNotFoundError:
        print('STATISTICS_PDF_AUTO_OPEN=SKIPPED_PDF_NOT_FOUND')
    except OSError as error:
        print('STATISTICS_PDF_AUTO_OPEN=FAILED_TO_REQUEST: ' + str(error))



def show_optional_prerequisites(suite_root: Path) -> None:
    """One best-effort import smoke; never installs software or gates JSON mode."""
    env = os.environ.copy()
    env.update({
        'PYTHONPATH': os.fspath(suite_root / 'statistics'),
        'PYTHONNOUSERSITE': '1',
        'PYTHONDONTWRITEBYTECODE': '1',
        'MPLBACKEND': 'Agg',
    })
    try:
        result = subprocess.run(
            [sys.executable, '-B', '-m', 'statistics_academic.r2_cli', '--check-dependencies'],
            cwd=suite_root, env=env, capture_output=True, text=True,
            timeout=20, check=False,
        )
        ready = (result.returncode == 0 and
                 'NUMPY_STATUS=IMPORT_OK' in result.stdout and
                 'MATPLOTLIB_STATUS=IMPORT_OK' in result.stdout and
                 'DEPENDENCY_CHECK=PASS_IMPORT_SMOKE_ONLY' in result.stdout)
        if ready:
            print('STATISTICS_RENDERING_IMPORTS=AVAILABLE_IMPORT_SMOKE_ONLY')
        else:
            print('STATISTICS_RENDERING_IMPORTS=UNAVAILABLE_OR_UNVERIFIED')
            print('Note: NumPy and Matplotlib are required for charts/PDF; '
                  'JSON-only analysis may remain available.')
            print('For detailed diagnostics use the Statistics CLI --check-dependencies option.')
    except (OSError, subprocess.TimeoutExpired):
        print('STATISTICS_RENDERING_IMPORTS=UNAVAILABLE_OR_UNVERIFIED')
        print('Note: Dependency probe could not complete; JSON-only analysis may remain available.')
    gui = bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))
    opener = Path('/usr/bin/xdg-open')
    if gui and opener.is_file() and os.access(opener, os.X_OK):
        print('STATISTICS_PDF_VIEWER_REQUEST=DESKTOP_AND_XDG_OPEN_FOUND')
    else:
        print('STATISTICS_PDF_VIEWER_REQUEST=OPTIONAL_DESKTOP_PREREQUISITES_MISSING')
    print('Dependency checks are informational; they do not qualify real-time performance.\n')

def main() -> int:
    suite_root = Path(__file__).resolve().parent.parent
    root_text = os.environ.get('MARTE_P4_RUNS_ROOT', '')
    home_text = os.environ.get('HOME', '')
    if (not root_text.startswith('/') or not home_text.startswith('/')
            or not re.fullmatch(r'/[A-Za-z0-9._ -]+(?:/[A-Za-z0-9._ -]+)*', root_text)):
        print('Statistics unavailable: results root or HOME is not configured safely.')
        return 2
    runs_root = Path(root_text)
    home = Path(home_text)
    if runs_root.is_symlink() or not runs_root.is_dir() or runs_root.resolve() != runs_root:
        print('Statistics unavailable: results directory is not available as a physical directory.')
        return 2
    print('\nStatistics — S04 Core Academic (R2 Phase 3)')
    print('Analysis is offline and descriptive; real-time performance is NOT qualified.')
    show_optional_prerequisites(suite_root)
    campaigns = list_campaigns(runs_root)
    if not campaigns:
        print('No S04 Core campaign directories found in the registered results root.')
        print('No analysis launched. Returning to Benchmark+ menu.')
        return 0
    print('\nAvailable campaign directories (not yet verified):')
    for index, campaign in enumerate(campaigns, 1):
        print(f'  {index}) {campaign.name}')
    selected = quit_or_number('Choose campaign (0 to return): ', len(campaigns))
    if selected is None:
        print('Statistics cancelled; no analysis launched.')
        return 0
    campaign = campaigns[selected - 1]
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
    print(f'\nSelected: {campaign.name}')
    print('Outputs (if confirmed): ~/Benchmark Statistics Reports P4/')
    print('Statistics will verify the original S04 campaign before publishing reports.')
    if not confirm():
        print('Statistics cancelled; no analysis launched.')
        return 0
    try:
        reports = private_reports_directory(home, runs_root, suite_root)
        token = secrets.token_hex(6)
        kind = 'run' if mode == 1 else 'campaign'
        base = f'{campaign.name}_{kind}_{token}'
        json_target = reports / (base + '.json')
        pdf_target = reports / (base + '.pdf')
        argv = [sys.executable, '-B', '-m', 'statistics_academic.r2_cli']
        if mode == 1:
            argv += ['run', os.fspath(campaign), str(run_index), os.fspath(json_target)]
        else:
            argv += ['campaign', os.fspath(campaign), os.fspath(json_target)]
            if mode == 3:
                argv += ['--pdf', os.fspath(pdf_target)]
        env = os.environ.copy()
        env['PYTHONPATH'] = os.fspath(suite_root / 'statistics')
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['PYTHONNOUSERSITE'] = '1'
        if mode == 3:
            env['MPLBACKEND'] = 'Agg'
        print('\nStarting read-only S04 evidence verification and Statistics analysis...')
        result = subprocess.run(argv, cwd=suite_root, env=env, check=False)
        print('STATISTICS_CLI_RC=' + str(result.returncode))
        print('STATISTICS_REALTIME_QUALIFICATION=NO')
        if result.returncode == 0:
            print('Statistics finished. Reports directory:', reports)
            if mode == 3:
                request_pdf_auto_open(pdf_target, reports)
        elif result.returncode == 12:
            print('PDF export did not complete; inspect the JSON separately.')
        else:
            print('Statistics did not report complete success. Review the diagnostic above.')
        return 0  # Return to main menu without hiding CLI status.
    except (OSError, ValueError) as error:
        print('Statistics stopped: ' + str(error))
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
