#!/usr/bin/env python3
"""Offline configuration verifier for private H4 TEST/DIAGNOSTIC.

Does not launch MARTe2 or change inputs.
"""
from pathlib import Path
import hashlib
import sys

EXPECTED_H3 = {
 "TEST":"d037561b32760fbd0e2aec9f1eefc5efda27b1918eca4742c89092a8a2f7e92e",
 "DIAGNOSTIC":"cd999ff249452298d650a22c8fe5b0b03bf48c0735f4630befdec8209cbb13a3",
}
EXPECTED_H4 = {
 "TEST":"aeb9805d06a6d6e8d6645d26f9bef5a4a6659ceb581965e98d8876906aaa6f38",
 "DIAGNOSTIC":"98b234eb37e32757eb8f810cf6d73d6fc415946115ffa130ee24c5db2c734027",
}
DEBUG_APPEND = '\n+DebugService = {\n    Class = DebugService\n    ControlPort = 8080\n    UdpPort = 8081\n    LogPort = 0\n    StreamIP = "127.0.0.1"\n}\n'
PLACEHOLDER = '__MARTE_RUN_DIR__/s03_output.bin'


def sha256(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def verify(mode, suite, runtime_config, run_dir):
    h3_path = suite / 'configurations/generated/S03H1/from_patcher' / (
        'smoke_s03h1_execution_profiles_' + mode.lower() + '_from_s02.marte'
    )
    h4_path = suite / 'configurations/generated/S03H4' / (
        'debug_idle_from_s03h3_' + mode.lower() + '.marte'
    )
    checks = {}
    h3 = h3_path.read_text(encoding='utf8')
    h4 = h4_path.read_text(encoding='utf8')
    runtime = runtime_config.read_text(encoding='utf8')
    expected_file = str(run_dir / 's03_output.bin')
    checks['H3_CANONICAL_IDENTITY_STATUS'] = sha256(h3) == EXPECTED_H3[mode]
    checks['H4_CONFIG_IDENTITY_STATUS'] = sha256(h4) == EXPECTED_H4[mode]
    checks['DEBUG_APPEND_ONLY_STATUS'] = h4 == h3 + DEBUG_APPEND
    checks['DEBUGSERVICE_SINGLE_INSTANCE_STATUS'] = (
        h4.count('+DebugService = {') == 1 and
        h4.count('Class = DebugService') == 1
    )
    checks['RUNTIME_SINGLE_PLACEHOLDER_STATUS'] = (
        h4.count(PLACEHOLDER) == 1 and
        runtime.count(PLACEHOLDER) == 0
    )
    checks['RUNTIME_EXACT_SUBSTITUTION_STATUS'] = (
        runtime == h4.replace(PLACEHOLDER, expected_file, 1)
    )
    for key, ok in checks.items():
        print(f'{key}={"PASS" if ok else "FAIL"}')
    passed = all(checks.values())
    print('CONFIG_PROFILE_VERIFICATION_STATUS=' + ('PASS' if passed else 'FAIL'))
    return 0 if passed else 1


def main():
    if len(sys.argv) != 5 or sys.argv[1] not in EXPECTED_H3:
        print('Usage: verify_h4_extended_profile.py TEST|DIAGNOSTIC <suite> <runtime-config> <run-dir>',file=sys.stderr)
        return 2
    mode = sys.argv[1]
    suite = Path(sys.argv[2]).resolve(strict=True)
    run_cfg = Path(sys.argv[3]).resolve(strict=True)
    run_dir = Path(sys.argv[4]).resolve(strict=True)
    try:
        return verify(mode, suite, run_cfg, run_dir)
    except (OSError, UnicodeError, ValueError) as exc:
        print('CONFIG_PROFILE_VERIFICATION_STATUS=FAIL')
        print('H4_VERIFIER_ERROR=' + str(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
