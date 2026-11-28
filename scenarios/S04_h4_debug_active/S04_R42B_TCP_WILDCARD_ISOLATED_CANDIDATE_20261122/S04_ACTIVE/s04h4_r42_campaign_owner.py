#!/usr/bin/env python3
"""S04 campaign adapter to an explicitly altered R4.2-B TCP listener policy.

Original R4.2 guided --plan-only -> one campaign-scoped TTY confirmation ->
run_i10() + original V2 validator for each of 3/10/N serial sessions.
No separate debugger, FORCE protocol or scientific reclassification.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

from s04h4_active_campaign import Prepared, Receipt, Stop, fingerprint_plan
from s04h4_r42_single_verdict_check import json_strict

ORIGINAL = (Path(__file__).resolve().parent.parent / 'S03H4_R42' / 'tools' /
            'h4_active_student_one_run_R1_7_INTERACTIVE.py')
ORIGINAL_SHA = 'c294f6b855055415f605a6f4a739bd7006eb813ad9b6f91809c6cb1c0f299fbc'


def load_owner():
    """Read exactly authenticated R4.2-B bytes once; execute those same bytes.

    This avoids checking a path and importing potentially changed bytes later.
    Source remains in the expected package path for native V2 validator lookup.
    """
    if ORIGINAL.is_symlink():
        raise Stop('R42_ORIGINAL_SYMLINK_REFUSED')
    fd = os.open(ORIGINAL, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 512_000 or st.st_size < 1:
            raise Stop('R42_ORIGINAL_SOURCE_UNSAFE')
        chunks=[]; length=0
        while True:
            block=os.read(fd,65536)
            if not block: break
            chunks.append(block); length+=len(block)
            if length>512_000: raise Stop('R42_ORIGINAL_SOURCE_TOO_LARGE')
        data=b''.join(chunks)
        end=os.fstat(fd)
        if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns) != (
            end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns):
            raise Stop('R42_ORIGINAL_SOURCE_CHANGED_DURING_READ')
        if hashlib.sha256(data).hexdigest()!=ORIGINAL_SHA:
            raise Stop('R42_ORIGINAL_SHA256_MISMATCH')
    finally:
        os.close(fd)
    module=types.ModuleType('s03h4_r42_original_for_s04')
    module.__file__=str(ORIGINAL)
    # Module __name__ is intentionally not '__main__'.
    exec(compile(data,str(ORIGINAL),'exec'),module.__dict__)
    return module


def owner_snapshot(args):
    """An exact plan/authorization binding, never a source of authority itself."""
    return json.dumps({
        'trace_plan': args.trace_plan,
        'operation': args.operation,
        'per_signal_operations': args.per_signal_operations,
        'force_values': args.force_values,
        'monitor_period_ms': args.monitor_period_ms,
        'runtime_profile': args.runtime_profile,
        'suite_root': str(args.suite_root),
        'advanced_sources': args.advanced_sources,
    },sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')


class R42CampaignOwner:
    """Plan approved ONCE in TTY, strictly sequential original R4.2 calls."""
    def __init__(self, suite: Path, purpose: str, runs: int, *, runtime_profile='r52',advanced_sources=False):
        self.suite=Path(suite)
        self.purpose=purpose
        self.runs=runs
        self.runtime_profile=runtime_profile
        self.advanced_sources=bool(advanced_sources)
        self.h4=load_owner()
        self._authorized=False
        self._args=None
        self._prepared=None
        self._snapshot=None
        self._next=1
        self._running=False
        self._pid=os.getpid()

    def prepare_once(self, camp: Path) -> Prepared:
        if self._authorized or self._prepared is not None:
            raise Stop('OWNER_ALREADY_PREPARED')
        if not sys.stdin.isatty():
            raise Stop('S04_CAMPAIGN_INTERACTIVE_TTY_REQUIRED')
        if (self.purpose not in ('DEVELOPMENT','ACCEPTANCE','AD_HOC_TEST') or
                type(self.runs) is not int or not 1<=self.runs<=100 or
                self.purpose=='DEVELOPMENT' and self.runs!=3 or
                self.purpose=='ACCEPTANCE' and self.runs!=10):
            raise Stop('S04_CAMPAIGN_SCOPE_INVALID')
        camp=Path(camp)
        args=argparse.Namespace(suite_root=self.suite,runtime_profile=self.runtime_profile,
              advanced_sources=self.advanced_sources,operation=None,trace_target=None,
              ddb1_signals=None,filewriter_signals=None,profile=None,view=None,
              duration=None,monitor_period_ms=500,plan_only=True)
        # Calls the R4.2-B source retaining the original guided menus, all 5
        # signals, all supported operations, duration, monitor and FORCE values.
        # --plan-only exits before one-run consent and before native side effects.
        result=self.h4.i10_one_session(args)
        if result!=0:
            raise Stop('STUDENT_CANCELLED_CAMPAIGN')
        if not sys.stdin.isatty():
            raise Stop('S04_CAMPAIGN_INTERACTIVE_TTY_REQUIRED')
        print('\nS04 MARTe Debug ACTIVE — CAMPAIGN AUTHORIZATION',flush=True)
        print('Campaign: '+self.purpose+'; serial runs: '+str(self.runs),flush=True)
        print('EXACTLY the displayed R4.2 signal/operation/FORCE plan on every run.',flush=True)
        print('No concurrent runs, no retries; a failed restoration/closeout stops the campaign.',flush=True)
        print('Real native MARTe2 may start and create NEW private evidence.',flush=True)
        # R4.2-B plan review + the ONLY affirmative consent prompt.
        if not self.h4.i10_confirm(args.trace_plan,args.operation,
                                    args.monitor_period_ms,args.per_signal_operations,
                                    args.force_values):
            raise Stop('STUDENT_CANCELLED_CAMPAIGN')
        frozen=owner_snapshot(args)
        document={'schema':'S04_R42_PREPARED_PLAN_V1','configuration':{
             k:getattr(args,k) for k in ('trace_plan','operation','per_signal_operations',
                                         'force_values','monitor_period_ms')}}
        contents=(json.dumps(document,sort_keys=True,indent=2,ensure_ascii=True)+'\n').encode('ascii')
        path=camp/'prepared_plan.json'
        if camp.is_symlink() or not camp.is_dir() or path.exists():
            raise Stop('UNSAFE_OR_EXISTING_CAMPAIGN_PLAN')
        # No plan is ever accepted back from disk as authorization.
        mask=os.umask(0o077)
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        finally:
            os.umask(mask)
        try:
            offset=0
            while offset<len(contents):
                written=os.write(fd,contents[offset:])
                if written<=0: raise Stop('CAMPAIGN_PLAN_WRITE_FAILED')
                offset+=written
            os.fsync(fd)
        finally:
            os.close(fd)
        prepared=Prepared(path,hashlib.sha256(contents).hexdigest(),
                bool(args.force_values),'S03H4_R42B_TCP_SCOPE_VARIANT')
        fingerprint_plan(prepared,camp)
        args.plan_only=False
        self._args=args
        self._prepared=prepared
        self._snapshot=frozen
        self._authorized=True
        return prepared

    def execute_once(self, prepared: Prepared, index: int, camp: Path) -> Receipt:
        if (not self._authorized or self._running or self._prepared is None or
             prepared!=self._prepared or os.getpid()!=self._pid or
             type(index) is not int or index!=self._next or index>self.runs or
             not sys.stdin.isatty()):
            raise Stop('S04_CAMPAIGN_GRANT_INVALID_OR_REPLAYED')
        fingerprint_plan(prepared,camp)
        args=self._args
        if owner_snapshot(args)!=self._snapshot:
            self.cancel()
            raise Stop('S04_CAMPAIGN_PLAN_CHANGED')
        self._running=True
        self._next+=1  # consume before executing: never retry on a failed run.
        try:
            # Same R4.2 native admission and FORCE protocol; TCP listener policy varied.
            args._student_session_authorized=True
            args._last_evidence_dir=None
            self.h4.i12_student_assert_real_runtime_admission(args)
            if not self.h4.i12_tcp_and_udp_ports_clear():
                raise Stop('S04_NATIVE_TCP_UDP_PORTS_OCCUPIED_BEFORE_RUN')
            rc=self.h4.run_i10(args)
            evidence=Path(args._last_evidence_dir) if args._last_evidence_dir else None
            if evidence is None: raise Stop('S04_NATIVE_EVIDENCE_MISSING')
            active_rc=self.h4.i12_show_integrated_active_validation(evidence,args.suite_root,rc)
            if owner_snapshot(args)!=self._snapshot:
                raise Stop('S04_CAMPAIGN_PLAN_CHANGED_AFTER_RUN')
            controller=json_strict(evidence/'h4_i10_result.json')
            official=json_strict(evidence/'h4_active_result.json')
            closeout=(controller.get('private_session_closeout') or
                (controller.get('force_result') or {}).get('private_session_closeout') or {})
            clean=(closeout.get('status')=='CLEAN' and closeout.get('ports_clear') is True
                   and not closeout.get('remaining_pids'))
            ports=self.h4.i12_tcp_and_udp_ports_clear()
            if (rc!=0 or active_rc!=0 or official.get('verdict')!='H4_ACTIVE_PASS'
                    or not clean or not ports):
                raise Stop('S04_OWNER_NATIVE_RESULT_OR_CLOSEOUT_FAILED')
            return Receipt(index,rc,'H4_ACTIVE_PASS','H4_ACTIVE_PASS',str(evidence),
                           clean,ports,'NO')
        except BaseException:
            self.cancel()
            raise
        finally:
            args._student_session_authorized=False
            self._running=False
            if self._next>self.runs:
                self.cancel()

    def cancel(self):
        self._authorized=False
        if self._args is not None:
            self._args._student_session_authorized=False
