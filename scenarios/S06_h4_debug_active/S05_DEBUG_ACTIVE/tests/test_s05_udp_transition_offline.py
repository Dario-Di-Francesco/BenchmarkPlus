"""Synthetic UDP/TCP regression tests. No sockets or native processes."""
import json
from pathlib import Path
import queue
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import s05
import s05_active_runtime as rt
import s05_exact33_native as native
import s05_general_run as general
from s05_dag_oracle import build_phase_catalog
from s05_debug_active_session import ActiveError
from s05_h4_selection import make_s05_plan, scenario_catalog
from test_s05_dag_oracle_offline import frame, PARAMS
from test_s05_r0739_exact33_experiment import FakeWire


class FakeDatagrams:
    """Queue-backed fake recvfrom with actual concurrent consumer, no sockets."""
    def __init__(self):
        self.queue = queue.Queue()
        self.receivers = set()
    def push(self, packet, sender=('127.0.0.1', 35063)):
        self.queue.put((packet, sender))
    def recvfrom(self, _):
        self.receivers.add(threading.get_ident())
        try:
            return self.queue.get(timeout=.006)
        except queue.Empty:
            raise socket.timeout()


def wait_for(predicate, timeout=1):
    end = time.monotonic()+timeout
    while not predicate():
        if time.monotonic() >= end:
            raise AssertionError('Synthetic receiver state not reached')
        time.sleep(.001)


class UDPTransitionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        ctx = patch.object(s05, 'SCENARIOS', self.tmp/'scenarios'); ctx.start(); self.addCleanup(ctx.stop)
        _, folder, _ = s05.generate(PARAMS)
        self.cat = scenario_catalog(s05, folder.name, 'MINIMAL')
        self.sock = FakeDatagrams()
        self.stop_feed = threading.Event()
        self.feeder = None
        self.rx = None
        # Fast synthetic clocks; actual policy values separately checked.
        for key,val in [('UDP_QUIET_S',.035),('UDP_DRAIN_MAX_S',.30)]:
            ctx=patch.object(rt,key,val);ctx.start();self.addCleanup(ctx.stop)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        self.stop_feed.set()
        if self.feeder is not None:
            self.feeder.join(timeout=1)
        if self.rx is not None:
            try: self.rx.close()
            except ActiveError: pass

    def create(self, ops=None, forces=None):
        if ops is None:
            # Exact second trial's selection: all 42 float64 targets forced,
            # all 45 TRACE, only 42 MONITOR. The earlier 29-target plan is
            # also tested separately below to preserve propagation coverage.
            ops={n:('trace_value_monitor_force' if n.startswith(('R_','S_')) else 'combined') for n in self.cat['signals']}
            forces={n:'2' for n,v in ops.items() if v=='trace_value_monitor_force'}
        self.plan=make_s05_plan(self.cat,{n:(self.cat['signals'][n]['data_source'],) for n in ops},ops,forces,250)
        self.sets=general._features(self.plan)
        self.phase,_=build_phase_catalog(s05,self.plan,self.cat)
        # Runtime IDs from the reported mapping for the three timing signals;
        # assign all remaining IDs uniquely for these synthetic frames.
        timer_ids={'Counter':6,'Time':7,'State1_Thread1_CycleTime':44}
        available=iter(i for i in range(45) if i not in timer_ids.values())
        self.ids={}
        for r in self.plan['selected']:
            n=r['signal'];sid=timer_ids[n] if n in timer_ids else next(available)
            self.ids[(r['source'],n)]=(r['canonical_candidate'],sid)
        self.values={n:(r['expected'] if r['expected'] is not None else 10) for n,r in self.phase['signals'].items()}
        self.rx=rt.ContinuousSequentialUDP(self.sock,self.plan,self.phase,{k:v[1] for k,v in self.ids.items()},
                  {k:self.plan['force_values'][k[1]] for k in self.sets['force']}, self.sets['trace'],self.sets['monitor'],self.tmp)

    def packet(self, keys, values=None):
        return frame({k:self.ids[k][1] for k in sorted(keys)},self.values if values is None else values)

    def observe_one(self, phase, *, packet=None):
        """Push only after the all-enable-ACK observation window opens."""
        if packet is None:packet=self.packet(self.sets[phase.lower()])
        t=threading.Thread(target=lambda:(wait_for(lambda:self.rx.state=='OBSERVING'),self.sock.push(packet)))
        t.start()
        try:return self.rx.observe(phase,time.monotonic()+3)
        finally:t.join(1)

    def complete_phase(self, phase):
        self.rx.start_phase(phase)
        self.assertTrue(self.observe_one(phase))
        self.rx.begin_disable(phase)
        self.rx.finish_phase(phase,time.monotonic()+2)

    def feed_observations(self, *, monitor_bad=None, flood=False):
        sent=set()
        def feed():
            while not self.stop_feed.wait(.001):
                phase,state=self.rx.phase,self.rx.state
                if state=='OBSERVING' and phase not in sent:
                    sent.add(phase)
                    packet=monitor_bad if phase=='MONITOR' and monitor_bad is not None else self.packet(self.sets[phase.lower()])
                    self.sock.push(packet)
                if flood and phase=='TRACE' and state=='DRAINING':
                    self.sock.push(self.packet(self.sets['trace']))
        self.feeder=threading.Thread(target=feed,daemon=True);self.feeder.start()

    def run_protocol(self, *, monitor_bad=None, residual=None, flood=False, fail_at=None):
        self.feed_observations(monitor_bad=monitor_bad,flood=flood)
        wire=FakeWire(self.plan,self.cat,fail_at=fail_at)
        def event(kind, fields):
            if kind=='TRACE_OFF_ACK' and fields['signal']=='Counter' and residual is not None:
                self.sock.push(residual)
            if kind=='trace_disabled' and residual is not None:
                self.sock.push(residual)  # after final ACK, before quiet
        def forbidden(*_):raise AssertionError('Legacy phase reader must not be used')
        try:
            res=native.experiment_protocol(self.plan,self.cat,wire,self.ids,lambda:True,forbidden,lambda:None,
                            time.monotonic()+5,event_sink=event,matrix_mode=True,phase_reporting=True,continuous=self.rx)
        finally:
            self.stop_feed.set();self.feeder.join(1)
        return res,wire

    def capture(self):
        return [json.loads(row) for row in (self.tmp/'udp_received.jsonl').read_text().splitlines()]

    def test_42_force_reproduction_residual_counter_time_retained(self):
        self.create();residual=self.packet(self.sets['trace'])
        # The exact reported failure class: old monitor-only decoder rejects
        # a valid previous-phase packet with IDs 6 and 7.
        with self.assertRaisesRegex(ActiveError,'unselected signal ID'):
            from s05_h4_udp import decode_s05_udp
            keys=self.sets['monitor'];ids={k:self.ids[k][1] for k in keys}
            decode_s05_udp(residual,ids,self.phase,dict(self.plan,selected=[r for r in self.plan['selected'] if (r['source'],r['signal']) in keys]))
        res,wire=self.run_protocol(residual=residual)
        self.assertTrue(res['complete_observation'],res['errors']);self.assertTrue(general.requested_observations_ok(res,self.sets))
        self.assertEqual(res['restored_count'],42);self.assertEqual(res['force_ack_count'],42);self.assertFalse(wire.current)
        ev=res['continuous_udp'];self.assertEqual(len(ev['phases']['TRACE']['seen']),45);self.assertEqual(len(ev['phases']['MONITOR']['seen']),42)
        self.assertEqual(ev['phases']['TRACE']['residual_frames'],2);self.assertEqual(ev['phases']['MONITOR']['observed_frames'],1)
        self.assertEqual([r['phase'] for r in ev['transitions']],['TRACE','MONITOR']);self.assertTrue(ev['receiver_joined'])
        self.assertEqual(len(self.sock.receivers),1)
        rows=self.capture();self.assertEqual(sum(r['state'] in ('DISABLING','DRAINING') and r['packet_hex']==residual.hex() for r in rows),2)
        self.assertEqual(len(rows),ev['frames_received']);self.assertFalse(ev['loss_free_claimed'])
        order=[e['event'] for e in res['events']];self.assertLess(order.index('UDP_TRANSITION_QUIET'),order.index('MONITOR_ATTEMPT'))

    def test_29_force_downstream_propagation_and_transition(self):
        ops={n:('trace_value_monitor_force' if n.startswith('S_') and 7<=int(n[2:])<=35 else 'combined') for n in self.cat['signals']}
        self.create(ops,{n:'222' if n=='S_7' else '2' for n,v in ops.items() if v=='trace_value_monitor_force'})
        self.assertEqual(self.values['S_36'],2)
        res,wire=self.run_protocol(residual=self.packet(self.sets['trace']))
        self.assertTrue(res['complete_observation'],res['errors']);self.assertEqual(res['restored_count'],29);self.assertFalse(wire.current)

    def test_no_residual_and_one_phase(self):
        self.create({'S_36':'trace'});res,wire=self.run_protocol()
        self.assertTrue(res['complete_observation'],res['errors']);self.assertEqual(res['monitor_status'],'NOT_REQUESTED')
        self.assertEqual(res['continuous_udp']['phases']['TRACE']['residual_frames'],0)
        self.assertEqual(len(res['continuous_udp']['transitions']),1)

    def test_monitor_only(self):
        self.create({'S_36':'monitor'});res,wire=self.run_protocol()
        self.assertTrue(res['complete_observation'],res['errors']);self.assertEqual(res['trace_status'],'NOT_REQUESTED')
        self.assertEqual(list(res['continuous_udp']['phases']),['MONITOR'])

    def test_wrong_monitor_value_still_fails_and_restores(self):
        self.create();values=dict(self.values,S_36=999)
        res,wire=self.run_protocol(monitor_bad=self.packet(self.sets['monitor'],values))
        self.assertFalse(res['complete_observation']);self.assertEqual(res['monitor_status'],'UDP_REJECTED');self.assertEqual(res['restored_count'],42)
        self.assertIn('expected=2; observed=999.0',res['continuous_udp']['error']);self.assertFalse(wire.current)
        self.assertEqual(json.loads((self.tmp/'udp_rejected.json').read_text())['phase'],'MONITOR')

    def test_late_trace_only_id_after_monitor_started_fails(self):
        self.create();res,wire=self.run_protocol(monitor_bad=self.packet(self.sets['trace']))
        self.assertFalse(res['complete_observation']);self.assertEqual(res['monitor_status'],'UDP_REJECTED');self.assertEqual(res['restored_count'],42)
        self.assertIn('unselected signal ID',res['continuous_udp']['error']);self.assertFalse(wire.current)

    def test_malformed_residual_stops_before_monitor(self):
        self.create();res,wire=self.run_protocol(residual=b'bad packet')
        self.assertFalse(res['complete_observation']);self.assertEqual(res['trace_status'],'UDP_REJECTED');self.assertEqual(res['monitor_status'],'NOT_ATTEMPTED')
        self.assertEqual(res['restored_count'],42);self.assertFalse(any(c.startswith('MONITOR SIGNAL ') for c in wire.commands));self.assertFalse(wire.current)
        self.assertEqual(json.loads((self.tmp/'udp_rejected.json').read_text())['packet_hex'],b'bad packet'.hex())

    def test_residual_wrong_value_stops_before_monitor(self):
        self.create();res,wire=self.run_protocol(residual=self.packet(self.sets['trace'],dict(self.values,S_36=999)))
        self.assertFalse(res['complete_observation']);self.assertEqual(res['trace_status'],'UDP_REJECTED');self.assertEqual(res['monitor_status'],'NOT_ATTEMPTED')
        self.assertEqual(res['restored_count'],42);self.assertFalse(wire.current)

    def test_continuous_arrivals_timeout_no_monitor_and_restore(self):
        self.create();res,wire=self.run_protocol(flood=True)
        self.assertFalse(res['complete_observation']);self.assertEqual(res['trace_status'],'UDP_TRANSITION_UNVERIFIED');self.assertEqual(res['monitor_status'],'NOT_ATTEMPTED')
        self.assertEqual(res['restored_count'],42);self.assertEqual(res['continuous_udp']['transitions'][0]['status'],'LOCAL_QUIET_NOT_DEMONSTRATED');self.assertFalse(wire.current)

    def test_unknown_id_during_drain_is_rejected(self):
        self.create({'S_36':'trace'});self.rx.start_phase('TRACE');self.assertTrue(self.observe_one('TRACE'));self.rx.begin_disable('TRACE')
        key=next(iter(self.sets['trace']));bad=frame({key:999},self.values);self.sock.push(bad)
        with self.assertRaisesRegex(ActiveError,'unselected signal ID'):self.rx.finish_phase('TRACE',time.monotonic()+2)

    def test_foreign_sender_not_ignored(self):
        self.create({'S_36':'trace'});self.rx.start_phase('TRACE');self.sock.push(self.packet(self.sets['trace']),('192.0.2.1',35063))
        wait_for(lambda:self.rx.error is not None)
        with self.assertRaisesRegex(ActiveError,'Foreign UDP sender'):self.rx.check()

    def test_between_phases_packet_is_not_silently_reassigned(self):
        self.create();self.complete_phase('TRACE');self.sock.push(self.packet(self.sets['trace']))
        wait_for(lambda:self.rx.error is not None)
        with self.assertRaisesRegex(ActiveError,'after verified local quiet'):self.rx.start_phase('MONITOR')
        self.assertEqual(self.rx.rejected['phase'],'BETWEEN_PHASES')

    def test_early_frames_do_not_count_as_observation(self):
        self.create({'S_36':'trace'});self.rx.start_phase('TRACE');self.sock.push(self.packet(self.sets['trace']))
        wait_for(lambda:self.rx.stats['TRACE']['frames']==1)
        self.assertEqual(self.rx.stats['TRACE']['seen'],set());self.assertEqual(self.rx.stats['TRACE']['observed_frames'],0)
        self.assertTrue(self.observe_one('TRACE'));self.rx.begin_disable('TRACE');self.rx.finish_phase('TRACE',time.monotonic()+2);self.rx.close()
        self.assertEqual(len(self.capture()),2)

    def test_evidence_cap_fails_explicitly(self):
        self.create({'S_36':'trace'})
        with patch.object(rt,'UDP_CAPTURE_MAX_BYTES',1):
            res,_=self.run_protocol()
        self.assertFalse(res['complete_observation']);self.assertEqual(res['trace_status'],'UDP_CAPTURE_INCOMPLETE')
        self.assertIn('capacity exceeded',res['continuous_udp']['error']);self.assertTrue((self.tmp/'udp_rejected.json').is_file())

    def test_force_ack_failure_never_starts_receiver(self):
        self.create();res,wire=self.run_protocol(fail_at='S_7')
        self.assertFalse(res['complete_observation']);self.assertEqual(res['continuous_udp']['frames_received'],0)
        self.assertFalse((self.tmp/'udp_received.jsonl').exists());self.assertEqual(set(wire.touch),set(wire.unforced))

    def test_receiver_evidence_failure_does_not_skip_unforce(self):
        self.create();original_close=self.rx.close
        def close_then_fail():
            original_close()
            raise OSError('synthetic evidence close failure')
        with patch.object(self.rx,'close',side_effect=close_then_fail):
            res,wire=self.run_protocol()
        self.assertFalse(res['complete_observation']);self.assertEqual(res['restored_count'],42)
        self.assertFalse(wire.current);self.assertIn('synthetic evidence close failure',' '.join(res['errors']))

    def test_budget_reserves_bounded_drain_only_for_sequential(self):
        self.create();
        with patch.object(rt,'UDP_DRAIN_MAX_S',2.0):
            scope=general.timing(self.plan,PARAMS)
            self.assertEqual(scope['udp_drain_reserve_s'],4.0);self.assertTrue(scope['budget']['feasible'])
            self.create({'Counter':'trace','S_36':'monitor'});scope=general.timing(self.plan,PARAMS)
            self.assertEqual(scope['udp_drain_reserve_s'],0);self.assertEqual(scope['mode'],'SIMULTANEOUS_DISJOINT')
            self.create({'S_36':'value'});scope=general.timing(self.plan,PARAMS)
            self.assertEqual(scope['udp_drain_reserve_s'],0)


if __name__=='__main__':unittest.main()
