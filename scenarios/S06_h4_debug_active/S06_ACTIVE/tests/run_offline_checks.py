"""Run only offline S06 tests; all real children and network actions forbidden."""
import sys,unittest
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
blocked=[]
def guard(event,args):
    if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','os.kill','os.killpg','pty.spawn','os.startfile'):
        blocked.append(event);raise RuntimeError('Offline S06 guard blocked '+event)
sys.addaudithook(guard)
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(root),pattern='test_*.py'))
print('OFFLINE_NATIVE_ACTIONS_BLOCKED='+str(len(blocked)))
sys.exit(0 if result.wasSuccessful() and not blocked else 1)
