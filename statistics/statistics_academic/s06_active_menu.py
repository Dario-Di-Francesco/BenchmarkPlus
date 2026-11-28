"""Standalone saved-campaign menu, following S06 Idle and S04 ACTIVE R2.3."""
import argparse
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
from . import s06_active_adapter as adapter
from .s06_active_cli import execute, output_parent
from .s06_menu import _choice


def run_menu(producer,parent):
    output_parent(producer,parent)
    while True:
        print('\nStatistics — S06 MARTe Debug ACTIVE (DEV ONLY)')
        campaigns=adapter.discover_campaigns(producer)
        print('Saved campaigns — NOT YET VERIFIED')
        for n,campaign in enumerate(campaigns,1):print(f'{n}) {adapter.campaign_display_name(campaign, producer)}')
        print('0) Back')
        if not campaigns: print('No saved ACTIVE campaigns found.');return 0
        selection=_choice('Campaign: ',len(campaigns))
        if selection is None:return 0
        campaign=campaigns[selection-1]
        print('1) One run — JSON and charts where supported\n2) Whole campaign — JSON and charts where supported\n3) Whole campaign — JSON and PDF (headless)\n0) Back')
        mode=_choice('Mode: ',3)
        if mode is None:continue
        index=None
        if mode==1:
            runs=sorted(int(p.name[4:]) for p in campaign.iterdir() if re.fullmatch(r'run_[0-9]{3}',p.name) and not p.is_symlink() and p.is_dir())
            if not runs: print('No saved runs.');continue
            for n,i in enumerate(runs,1):print(f'{n}) run_{i:03d}')
            selected=_choice('Run: ',len(runs))
            if selected is None:continue
            index=runs[selected-1]
        try:
            if input('Analyze saved evidence read-only? [y/N]: ').strip().lower()!='y':continue
            folder=execute(producer,campaign,parent,mode,index)
            if mode==3:open_pdf_until_viewer_exits(folder/'STATISTICS_REPORT_EN.pdf',folder)
        except (Exception,KeyboardInterrupt,EOFError) as exc:
            print('Analysis blocked or cancelled: '+str(exc))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--producer-root',required=True,type=Path)
    parser.add_argument('--output-parent',required=True,type=Path)
    args=parser.parse_args(argv)
    try:return run_menu(args.producer_root,args.output_parent)
    except (Exception,KeyboardInterrupt) as exc:
        print('Statistics unavailable: '+str(exc));return 3


# Unchanged viewer behavior adapted from S04 ACTIVE standalone R2.3.
def _safe_published_file(path, folder, header):
    """Accept only private newly published regular files, never links or unsafe aliases."""
    try:
        info = path.lstat()
        if (path.parent != folder or path.is_symlink() or not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid() or info.st_mode & 0o022 or info.st_nlink != 1):
            return False
        with path.open('rb') as stream:
            return stream.read(len(header)) == header
    except OSError:
        return False


def _desktop_available():
    return bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))


def _system_executable(name):
    """Only locally installed system viewer binaries; never evaluate a shell string."""
    path = Path('/usr/bin') / name
    return path if path.is_file() and os.access(path, os.X_OK) else None


def _blocking_pdf_viewer():
    """Prefer a directly launched installed desktop document viewer.

    Unlike xdg-open/GIO, a direct viewer process can normally be awaited.
    A pre-existing single-instance viewer may delegate the document and exit
    immediately; in that case true per-window closure cannot be guaranteed.
    """
    for name in ('evince', 'papers', 'atril', 'xreader', 'okular', 'qpdfview'):
        path = _system_executable(name)
        if path is not None:
            return path
    return None


def open_pdf_until_viewer_exits(pdf_path, folder):
    """Open the just-published PDF and return after the viewer process exits.

    This is an automatic one-step flow: no PDF recovery or viewer menus.
    PDF must remain private, owned and a regular file with its genuine header.
    No shell, sudo, network or changes to original evidence are involved.
    """
    if not _safe_published_file(pdf_path, folder, b'%PDF-'):
        print('PDF_VIEWER=REFUSED_UNSAFE_OR_INVALID_REPORT')
        print('PDF preserved at:', pdf_path)
        return False
    if not _desktop_available():
        print('PDF_VIEWER=NO_GRAPHICAL_SESSION')
        print('PDF preserved at:', pdf_path)
        return False
    viewer = _blocking_pdf_viewer()
    if viewer is None:
        print('PDF_VIEWER=NO_DIRECT_VIEWER_AVAILABLE')
        print('PDF preserved at:', pdf_path)
        return False
    print('Opening Statistics PDF with:', viewer.name, flush=True)
    print('Close the PDF window to return to saved campaigns.', flush=True)
    try:
        with tempfile.TemporaryFile(mode='w+b') as diagnostic:
            child = subprocess.Popen([str(viewer), str(pdf_path)], cwd=folder,
                                     env=os.environ.copy(), stdin=subprocess.DEVNULL,
                                     stdout=diagnostic, stderr=diagnostic,
                                     close_fds=True)
            status = child.wait()
            if status != 0:
                diagnostic.seek(0)
                detail = diagnostic.read(500).decode('utf-8', errors='replace').strip()
                print('PDF_VIEWER=FAILED_RC_' + str(status))
                if detail:
                    print('Viewer diagnostic:', ' '.join(detail.splitlines())[:350])
                print('PDF preserved at:', pdf_path)
                return False
    except OSError as error:
        print('PDF_VIEWER=START_FAILED:', error)
        print('PDF preserved at:', pdf_path)
        return False
    except KeyboardInterrupt:
        print('PDF_VIEWER=WAIT_INTERRUPTED; report remains available')
        return False
    # Process exit is observable, unlike a GUI window-close event. Some
    # single-instance viewers can exit early when forwarding to an old process.
    print('Returning to saved campaigns.')
    return True



if __name__=='__main__': raise SystemExit(main())
