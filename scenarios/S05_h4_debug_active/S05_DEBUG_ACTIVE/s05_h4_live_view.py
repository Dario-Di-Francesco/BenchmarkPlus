"""S05 33/30 exploratory output using the H4 StudentView event vocabulary.

One existing H4 transport owns the TCP socket and framing. This wrapper only
paces writes and echoes protocol events; it does not implement another parser,
change signals, or alter a single wire payload. The raw run evidence remains
in active_session.txt and run.log. No official S05 ACTIVE verdict is issued.
"""
import time

# Deliberately well below the native DebugService limit of 100 cmd/s/client.
# The established 30 ms default remains unchanged. The *single* historical
# exact33 experiment explicitly opts into 10 ms for a controlled native trial;
# 10 ms is at the DebugService's observed 100 cmd/s limit, not a safe default.
MIN_COMMAND_GAP_S = 0.030
EXPERIMENTAL_MIN_COMMAND_GAP_S = 0.010


class StudentView:
    """A small S05 adapter to the established H4 debug-event display style."""
    PREFIX = '[S05-H4][DEBUG] '

    def __init__(self, out=None):
        self.out = out

    def show(self, message):
        line = self.PREFIX + str(message)
        if self.out is None:
            print(line, flush=True)
        else:
            self.out(line)

    def event(self, kind, fields):
        label = fields.get('signal')
        if kind == 'FORCE_ACK':
            self.show(f'FORCE ACK {label} (effect not yet verified)')
        elif kind == 'FORCE_EFFECT_VERIFIED':
            self.show(f'FORCE EFFECT VERIFIED {label}={fields["value"]}')
        elif kind == 'FORCE_EFFECT_MISMATCH':
            self.show(f'FORCE EFFECT NOT VERIFIED {label} observed={fields["value"]}')
        elif kind == 'UNFORCE_ACK':
            self.show(f'UNFORCE ACK {label} (restoration not yet verified)')
        elif kind == 'UNFORCE_RESTORATION_VERIFIED':
            self.show(f'UNFORCE RESTORATION VERIFIED {label}={fields["value"]}')
        elif kind == 'RESTORATION_MISMATCH':
            self.show(f'UNFORCE RESTORATION NOT VERIFIED {label}={fields["value"]}')
        elif kind in ('TRACE_ACK','TRACE_OFF_ACK','MONITOR_ACK','UNMONITOR_ACK'):
            extra = f' period={fields["period_ms"]} ms' if 'period_ms' in fields else ''
            self.show(f'{kind.replace("_", " ")} {label}{extra}')
        elif kind in ('TRACE_UDP_PHASE','MONITOR_UDP_PHASE'):
            # A zero-target phase is not an incomplete observation.
            if type(fields.get('count')) is int and fields['count'] == 0 and fields.get('observed') is False:
                self.show(f'{kind.split("_", 1)[0]}: NOT REQUESTED')
            else:
                status = 'OBSERVED' if fields.get('observed') else 'INCOMPLETE'
                self.show(f'{kind.replace("_", " ")} {status} ({fields.get("count", 0)} targets)')
        elif kind == 'UDP_TRANSITION_QUIET':
            self.show(f'{fields["phase"]} UDP transition complete: '
                      f'{fields["residual_frames"]} residual datagrams retained; '
                      f'local quiet after {fields["elapsed_s"]:.3f} s')
        elif kind == 'EXPERIMENT_INTERRUPTED':
            self.show('EXPERIMENT INTERRUPTED: ' + str(fields.get('reason')))
        elif kind == 'FINAL_COUNTS':
            requested = fields.get('force_requested', 30)
            self.show('FINAL EVIDENCE: FORCE {force_ack}/{requested}; effects {forced_values}/{requested}; '
                      'UNFORCE {unforce_ack}/{requested}; restored {restored}/{requested}; '
                      'TRACE={trace}; MONITOR={monitor}'.format(requested=requested, **fields))
        elif kind == 'VALUE_OBSERVED':
            self.show(f'VALUE OBSERVED {label}={fields["value"]}')
        elif kind == 'all_baselines_authenticated':
            self.show(f'VALUE baseline read: {fields.get("count", 0)} authenticated signals')


class PacedH4Wire:
    """Minimum-gap safety envelope around existing H4Transport (not a parser).

    Cleanup also uses this same object, so urgent UNFORCE is never exempt from
    DebugService's rate limit. A native loss of ownership still fails closed in
    the underlying transport and cannot be bypassed here.
    """
    def __init__(self, wire, view, *, clock=None, pause=None, interval=MIN_COMMAND_GAP_S,
                 experimental_exact33=False):
        # All normal S05 clients retain >=30 ms. Only the explicitly sealed
        # historical exact33 experiment can opt into the 10 ms boundary trial.
        floor = EXPERIMENTAL_MIN_COMMAND_GAP_S if experimental_exact33 is True else MIN_COMMAND_GAP_S
        if (type(interval) is not float or not floor <= interval <= 0.1):
            raise ValueError('Invalid private command pacing interval')
        self.wire, self.view = wire, view
        self.capture = wire.capture
        self.clock = clock if clock is not None else time.monotonic
        self.pause = pause if pause is not None else time.sleep
        self.interval = interval
        self.last_send = None

    def sendall(self, payload):
        if not isinstance(payload, bytes) or len(payload) > 512 or not payload.endswith(b'\n') or payload.count(b'\n') != 1:
            raise ValueError('Paced write must contain exactly one bounded H4 command')
        # Validate for printing; underlying H4 transport remains authoritative.
        command = payload[:-1].decode('ascii')
        while self.last_send is not None:
            remaining = self.interval - (self.clock() - self.last_send)
            if remaining <= 1e-9:
                break
            self.pause(remaining)
        # Record the attempted write before requesting it; failures are handled
        # by the existing controller's ambiguous-ACK closeout obligations.
        self.last_send = self.clock()
        self.view.show('TCP -> ' + command)
        self.wire.sendall(payload)

    def line(self):
        line = self.wire.line()
        if line.startswith('OK ') or line.startswith('ERR') or line.startswith('ERROR'):
            self.view.show('TCP <- ' + line[:160])
        elif line.startswith('{'):
            # The existing S05 typed parser authenticates the actual JSON.
            self.view.show('TCP <- typed VALUE payload (validated by S05 controller)')
        else:
            self.view.show('TCP <- reply (validated by H4 framing)')
        return line

    def discover(self):
        chunks = self.wire.discover()
        self.view.show('TCP <- DISCOVER complete (raw catalog authenticated and retained)')
        return chunks
