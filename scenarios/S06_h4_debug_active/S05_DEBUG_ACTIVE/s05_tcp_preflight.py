"""Read-only TCP-command feasibility preview for S05 academic private ACTIVE paths.

This counts commands (not UDP samples), uses the existing 30 ms pacing bound,
and rejects plans whose *minimum* command scheduling time already consumes
its reserved control window. A positive estimate is NOT a run-time guarantee,
an ACTIVE qualification, or authorization to use a broader native plan.

No IO, subprocess, networking, sleeps, mutations, or changes to plan SHA.
"""
from s05_h4_live_view import MIN_COMMAND_GAP_S, EXPERIMENTAL_MIN_COMMAND_GAP_S
import h4_i12_reuse as h4

# The 20s experiments allow 15s for the controller, leaving runner closeout.
# Reserve 4s *inside* the controller window for responses, UDP observations,
# startup/scheduling overhead and unexpected delays. Not an RT guarantee.
EXPERIMENT_CONTROL_WINDOW_S = 15.0
PREVIEW_RESERVE_S = 4.0


class TcpBudgetError(ValueError):
    pass


def evaluate_tcp_budget(plan, *, protocol, control_window_s, reserve_s=PREVIEW_RESERVE_S,
                        gap_s=MIN_COMMAND_GAP_S, additional_counter_reads=0):
    """Return a conservative fixed-command lower-bound budget for one plan.

    protocol='exploratory': D30P100 / exact33 experimental phase counts,
    including one baseline VALUE per selected point, one forced-effect VALUE
    and restoration VALUE per FORCE, then TRACE and MONITOR on/off.

    protocol='private_smoke': generic private bridge has two VALUE probes per
    value selection and *up to four* forced/restored VALUE probes; its command
    envelope is intentionally higher than a best-case run.

    Both count DISCOVER as one command. Repeat/timeout retries are NOT silently
    assumed, and UDP samples never count as TCP commands.
    """
    if protocol not in ('exploratory', 'private_smoke'):
        raise TcpBudgetError('Unknown TCP budget protocol')
    if (type(gap_s) is not float or
            not EXPERIMENTAL_MIN_COMMAND_GAP_S <= gap_s <= 0.1):
        raise TcpBudgetError('Invalid bounded TCP pacing interval')
    if (type(control_window_s) not in (int, float) or type(reserve_s) not in (int, float)
            or not 0 < control_window_s <= 3600 or not 0 <= reserve_s <= 3600):
        raise TcpBudgetError('Invalid bounded controller time allocation')
    if type(plan) is not dict or type(plan.get('selected')) is not list:
        raise TcpBudgetError('Missing authenticated selection plan')
    rows = plan['selected']
    if not rows or len(rows) > 4096:
        raise TcpBudgetError('Selection count is empty or unbounded')
    seen, counts = set(), {'selected': len(rows), 'force': 0, 'trace': 0,
                           'monitor': 0, 'value': 0}
    force_names = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('source'), str) or not isinstance(row.get('signal'), str):
            raise TcpBudgetError('Malformed selection row')
        identity = row['source'], row['signal']
        if identity in seen:
            raise TcpBudgetError('Duplicate selection point')
        seen.add(identity)
        try:
            features = h4.i11_features(row['operation'])
        except (KeyError, TypeError, ValueError) as exc:
            raise TcpBudgetError('Unrecognized operation in TCP plan') from exc
        for feature in ('force', 'trace', 'monitor', 'value'):
            if feature in features:
                counts[feature] += 1
        if 'force' in features:
            force_names.add(row['signal'])
    if type(plan.get('force_values')) is not dict or set(plan['force_values']) != force_names:
        raise TcpBudgetError('FORCE values do not match selected FORCE signals')
    if protocol == 'exploratory':
        # Exactly what the D30P100 and 33/30 experimental controllers send.
        command_count = (1 + counts['selected'] + 4 * counts['force'] +
                         2 * counts['trace'] + 2 * counts['monitor'])
    else:
        # Conservative upper envelope of *planned* bridge probes (a timeout or
        # uncertain ACK can still cost more time; this is not a guarantee).
        command_count = (1 + 12 * counts['force'] + 2 * counts['value'] +
                         2 * counts['trace'] + 2 * counts['monitor'])
    if (type(additional_counter_reads) is not int or additional_counter_reads not in (0, 4*counts['force'])
            or (additional_counter_reads and protocol != 'exploratory')):
        raise TcpBudgetError('Invalid additional Counter probe budget')
    command_count += additional_counter_reads
    # The first command has no leading pacing delay; every later command does.
    minimum_tcp_s = round(max(command_count - 1, 0) * gap_s, 3)
    available_s = round(float(control_window_s) - float(reserve_s), 3)
    margin_s = round(available_s - minimum_tcp_s, 3)
    feasible = margin_s >= 0
    return {
        'status': 'ESTIMATE_WITH_MARGIN' if feasible else 'BLOCKED_MINIMUM_TCP_EXCEEDS_WINDOW',
        'feasible': feasible, 'protocol': protocol, 'counts': counts,
        'tcp_command_count': command_count, 'command_gap_ms': int(gap_s * 1000),
        'tcp_minimum_s': minimum_tcp_s, 'control_window_s': float(control_window_s),
        'reserve_s': float(reserve_s), 'available_command_s': available_s,
        'margin_s': margin_s, 'guaranteed_completion': False,
        'native_execution_authorized': False,
    }


def require_tcp_budget(plan, *, protocol, control_window_s, gap_s=MIN_COMMAND_GAP_S):
    """Fail closed before FORCE if the pacing lower bound is unworkable."""
    result = evaluate_tcp_budget(plan, protocol=protocol, control_window_s=control_window_s,
                                 gap_s=gap_s)
    if not result['feasible']:
        raise TcpBudgetError('TCP_PREFLIGHT_BLOCKED: ' +
                             f'{result["tcp_command_count"]} commands require at least '
                             f'{result["tcp_minimum_s"]:.2f}s pacing, only '
                             f'{result["available_command_s"]:.2f}s available after reserve')
    return result


def print_tcp_budget(result):
    """Plain student-facing report: accurate lower bound, not a timing promise."""
    print('TCP_PREFLIGHT_STATUS=' + result['status'])
    print('TCP_PREFLIGHT_COMMANDS=' + str(result['tcp_command_count']))
    print('TCP_PREFLIGHT_GAP_MS=' + str(result['command_gap_ms']))
    print('TCP_PREFLIGHT_MINIMUM_S=' + f'{result["tcp_minimum_s"]:.2f}')
    print('TCP_PREFLIGHT_CONTROL_WINDOW_S=' + f'{result["control_window_s"]:.2f}')
    print('TCP_PREFLIGHT_RESERVED_S=' + f'{result["reserve_s"]:.2f}')
    print('TCP_PREFLIGHT_MARGIN_S=' + f'{result["margin_s"]:.2f}')
    print('TCP_PREFLIGHT_TIMING_GUARANTEE=NO; MONITOR_PERIOD_IS_UDP_NOT_TCP')
