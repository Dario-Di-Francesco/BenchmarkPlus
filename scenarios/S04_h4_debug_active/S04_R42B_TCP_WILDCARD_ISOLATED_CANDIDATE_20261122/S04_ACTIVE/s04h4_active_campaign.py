#!/usr/bin/env python3
"""S04 ACTIVE campaign selection and immutable owner plan / receipt contracts.

The only execution loop is in s04h4_active_engine_v2.run_campaign().
S03-H4 owns native admission and runtime execution (currently unreleased).
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import stat

PURPOSES = {"DEVELOPMENT": 3, "ACCEPTANCE": 10, "AD_HOC_TEST": None}
MAX_RUNS = 100  # Provisional S04 guardrail, not an I12 or scientific rule.
MAX_PLAN_BYTES = 256 * 1024


class Stop(Exception):
    """Fail-closed refusal; never silently turn a failure into success."""


@dataclass(frozen=True)
class Campaign:
    purpose: str
    runs: int

    @classmethod
    def select(cls, purpose: str, requested: int | None = None) -> "Campaign":
        if purpose not in PURPOSES:
            raise Stop("UNKNOWN_CAMPAIGN_PURPOSE")
        preset = PURPOSES[purpose]
        if preset is not None and requested is not None:
            raise Stop("PRESET_RUN_OVERRIDE_FORBIDDEN")
        runs = preset if preset is not None else requested
        if type(runs) is not int or not (1 <= runs <= MAX_RUNS):
            raise Stop("RUN_COUNT_OUT_OF_SCOPE_1_TO_100")
        return cls(purpose, runs)


@dataclass(frozen=True)
class Prepared:
    """An opaque *owner-produced* plan, not a new S03-H4 plan schema."""
    path: Path
    sha256: str
    has_force: bool
    owner_producer_id: str


@dataclass(frozen=True)
class Receipt:
    index: int
    raw_rc: int
    active_functional: str
    native_h4_scientific: str
    evidence_dir: str
    closeout_verified: bool
    resources_clear: bool
    measurement_eligibility: str = "NO"


def fingerprint_plan(prepared: Prepared, private_dir: Path) -> None:
    """Ensure the same owner-issued bytes are selected for every run (not authority)."""
    p = Path(prepared.path)
    home = Path(private_dir)
    if (not p.is_absolute() or not home.is_absolute() or p.is_symlink() or
            not p.is_file() or p.parent != home or p.name != "prepared_plan.json"):
        raise Stop("UNSAFE_PREPARED_PLAN_PATH")
    if any(part.is_symlink() for part in (home, *home.parents)):
        raise Stop("SYMLINKED_CAMPAIGN_DIR")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        first = os.fstat(fd)
        if (not stat.S_ISREG(first.st_mode) or first.st_uid != os.getuid() or
                first.st_mode & 0o022 or first.st_nlink != 1 or
                not 0 < first.st_size <= MAX_PLAN_BYTES):
            raise Stop("UNSAFE_PREPARED_PLAN_FILE")
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
        last = os.fstat(fd)
        if ((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns)
                != (last.st_dev, last.st_ino, last.st_size, last.st_mtime_ns, last.st_ctime_ns)):
            raise Stop("PREPARED_PLAN_CHANGED_DURING_READ")
        if digest.hexdigest() != prepared.sha256:
            raise Stop("PREPARED_PLAN_CHANGED")
    finally:
        os.close(fd)
    if not prepared.owner_producer_id.strip():
        raise Stop("UNKNOWN_S03H4_OWNER")


