#!/usr/bin/env python3
"""Benchmark+ Statistics selector: six individual sources and comparative reports, no duplicate engine.

A zero exit from an individual Statistics CLI can also mean an early return,
empty campaign list or an unqualified report. Never classify it as scientific PASS.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

from statistics_menu import main as core_main, private_reports_directory
from statistics_s04_idle_menu import main as idle_main


def child_result(name: str, code: int | None) -> int:
    """Keep the child's operational exit status; do not infer scientific PASS."""
    rc = code if isinstance(code, int) else 2
    if rc < 0:
        rc = min(255, 128 + abs(rc))
    print(name + '_RC=' + str(rc))
    print('STATISTICS_SELECTION_STATUS=' +
          ('CHILD_ERROR' if rc else 'RETURNED_RESULT_NOT_SCIENTIFIC_PASS'))
    return rc


def required_results_root() -> str | None:
    registered = os.environ.get('MARTE_P4_RUNS_ROOT', '')
    if not registered or not Path(registered).is_absolute():
        print('Statistics stopped: a registered absolute results root is required.')
        print('STATISTICS_SELECTION_STATUS=ERROR_NO_REGISTERED_RESULTS_ROOT')
        return None
    return registered


def invoke_module(suite: Path, module: str, *arguments: str) -> int:
    env = os.environ.copy()
    env['PYTHONPATH'] = str(suite / 'statistics')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONNOUSERSITE'] = '1'
    try:
        return subprocess.run(
            [sys.executable, '-B', '-m', module, *arguments],
            cwd=suite, env=env, check=False,
        ).returncode
    except OSError as exc:
        print('Statistics child could not start: ' + str(exc))
        return 2


def main() -> int:
    print('\nStatistics — select scenario')
    print('1) S04 Core')
    print('2) S04 MARTe Debug Idle')
    print('3) S04 MARTe Debug ACTIVE')
    print('4) S06 Core')
    print('5) S06 MARTe Debug Idle')
    print('6) S06 MARTe Debug ACTIVE')
    print('7) Comparative Statistics')
    print('0) Back')
    try:
        choice = input('Scenario (0 to return): ').strip()
    except (KeyboardInterrupt, EOFError):
        choice = '0'
    if choice in ('0', ''):
        print('Statistics cancelled; no analysis launched.')
        print('STATISTICS_SELECTION_STATUS=CANCELLED')
        return 0

    if choice not in ('1', '2', '3', '4', '5', '6', '7'):
        print('Invalid Statistics selection; no analysis launched.')
        print('STATISTICS_SELECTION_STATUS=INVALID_SELECTION')
        return 2

    try:
        suite = Path(__file__).absolute().parent.parent
        if choice == '1':
            return child_result('STATISTICS_S04_CORE', core_main())

        if choice == '2':
            registered = required_results_root()
            if registered is None:
                return 2
            return child_result('STATISTICS_S04_IDLE', idle_main(['--results-root', registered]))

        if choice == '4':
            if required_results_root() is None:
                return 2
            return child_result('STATISTICS_S06_MENU',
                                invoke_module(suite, 'statistics_academic.s06_menu'))

        if choice == '5':
            s05_root = suite / 'scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE'
            if (s05_root.name != 'S05_DEBUG_IDLE' or s05_root.is_symlink()
                    or not s05_root.is_dir()
                    or s05_root.resolve(strict=True) != s05_root):
                print('Statistics S06 Debug IDLE unavailable: installed producer is missing.')
                print('STATISTICS_SELECTION_STATUS=ERROR_MISSING_PRODUCER')
                return 2
            if not (s05_root / 'suite/common/runs_root.path').is_file():
                print('No S06 Debug IDLE campaigns yet. Open S06 Debug IDLE first.')
                print('STATISTICS_SELECTION_STATUS=NO_CAMPAIGNS')
                return 0
            return child_result('STATISTICS_S06_IDLE_MENU', invoke_module(
                suite, 'statistics_academic.s06_idle_menu', '--s05-root', str(s05_root)))

        if choice == '7':
            registered = required_results_root()
            if registered is None:
                return 2
            component = suite / 'comparative_component'
            env = os.environ.copy()
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONNOUSERSITE'] = '1'
            try:
                rc = subprocess.run(
                    [sys.executable, '-I', '-B', str(component / 'comparative_statistics/run_comparative_statistics.py'),
                     '--suite-root', str(suite), '--reference-manifest',
                     str(component / 'reference/R8_SHA256SUMS.txt'), '--design-preview', '--select-report-format'],
                    cwd=suite, env=env, check=False).returncode
            except OSError as exc:
                print('Comparative Statistics child could not start: ' + str(exc))
                rc = 2
            return child_result('STATISTICS_COMPARATIVE', rc)

        if choice == '6':
            registered = required_results_root()
            if registered is None:
                return 2
            producer = suite / 'scenarios/S06_h4_debug_active'
            record = producer / 'S05_DEBUG_ACTIVE/suite/common/runs_root.path'
            if not record.exists() and not record.is_symlink():
                print('No S06 Debug ACTIVE campaigns yet. Open S06 Debug ACTIVE first.')
                print('STATISTICS_SELECTION_STATUS=NO_CAMPAIGNS')
                return 0
            reports = private_reports_directory(Path.home(), Path(registered), suite)
            return child_result('STATISTICS_S06_ACTIVE_MENU', invoke_module(
                suite, 'statistics_academic.s06_active_menu', '--producer-root', str(producer),
                '--output-parent', str(reports)))

        registered = required_results_root()
        if registered is None:
            return 2
        try:
            reports = private_reports_directory(Path.home(), Path(registered), suite)
        except (OSError, ValueError) as exc:
            print('S04 ACTIVE Statistics reports directory refused: ' + str(exc))
            print('STATISTICS_SELECTION_STATUS=ERROR_REPORT_DESTINATION_REFUSED')
            return 2
        # Keep the unmodified S04 R4.2-B admission and RAW renderer.
        env = os.environ.copy()
        env['PYTHONPATH'] = str(suite / 'statistics')
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['PYTHONNOUSERSITE'] = '1'
        env['MPLBACKEND'] = 'Agg'
        try:
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'statistics_academic.s04_active_menu',
                 '--results-root', registered, '--reports-root', str(reports),
                 '--suite-root', str(suite)],
                cwd=suite, env=env, check=False,
            )
            rc = result.returncode
        except OSError as exc:
            print('S04 ACTIVE Statistics child could not start: ' + str(exc))
            rc = 2
        return child_result('STATISTICS_S04_ACTIVE_MENU', rc)
    except (OSError, ValueError, RuntimeError) as exc:
        print('Statistics selector stopped: ' + str(exc))
        print('STATISTICS_SELECTION_STATUS=CHILD_ERROR')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
