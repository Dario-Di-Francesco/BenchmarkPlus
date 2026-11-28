#!/usr/bin/env python3
"""S06 ACTIVE: direct Core/IDLE navigation, original S05 guided selection.
Private DEV only; explicit campaign confirmation and authenticated plan required.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import sys

import s06_active_engine as engine
import s06_active_display as presentation

class MenuAbort(Exception):
    pass


def ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise MenuAbort() from exc


def ask_number(prompt, maximum, zero=True):
    value = ask(prompt)
    if zero and value == '0':
        return None
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= maximum:
        raise engine.Stop('INVALID_MENU_NUMBER')
    return int(value)


def create_scenario(source):
    """Same S05 scientific archive generator as Core/IDLE; never native ACTIVE."""
    s05 = source['s05']
    params = {}
    defaults = dict(s05.DEFAULTS, DURATION=20)
    print('\n=== Create S05 scenario ===')
    print('Press Enter for a default, or c to cancel.')
    for key in s05.PARAMETERS:
        value = ask(f'{key} [{defaults[key]}]: ')
        if value.lower() == 'c':
            print('CANCELLED: no scenario created')
            return
        params[key] = value or defaults[key]
    normalized = s05.normalized_params(params)
    print('Parameters:', ', '.join(f'{k}={normalized[k]}' for k in s05.PARAMETERS))
    from s05_prudential import show_creation_preview
    show_creation_preview(normalized)
    if ask('Create scenario? [y/N]: ').lower() != 'y':
        print('CANCELLED: no scenario created')
        return
    folder,identifier,info = source['names'].create(s05,normalized)
    print('CREATED:',folder.name)
    print('Scientific identity:',identifier)
    print('Path:',folder)
    print('Frequency:',info['params']['FREQ'],'Hz | Duration:',info['params']['DURATION'],'s')
    print('Profiles: MINIMAL, TEST')
    print('NOT RUN IN MARTe2')


def select_scenario(s05):
    """Keep the S06 direct menu; reuse S05's verified descriptive archives."""
    import s05_student_names as names
    while True:
        print('\n=== S06 MARTe Debug ACTIVE — Select scenario ===')
        available=[]; represented=set()
        root=names.archive_root(s05)
        if root.exists() or root.is_symlink():
            names._owned_dir(root)
            for folder in sorted(root.iterdir()):
                if not folder.name.startswith(names.PREFIX+'_'): continue
                try:
                    identifier,info=names.verify_archive(s05,folder)
                    available.append((identifier,folder.name,info)); represented.add(identifier)
                except (OSError,ValueError,RuntimeError) as exc:
                    print(folder.name+' [INVALID: '+str(exc)+']')
        for identifier in s05.saved_scenarios():
            if identifier in represented: continue
            info=s05.verify(identifier)
            available.append((identifier,names.legacy_name(s05,identifier,info),info))
        if not available:
            print('No archived scenarios. Create a scenario first.'); return None
        for idx,(identifier,label,info) in enumerate(available,1):
            print(f'{idx}) {label}'+(' [bundled/legacy timestamp]' if identifier not in represented else ''))
        print('0) Back')
        raw=ask('Select scenario: ')
        if raw=='0': return None
        if not re.fullmatch(r'[0-9]+',raw,re.ASCII) or not 1<=int(raw)<=len(available):
            print('Invalid scenario selection.');continue
        identifier,label,info=available[int(raw)-1]
        print('\nScenario:',label)
        print('Scientific identity:',identifier)
        print('Parameters:',', '.join(f'{k}={info["params"][k]}' for k in s05.PARAMETERS))
        print('Archived profiles: MINIMAL, TEST')
        if ask('Use this scenario? [y/N]: ').lower()=='y':
            engine.require(s05.verify(identifier)==info,'ARCHIVED_SCENARIO_CHANGED_AFTER_SELECTION')
            return identifier,label,info
        print('Scenario not confirmed.')


def select_signals(catalog):
    """Reuse the new S05 selector while retaining the individual S06 UX."""
    from s05_student_flow import _select_operations,_choose_force_value
    from s05_h4_selection import make_s05_plan
    import s05_h4_r42_guided as guided
    import h4_i12_reuse as h4
    selection=_select_operations(catalog,quick=False)
    if selection is None: return None
    names,operations=selection;forces={}
    for name,operation in operations.items():
        if 'force' in h4.i11_features(operation):
            value=_choose_force_value(name,catalog['signals'][name])
            if value is None: return None
            forces[name]=value
    monitor=any('monitor' in h4.i11_features(op) for op in operations.values())
    period=guided.choose_monitor_period() if monitor else 500
    if period is None: return None
    points={name:(catalog['signals'][name]['data_source'],) for name in names}
    return make_s05_plan(catalog,points,operations,forces,monitor_period_ms=period)


def choose_purpose():
    """Same three campaign purposes as Core/IDLE; native AD_HOC is capped at 10."""
    while True:
        print('\n=== S06 MARTe Debug ACTIVE — Run mode ===')
        print('1) DEVELOPMENT — 3 runs')
        print('2) ACCEPTANCE — 10 runs')
        print('3) AD_HOC_TEST — Custom runs')
        print('4) Back')
        option = ask('Selection: ')
        if option in ('0', '4'):
            return None
        if option == '1':
            return ('DEVELOPMENT', None)
        if option == '2':
            return ('ACCEPTANCE', None)
        if option == '3':
            raw = ask('Number of serial runs (1–10, 0 to cancel): ')
            if raw == '0':
                continue
            if re.fullmatch(r'[0-9]+', raw, re.ASCII) and 1 <= int(raw) <= 10:
                return ('AD_HOC_TEST', int(raw))
            print('Invalid number of runs; allowed 1–10.')
            continue
        print('Invalid run mode.')


def choose_profile():
    """DIAGNOSTIC is intentionally absent in the S06 ACTIVE student UX."""
    while True:
        print('\n=== S06 MARTe Debug ACTIVE — Select profile ===')
        print('1) MINIMAL')
        print('2) TEST')
        print('3) Back')
        choice = ask('Selection: ')
        if choice in ('0', '3'):
            return None
        profile = {'1':'MINIMAL', '2':'TEST'}.get(choice)
        if profile is not None:
            return profile
        print('Invalid profile.')


def show_previous_campaigns(source, display_mode='FULL'):
    """Read-only historic viewer, limited to this extraction and SHA sealed."""
    root = engine.registered_root(source)
    campaigns = presentation.list_history(root / engine.NAMESPACE)
    if not campaigns:
        print('S06_ACTIVE_HISTORY=NONE: no previous campaigns in this extraction')
        return
    print('\n=== Previous S06 ACTIVE campaigns (read-only) ===')
    for idx, folder in enumerate(campaigns, 1):
        print(f'{idx}) {folder.name}')
    chosen = ask_number('Campaign number (0 to cancel): ', len(campaigns))
    if chosen is not None:
        presentation.render_history_campaign(campaigns[chosen - 1], display_mode)


def run_simulation(source):
    """Original S06 navigation and single confirmation; SEMANTIC producer."""
    chosen=select_scenario(source['s05'])
    if chosen is None: return
    scenario,label,info=chosen
    from s05_h4_selection import scenario_catalog
    from debug_active_menu import save_offline_plan
    from s05_prudential import scenario_geometry
    if not scenario_geometry(info['params'])['inside']:
        raise engine.Stop('OUTSIDE_S05_SEMANTIC_PRUDENTIAL_REGION: select or create another scenario')
    while True:
        selected_mode=choose_purpose()
        if selected_mode is None:return
        purpose,runs=selected_mode
        while True:
            profile=choose_profile()
            if profile is None:break
            fresh=source['s05'].verify(scenario)
            engine.require(fresh==info,'ARCHIVED_SCENARIO_CHANGED_AFTER_SELECTION')
            catalog=scenario_catalog(source['s05'],scenario,profile)
            print('Private academic DEV: TRACE / VALUE / MONITOR and FORCE on authenticated R/S signals.')
            print('Known CycleTime MONITOR refusal: select TRACE + VALUE for this signal.')
            plan=select_signals(catalog)
            if plan is None:
                print('CANCELLED: no campaign started');return
            engine.require(plan.get('duration_sufficient') is True,'S05_PLAN_DURATION_INSUFFICIENT')
            scope=source['scope'](source['s05'],plan,catalog)
            count=engine.run_count(purpose,runs)
            engine.scenario_label(source,plan,label)
            print('\n=== S06 MARTe Debug ACTIVE — Confirm campaign ===')
            print('Scenario:',label)
            print('Scientific identity:',scenario)
            print('Parameters:',', '.join(f'{k}={fresh["params"][k]}' for k in source['s05'].PARAMETERS))
            print('Purpose:',purpose,'| Profile:',profile,'| Runs:',count)
            source['general'].review(plan,catalog,scope)
            print('PLAN_SHA256='+plan['plan_sha256'])
            print('Log display: FULL (original S05/MARTe2 evidence during and after runs)')
            print('SEMANTIC producer: nominal duration is NOT the private native window.')
            print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO')
            print('The campaign runs serially; the first unverified run stops further execution.')
            if ask('Start benchmark? [y/N]: ').lower()!='y':
                print('CANCELLED: no campaign started');return
            path=save_offline_plan(plan,engine.registered_root(source))
            reviewed=engine.preflight(source,path,label)
            engine.require(reviewed['plan_sha256']==plan['plan_sha256'] and reviewed['scenario']==scenario
                           and reviewed['profile']==profile and reviewed['scope']==scope,'CONFIRMED_PLAN_CHANGED')
            previous=os.environ.get('S06_ACTIVE_NATIVE_GO')
            os.environ['S06_ACTIVE_NATIVE_GO']='YES'
            try:
                rc=engine.execute(source,path,reviewed,purpose,count,engine.APPROVAL,display_mode='FULL')
            finally:
                if previous is None: os.environ.pop('S06_ACTIVE_NATIVE_GO',None)
                else: os.environ['S06_ACTIVE_NATIVE_GO']=previous
            print('S06_ACTIVE_CAMPAIGN_EXIT_CODE='+str(rc));return


def show_help():
    print('\nS06 MARTe Debug ACTIVE — Student help')
    print('Create archives S05 scenarios. Run simulation goes directly to scenario selection.')
    print('MINIMAL/TEST; DEVELOPMENT=3, ACCEPTANCE=10, AD_HOC_TEST=1..10 serial runs.')
    print('The S05 SEMANTIC prudential region and TCP budget control admission; no guarantee of PASS.')
    print('All authenticated scientific R/S signals may be selected individually; timing signals remain read-only.')
    print('TCP pacing is 30 ms; nominal, active and private native durations are separate.')
    print('The new S05 producer records Counter mutation brackets and a separate dynamic binary assessment.')
    print('Use TRACE + VALUE on CycleTime; MONITOR refusal remains open.')
    print('Start benchmark? [y/N]: y authorizes one local campaign; CLI requires separate GO and exact approval.')
    print('No retry; incomplete evidence, nonzero S05 exit or unverified closeout stops the campaign.')
    print('Physical ASCII-safe writable path; normal Ubuntu 22.04 x86-64 user, Python 3.10, Bash and GNU tools.')
    print('Results are private under the Benchmark+ central S06_DEBUG_ACTIVE namespace. Use a fresh installation after a move; no evidence relocation.')
    print('Default scenario duration is 20 seconds. FULL shows original logs; --history reads sealed campaigns.')
    print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO. See the integration report for native qualification limits.')


def main():
    os.umask(0o077)
    try:
        source = engine.load_source()
        source['start'].register_results()  # Only normal menu; never --check.
        while True:
            print('\n============================================================')
            print('MARTe2 Benchmark Suite — S06 MARTe Debug ACTIVE')
            print('============================================================')
            print('1) Create scenario')
            print('2) Run simulation')
            print('3) Help')
            print('4) Exit')
            try:
                selection = ask('Selection: ')
                if selection == '4':
                    print('Exit S06 ACTIVE')
                    return 0
                if selection == '1':
                    create_scenario(source)
                elif selection == '2':
                    run_simulation(source)
                elif selection == '3':
                    show_help()
                else:
                    print('Invalid selection; no execution.')
            except MenuAbort:
                print('\nCANCELLED: no pending native launch')
                return 0
            except (engine.Stop, ValueError, RuntimeError, OSError, KeyError) as exc:
                print('S06_ACTIVE_MENU_BLOCKED=' + str(exc))
    except (engine.Stop, ValueError, RuntimeError, OSError, ImportError) as exc:
        print('S06_ACTIVE_START_BLOCKED=' + str(exc), file=sys.stderr)
        return 20


if __name__ == '__main__':
    sys.exit(main())
