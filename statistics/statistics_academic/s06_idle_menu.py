#!/usr/bin/env python3
"""Standalone S06 Debug IDLE Statistics submenu; never alters the main suite menu."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys
from . import s06_menu as core_menu

REPORT_FOLDER = 'Benchmark Statistics Reports S06 Debug Idle'


def run_menu(s05_root):
    try:
        root = core_menu._physical(Path(s05_root)) and Path(s05_root)
        if not root or root.name != 'S05_DEBUG_IDLE':
            raise ValueError('Physical S05_DEBUG_IDLE R0.4.1 directory required.')
        from .s06_idle_adapter import registered_results, campaign_display_name
        results = registered_results(root)
        if not core_menu._physical(results):
            raise ValueError('S05 Debug IDLE results directory missing or not physical.')
        namespace=results/'.s06_idle_v1'
        campaigns = ([p for p in sorted(namespace.iterdir())
                      if core_menu._physical(p) and not p.is_symlink() and p.name.startswith('S06_IDLE_')]
                     if namespace.is_dir() and core_menu._physical(namespace) else [])
        print('\nStatistics — S06 MARTe Debug IDLE')
        print('All values are descriptive. Real-time performance is NOT QUALIFIED.')
        if not campaigns:
            print('No S06 Debug IDLE campaigns found under this S05_DEBUG_IDLE results root.')
            return 0
        print('\nS06 Debug IDLE campaign directories (NOT YET VERIFIED):')
        for i,c in enumerate(campaigns, 1):
            print(f'{i}) {campaign_display_name(c, root)}')
        choice=core_menu._choice('Choose campaign (0 to return): ', len(campaigns))
        if choice is None: return 0
        campaign=campaigns[choice-1]
        print('\n1) One run — JSON and charts where supported')
        print('2) Whole campaign — JSON and charts where supported')
        print('3) Whole campaign — JSON and PDF (headless)')
        mode=core_menu._choice('Statistics mode (0 to return): ',3)
        if mode is None: return 0
        index=None
        if mode == 1:
            index=core_menu._choice('Run number (0 to return): ',1000000)
            if index is None: return 0
        print('\nSelected: '+campaign.name)
        print('Full scientific admission is required before any report is published.')
        try:
            confirm=input('Start read-only Statistics analysis? [y/N]: ').strip().lower() == 'y'
        except (KeyboardInterrupt, EOFError): confirm=False
        if not confirm:
            print('Statistics cancelled; no analysis launched.')
            return 0
        home=Path(os.environ.get('HOME',''))
        if not home.is_absolute() or not core_menu._physical(home):
            raise ValueError('Private HOME directory is required.')
        suite=Path(__file__).absolute().parents[2]
        reports=home/REPORT_FOLDER
        if core_menu._overlaps(reports, root) or core_menu._overlaps(reports, suite):
            raise ValueError('Reports overlap protected inputs or source.')
        reports=_private_reports(reports)
        stem=campaign.name+('_run'+str(index).zfill(3) if index else '_campaign')+'_'+secrets.token_hex(6)
        dest=reports/(stem+'.json'); pdf=reports/(stem+'.pdf')
        cmd=[sys.executable,'-B','-m','statistics_academic.s06_idle_cli']
        if mode==1:
            cmd+=['s06-idle-run','--s05-root',str(root),str(campaign),str(index),str(dest)]
        else:
            cmd+=['s06-idle-campaign','--s05-root',str(root),str(campaign),str(dest)]
            if mode==3: cmd+=['--pdf',str(pdf)]
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1',
             'PYTHONPATH':str(suite/'statistics')}
        if mode==3: env['MPLBACKEND']='Agg'
        done=subprocess.run(cmd,cwd=suite,env=env,check=False)
        print('STATISTICS_S06_IDLE_CLI_RC='+str(done.returncode))
        if done.returncode==0:
            print('Reports saved in: '+str(reports))
            if mode==3: core_menu.maybe_open_pdf(pdf,reports)
        else:
            print('Analysis did not complete successfully; see the status above.')
        return done.returncode
    except (OSError,ValueError) as exc:
        print('Statistics S06 Debug IDLE unavailable: '+str(exc))
        return 2


def _private_reports(target):
    import stat
    old=os.umask(0o077)
    try: target.mkdir(mode=0o700,exist_ok=True)
    finally: os.umask(old)
    if not core_menu._physical(target) or target.stat().st_uid != os.geteuid() or stat.S_IMODE(target.stat().st_mode)&0o077:
        raise ValueError('Reports directory is not private (0700).')
    return target


def main(argv=None):
    parser=argparse.ArgumentParser(description='S06 MARTe Debug IDLE Statistics (isolated DEV R1)')
    parser.add_argument('--s05-root',required=True,help='Absolute physical R0.4.1 S05_DEBUG_IDLE directory')
    args=parser.parse_args(argv)
    return run_menu(args.s05_root)


if __name__=='__main__': raise SystemExit(main())
