#!/usr/bin/env python3
"""Authenticated foreground S06 ACTIVE entry; never grants native authority."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).absolute().parent.parent
CHILD = ROOT / 'scenarios/S06_h4_debug_active/S06_ACTIVE/start.py'


def child_environment():
    env = {k: v for k, v in os.environ.items() if k in ('HOME', 'TERM', 'LANG', 'LANGUAGE', 'LC_ALL', 'LC_CTYPE', 'LC_MESSAGES', 'COLORTERM')}
    env.update(PATH='/usr/bin:/bin', PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
    return env


def main():
    if sys.argv[1:] not in ([], ['--check'], ['--host-check']):
        return 20
    try:
        if ROOT.resolve(strict=True) != ROOT or CHILD.resolve(strict=True) != CHILD or not CHILD.is_file():
            raise ValueError('Nonphysical S06 ACTIVE entry')
        env = child_environment()
        python = '/usr/bin/python3'
        check = subprocess.run([python, '-B', str(ROOT/'benchmark.py'), '--verify-only'],
                               cwd=ROOT, env=env, check=False)
        if check.returncode:
            return 20
        os.umask(0o077)
        return subprocess.run([python, '-B', str(CHILD), *sys.argv[1:]], cwd=CHILD.parent,
                              env=env, check=False).returncode
    except (OSError, ValueError) as exc:
        print('S06_ACTIVE_ENTRY_BLOCKED=' + str(exc), file=sys.stderr)
        return 20


if __name__ == '__main__':
    raise SystemExit(main())
