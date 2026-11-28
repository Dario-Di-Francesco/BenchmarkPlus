#!/usr/bin/env python3
"""ACTIVE DDB1-only authoritative gate. Offline-only, fail-closed.
No historical H4 parser verdict is required to decide ACTIVE PASS or FAIL.
Not a real-time performance qualification.
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import re
import struct
import sys
from pathlib import Path

BASE = {"SentinelScalarA": 324508639, "SentinelScalarB": 610839776}
FEATURES = {"trace", "value", "monitor", "force"}
ALLOWED = {
    "trace": {"trace"}, "value": {"value"}, "monitor": {"monitor"},
    "force": {"force"}, "combined": {"trace", "value"},
    "trace_monitor": {"trace", "monitor"},
    "monitor_value": {"monitor", "value"},
    "trace_monitor_value": {"trace", "monitor", "value"},
    "value_force": {"value", "force"},
    "trace_force": {"trace", "force"},
    "monitor_force": {"monitor", "force"},
    "trace_value_force": {"trace", "value", "force"},
    "trace_monitor_force": {"trace", "monitor", "force"},
    "value_monitor_force": {"value", "monitor", "force"},
    "trace_value_monitor_force": {"trace", "value", "monitor", "force"},
    "trace_monitor_value": {"trace", "value", "monitor"},
    "trace_monitor_value_force": {"trace", "value", "monitor", "force"},
}
CSV_HEADER = ['Counter', 'Time', 'CycleTime', 'SentinelScalarA',
              'SentinelScalarB', 'SentinelVector0', 'SentinelVector1', 'SentinelVector2']
RUNTIME_REQUIRED = ('DEPENDENCY_INTEGRITY_STATUS', 'PROTECTED_BASELINE_INVARIANCE',
                    'CSV_EXPORT_STATUS', 'MODE_STATUS', 'PROFILE_CONFIG_STATUS',
                    'PROFILE_RUNTIME_STATUS', 'DEBUG_IDLE_STATUS')
MAX_INPUT = 64 * 1024 * 1024

class Rejected(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise Rejected(reason)

def safe_regular(parent, name, cap=MAX_INPUT):
    require(parent.is_dir() and not parent.is_symlink(), 'UNSAFE_DIRECTORY')
    p = parent / name
    require(not p.is_symlink() and p.is_file() and 0 < p.stat().st_size <= cap,
            'MISSING_UNSAFE_OR_OVERSIZED:' + name)
    return p

def raw(parent, name, cap=MAX_INPUT):
    return safe_regular(parent, name, cap).read_bytes()


# Small strict data decoders, owned by ACTIVE rather than the historical verdict.
def unique_json(data):
    def pairs(items):
        output = {}
        for key, value in items:
            require(key not in output, 'DUPLICATE_JSON_KEY:' + str(key))
            output[key] = value
        return output
    return json.loads(data, object_pairs_hook=pairs)

def fields(data):
    output = {}
    for line in data.decode('utf-8', 'strict').splitlines():
        if re.fullmatch(r'[A-Z][A-Z0-9_]*=.*', line):
            key, value = line.split('=', 1)
            require(key not in output, 'DUPLICATE_FIELD:' + key)
            output[key] = value
    return output

def json_file(parent, name):
    return unique_json(raw(parent, name, 2 * 1024 * 1024))

def kv_file(parent, name):
    return fields(raw(parent, name, 2 * 1024 * 1024))

def file_hash(b):
    return hashlib.sha256(b).hexdigest()

def check_manifest(run):
    manifest = raw(run, 'results.sha256', 50000).decode('utf-8')
    seen = set()
    for entry in manifest.splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)', entry)
        require(match is not None, 'INVALID_RESULTS_MANIFEST')
        digest, name = match.groups()
        require(name not in seen and name != 'results.sha256', 'DUPLICATE_OR_RECURSIVE_MANIFEST')
        seen.add(name)
        require(file_hash(raw(run, name)) == digest, 'MANIFEST_HASH_MISMATCH:' + name)
    require({'s03_output.bin', 's03_output.csv', 'launcher_summary.txt',
             'protected_baseline_before.sha256',
             'protected_baseline_after.sha256'} <= seen, 'INCOMPLETE_ORIGINAL_MANIFEST')
    return len(seen)

def check_csv(data, binary):
    rows = list(struct.iter_unpack('<8I', binary[232:]))
    require(len(rows) >= 50, 'INSUFFICIENT_BINARY_RECORDS')
    f = io.StringIO(data.decode('utf-8', errors='strict'), newline='')
    reader = csv.reader(f)
    require(next(reader, []) == CSV_HEADER, 'CSV_HEADER_MISMATCH')
    n = 0
    for line in reader:
        require(n < len(rows) and len(line) == 8, 'CSV_ROW_COUNT_OR_WIDTH')
        require(all(re.fullmatch(r'0|[1-9][0-9]*', x or '') for x in line),
                'CSV_NONINTEGER_OR_NONCANONICAL')
        require(tuple(map(int, line)) == rows[n], 'CSV_BINARY_MISMATCH_AT_' + str(n + 1))
        n += 1
    require(n == len(rows), 'CSV_BINARY_ROW_COUNT_MISMATCH')
    return n

def operations(result):
    plan = result['trace_plan']
    require(plan.get('schema_version') == 2 and plan.get('scenario') == 'S03H4'
            and plan.get('profile') in ('MINIMAL', 'TEST') and
            plan.get('target') == 'DDB1', 'UNSUPPORTED_ACTIVE_SCOPE')
    required = ['ddb1.' + x['signal'] for x in plan['targets']]
    require(len(required) == len(set(required)) and required and
            all(x['source'] == 'DDB1' and x['signal'] in
                ('SentinelScalarA', 'SentinelScalarB', 'SentinelVector', 'Counter', 'Time')
                for x in plan['targets']) and
            result['required_pairs'] == required, 'UNSUPPORTED_TARGETS_OR_PAIRS')
    if result['operation'] == 'per_signal':
        op = result.get('per_signal_operations')
        require(type(op) is dict and set(op) == {x['signal'] for x in plan['targets']},
                'MISSING_OPERATION_MAP')
        mapping = {name: ALLOWED.get(value) for name, value in op.items()}
        require(all(items and items <= FEATURES for items in mapping.values()),
                'UNSUPPORTED_PER_SIGNAL_OPERATION')
    else:
        one = ALLOWED.get(result['operation'])
        require(one is not None, 'UNSUPPORTED_SINGLE_OPERATION')
        mapping = {x['signal']: one for x in plan['targets']}
    req = {ft: ['ddb1.' + s for s, fs in mapping.items() if ft in fs] for ft in FEATURES}
    require(all(pair.split('.')[1] in BASE for pair in req['force']),
            'FORCE_OUTSIDE_SCALAR_DDB1')
    return plan, req

def check_controller(result, evidence, req):
    plan = result['trace_plan']
    ident = file_hash(json.dumps(plan, sort_keys=True, separators=(',', ':')).encode())
    require(result.get('trace_plan_id') == ident and result.get('i10_schema_version') == 1,
            'PLAN_ID_OR_SCHEMA')
    required = result['required_pairs']
    discovered = result.get('discovered_signals') or {}
    require(set(discovered) == set(required) and
            len({v['id'] for v in discovered.values()}) == len(required) and
            all(v['name'].endswith('.' + k.split('.')[1]) for k,v in discovered.items()),
            'DISCOVERY_INCOMPLETE')
    is_force = bool(req['force'])
    expected_status = 'FORCE_EFFECT_DEMONSTRATED_ONLY' if is_force else 'FUNCTIONAL_PASS_ONLY'
    require(result.get('overall_status') == expected_status and not result.get('reason')
            and not result.get('value_failures'), 'CONTROLLER_NOT_SUCCESSFUL')
    trace = result.get('trace_result') or {}
    if req['trace']:
        require(result.get('trace_status') == ('FORCE_TRACE_OBSERVED_ONLY' if is_force else
                'FUNCTIONAL_PASS_ONLY') and
                trace.get('status') == result['trace_status'] and not trace.get('reason'),
                'TRACE_NOT_VERIFIED')
        if is_force:
            require(set(trace.get('counts', {})) == set(req['trace']) and
                    all(type(c) is int and c >= 2 for c in trace['counts'].values()) and
                    trace.get('real_time_validated') is False and
                    trace.get('udp_origin_tagged') is False, 'FORCE_TRACE_COUNTS_OR_LIMITS')
        else:
            require(set(trace.get('udp_entries_after_last_ack', {})) == set(req['trace'])
                    and all(type(c) is int and c >= 1 for c in
                            trace['udp_entries_after_last_ack'].values()),
                    'BASELINE_TRACE_POST_ACK_EVIDENCE')
    else:
        require(result.get('trace_status') == 'NOT_REQUESTED', 'UNREQUESTED_TRACE')
    if req['value']:
        exp = 'FORCE_VALUE_OBSERVED_ONLY' if is_force else 'PASS'
        require(result.get('value_status') == exp and
                set(result.get('value_checks', {})) == set(req['value']), 'VALUE_COVERAGE')
        for pair in req['value']:
            vals = result['value_checks'][pair]
            name = pair.split('.')[1]
            if name in BASE:
                if pair in req['force']:
                    target = int(result['force_result']['values_requested'][name])
                    require(vals.get('values') == [target] and
                            vals.get('status') == 'FORCE_VALUE_OBSERVED_ONLY',
                            'VALUE_FORCED_MISMATCH:' + name)
                else:
                    require(vals.get('values') == [BASE[name]] and
                            vals.get('status') == 'PASS', 'VALUE_BASELINE_MISMATCH:' + name)
            else:
                require(vals.get('status') in ('PASS','FORCE_VALUE_OBSERVED_ONLY') and
                        type(vals.get('values')) is list and bool(vals['values']),
                        'DYNAMIC_VALUE_UNVERIFIED:' + name)
    else:
        require(result.get('value_status') == 'NOT_REQUESTED', 'UNREQUESTED_VALUE')
    if req['monitor']:
        mon = result.get('monitor_result') or {}
        expect = 'FORCE_MONITOR_OBSERVED_ONLY' if is_force else 'FUNCTIONAL_PASS_ONLY'
        require(mon.get('status') == expect and not mon.get('reason') and
                mon.get('monitor_ack_count') == len(req['monitor']) and
                mon.get('unmonitor_ack_count') == len(req['monitor']) and
                set(mon.get('samples_by_signal', {})) == set(req['monitor']) and
                all(type(x) is int and x >= 2 for x in mon['samples_by_signal'].values()) and
                mon.get('period_accuracy_validated') is False,
                'MONITOR_NOT_VERIFIED')
    else:
        require(result.get('monitor_result') is None, 'UNREQUESTED_MONITOR')
    if is_force:
        f = result.get('force_result') or {}
        require(f == json_file(evidence, 'h4_i12_force_result.json'),
                'FORCE_RESULT_FILES_DISAGREE')
        requested = {}
        for pair in req['force']:
            name = pair.split('.')[1]
            v = f.get('values_requested', {}).get(name)
            require(type(v) is str and re.fullmatch(r'0|[1-9][0-9]{0,9}', v or '')
                    and int(v) <= 0xffffffff and int(v) != BASE[name],
                    'INVALID_FORCE_NUMERIC_VALUE:' + name)
            requested[name] = int(v)
        require(set(f['values_requested']) == set(requested) and
                f.get('status') == expected_status and not f.get('failures') and
                f.get('force_acks') == req['force'] and
                f.get('unforce_acks') == req['force'][::-1] and
                f.get('restoration_verified') is True and
                f.get('restoration_status') == 'VERIFIED',
                'FORCE_ACK_OR_RESTORATION_INVALID')
        closeout = f.get('private_session_closeout') or {}
        require(closeout.get('status') == 'CLEAN' and
                closeout.get('ports_clear') is True and
                closeout.get('remaining_pids') == [], 'FORCE_CLOSEOUT_UNVERIFIED')
        ownership = f.get('tcp_service_ownership') or {}
        # R4.2-B: preserve status/scope agreement; never accept an unverified
        # wildcard claim or substitute an ownership claim for observed FORCE data.
        allowed_ownership = {
            ('OWNED_LOOPBACK_TCP_ESTABLISHED', '127.0.0.1:8080'),
            ('OWNED_WILDCARD_TCP_LOCAL_PEER_ESTABLISHED', '0.0.0.0:8080'),
        }
        require((ownership.get('status'), ownership.get('listener_scope')) in allowed_ownership,
                'FORCE_TCP_OWNERSHIP')
        for pair in req['force']:
            name = pair.split('.')[1]
            b,v = BASE[name],requested[name]
            for key, end in [('observed_during_force',v),('observed_after_unforce',b)]:
                seq = f.get(key,{}).get(pair)
                require(type(seq) is list and len(seq) >= 2 and
                        seq[-2:] == [[end],[end]] and
                        all(type(row) is list and len(row) == 1 and
                            type(row[0]) is int and row[0] in (b,v) for row in seq),
                        'FORCE_VALUE_OR_RESTORE_NOT_OBSERVED:' + pair)
        if req['trace']:
            require(f.get('trace_observation') == trace, 'FORCE_TRACE_DISAGREEMENT')
        if req['monitor']:
            require(f.get('monitor_observation') == result['monitor_result'],
                    'FORCE_MONITOR_DISAGREEMENT')
        if req['value']:
            require(f.get('value_observation') == result['value_checks'],
                    'FORCE_VALUE_DISAGREEMENT')
        return requested, closeout
    closeout = result.get('private_session_closeout') or {}
    require(closeout.get('status') == 'CLEAN' and closeout.get('ports_clear') is True and
            closeout.get('remaining_pids') == [], 'NONFORCE_CLOSEOUT_UNVERIFIED')
    return {}, closeout


def check_event_logs(evidence, req, forced):
    """Correlate independent controller text logs with asserted outcomes.
    Do not use timestamps as thread-level or same-cycle proof.
    """
    for name in ('student_trace.log', 'verbose_view.log'):
        data = raw(evidence, name, 4 * 1024 * 1024).decode('utf-8', 'strict')
        events = [line.split('[DEBUG] ', 1)[1] for line in data.splitlines()
                  if '[DEBUG] ' in line]
        for pair in req['force']:
            value = forced[pair.split('.')[1]]
            for line in ('FORCE ACK ' + pair + ' (effect not yet verified)',
                         'FORCE EFFECT VERIFIED ' + pair + '=' + str(value),
                         'UNFORCE ACK ' + pair + ' (restoration not yet verified)',
                         'UNFORCE RESTORATION VERIFIED ' + pair):
                require(events.count(line) == 1, 'FORCE_LOG_COVERAGE:' + name)
        for pair in req['trace']:
            for line in ('TRACE ACK ' + pair, 'TRACE OFF ACK ' + pair):
                require(events.count(line) == 1, 'TRACE_LOG_COVERAGE:' + name)
        for pair in req['monitor']:
            require(sum(x.startswith('MONITOR ACK ' + pair + ' period=') for x in events) == 1
                    and events.count('UNMONITOR ACK ' + pair) == 1,
                    'MONITOR_LOG_COVERAGE:' + name)
        for pair in req['value']:
            require(sum(x.startswith('VALUE ' + pair + '=') for x in events) == 1,
                    'VALUE_LOG_COVERAGE:' + name)
        if req['trace'] and req['monitor']:
            trace_off = [i for i,x in enumerate(events) if x.startswith('TRACE OFF ACK ')]
            monitor_start = [i for i,x in enumerate(events) if x.startswith('MONITOR ACK ')]
            require(trace_off and monitor_start and max(trace_off) < min(monitor_start),
                    'TRACE_MONITOR_PHASE_ORDER')
        require(any(x.startswith('I12 PRIVATE CLOSEOUT: CLEAN') for x in events),
                'NO_CLEAN_CLOSEOUT_IN_LOG:' + name)


EXPECTED_SIGNALS = (
    ('Counter', 1), ('Time', 1), ('State1_Thread1_CycleTime', 1),
    ('SentinelScalarA', 1), ('SentinelScalarB', 1), ('SentinelVector', 3),
)
VECTOR = (16909060, 286397204, 555885348)

def active_binary(data, requested):
    """Validate every H4 record; never call historical parse_s03_binary."""
    require(type(data) is bytes and len(data) >= 232 and
            (len(data) - 232) % 32 == 0, 'ACTIVE_BINARY_HEADER_OR_ALIGNMENT')
    count = struct.unpack_from('<I', data, 0)[0]
    require(count == len(EXPECTED_SIGNALS), 'ACTIVE_SIGNAL_COUNT')
    offset = 4
    for name, elements in EXPECTED_SIGNALS:
        kind = data[offset:offset+2]
        raw_name = data[offset+2:offset+34]
        nel = struct.unpack_from('<I', data, offset+34)[0]
        visible, sep, padding = raw_name.partition(b'\x00')
        require(kind.hex() == '0408' and visible == name.encode('ascii')
                and nel == elements and sep == b'\x00'
                and padding == b'\x00'*len(padding),
                'ACTIVE_HEADER_MISMATCH:' + name)
        offset += 38
    require(offset == 232, 'ACTIVE_HEADER_LENGTH')
    rows = list(struct.iter_unpack('<8I', data[232:]))
    require(len(rows) >= 50, 'ACTIVE_TOO_FEW_RECORDS')
    require(all(row[0] == i+1 for i, row in enumerate(rows)), 'ACTIVE_COUNTER_SEQUENCE')
    require(all(rows[i][1] >= rows[i-1][1] for i in range(1,len(rows))),
            'ACTIVE_TIME_REGRESSION')
    require(any(row[2] > 0 for row in rows), 'ACTIVE_CYCLETIME_ALL_ZERO')
    require(all(row[5:] == VECTOR for row in rows), 'ACTIVE_VECTOR_CHANGED')
    require(set(requested) <= set(BASE), 'ACTIVE_FORBIDDEN_FORCE_TARGET')
    phases = {}
    for index, name in ((3,'SentinelScalarA'),(4,'SentinelScalarB')):
        values = [row[index] for row in rows]
        baseline = BASE[name]
        if name not in requested:
            require(all(x == baseline for x in values),
                    'ACTIVE_UNREQUESTED_SCALAR_CHANGED:' + name)
            continue
        target = requested[name]
        require(type(target) is int and 0 <= target <= 0xffffffff and target != baseline,
                'ACTIVE_INVALID_FORCE:' + name)
        require(all(x in (baseline,target) for x in values),
                'ACTIVE_UNEXPECTED_SCALAR_VALUE:' + name)
        hits = [i for i,x in enumerate(values) if x == target]
        require(bool(hits), 'ACTIVE_FORCE_ABSENT_FROM_FILE:' + name)
        lo,hi = hits[0],hits[-1]
        require(lo >= 1 and hi < len(values)-1 and len(hits) == hi-lo+1,
                'ACTIVE_MISSING_BASELINE_OR_NONCONTIGUOUS_FORCE:' + name)
        require(all(x == baseline for x in values[:lo]) and
                all(x == target for x in values[lo:hi+1]) and
                all(x == baseline for x in values[hi+1:]),
                'ACTIVE_FORCE_RESTORATION_PATTERN:' + name)
        phases[name] = {'before':[1,lo], 'during':[lo+1,hi+1],
                        'after':[hi+2,len(values)], 'baseline':baseline,
                        'forced':target,'forced_samples':len(hits)}
    if len(phases) == 2:
        a,b=phases['SentinelScalarA']['during'],phases['SentinelScalarB']['during']
        require(a[0] <= b[0] <= b[1] <= a[1], 'ACTIVE_FORCE_ORDER')
    return {'records':len(rows),'force_phases':phases,
            'counter_sequence':'PASS','time_monotonicity':'PASS',
            'cycle_time_nonzero':'PASS','sentinel_vector':'PASS',
            'structure_and_layout':'PASS', 'scalar_transitions':'PASS'}


def audit_session(evidence_dir, runs_root=None):
    evidence = Path(evidence_dir).absolute()
    result = json_file(evidence, 'h4_i10_result.json')
    plan, req = operations(result)
    forced, closeout = check_controller(result, evidence, req)
    check_event_logs(evidence, req, forced)
    recorded = result.get('original_h4_evidence', {}).get('run_dir')
    # Legacy field is a run locator only; never use its validation verdict.
    require(type(recorded) is str and Path(recorded).is_absolute(),
            'ACTIVE_RUN_DIR_NOT_RECORDED')
    run = Path(recorded)
    require(run.is_dir() and not run.is_symlink() and
            run.name.endswith('_S03H4_' + plan['profile'] + '_launcher'),
            'ACTIVE_INVALID_RUN_DIRECTORY')
    if runs_root is not None:
        require(run.parent == Path(runs_root), 'ACTIVE_RUN_OUTSIDE_PINNED_ROOT')
    manifest_count = check_manifest(run)
    summary = kv_file(run, 'launcher_summary.txt')
    require(summary.get('RUN_DIR') == recorded and
            summary.get('SCENARIO') == 'S03H4' and
            summary.get('MODE') == plan['profile'] and
            summary.get('DURATION') == str(plan['duration_s']),
            'ACTIVE_LAUNCHER_PLAN_MISMATCH')
    for key in RUNTIME_REQUIRED:
        require(summary.get(key) == 'PASS', 'ACTIVE_RUNTIME_INVARIANT_FAILED:' + key)
    require(raw(run,'protected_baseline_before.sha256') ==
            raw(run,'protected_baseline_after.sha256'),
            'ACTIVE_PROTECTED_BASELINE_CHANGED')
    binary = raw(run,'s03_output.bin')
    csv_rows = check_csv(raw(run,'s03_output.csv'),binary)
    binary_result = active_binary(binary,forced)
    require(binary_result['records'] == csv_rows,'ACTIVE_CSV_RECORD_MISMATCH')
    return {
        'verdict':'H4_ACTIVE_PASS',
        'schema':'H4_ACTIVE_SINGLE_VERDICT_V2',
        'scope':'S03H4_DDB1_ONLY',
        'validation':{'functional':'PASS','semantic':'PASS','data_integrity':'PASS',
                      'closeout':'PASS'},
        'binary':binary_result,
        'requested_features':{name:bool(req[name]) for name in sorted(FEATURES)},
        'force_values_verified_in_file':forced,
        'csv_equals_binary':True,
        'manifest_files_verified':manifest_count,
        'rt_qualification':'OUT_OF_SCOPE_NOT_VALIDATED',
        'same_cycle':'NOT_VERIFIED',
        'history_excluded_from_authoritative_verdict':True,
        'note':'Single authoritative ACTIVE verdict; the reference R13 launcher remains unchanged'
    }

def evaluate(evidence_dir, runs_root=None):
    try:
        return audit_session(evidence_dir,runs_root),0
    except (Rejected,KeyError,ValueError,TypeError,OSError,
            UnicodeError,json.JSONDecodeError,csv.Error,struct.error,StopIteration) as exc:
        return {'verdict':'H4_ACTIVE_FAIL',
                'schema':'H4_ACTIVE_SINGLE_VERDICT_V2',
                'reason':str(exc),
                'rt_qualification':'OUT_OF_SCOPE_NOT_VALIDATED'},1

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence-dir',type=Path,required=True)
    args=ap.parse_args()
    report,rc=evaluate(args.evidence_dir)
    print(json.dumps(report,indent=2,sort_keys=True,ensure_ascii=False))
    return rc

if __name__=='__main__':sys.exit(main())
