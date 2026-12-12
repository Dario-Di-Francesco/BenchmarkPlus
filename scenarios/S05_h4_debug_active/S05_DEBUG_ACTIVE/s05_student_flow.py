"""S05-first student journey; reused H4 choices and tightly scoped private tests.

The general private experimental route admits valid inside-region plans.
Historical plans remain advice; the original narrow routes remain unchanged.
All native attempts require technical checks and local confirmation.
"""
import json
import os
from pathlib import Path

import h4_i12_reuse as h4
from debug_active_menu import MenuError, save_offline_plan
from s05_debug_active_session import ActiveError, exact_float64_decimal
from s05_h4_selection import scenario_catalog, make_s05_plan
from s05_student_private_launch import (
    StudentLaunchError, execute_saved_private_trial, launcher_arguments,
    registered_root,
)
import s05_active_runtime as runtime
from s05_exact33_prepare import ID as EXACT_SCENARIO, EXPECTED_SHA, exact_plan
from s05_exact33_native import check_exact
import s05_h4_r42_guided as guided
from s05_tcp_preflight import evaluate_tcp_budget, print_tcp_budget
import s05_prudential as prudential
import s05_student_names as names

ACTIVE_PROFILES = ('MINIMAL', 'TEST')
MAX_SHOWN_RESULTS = 10
MAX_RESULT_DIRS = 1024


def number(prompt, maximum):
    """Strict 1..maximum choice, 0 for cancel; never confuse empty with 1."""
    raw = input(prompt).strip()
    if raw == '0':
        return None
    if not raw.isascii() or not raw.isdecimal() or not 1 <= int(raw) <= maximum:
        raise MenuError('Enter a number shown in the menu, or 0 to go back')
    return int(raw)


def select_scenario(s05):
    """List readable copies and legacy archives; select only verified identities."""
    entries = []
    represented = set()
    root = names.archive_root(s05)
    if root.exists() or root.is_symlink():
        names._owned_dir(root)
        for folder in sorted(root.iterdir(), key=lambda p: p.name):
            if not folder.name.startswith(names.PREFIX + '_'):
                continue
            try:
                identifier, info = names.verify_archive(s05, folder)
                entries.append((identifier, folder.name, info, False, folder))
                represented.add(identifier)
            except (ValueError, OSError) as exc:
                print(f'{folder.name} [INVALID: {str(exc)[:100]}]')
    for identifier in s05.saved_scenarios():
        if identifier in represented:
            continue
        try:
            info = s05.verify(identifier)
            label = (identifier if info.get('archive_name') == identifier else
                     names.legacy_name(s05, identifier, info))
            entries.append((identifier, label, info, True, None))
        except (ValueError, OSError) as exc:
            print(f'{identifier} [INVALID: {str(exc)[:100]}]')
    print('\n=== S05 SCENARIOS ===')
    if not entries:
        print('No valid saved S05 scenarios. Choose Create a new scenario first.')
        return None
    for index, (identifier, name, info, legacy, folder) in enumerate(entries, 1):
        params = info['params']
        print(f'{index}) {name}' + (' [legacy archive]' if legacy else '') +
              f' | {params["FREQ"]} Hz | {params["DURATION"]} s | {len(info["writer_signals"])} signals')
    index = number('Choose scenario (0 = back): ', len(entries))
    if index is None:
        return None
    identifier, name, info, legacy, folder = entries[index-1]
    if folder is not None:
        if names.verify_archive(s05, folder) != (identifier, info):
            raise MenuError('Student scenario changed during selection')
    elif s05.verify(identifier) != info:
        raise MenuError('Scenario changed during selection')
    if info.get('archive_name') == identifier:
        # R10 named archives keep their original files. The generalized route
        # uses the canonical scientific ID and regenerates only a new canonical
        # source archive after checking the named model against the generator.
        expected = s05.output_files(info['params'])
        for member in s05.ARCHIVE_FILES[:-1]:
            if member == 'scenario.json':
                original = dict(info); original.pop('archive_name')
                if original != json.loads(expected[member]):
                    raise MenuError('Legacy named scenario model differs from the generator')
            elif (s05.scenario_folder(identifier)/member).read_bytes() != expected[member]:
                raise MenuError('Legacy named scenario differs from the generator: '+member)
        old_mask = os.umask(0o077)
        try:
            _, canonical, _ = s05.generate(info['params'])
        finally:
            os.umask(old_mask)
        identifier = canonical.name
        print('Verified canonical scenario source created or reused; original archive preserved.')
    return identifier, name


def select_profile():
    """R4.2 style with a default; DIAGNOSTIC is not an ACTIVE option."""
    print('\n============================================================')
    print(' S05 — Debug settings')
    print('============================================================')
    print(' Select execution profile:')
    print('   1 - MINIMAL [default]')
    print('   2 - TEST (exploratory, not native-qualified)')
    print('   0 - Cancel, do not start MARTe2')
    while True:
        value = guided._read(' Profile [1]: ')
        if value is None:
            return None
        selected = {'': 'MINIMAL', '1': 'MINIMAL', '2': 'TEST'}.get(value)
        if selected:
            print(' Profile selected: ' + selected)
            return selected
        print(' Invalid selection. Enter 1, 2, or 0.')


def _choose_force_value(name, row):
    """Explicit H4-style FORCE integer value; zero is valid, q cancels."""
    baseline = row['expected']
    if baseline is None:
        raise MenuError('FORCE requires an eligible float64 signal')
    print(' FORCE target: ' + name + ' | float64 | baseline=' + str(baseline))
    print(' Suggested demonstration value: ' + str(baseline + 1000))
    while True:
        try:
            raw = input(' Enter explicit FORCE value (q = cancel; 0 is valid): ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\n Cancelled. MARTe2 was not started.')
            return None
        if raw.lower() == 'q':
            return None
        try:
            value = exact_float64_decimal(raw)
            if value == baseline:
                raise ActiveError('FORCE value must differ from baseline')
        except ActiveError as exc:
            print(' Invalid FORCE value: ' + str(exc))
            continue
        return raw


def _select_operations(catalog, *, quick=False):
    """Original guided signal/operation selection, before any FORCE values."""
    signals = catalog['signals']
    if not signals:
        raise MenuError('The authenticated S05 scenario has no selectable signals')
    while True:
        count = guided.select_count(signals)
        if count is None:
            return None
        names = tuple(signals) if quick and count == len(signals) else guided.select_unique_names(signals, count)
        if names is None:
            return None
        confirm = guided.confirm_names(names)
        if confirm is None:
            return None
        if confirm:
            break
        print(' Signal selection not confirmed; restart signal selection.\n')

    # R4.2 order: operations after confirmed distinct names, NOT between each
    # signal choice. Invalid FORCE prompts retry, not the S05 root menu.
    while True:
        operations = {}
        if quick and len(names) > 1:
            choice = guided._confirm(' Use the same operation for every selected signal? [y/N]: ')
            if choice is None:
                return None
            if choice:
                eligible = all(signals[name]['force_preview_eligible'] and
                               signals[name]['data_source'].startswith('DDB_') for name in names)
                operation = guided.choose_operation('all selected signals', eligible)
                if operation is None:
                    return None
                operations = dict.fromkeys(names, operation)
        for name in (() if operations else names):
            row = signals[name]
            # FORCE availability is per authenticated R/S signal, not a global
            # quota or a restriction to terminal output / MINIMAL profile.
            eligible = bool(row['force_preview_eligible'] and
                            row['data_source'].startswith('DDB_'))
            operation = guided.choose_operation(name, eligible)
            if operation is None:
                return None
            operations[name] = operation
        confirmed = guided.confirm_operations(operations)
        if confirmed is None:
            return None
        if confirmed:
            break
        print(' Operations not confirmed; choose operations again.\n')

    return names, operations


def _operation_preview(catalog, operations):
    """Count the chosen operations, not a runnable plan (no FORCE values yet)."""
    rows = [{'source': catalog['signals'][name]['data_source'],
             'signal': name, 'operation': operation}
            for name, operation in operations.items()]
    # The existing budget counter checks FORCE keys, not values. None means
    # not entered yet. This preview is never hashed, saved or sent to a runner.
    preview = {'selected': rows, 'force_values': {
        name: None for name, op in operations.items() if 'force' in h4.i11_features(op)}}
    budget = evaluate_tcp_budget(preview, protocol='private_smoke',
                                 control_window_s=min(float(catalog['params']['DURATION']), 25.0))
    return preview, budget


def _before_force_values(catalog, operations, period, historical):
    """Offer a fixed, exact same-scenario alternative before typing FORCE values.

    Historical settings change only the Debug plan, not the saved scenario.
    No synthetic selection or altered FORCE value is called historically tested.
    The sequential budget is an estimate for the original route only.
    """
    preview, budget = _operation_preview(catalog, operations)
    if historical is not None:
        counts = budget['counts']
        print('\n=== DEBUG SETTINGS REVIEW ===')
        print('The selected Debug settings are not yet verified for this scenario and protocol.')
        if not budget['feasible']:
            print('WARNING: The original sequential TCP budget is insufficient.')
        else:
            print('The original sequential runtime does not admit this scenario.')
        print('A previously tested simultaneous plan for the SAME scenario is available:')
        print('                 Requested    Recommended')
        for feature in prudential.LOAD:
            print(f'{feature.upper():<17}{counts[feature]:>9}{historical[feature]:>15}')
        print(f'MONITOR period:  {period} ms -> {historical["monitor_period_ms"]} ms')
        print('N, M, P, FREQ and all other scenario parameters remain unchanged.')
        print('Signal selections and FORCE values will use the exact historical plan.')
        print('Historical functional PASS; semantic FAIL; not RT-qualified.')
        print('1) Accept recommended Debug settings')
        print('2) Modify my selection')
        print('3) Continue manual selection (original execution restrictions apply)')
        print('0) Cancel')
        valid = ('1', '2', '3', '0')
    else:
        # The old exact33 route uses a different budget. Do not reject its
        # selection using the private-smoke envelope before exact values exist.
        if catalog['scenario_id'] == EXACT_SCENARIO:
            alternate = evaluate_tcp_budget(preview, protocol='exploratory', control_window_s=15.0)
            if alternate['feasible']:
                return '3'
        if budget['feasible'] or not budget['counts']['force']:
            # With no FORCE values pending, the existing full review is enough.
            return '3'
        print('\nWARNING: The selected operations exceed the sequential TCP budget.')
        print('No executable historical alternative for this exact scenario is available in this menu.')
        print('2) Modify my selection')
        print('3) Continue manual selection for offline review')
        print('0) Cancel')
        valid = ('2', '3', '0')
    while True:
        choice = input('Selection: ').strip().lower()
        if choice in ('', 'q', 'c', 'n'):
            return '0'
        if choice in valid:
            return choice
        print('Invalid selection.')


def select_signals(catalog, *, historical=None, early_review=False, general=False):
    """Original guided planner, with an optional pre-FORCE student review."""
    signals = catalog['signals']
    while True:
        selection = _select_operations(catalog, quick=True) if general else _select_operations(catalog)
        if selection is None:
            return None
        names, operations = selection
        monitor = any('monitor' in h4.i11_features(op) for op in operations.values())
        # For historical settings the period is part of the recommendation;
        # ask it before FORCE values. Other scenarios retain the original order.
        period = None
        if historical is not None or general:
            period = guided.choose_monitor_period() if monitor else 500
            if period is None:
                return None
        if early_review:
            choice = (_general_before_force_values(catalog, operations, period, historical) if general else
                      _before_force_values(catalog, operations, period, historical))
            if choice == '0':
                return None
            if choice == '2':
                continue
            if choice == '1':
                # Explicit acceptance of the entire pinned plan; never just
                # reduce counters or transfer FORCE values by signal suffix.
                return historical['plan'], 'concise'
        break

    forces = {}
    for name, operation in operations.items():
        if 'force' in h4.i11_features(operation):
            raw_value = _choose_force_value(name, signals[name])
            if raw_value is None:
                return None
            forces[name] = raw_value

    view = guided.choose_view()
    if view is None:
        return None
    if period is None:
        period = guided.choose_monitor_period() if monitor else 500
    if period is None:
        return None
    # Always use the authenticated producer point automatically, regardless
    # of profile. No FileWriter/Display interactive source choices.
    points = {name: (signals[name]['data_source'],) for name in names}
    plan = make_s05_plan(catalog, points, operations, forces,
                         monitor_period_ms=period)
    return plan, view


def _general_before_force_values(catalog, operations, period, historical):
    """Review the real generalized TCP estimate before asking for FORCE values."""
    from s05_general_run import timing
    preview, _ = _operation_preview(catalog, operations)
    scope = timing(preview, catalog['params'])
    print(f'\nPrivate native window: {scope["native_s"]} s; active window: {scope["active_s"]} s.')
    print('Estimated TCP margin: ' + f'{scope["budget"]["margin_s"]:.2f} s; no completion guarantee.')
    print('Requested settings can be attempted without a historical match, after technical checks.')
    if historical is None:
        return '3'
    counts = scope['budget']['counts']
    print('Optional previously tested Debug settings for this same scenario:')
    print('                 Requested    Recommended')
    for feature in prudential.LOAD:
        print(f'{feature.upper():<17}{counts[feature]:>9}{historical[feature]:>15}')
    print(f'MONITOR period: {period} ms -> {historical["monitor_period_ms"]} ms')
    print('1) Accept exact historical Debug settings')
    print('2) Modify my selection')
    print('3) Keep my selected operations')
    print('0) Cancel')
    while True:
        answer = input('Selection: ').strip().lower()
        if answer in ('', 'q', 'c', 'n'):
            return '0'
        if answer in ('1','2','3','0'):
            return answer
        print('Invalid selection.')


def _general_run_scenario(s05, catalog, runs_root, *, scenario_name=None):
    from s05_general_run import historical_settings, eligibility, review, launch
    selected = None
    historical = None
    try:
        references = historical_settings(catalog)
    except (OSError, ValueError) as exc:
        print('Historical settings unavailable: ' + str(exc))
        references = []
    if references:
        # Default to the least intrusive documented plan, without hiding other
        # exact same-scenario alternatives. This choice is only a convenience.
        references.sort(key=lambda c: (c['force'], c['trace']+c['monitor'], c['case_id']))
        historical = references[0]
        print('Previously tested Debug settings for this scenario:')
        for index, case in enumerate(references, 1):
            print(f'{index}) TRACE={case["trace"]}, MONITOR={case["monitor"]}, FORCE={case["force"]}; '
                  f'MONITOR={case["monitor_period_ms"]} ms (historical functional PASS; semantic {case["semantic_status"]})')
        print('0) Select Debug settings manually')
        while True:
            answer = input('Select tested settings [1], or 0 for manual: ').strip()
            if answer == '0':
                break
            if answer == '':
                answer = '1'
            if answer.isascii() and answer.isdecimal() and 1 <= int(answer) <= len(references):
                historical = references[int(answer)-1]
                selected = (historical['plan'], 'concise')
                break
            print('Invalid selection.')
    if selected is None:
        selected = select_signals(catalog, historical=historical, early_review=True, general=True)
    if selected is None:
        print('CANCELLED: no execution')
        return
    plan, view = selected
    if not plan['duration_sufficient']:
        print(f'Scenario duration {plan["duration_s"]} s is below the original minimum {plan["duration_minimum_s"]} s for these operations.')
        if input('Create a new scenario with the minimum duration and keep all other settings? [y/N]: ').strip().lower() != 'y':
            print('CANCELLED: original scenario unchanged, no execution')
            return
        # Only duration changes, so the original seed/topology and selected
        # targets are preserved. Rebuild the full plan, do not edit its hash.
        params = dict(catalog['params'], DURATION=plan['duration_minimum_s'])
        folder, identifier, _ = names.create(s05, params)
        scenario_name = folder.name
        new_catalog = scenario_catalog(s05, identifier, catalog['profile'])
        if new_catalog['signals'] != catalog['signals']:
            raise MenuError('Duration-only scenario changed the signal model')
        choices = {r['signal']:(r['source'],) for r in plan['selected']}
        plan = make_s05_plan(new_catalog, choices, plan['operations'], plan['force_values'], plan['monitor_period_ms'])
        catalog = new_catalog
        print('Scenario saved: ' + folder.name + '; original scenario retained.')
    scope = eligibility(s05, plan, catalog)
    if scenario_name is not None:
        print('Scenario: ' + scenario_name)
    review(plan, catalog, scope)
    print('The generic route uses the selected plan, not a historical replay.')
    print('Previously tested settings do not imply a new functional/semantic PASS.')
    answer = input('Next step [1 = technical checks, p = prepare offline, 0 = cancel]: ').strip().lower()
    if answer in ('1','p'):
        label = {} if scenario_name is None else {'scenario_name': scenario_name}
        launch(s05, runs_root, plan, catalog, scope, prepare_only=(answer=='p'), display_mode=view, **label)
    else:
        print('CANCELLED: no preparation and no execution')


def native_eligibility(plan, catalog):
    """Legacy narrow route only; general inside-region admission is separate."""
    try:
        if plan.get('plan_sha256') == EXPECTED_SHA:
            check_exact(plan, catalog)
            return True, 'TRANSCRIPT_LOCKED_EXPLORATORY_ONLY_NOT_ACTIVE_QUALIFIED'
        if plan['profile'] != 'MINIMAL':
            return False, 'TEST is available in the menu, but native Debug ACTIVE TEST is not yet qualified'
        runtime.require_private_smoke(plan, catalog)
        return True, None
    except (ActiveError, ValueError) as exc:
        return False, str(exc)


def show_review(plan, catalog, display_mode="verbose", *, student=False):
    eligible, reason = native_eligibility(plan, catalog)
    print('\n============================================================')
    print('S05 MARTe DEBUG ACTIVE — PRE-RUN REVIEW')
    print('============================================================')
    print('Scenario: ' + plan['scenario'])
    print('Profile: ' + plan['profile'])
    print('Display: ' + display_mode.upper() + ' (full native log retained)')
    print('Frequency: ' + str(catalog['params']['FREQ']) + ' Hz')
    print('Duration: ' + str(plan['duration_s']) + ' seconds')
    if student and not eligible:
        # Offline-only previews do not need a long per-signal dump. The plan
        # stays intact, and native-eligible plans still display every value.
        counts = {feature: sum(feature in h4.i11_features(x['operation'])
                              for x in plan['selected'])
                  for feature in ('trace', 'monitor', 'force', 'value')}
        print('Selected Debug operations: ' + ', '.join(f'{k.upper()}={v}' for k,v in counts.items()))
        print('Full selection is retained in the plan; no operations will be sent.')
    else:
        print('Selected signals:')
        for item in plan['selected']:
            features = h4.i11_features(item['operation'])
            print(f'  {item["signal"]} at {item["source"]}: ' + ' + '.join(x.upper() for x in features))
            if 'force' in features:
                value = plan['force_values'][item['signal']]
                base = catalog['signals'][item['signal']]['expected']
                print(f'    Expected: {base} -> FORCE {value} -> UNFORCE {base}')
    if any('monitor' in h4.i11_features(item['operation']) for item in plan['selected']):
        print('MONITOR period: ' + str(plan['monitor_period_ms']) + ' ms')
    if not student:
        print('PLAN_SHA256=' + plan['plan_sha256'])
    # A preview remains advisory; native authority stays in the existing gate.
    tcp_preview=evaluate_tcp_budget(
        plan, protocol='exploratory' if plan.get('plan_sha256') == EXPECTED_SHA else 'private_smoke',
        control_window_s=15.0 if plan.get('plan_sha256') == EXPECTED_SHA else
                         min(float(plan['duration_s']), 25.0))
    if not student:
        print_tcp_budget(tcp_preview)
    elif not tcp_preview['feasible']:
        print('TCP preflight: insufficient time for the selected operations.')
    if eligible and not tcp_preview['feasible']:
        eligible=False
        reason='TCP preflight: minimum command pacing exceeds reserved duration'
    exact = eligible and plan.get('plan_sha256') == EXPECTED_SHA
    print('RUNTIME_STATUS=' + ('EXPLORATORY_EXACT_33_30_ONLY' if exact else
                               'PRIVATE_TRIAL_ELIGIBLE' if eligible else 'NOT_YET_NATIVE_QUALIFIED'))
    if not eligible:
        print('NATIVE_EXECUTION=BLOCKED: ' + str(reason))
        if student:
            print('These settings can be reviewed offline only.')
        else:
            print('All authenticated R/S signals support FORCE in the student menu,')
            print('but this selection is OFFLINE ONLY until its native session,')
            print('propagation and binary ACTIVE validation are qualified.')
    else:
        print('This private test sends real local FORCE and UNFORCE after confirmation.')
        if exact:
            print('This exact 33/30 experiment CANNOT issue an official S05 ACTIVE PASS.')
            print('Missing passive/timer mapping is reported; all 30 FORCE IDs remain mandatory.')
        print('Known MARTe2 shutdown anomaly remains visible in the official report.')
    # Advisory only: never alter eligibility, the request, or native confirmation.
    try:
        prudential.show_debug_review(plan, catalog, exact33=(plan.get('plan_sha256') == EXPECTED_SHA), student=student)
    except (OSError, ValueError) as exc:
        print('PRUDENTIAL_ADVICE_UNAVAILABLE: ' + str(exc))
    return eligible


def run_scenario(s05, scenario, runs_root, *, scenario_name=None):
    """Normal student Run: general inside-region route, legacy outside route."""
    profile = select_profile()
    if profile is None:
        print('CANCELLED: no execution')
        return
    catalog = scenario_catalog(s05, scenario, profile)
    if scenario_name is not None:
        names.validate_name(s05, scenario_name, catalog['params'])
    if prudential.scenario_geometry(catalog['params'])['inside']:
        return _general_run_scenario(s05, catalog, runs_root, scenario_name=scenario_name)
    selected = None
    if scenario == EXACT_SCENARIO and profile == 'MINIMAL':
        print('\nA previous 33-signal / 30-FORCE selection exists for this scenario.')
        print('Reuse the 30 exact previously entered values (no re-entry)?')
        choice = input('Use saved selection? [y/N]: ').strip().lower()
        if choice == 'y':
            locked, verified_catalog = exact_plan()
            check_exact(locked, verified_catalog)
            selected = (locked, 'concise')
    if selected is None:
        selected = select_signals(catalog, historical=None, early_review=True)
    if selected is None:
        print('CANCELLED: no execution')
        return
    plan, display_mode = selected
    eligible = show_review(plan, catalog, display_mode, student=True)
    if not plan['duration_sufficient']:
        print('NATIVE_EXECUTION=BLOCKED: duration too short for chosen operations')
        return
    if not eligible:
        print('OFFLINE_PREVIEW_ONLY: no MARTe2 launched and no FORCE sent.')
        return
    answer = input('Run this private experiment now? [y/N]: ').strip().lower()
    if answer != 'y':
        print('CANCELLED: no MARTe2 execution')
        return
    # Explicit action only. The plan remains non-authoritative and is
    # revalidated by the native runtime before any connection or FORCE.
    path = save_offline_plan(plan, runs_root)
    launcher_arguments(s05, plan, catalog, path)
    report = execute_saved_private_trial(s05, runs_root, path, 'RUN PRIVATE ACTIVE',
                                         display_mode=display_mode if plan['plan_sha256'] == EXPECTED_SHA else None)
    if plan['plan_sha256'] == EXPECTED_SHA:
        # Existing original S05 render: no synthesized verdict or missing files.
        from run_exact33_experiment import _render_old_s05_output
        _render_old_s05_output(Path(report['log']), verbose=(display_mode == 'verbose'),
                               h4_style=True)
        print('S05_EXPLORATORY_RUN_RC=' + str(report['launcher_rc']))
        print('OFFICIAL_S05_ACTIVE_VERDICT=NOT_ISSUED_FOR_EXACT_33_30')
        return
    print('\n=== S05 MARTe DEBUG ACTIVE — RESULTS ===')
    print('LAUNCHER_RC=' + str(report['launcher_rc']))
    print('LOG=' + report['log'])
    print('RUN_DIR=' + str(report['run_dir'] or 'NOT_CREATED'))
    print('S05_ACTIVE_VERDICT=' + str(report['official_verdict'] or 'NOT_ISSUED'))
    print('S05_ACTIVE_REASONS=' + str(report['official_reasons'] or 'NOT_AVAILABLE'))
    # Only display, never change, existing signed/finalized run information.
    run_string = report.get('run_dir')
    if run_string:
        run_dir = Path(run_string)
        registered = Path(runs_root)
        if (run_dir.is_absolute() and run_dir.parent == registered and
                not run_dir.is_symlink() and run_dir.is_dir() and
                run_dir.resolve(strict=True) == run_dir):
            summary = run_dir / 's05_summary.txt'
            if summary.is_file() and not summary.is_symlink():
                fields = {}
                for line in summary.read_text(encoding='utf-8', errors='replace').splitlines():
                    if '=' in line:
                        key, value = line.split('=', 1)
                        if key in ('ACTIVE_STATUS', 'ACTIVE_CONTROLLER_RC',
                                   'FUNCTIONAL_STATUS', 'SHUTDOWN_STATUS'):
                            fields[key] = value
                print('ACTIVE_COMMAND_STATUS=' + fields.get('ACTIVE_STATUS', 'UNKNOWN'))
                print('ACTIVE_CONTROLLER_RC=' + fields.get('ACTIVE_CONTROLLER_RC', 'UNKNOWN'))
                print('S05_FUNCTIONAL_STATUS=' + fields.get('FUNCTIONAL_STATUS', 'UNKNOWN'))
                print('MARTe2_SHUTDOWN_STATUS=' + fields.get('SHUTDOWN_STATUS', 'UNKNOWN'))
    if display_mode == 'verbose':
        # Display a bounded number of bytes from the existing native log,
        # without changing its contents or presenting it as a new verdict.
        log_file = Path(report['log'])
        if (log_file.is_file() and not log_file.is_symlink() and
                log_file.parent == Path(runs_root) and log_file.stat().st_size <= 1024 * 1024):
            print('\n=== VERBOSE — NATIVE LAUNCHER/DEBUG LOG (POST-RUN) ===')
            print(log_file.read_text(encoding='utf-8', errors='replace'))
        else:
            print('VERBOSE_LOG=Available at the log path above; not displayed if unsafe/oversized')
    print('The official verdict remains authoritative; known shutdown anomalies are visible.')


def create_scenario(s05, runs_root):
    defaults = dict(s05.DEFAULTS)
    while True:
        request = {}
        print('\n=== CREATE S05 SCENARIO ===')
        print('Enter c at any question to return without creating.')
        for key in s05.PARAMETERS:
            raw = input(f'{key} [{defaults[key]}]: ').strip()
            if raw.lower() == 'c':
                print('CANCELLED: no scenario created')
                return
            request[key] = raw if raw else defaults[key]
        params = s05.normalized_params(request)
        print('Scenario request: ' + ', '.join(f'{key}={params[key]}' for key in s05.PARAMETERS))
        geo = prudential.scenario_geometry(params)
        try:
            alternative = prudential.show_creation_preview(params)
        except (OSError, ValueError) as exc:
            print('Historical recommendation unavailable: ' + str(exc))
            alternative = None
        if geo['inside']:
            if input('Create this scenario? [y/N]: ').strip().lower() != 'y':
                print('CANCELLED: no scenario created')
                return
        else:
            if alternative is not None:
                print('1) Create recommended scenario')
            print('2) Modify configuration')
            print('3) Keep original configuration')
            print('0) Cancel')
            while True:
                choice = input('Selection: ').strip().lower()
                if choice in ('', '0', 'n', 'c'):
                    print('CANCELLED: no scenario created')
                    return
                if choice in ('2', '3') or (choice == '1' and alternative is not None):
                    break
                print('Invalid selection.')
            if choice == '2':
                defaults = params
                continue
            if choice == '1':
                # Explicit selection of the entire historical parameter tuple.
                params = s05.normalized_params(alternative['params'])
                if not prudential.scenario_geometry(params)['inside']:
                    raise MenuError('Recommended configuration is no longer inside the prudential region')
            else:
                if input('Create original configuration outside the prudential region? [y/N]: ').strip().lower() != 'y':
                    print('CANCELLED: no scenario created')
                    return
        folder, identifier, info = names.create(s05, params)
        print(f'CREATED: {folder.name} | {params["FREQ"]} Hz | '
              f'{params["DURATION"]} s | {len(info["writer_signals"])} signals')
        print('Scenario directory: ' + str(folder))
        print('Scenario saved. Select Run S05 scenario to continue.')
        return


def previous_results(runs_root):
    """Read-only display; never reinterpret or overwrite official verdict files."""
    root = Path(runs_root)
    if root.is_symlink() or not root.is_dir() or root.resolve(strict=True) != root:
        raise MenuError('Invalid results directory')
    dirs = list(root.iterdir())
    if len(dirs) > MAX_RESULT_DIRS:
        raise MenuError('Too many entries in results directory')
    entries = [p for p in dirs if p.is_dir() and not p.is_symlink() and
               p.name.startswith('20')]
    print('\n=== PREVIOUS S05 ACTIVE RESULTS ===')
    if not entries:
        print('No previous native results in this copy.')
        return
    for folder in sorted(entries, reverse=True)[:MAX_SHOWN_RESULTS]:
        report = folder / 's05_active_result.json'
        if report.is_symlink() or not report.is_file():
            print(folder.name + ' | official report unavailable')
            continue
        try:
            with report.open('r', encoding='utf-8') as fh:
                result = json.load(fh)
            if not isinstance(result, dict):
                raise ValueError('Invalid result format')
            print(folder.name + ' | ' + str(result.get('verdict', 'UNKNOWN')))
            print('  Reasons: ' + '; '.join(str(x) for x in result.get('reasons', []))[:300])
        except (OSError, ValueError, TypeError):
            print(folder.name + ' | cannot read official report')
    print('Known shutdown anomalies remain separate from functional evidence.')


def run_fixed_d30p100_demo():
    """Delegate only the exact previously tested private D30P100 fixture.

    This menu entry does not authorize general student plans: the original
    D30P100 CLI independently checks archive, identity, TCP budget, environment,
    session ownership and its exact plan SHA, then asks for literal confirmation.
    """
    from run_s05_d30p100 import main as run_locked_demo
    print('\n=== S05 ACADEMIC — VERIFIED-SCOPE PRIVATE DEMONSTRATION ===')
    print('EXPERIMENT_ONLY: 30 FORCE / 30 TRACE / 30 MONITOR at 100 ms.')
    print('Only the previously tested scenario and 30 fixed FORCE values are allowed.')
    print('This is NOT a general student-native permission or an official ACTIVE PASS.')
    print('The same standalone D30P100 controller performs all checks and requests')
    print('the literal RUN S05 D30P100 confirmation. No automatic retry.')
    rc = run_locked_demo([])
    print('STUDENT_DEMO_WRAPPER_RC=' + str(rc))
    print('STUDENT_DEMO_OFFICIAL_ACTIVE_VERDICT=NOT_ISSUED_EXPLORATORY_ONLY')
    return rc


def run_fixed_100hz_single_force_demo(s05, runs_root):
    """Reuse the original 100 Hz native private one-shot, no policy widening.

    The 100 Hz scenario is bundled and authenticated. The exact single-target
    plan is checked by the original runtime, including its TCP budget.
    All execution still requires the student's literal confirmation.
    """
    from s05_active_runtime import require_private_smoke
    from s05_tcp_preflight import require_tcp_budget, print_tcp_budget
    scenario = 'S05_1e72ed7d3419'
    catalog = scenario_catalog(s05, scenario, 'MINIMAL')
    plan = make_s05_plan(catalog,
        {'R_1': ('DDB_0',), 'S_1': ('DDB_1',)},
        {'R_1': 'trace_monitor_value', 'S_1': 'trace_value_monitor_force'},
        {'S_1': '2001'}, monitor_period_ms=500)
    if plan['plan_sha256'] != '36088ebf447b3054dcbbff50b5239a06ce9d49e2d7ee90ca1374c5517d4192c6':
        raise ActiveError('100 Hz fixed plan does not match the pinned preview')
    require_private_smoke(plan, catalog)
    budget = require_tcp_budget(plan, protocol='private_smoke', control_window_s=20.0)
    print('\n=== S05 ACADEMIC — 100 HZ SINGLE-FORCE PRIVATE TRIAL ===')
    print('FREQUENCY_HZ=100')
    print('DURATION_S=20')
    print('SELECTED_SIGNALS=R_1,S_1')
    print('FORCE_TARGET=S_1')
    print('FORCE_VALUE=2001')
    print('MONITOR_PERIOD_MS=500')
    print('PLAN_SHA256=' + plan['plan_sha256'])
    print_tcp_budget(budget)
    print('PRIVATE_EXPERIMENT_ONLY: not a frequency maximum or RT certification.')
    print('A known MARTe2 shutdown anomaly may prevent official ACTIVE PASS.')
    print('The original private launcher requires full ownership and integrity checks.')
    answer = input('Type RUN PRIVATE ACTIVE to execute (anything else cancels): ').strip()
    if answer != 'RUN PRIVATE ACTIVE':
        print('CANCELLED: no MARTe2 execution and no FORCE sent')
        return 0
    saved = save_offline_plan(plan, runs_root)
    # Recheck the plan and launcher after the only human confirmation.
    launcher_arguments(s05, plan, catalog, saved)
    report = execute_saved_private_trial(s05, runs_root, saved, answer)
    print('STUDENT_100HZ_LAUNCHER_RC=' + str(report['launcher_rc']))
    print('STUDENT_100HZ_LOG=' + str(report['log']))
    print('RUN_DIR=' + str(report['run_dir'] or 'NOT_CREATED'))
    print('S05_ACTIVE_VERDICT=' + str(report['official_verdict'] or 'NOT_ISSUED'))
    print('S05_ACTIVE_REASONS=' + str(report['official_reasons'] or 'NOT_AVAILABLE'))
    print('No official ACTIVE PASS is asserted by this menu entry.')
    return report['launcher_rc']


def show_help():
    print('\n=== S05 HELP ===')
    print('Create: enter N, M, P, SEED, FREQ, DURATION and CONST_VALUE.')
    print('Outside the prudential region, S05 suggests a nearby previously tested configuration.')
    print('You may accept, edit, keep the original or cancel. Inside does not guarantee PASS.')
    print('Run: choose a saved scenario and MINIMAL or TEST, then select Debug operations.')
    print('All valid inside-region scenarios can attempt the general private experiment, regardless of historical identity.')
    print('Choose tested settings when available, or your own operations. The native window is shown before confirmation.')
    print('Choose 1 for technical checks or p for offline preparation. After checks, y at Start simulation? explicitly authorizes one local run.')
    print('Original technical preflight, local confirmation, ownership, and restoration checks apply; outside-region legacy restrictions remain unchanged.')
    print('New scenarios and experiment directories use S05_DEBUG_ACTIVE names with parameters and local minute timestamps.')
    print('Results and detailed logs are retained in the registered external S05_DEBUG_ACTIVE results directory.')
    print('Read README.md and docs/STUDENT_QUICK_START_EN.md for installation, examples and result interpretation.')
    print('Historical functional PASS is not a semantic PASS or real-time qualification.')


def main_menu(s05, runs_root):
    """The original four-choice student interface, with no experiment entries."""
    while True:
        print('\n============================================================')
        print('MARTe2 Benchmark Suite — S05 MARTe Debug ACTIVE')
        print('============================================================')
        print('1) Create S05 scenario')
        print('2) Run S05 scenario')
        print('3) S05 help')
        print('0) Back to main menu')
        try:
            selection = input('Selection: ').strip()
            if selection == '0':
                print('Exit S05')
                return
            if selection == '1':
                create_scenario(s05, runs_root)
            elif selection == '2':
                scenario = select_scenario(s05)
                if scenario is not None:
                    identifier, name = scenario
                    run_scenario(s05, identifier, runs_root, scenario_name=name)
            elif selection == '3':
                show_help()
            else:
                print('Invalid menu option; no execution.')
        except (EOFError, KeyboardInterrupt):
            print('\nExit S05; no pending launch')
            return
        except (ActiveError, StudentLaunchError, MenuError, s05.ScenarioError,
                OSError, ValueError) as exc:
            print('S05_MENU_BLOCKED=' + str(exc))
