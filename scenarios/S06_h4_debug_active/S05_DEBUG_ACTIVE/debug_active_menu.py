"""S05 ACTIVE guided offline planning; H4 R4.2 confirmation UX, no native actions."""
import json
from pathlib import Path

import h4_i12_reuse as h4
from s05_debug_active_session import ActiveError
from s05_h4_selection import scenario_catalog, make_s05_plan
from s05_tcp_preflight import evaluate_tcp_budget, print_tcp_budget


class MenuError(ValueError):
    pass


def _number(prompt, limit):
    raw = input(prompt).strip()
    if raw == '0':
        return None
    if not raw.isascii() or not raw.isdecimal() or not (1 <= int(raw) <= limit):
        raise MenuError('Selection must be an exact number in range')
    return int(raw)


def _points(prompt, limit):
    raw = input(prompt).strip()
    if raw == '0':
        return None
    parts = [x.strip() for x in raw.split(',')]
    if not parts or any(not x.isascii() or not x.isdecimal() or
                        int(x) < 1 or int(x) > limit for x in parts):
        raise MenuError('Invalid point selection')
    indexes = [int(x)-1 for x in parts]
    if len(indexes) != len(set(indexes)):
        raise MenuError('Duplicate selection point')
    return indexes



def _monitor_period():
    """Use the validated H4 monitor-period choices, no timing accuracy promise."""
    options = h4.MONITOR_PERIOD_CHOICES
    print('MONITOR sample-period choices (milliseconds):')
    for index, period in enumerate(options, 1):
        print(f'  {index}) {period} ms')
    raw = input('Period [500 ms; 0 to cancel]: ').strip()
    if raw == '0':
        return None
    if not raw:
        return 500
    if not raw.isascii() or not raw.isdecimal() or not 1 <= int(raw) <= len(options):
        raise MenuError('Unsupported MONITOR period choice')
    return options[int(raw)-1]


def save_offline_plan(plan, runs_root):
    """Save only a revalidated offline plan under an already registered private root.

    No launcher is called, and the plan explicitly retains native_execution_authorized=False.
    Existing files are never overwritten.
    """
    if plan.get('native_execution_authorized') is not False or plan.get('force_authorized') is not False:
        raise MenuError('Offline plan cannot authorize native commands')
    if plan.get('duration_sufficient') is not True:
        raise MenuError('Scenario duration is insufficient; create a longer approved S05 scenario')
    root = Path(runs_root)
    if root.is_symlink() or not root.is_dir() or root.resolve(strict=True) != root:
        raise MenuError('Unsafe/unregistered results root')
    subdir = root / 'plans'
    if subdir.is_symlink():
        raise MenuError('Plan directory cannot be a symlink')
    subdir.mkdir(mode=0o700, exist_ok=True)
    if subdir.resolve(strict=True) != subdir or not subdir.is_dir():
        raise MenuError('Unsafe plan directory')
    canonical = json.dumps(plan, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n'
    name = f"{plan['scenario']}_{plan['profile']}_{plan['plan_sha256'][:16]}.json"
    path = subdir / name
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file() or path.read_text(encoding='ascii') != canonical:
            raise MenuError('Plan filename collision or unsafe existing file')
        return path
    with path.open('x', encoding='ascii') as destination:
        destination.write(canonical)
    return path

def menu_run(s05, plans_root=None):
    identifiers = s05.saved_scenarios()
    print('\n=== S05 Debug ACTIVE — S03-H4-style offline selection preview ===')
    if not identifiers:
        print('No archived scenarios. Use Create first.')
        return
    for idx, identifier in enumerate(identifiers, 1):
        print(f'{idx}) {identifier}')
    idx = _number('Scenario (0 to cancel): ', len(identifiers))
    if idx is None:
        return
    profile_names = ('MINIMAL', 'TEST', 'DIAGNOSTIC')
    for i, profile in enumerate(profile_names, 1):
        print(f'{i}) {profile}')
    idx_profile = _number('Profile (0 to cancel): ', len(profile_names))
    if idx_profile is None:
        return
    profile = profile_names[idx_profile - 1]
    try:
        catalog = scenario_catalog(s05, identifiers[idx-1], profile)
        names = list(catalog['signals'])
        print(f'\nThis scenario exposes {len(names)} distinct signals.')
        print('Choose any number of signals up to the scenario catalog size.')
        print('Each signal may be observed at multiple available points.')
        maximum = len(names)
        count = _number(f'Number of signals (1..{maximum}, 0 to cancel): ', maximum)
        if count is None:
            return
        for i, name in enumerate(names, 1):
            signal = catalog['signals'][name]
            print(f'{i:2d}) {name:28s} {signal["type"]:7s} producer={signal["producer"]}'
                  + (' [terminal output]' if signal['leaf'] else ''))
        choices, ops, values = {}, {}, {}
        for _ in range(count):
            raw = _number('Select an unused signal (0 to cancel): ', len(names))
            if raw is None:
                return
            name = names[raw - 1]
            if name in choices:
                raise MenuError('Duplicate signal; cancel and reselect')
            row = catalog['signals'][name]
            print(f'Signal {name}: available command points:')
            for k, point in enumerate(row['points'], 1):
                print(f'  {k}) {point}')
            point_indexes = _points('Point numbers, comma-separated (0 to cancel): ', len(row['points']))
            if point_indexes is None:
                return
            choices[name] = tuple(row['points'][p] for p in point_indexes)
            print('S03-H4 I11 operation combinations:')
            for k, operation, features in h4.I11_MENU:
                print(f'  {k:2d}) {operation}')
            op_idx = _number('Operation number (0 to cancel): ', len(h4.I11_MENU))
            if op_idx is None:
                return
            operation = h4.I11_MENU[op_idx - 1][1]
            ops[name] = operation
            if 'force' in h4.i11_features(operation):
                print('FORCE is preview-only, and requires one terminal float64 DDB output.')
                default = row['expected'] + 1000 if row['expected'] is not None else None
                raw_value = input(f'Proposed FORCE value [{default}]: ').strip()
                values[name] = raw_value if raw_value else str(default)
        monitor = any('monitor' in h4.i11_features(operation) for operation in ops.values())
        period_ms = _monitor_period() if monitor else 500
        if period_ms is None:
            print('CANCELLED: no plan saved, no execution attempted')
            return
        plan = make_s05_plan(catalog, choices, ops, values, monitor_period_ms=period_ms)
        print('\n--- S05 ACTIVE source/command PLAN-ONLY ---')
        for item in plan['selected']:
            print(f'  {item["source"]}/{item["signal"]}: {item["operation"]}'
                  f' | alias candidate={item["canonical_candidate"]}')
        print('PROFILE=' + catalog['profile'])
        print('SCENARIO_DURATION_S=' + str(catalog['params']['DURATION']))
        print('SELECTED_DISTINCT_SIGNALS=' + str(len(choices)))
        print('SELECTED_SOURCE_SIGNAL_PAIRS=' + str(len(plan['selected'])))
        print('PLAN_SHA256=' + plan['plan_sha256'])
        print('DURATION_SUFFICIENT=' + ('YES' if plan['duration_sufficient'] else 'NO'))
        print('MONITOR_PERIOD_MS=' + str(plan['monitor_period_ms']))
        print('MINIMUM_PROPOSED_DURATION_S=' + str(plan['duration_minimum_s']))
        print_tcp_budget(evaluate_tcp_budget(plan, protocol='private_smoke',
                          control_window_s=min(float(plan['duration_s']),25.0)))
        print('TCP_PREFLIGHT_ADVISORY=YES; OFFLINE_PLAN_NEVER_AUTHORIZES_NATIVE_EXECUTION')
        print('RUNTIME_MAPPING_VERIFIED=NO')
        print('UDP_FLOAT64_RUNTIME_VERIFIED=NO')
        print('ACTIVE_NATIVE_EXECUTION_AUTHORIZED=NO')
        print('FORCE=BLOCKED; UNFORCE=BLOCKED')
        print('Planning sends no native debug commands. Separately approved private trials use option 4 after a new confirmation.')
        print('Offline plans never authorize FORCE and require runtime DISCOVER identity validation.')
        try:
            answer = input('Save this offline plan for later controlled validation? [y/N]: ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            print('CANCELLED: no plan saved')
            return
        if answer == 'y':
            if plans_root is None:
                print('OFFLINE_PLAN_NOT_SAVED=NO_REGISTERED_RUNS_ROOT')
            else:
                saved = save_offline_plan(plan, plans_root)
                print('OFFLINE_PLAN_SAVED=' + str(saved))
        else:
            print('OFFLINE_PLAN_NOT_SAVED=USER_DECLINED')
    except (ActiveError, s05.ScenarioError, ValueError) as exc:
        print('ACTIVE_PLAN=BLOCKED: ' + str(exc))
