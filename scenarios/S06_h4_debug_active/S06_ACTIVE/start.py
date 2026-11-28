#!/usr/bin/env python3
"""S06 MARTe Debug ACTIVE starter; --check is strictly read-only."""
import sys
import os
from pathlib import Path
sys.dont_write_bytecode = True
# Check the actual invocation before Python resolves the import directory.
if __name__ == "__main__":
    entry = Path(os.path.abspath(sys.argv[0]))
    if entry.resolve(strict=True) != entry:
        print("S06_ACTIVE_START_BLOCKED=NONPHYSICAL_PACKAGE_ROOT", file=sys.stderr)
        raise SystemExit(20)
from s06_active_engine import main as engine_main
from s06_active_standalone import main as menu_main

if __name__ == '__main__':
    if sys.argv[1:] == ['--relocate-results']:
        print('S06_ACTIVE_RELOCATION_BLOCKED=Integrated results are not relocated; use a fresh installation.', file=sys.stderr)
        raise SystemExit(20)
    if sys.argv[1:] == ['--history']:
        from s06_active_engine import load_source, Stop
        from s06_active_standalone import show_previous_campaigns, MenuAbort
        try:
            show_previous_campaigns(load_source())
        except (OSError, ValueError, RuntimeError, MenuAbort, Stop) as exc:
            print('HISTORY_UNAVAILABLE: ' + str(exc))
        raise SystemExit(0)
    if len(sys.argv) > 1:
        raise SystemExit(engine_main(sys.argv[1:]))
    raise SystemExit(menu_main())
