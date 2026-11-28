#!/usr/bin/env python3
"""Benchmark+ S06 Debug IDLE bridge: pinned standalone bootstrap and foreground UI.

Runtime registration is owned by the authenticated S05 Debug IDLE source.
No simulation starts until the student confirms the S06 campaign plan.
"""
from pathlib import Path
import os
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).absolute().parent
ENGINE = HERE / "S06_IDLE_CORE_PARITY_R0_4_1_20261121"
PRODUCER = HERE / "S05_DEBUG_IDLE"


def main():
    try:
        if HERE.resolve(strict=True) != HERE or PRODUCER.resolve(strict=True) != PRODUCER:
            raise RuntimeError("Nonphysical S06 producer path")
        sys.path.insert(0, str(ENGINE))
        from s05_one_shot import trusted_start
        start = trusted_start(PRODUCER)
        if start.ROOT != PRODUCER:
            raise RuntimeError("S06 producer bootstrap identity mismatch")
        start.check_payload()
        # Original registration binds this exact standalone producer to its own
        # private results namespace, distinct from the Benchmark+ Core root.
        old_umask = os.umask(0o077)
        try:
            start.register_results()
        finally:
            os.umask(old_umask)
        import s06_idle_standalone
        return s06_idle_standalone.main()
    except (OSError, ValueError, RuntimeError, UnicodeError) as exc:
        print("S06_IDLE_ENTRY_STATUS=STOP: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
