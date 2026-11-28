#!/usr/bin/env python3
"""Interactive standalone S04 MARTe Debug Idle, independent of the main menu.

This interface never silently starts MARTe2: execution requires explicit y/Y.
The scientific engine always launches S03H4 with DebugService DEBUG_IDLE, never H3.
"""
from __future__ import annotations

import sys
from pathlib import Path

import s04h4_engine_v2 as engine


def read_choice(label: str, table: dict[str, str]) -> str:
    answer = input(label).strip()
    if answer not in table:
        raise ValueError('INVALID_CHOICE:' + label.strip())
    return table[answer]


def positive(label: str, *, default: int | None = None) -> int:
    answer = input(label).strip()
    if not answer and default is not None:
        return default
    if not answer.isascii() or not answer.isdecimal() or not answer.strip('0'):
        raise ValueError('POSITIVE_INTEGER_REQUIRED')
    if len(answer) > 6:
        raise ValueError('POSITIVE_INTEGER_OUT_OF_RANGE')
    return int(answer)


def main() -> int:
    try:
        print('S04 MARTe Debug Idle — standalone V2.1.1')
        print('Real scenario: S03-H4 | MARTe Debug: DEBUG_IDLE')
        print('1) DEVELOPMENT (3 x 8 seconds)')
        print('2) ACCEPTANCE (10 x 8 seconds; no official acceptance)')
        print('3) AD_HOC_TEST')
        purpose = read_choice('Purpose: ', {'1': 'DEVELOPMENT', '2': 'ACCEPTANCE', '3': 'AD_HOC_TEST'})
        print('1) MINIMAL')
        print('2) TEST')
        print('3) DIAGNOSTIC')
        profile = read_choice('Profile: ', {'1': 'MINIMAL', '2': 'TEST', '3': 'DIAGNOSTIC'})
        if purpose == 'AD_HOC_TEST':
            runs = positive('Number of serial runs (positive integer): ')
            duration = positive('Simulation duration [seconds] (default: 8): ', default=8)
        else:
            runs = None
            duration = None
        # Check user-provided bounds BEFORE confirmation, not after starting.
        expected_count = (3 if purpose == 'DEVELOPMENT' else 10) if runs is None else runs
        expected_duration = 8 if duration is None else duration
        if not 1 <= expected_count <= engine.MAX_RUNS:
            raise ValueError('RUN_COUNT_OUT_OF_SCOPE_1_TO_100')
        if not engine.MIN_DURATION <= expected_duration <= engine.MAX_DURATION:
            raise ValueError('DURATION_OUT_OF_SCOPE_5_TO_60_SECONDS_S03H4_MIN_50_SAMPLES')
        print(f'\nScenario: S04 MARTe Debug Idle / {purpose} / {expected_count} serial runs')
        print(f'Profile: {profile}')
        print(f'Duration: {expected_duration} s')
        print('MARTe Debug: DEBUG_IDLE')
        answer = input('\nStart execution? [y/N]: ').strip()
        if answer not in ('y', 'Y'):
            print('Execution cancelled.\nLAUNCHER_EXECUTED=NO')
            return 0
        print('LAUNCHER_EXECUTED=YES', flush=True)
        suite = Path(__file__).resolve().parents[2]
        rc = engine.run_workflow(str(suite), purpose, profile, runs, duration, True)
        print(f'ORCHESTRATOR_RC={rc}', flush=True)
        print('MENU_RECLASSIFIES_LAUNCHER_RESULT=NO')
        return rc
    except (EOFError, KeyboardInterrupt):
        print('\nExecution cancelled.\nLAUNCHER_EXECUTED=NO', flush=True)
        return 130
    except ValueError as error:
        print('STANDALONE_INPUT_STATUS=STOP', file=sys.stderr)
        print('STOP_REASON=' + str(error), file=sys.stderr)
        print('LAUNCHER_EXECUTED=NO', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
