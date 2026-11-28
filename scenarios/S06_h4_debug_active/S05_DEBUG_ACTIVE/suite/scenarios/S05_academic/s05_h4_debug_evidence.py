#!/usr/bin/env python3
"""Evaluate S05 Debug IDLE derivation and historical H4 log markers.

Read-only per-run evidence check. Does not run MARTe2 or open network sockets.
Debug marker checks reuse S03-H4 validation ideas, not S03-specific science.
"""
import json
from pathlib import Path
import re
import shlex
import sys

import s05
import s05_debug_idle_adapter as adapter


def evaluate(identifier, profile, run_dir):
    info, source = adapter.checked_source(identifier, profile)
    root = Path(run_dir)
    if not s05.f02_absolute(str(root)) or root.is_symlink() or root.resolve(strict=True) != root:
        raise ValueError('Run directory is not physical F02')
    stage = root / adapter.OUTPUT_CONFIG
    metadata = root / adapter.OUTPUT_PROVENANCE
    runtime = root / 'configuration.marte'
    log = root / 'run.log'
    command = root / 'command.txt'
    for file in (stage, metadata, runtime, log, command):
        if file.is_symlink() or not file.is_file():
            raise ValueError('Missing/non-regular/symlinked Debug evidence: ' + file.name)
    derived = source + adapter.DEBUG_APPEND
    if stage.read_bytes() != derived:
        raise ValueError('Derived configuration differs from the verified S05 source')
    meta = json.loads(metadata.read_text(encoding='ascii'))
    if meta != adapter.expected_provenance(identifier, profile, source, derived):
        raise ValueError('Derivation provenance mismatch')
    expected_runtime = derived.replace(s05.RUN_PLACEHOLDER.encode('ascii'), str(root).encode('ascii'))
    if runtime.read_bytes() != expected_runtime:
        raise ValueError('H3 runner did not materialize the exact Debug IDLE derivative')
    suite = Path(__file__).resolve().parents[2]
    wrapper = suite / 'launcher' / 'h4_marte_app_wrapper.sh'
    command_text = command.read_text(encoding='utf-8').removesuffix('\n')
    if '\n' in command_text:
        raise ValueError('Malformed H4 runner command evidence')
    try:
        # Bash printf %q escapes spaces in the runner's F02 arguments.
        argv = shlex.split(command_text)
    except ValueError as exc:
        raise ValueError('Malformed H4 runner command evidence') from exc
    if len(argv) != 12 or argv[:4] != ['timeout', '--foreground', '--signal=INT', '--kill-after=2s']:
        raise ValueError('Malformed H4 runner command evidence')
    duration, executable, loader_flag, loader, config_flag, config, state_flag, state = argv[4:]
    if ([loader_flag, config_flag, state_flag] != ['-l', '-f', '-s']
            or not re.fullmatch(r'[0-9]*[1-9][0-9]*s', duration)
            or not s05.f02_absolute(config)
            or not re.fullmatch(r'[A-Za-z0-9_-]+', state)):
        raise ValueError('Malformed H4 runner command evidence')
    if executable != str(wrapper):
        raise ValueError('H4 wrapper was not selected as MARTeApp executable')
    if loader != 'RealTimeLoader':
        raise ValueError('H4 runner command did not select RealTimeLoader')
    # Identical three positive criteria used in the existing S03-H4 validator.
    content = log.read_text(encoding='utf-8', errors='replace')
    checks = {
        'DEBUG_BROKER_INIT_LINES': len(re.findall(r'>> INIT optimized BROKER', content)),
        'DEBUG_REGISTER_LINES': len(re.findall(r'>> registering HelloWorldApp\.Data\.', content)),
        'DEBUG_GAM_FOUND_LINES': len(re.findall(r">> GAM lookup '[^\n']+': FOUND", content)),
    }
    return checks


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print('Usage: s05_h4_debug_evidence.py SCENARIO_ID PROFILE RUN_DIR', file=sys.stderr)
        return 2
    ident, profile, run_dir = args
    try:
        checks = evaluate(ident, profile, run_dir)
    except (OSError, ValueError, UnicodeError, RuntimeError, s05.ScenarioError, adapter.AdapterError) as exc:
        print('DEBUG_IDLE_STATUS=NOT_DEMONSTRATED')
        print('DEBUG_IDLE_BLOCK_REASON=' + str(exc))
        print('MEASUREMENT_ELIGIBILITY=NO')
        return 2
    for key, count in checks.items():
        print(f'{key}={count}')
    passed = all(checks.values())
    print('DEBUG_IDLE_STATUS=' + ('PASS' if passed else 'NOT_DEMONSTRATED'))
    print('DEBUG_IDLE_ASSESSMENT=H4_LOG_MARKERS_ONLY')
    print('NO_DEBUG_COMMANDS_FROM_LAUNCHER=BY_DESIGN_NOT_NETWORK_PROOF')
    print('MEASUREMENT_ELIGIBILITY=NO')
    return 0 if passed else 2


if __name__ == '__main__':
    sys.exit(main())
