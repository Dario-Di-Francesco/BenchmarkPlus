#!/usr/bin/env python3
"""S06 Core student Statistics submenu registered by the R5.2 selector.

Matches the three S04 Core/Debug Idle analysis choices. The established
Statistics selector dispatches to this isolated module. Delegates to s06_cli.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

CAMPAIGN_PATTERN = re.compile(r'S06_CORE_[A-Za-z0-9_]+\Z', re.ASCII)
F02_COMPONENT = re.compile(r'[A-Za-z0-9._ -]+\Z', re.ASCII)
REPORT_FOLDER = 'Benchmark Statistics Reports S06'


def _choice(label, upper):
    while True:
        try:
            raw = input(label).strip()
        except (KeyboardInterrupt, EOFError):
            print('\nStatistics cancelled.')
            return None
        if not raw or raw == '0':
            return None
        if raw.isascii() and raw.isdecimal() and 1 <= int(raw) <= upper:
            return int(raw)
        print(f'Choose 1-{upper}, or 0 to return.')


def _physical(path):
    return (path.is_absolute() and not path.is_symlink() and
            path.resolve(strict=True) == path and path.is_dir())


def _f02(path):
    return (path.is_absolute() and path != Path('/') and
            all(part not in ('', '.', '..') and F02_COMPONENT.fullmatch(part)
                for part in path.parts[1:]))


def _overlaps(a, b):
    return a == b or a in b.parents or b in a.parents


def registered_results(suite):
    """Read exactly the one-line installer registration, never source as shell."""
    reg = suite/'common/runs_root.path'
    if reg.is_symlink() or not reg.is_file():
        raise ValueError('Installer results registration is missing or unsafe.')
    data = reg.read_bytes()
    if not data.endswith(b'\n') or data.count(b'\n') != 1 or b'\x00' in data:
        raise ValueError('Installer results registration has invalid format.')
    try:
        root = Path(data[:-1].decode('ascii'))
    except UnicodeError as exc:
        raise ValueError('Results registration is not ASCII.') from exc
    if not _f02(root) or not _physical(root) or _overlaps(root, suite):
        raise ValueError('Registered results root is not separate and physical.')
    # The R5.2 main menu exports MARTE_P4_RUNS_ROOT; never let its displayed
    # selection silently diverge from the installer-owned registration.
    for variable in ('MARTE_ACADEMIC_RUNS_ROOT', 'MARTE_P4_RUNS_ROOT'):
        explicit = os.environ.get(variable)
        if explicit and explicit != str(root):
            raise ValueError('Environment results root conflicts with registration: ' + variable)
    return root


def available_campaigns(results):
    parent = results/'.s04_academic_campaigns'
    if not parent.is_dir() or parent.is_symlink() or not _physical(parent):
        return []
    return [p for p in sorted(parent.iterdir())
            if CAMPAIGN_PATTERN.fullmatch(p.name) and not p.is_symlink()
            and _physical(p)]


def report_folder(home, suite, results):
    if not _physical(home):
        raise ValueError('HOME is not a physical directory.')
    target=home/REPORT_FOLDER
    if _overlaps(target, suite) or _overlaps(target, results):
        raise ValueError('Reports overlap protected suite or results.')
    old_umask=os.umask(0o077)
    try:
        target.mkdir(mode=0o700, exist_ok=True)
    finally:
        os.umask(old_umask)
    if not _physical(target) or target.stat().st_uid != os.geteuid() or (
            stat.S_IMODE(target.stat().st_mode) & 0o077):
        raise ValueError('Reports directory must be owned and private (0700).')
    return target


def maybe_open_pdf(pdf, reports):
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('PDF_VIEWER=SKIPPED_HEADLESS')
        return
    opener=Path('/usr/bin/xdg-open')
    try:
        st=pdf.lstat()
        if (not opener.is_file() or not os.access(opener, os.X_OK)
                or not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
                or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) & 0o077
                or pdf.parent != reports):
            print('PDF_VIEWER=SKIPPED_UNSAFE_OR_UNAVAILABLE')
            return
        with pdf.open('rb') as stream:
            if stream.read(5) != b'%PDF-':
                print('PDF_VIEWER=SKIPPED_INVALID_PDF')
                return
        subprocess.Popen((str(opener),str(pdf)),cwd=reports,
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)
        print('PDF_VIEWER=REQUESTED_NOT_CONFIRMED')
    except OSError:
        print('PDF_VIEWER=REQUEST_FAILED')


def run_menu(suite=None):
    """S06 submenu entry point; does not modify the general Benchmark+ menu."""
    suite = suite or Path(__file__).absolute().parents[2]
    try:
        if not _physical(suite):
            raise ValueError('Suite path is not physical.')
        results=registered_results(suite)
        campaigns=available_campaigns(results)
        print('\nStatistics — S06 Core')
        print('All values are descriptive. Real-time performance is NOT QUALIFIED.')
        if not campaigns:
            print('No S06 campaigns found in the registered results directory.')
            return 0
        print('\nS06 campaign directories (NOT YET VERIFIED):')
        for i,campaign in enumerate(campaigns,1):
            print(f'{i}) {campaign.name}')
        choose=_choice('Choose campaign (0 to return): ',len(campaigns))
        if choose is None:
            return 0
        campaign=campaigns[choose-1]
        print('\n1) One run — JSON and charts where supported')
        print('2) Whole campaign — JSON and charts where supported')
        print('3) Whole campaign — JSON and PDF (headless)')
        mode=_choice('Statistics mode (0 to return): ',3)
        if mode is None:
            return 0
        selected=None
        if mode==1:
            selected=_choice('Run number (0 to return): ',1000000)
            if selected is None:
                return 0
        print('\nSelected: '+campaign.name)
        print('Full scientific admission is required before any report is published.')
        try:
            accepted=input('Start read-only Statistics analysis? [y/N]: ').strip().lower()=='y'
        except (KeyboardInterrupt, EOFError):
            accepted=False
        if not accepted:
            print('Statistics cancelled; no analysis launched.')
            return 0
        home_text=os.environ.get('HOME','')
        if not home_text.startswith('/'):
            raise ValueError('HOME must be an absolute directory.')
        home=Path(home_text)
        reports=report_folder(home,suite,results)
        stem=campaign.name+('_run'+str(selected).zfill(3) if selected else '_campaign')+'_'+secrets.token_hex(6)
        json_target=reports/(stem+'.json')
        pdf_target=reports/(stem+'.pdf')
        cmd=[sys.executable,'-B','-m','statistics_academic.s06_cli']
        if mode==1:
            cmd += ['s06-run',str(campaign),str(selected),str(json_target)]
        else:
            cmd += ['s06-campaign',str(campaign),str(json_target)]
            if mode==3:
                cmd += ['--pdf',str(pdf_target)]
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1',
             'PYTHONPATH':str(suite/'statistics')}
        if mode==3:
            env['MPLBACKEND']='Agg'
        result=subprocess.run(cmd,cwd=suite,env=env,check=False)
        print('STATISTICS_S06_CLI_RC='+str(result.returncode))
        if result.returncode==0:
            print('Reports saved in: '+str(reports))
            if mode==3:
                maybe_open_pdf(pdf_target,reports)
        else:
            print('Analysis did not complete successfully; see the status above.')
        return result.returncode
    except (OSError,ValueError) as exc:
        print('Statistics S06 unavailable: '+str(exc))
        return 2


if __name__=='__main__':
    raise SystemExit(run_menu())
