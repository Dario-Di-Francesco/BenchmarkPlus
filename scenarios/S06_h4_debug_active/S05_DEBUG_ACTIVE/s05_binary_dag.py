"""Additional S05 binary semantics: authenticated DAG plus bounded Counter evidence.

The unchanged original validator remains authoritative for baseline and functional
checks. This is an exploratory, phase-aware compatibility assessment, not exact
intra-cycle reconstruction, native protocol certification or RT qualification.
"""
import hashlib
import math
from pathlib import Path
import struct

from s05_active_bridge import _read_value, resolve_discovery
from s05_dag_oracle import build_phase_catalog
from s05_debug_active_session import ActiveError, exact_float64_decimal

COUNTER_KEY = ('DDB_0', 'Counter')
COUNTER_NAME = 'HelloWorldApp.Data.DDB_0.Counter'
SCHEMA = 'S05_FORCE_COUNTER_JOURNAL_1'


def counter_binding(chunks, ids, profile=None):
    """A read-only auxiliary probe, even when Counter is not selected by student."""
    if COUNTER_KEY in ids:
        binding = ids[COUNTER_KEY]
    else:
        row = dict(signal='Counter', source='DDB_0', type='uint32', elements=1,
                   canonical_candidate=COUNTER_NAME)
        binding = resolve_discovery(chunks, {'selected': [row], 'profile': profile})[COUNTER_KEY]
        if binding[1] in {v[1] for v in ids.values()}:
            raise ActiveError('Counter probe ID overlaps selected signal')
    if binding[0] != COUNTER_NAME or type(binding[1]) is not int or binding[1] < 0:
        raise ActiveError('Invalid authenticated Counter probe binding')
    return binding


class ForceCycleJournal:
    """Use the same paced TCP transport; no socket or mutation of our own."""
    def __init__(self, plan, binding):
        self.data = dict(schema=SCHEMA, scenario=plan['scenario'],
                         plan_sha256=plan['plan_sha256'], config_sha256=plan['archived_config_sha256'],
                         counter=dict(canonical=binding[0], id=binding[1]), events=[], errors=[])
        self.last = 0
        self.pending = None

    @property
    def usable(self):
        return not self.data['errors'] and self.pending is None

    def invalidate(self, reason):
        self.data['errors'].append(str(reason))

    def _counter(self, wire):
        value = _read_value(wire, self.data['counter']['canonical'], 'uint32')
        if type(value) is not int or not 1 <= value <= 0xffffffff or value < self.last:
            raise ActiveError('Counter probe is zero, invalid, regressed or wrapped')
        self.last = value
        return value

    def before(self, wire, kind, name):
        if not self.usable:
            raise ActiveError('Counter journal is incomplete')
        try:
            value = self._counter(wire)
            row = dict(kind=kind, signal=name, before_counter=value, after_counter=None, ack=False)
            self.data['events'].append(row)
            self.pending = row
        except Exception as exc:
            self.invalidate('Before '+kind+' '+name+': '+str(exc))
            raise

    def after(self, wire, kind, name):
        if self.pending is None or (self.pending['kind'],self.pending['signal']) != (kind,name):
            self.invalidate('Unexpected command ACK for Counter journal')
            raise ActiveError('Counter journal command order mismatch')
        self.pending['ack'] = True  # caller has checked the exact native ACK
        try:
            self.pending['after_counter'] = self._counter(wire)
            self.pending = None
        except Exception as exc:
            self.invalidate('After '+kind+' '+name+': '+str(exc))
            raise

    def evidence(self):
        return self.data


def _require(test, reason):
    if not test:
        raise ValueError(reason)


def _windows(plan, oracle, journal, control, sample_count):
    _require(isinstance(journal, dict) and journal.get('schema') == SCHEMA and
             journal.get('scenario') == plan['scenario'] and
             journal.get('plan_sha256') == plan['plan_sha256'] and
             journal.get('config_sha256') == plan['archived_config_sha256'] and
             journal.get('errors') == [], 'Missing or incomplete authenticated Counter journal')
    binding = journal.get('counter', {})
    _require(binding.get('canonical') == COUNTER_NAME and type(binding.get('id')) is int and binding['id'] >= 0,
             'Invalid Counter journal binding')
    names = [r['signal'] for r in plan['selected'] if r['signal'] in plan['force_values']]
    order = [('FORCE', n) for n in names] + [('UNFORCE', n) for n in reversed(names)]
    events = journal.get('events')
    _require(isinstance(events, list) and len(events) == len(order), 'Incomplete mutation brackets')
    _require(isinstance(control, dict) and control.get('scenario') == plan['scenario'] and
             control.get('plan_sha256') == plan['plan_sha256'] and control.get('complete_observation') is True and
             control.get('errors') == [], 'Incomplete controller or restoration evidence')
    ack_order = [(e['event'].removesuffix('_ACK'),e['signal']) for e in control.get('events', [])
                 if e.get('event') in ('FORCE_ACK','UNFORCE_ACK')]
    _require(ack_order == order, 'Mutation ACK order differs from plan')
    targets = control.get('force_targets', {})
    _require(set(targets) == set(names), 'Incomplete FORCE target evidence')
    for name in names:
        r = targets[name]; expected = oracle['signals'][name]
        _require(r.get('source') == expected['source'] and r.get('baseline') == expected['baseline'] and
                 r.get('requested') == plan['force_values'][name] and r.get('force_ack') is True and
                 r.get('unforce_ack') is True and r.get('force_value_matches') is True and
                 r.get('restored_value_matches') is True and
                 r.get('observed_after_force') == exact_float64_decimal(plan['force_values'][name]) and
                 r.get('observed_after_unforce') == expected['baseline'], 'FORCE/readback/restore evidence mismatch: '+name)
    windows = {n: {} for n in names}
    previous = 0
    for row, (kind, name) in zip(events, order):
        b, a = row.get('before_counter'), row.get('after_counter')
        _require(row.get('kind') == kind and row.get('signal') == name and row.get('ack') is True and
                 type(b) is int and type(a) is int and 1 <= b <= a <= sample_count and b >= previous,
                 'Invalid or uncorrelated mutation bracket: '+kind+' '+name)
        previous = a
        windows[name][kind] = (b,a)
    return windows


def _allowed(counter, rows, windows, overrides):
    """Conservative per-signal possibilities inside measured transition cycles.

    A command can affect different brokers within the same cycle. The writer is
    last in the verified single thread; a cycle strictly between the bracket
    boundaries has a known stable override set. For a boundary cycle we use the
    union of possible ancestor/direct values, NOT arbitrary observed values.
    Cross-signal intra-cycle ordering is intentionally not certified.
    """
    values = {}
    for name, row in rows.items():  # authenticated generator topological order
        inherited = frozenset((row['baseline'],)) if row['parent'] is None else values[row['parent']]
        if name not in windows:
            values[name] = inherited
            continue
        fb, fa = windows[name]['FORCE']; ub, ua = windows[name]['UNFORCE']
        if counter < fb or counter > ua:
            values[name] = inherited
        elif fa < counter < ub:
            values[name] = frozenset((overrides[name],))
        else:
            values[name] = inherited | frozenset((overrides[name],))
    return values


def validate_dynamic(s05, plan, catalog, binary, original, journal, control, expected_sha256):
    """Read an already finalized binary. Preserve original report byte-for-byte.

    No PASS if functional checks failed or event correlation is unavailable.
    Every float64 is checked; bounded ambiguous cells have a distinct status.
    """
    report = dict(schema='S05_DYNAMIC_BINARY_SEMANTICS_1', scenario=plan['scenario'],
                  plan_sha256=plan['plan_sha256'], config_sha256=plan['archived_config_sha256'],
                  original_semantic_status=original.get('SEMANTIC_BINARY_STATUS','NOT_DEMONSTRATED'),
                  DYNAMIC_SEMANTIC_BINARY_STATUS='NOT_DEMONSTRATED',
                  exact_intra_cycle_order='NOT_DEMONSTRATED', rt_qualified=False, official_active_pass=False,
                  first_error=None, checked_records=0, checked_float_values=0, ambiguous_float_values=0,
                  transition_records=0, stable_baseline_records=0, stable_all_forced_records=0,
                  stable_restored_records=0)
    if not plan['force_values']:
        report['DYNAMIC_SEMANTIC_BINARY_STATUS']='NOT_APPLICABLE_NO_FORCE'
        return report
    try:
        _require(original.get('FUNCTIONAL_BINARY_STATUS') == 'PASS' and original.get('SCENARIO') == plan['scenario'] and
                 all(original.get(k) == 'PASS' for k in ('HEADER_STATUS','RECORD_LAYOUT_STATUS','COUNTER_STATUS','TIME_STATUS','CYCLE_TIME_STATUS')),
                 'Original functional validation is not PASS')
        from validate_s05_binary import TYPE, HEADER_SIGNAL_BYTES
        _, oracle = build_phase_catalog(s05, plan, catalog)
        signals = s05.verify(plan['scenario'])['writer_signals']
        rows = oracle['signals']; writer_names = [r['name'] for r in signals[3:]]
        _require(set(writer_names) == set(rows), 'Writer DAG coverage mismatch')
        record = struct.Struct('<'+''.join(TYPE[r['type']][1] for r in signals))
        count = original.get('COMPLETE_SAMPLE_COUNT')
        _require(type(count) is int and 2 <= count < 2**32, 'Invalid sample count (Counter wrap unsupported)')
        windows = _windows(plan, oracle, journal, control, count)
        overrides = {n:exact_float64_decimal(v) for n,v in plan['force_values'].items()}
        boundaries = {1}; delta = {}
        for w in windows.values():
            for b,a in w.values():
                boundaries.update((b,a+1))
                delta[b] = delta.get(b,0)+1
                delta[a+1] = delta.get(a+1,0)-1
        first = min(w['FORCE'][0] for w in windows.values())
        all_active = max(w['FORCE'][1] for w in windows.values())
        first_restore = min(w['UNFORCE'][0] for w in windows.values())
        last_restore = max(w['UNFORCE'][1] for w in windows.values())
        header = struct.pack('<I',len(signals)) + b''.join(struct.pack('<H32sI', TYPE[r['type']][0],r['name'].encode('ascii'),1) for r in signals)
        _require(len(header) == 4+HEADER_SIGNAL_BYTES*len(signals) and
                 original.get('EXPECTED_HEADER_BYTES') == len(header) and original.get('EXPECTED_RECORD_BYTES') == record.size and
                 original.get('EXPECTED_SIGNAL_COUNT') == len(signals), 'Original binary schema mismatch')
        path = Path(binary)
        size = len(header)+count*record.size
        _require(not path.is_symlink() and path.is_file() and path.stat().st_size == size and original.get('FILE_SIZE_BYTES') == size,
                 'Binary identity/layout changed')
        digest = hashlib.sha256(); mismatch_count = 0; allowed = None; transitions = 0
        with path.open('rb') as fp:
            raw = fp.read(len(header)); digest.update(raw)
            _require(raw == header, 'Binary header changed')
            for index in range(count):
                raw = fp.read(record.size); digest.update(raw)
                _require(len(raw) == record.size, 'Short binary record')
                values = record.unpack(raw); counter = values[0]
                _require(counter == index+1, 'Binary Counter changed or wrapped')
                if counter in boundaries:
                    transitions += delta.get(counter,0)
                    candidates = _allowed(counter, rows, windows, overrides)
                    allowed = [candidates[n] for n in writer_names]
                if counter < first: report['stable_baseline_records'] += 1
                elif all_active < counter < first_restore: report['stable_all_forced_records'] += 1
                elif counter > last_restore: report['stable_restored_records'] += 1
                if transitions:
                    report['transition_records'] += 1
                for j,(observed, possibilities) in enumerate(zip(values[3:], allowed)):
                    report['checked_float_values'] += 1
                    if len(possibilities)>1: report['ambiguous_float_values'] += 1
                    if not math.isfinite(observed) or observed not in possibilities:
                        mismatch_count += 1
                        if report['first_error'] is None:
                            report['first_error'] = dict(code='DAG_BINARY_VALUE_MISMATCH', signal=writer_names[j],
                                counter=counter, record_index=index, byte_offset=len(header)+index*record.size+12+8*j,
                                expected=sorted(possibilities), observed=observed if math.isfinite(observed) else str(observed))
                report['checked_records'] += 1
            _require(not fp.read(1), 'Unexpected binary trailing bytes')
        _require(digest.hexdigest() == expected_sha256, 'Binary SHA-256 differs from finalized native manifest')
        report['binary_sha256']=digest.hexdigest(); report['mismatch_count']=mismatch_count
        report['mutation_windows']={n:{k:list(v) for k,v in w.items()} for n,w in windows.items()}
        if mismatch_count:
            report['DYNAMIC_SEMANTIC_BINARY_STATUS']='FAIL'
        elif not all(report[k]>0 for k in ('stable_baseline_records','stable_all_forced_records','stable_restored_records')):
            report['reason']='Missing stable baseline, all-forced or restored record coverage'
        else:
            report['DYNAMIC_SEMANTIC_BINARY_STATUS']='PASS_BOUNDED_TRANSITIONS' if report['transition_records'] else 'PASS'
    except (ValueError, KeyError, TypeError, AttributeError, OSError, struct.error, ActiveError) as exc:
        report['reason']=str(exc)
    return report
