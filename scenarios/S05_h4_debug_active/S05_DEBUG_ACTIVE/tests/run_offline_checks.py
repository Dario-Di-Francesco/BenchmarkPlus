#!/usr/bin/env python3
"""Run the maintained student offline suite; forbid native processes and sockets."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT/'tests'), str(ROOT), str(ROOT/'suite/scenarios/S05_academic')]
blocked = []


def guard(event, args):
    if event == 'subprocess.Popen':
        _, argv = args[:2]
        # Existing Exact33 test checks Bash syntax, not execution.
        if list(argv) == ['bash', '-n', str(ROOT/'suite/launcher/s05_h4_experimental_exact33_entry.sh')]:
            return
        blocked.append(event)
        raise RuntimeError('Offline checks refuse a real child process')
    if event.startswith('socket.') or event in ('os.system', 'os.exec', 'os.posix_spawn',
            'os.fork', 'os.forkpty', 'os.kill', 'os.killpg', 'pty.spawn', 'os.startfile'):
        blocked.append(event)
        raise RuntimeError('Offline checks refuse native or network action')


sys.addaudithook(guard)
modules = ['test_s05_general_run_offline', 'test_s05_prudential_offline',
           'test_s05_r0739_exact33_experiment', 'test_s05_h4_udp_offline',
           'test_s05_tcp_preflight_offline', 'test_s05_r0738_all_rs_force_selection',
           'test_s05_student_portability_offline', 'test_s05_student_names_offline',
           'test_s05_dag_oracle_offline', 'test_s05_udp_transition_offline', 'test_s05_binary_dag_offline']
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(modules))
print('OFFLINE_NATIVE_ACTIONS_BLOCKED=' + str(len(blocked)))
sys.exit(0 if not blocked and result.wasSuccessful() else 1)
