"""Private exploratory S05 route for an arbitrary authenticated inside-region plan.

Application adapter reusing the original authenticated diagnostic modules and their
DISCOVER, environment, output audit, H4 owner/closeout, typed UDP, original
matrix controller and original scientific validator. No historical IDs grant
execution. The legacy native gates and historical launcher remain unchanged.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import stat
import re
import sys

sys.path.insert(0, str(Path(__file__).absolute().parent))  # isolated Python worker import root
import s05_student_runtime as assets
import s05_student_names as names
from s05_dag_oracle import build_phase_catalog
from s05_binary_dag import counter_binding, ForceCycleJournal, validate_dynamic

ROOT = Path(__file__).absolute().parent
REQUEST_MAX = 3 * 1024 * 1024
CONNECT_S, DISCOVER_S = 10, 60
GAP_S = .030  # original ordinary-client limit; no generic 10 ms exception
MAX_ACTIVE_S = 180
MAX_NATIVE_S = 4294
CONFIRM = 'RUN S05 PRIVATE ONCE'
S06_CONFIRM = 'RUN S06 ACTIVE CAMPAIGN'


def _s06_grant(approval, request_bytes, plan):
    """Bind an explicitly approved serial run to the exact private request."""
    if (type(approval) is not dict or set(approval) != {'confirmation','plan_sha256','campaign','index','count'}
            or approval['confirmation'] != S06_CONFIRM or approval['plan_sha256'] != plan['plan_sha256']
            or type(approval['index']) is not int or type(approval['count']) is not int
            or not 1 <= approval['index'] <= approval['count'] <= 10
            or not isinstance(approval['campaign'], str)
            or not re.fullmatch(r'S06_ACTIVE_[0-9]{8}T[0-9]{6}Z_[0-9a-f]{8}',approval['campaign'])):
        raise ValueError('Invalid explicit S06 campaign approval')
    return dict(approval, request_sha256=hashlib.sha256(request_bytes).hexdigest())


def _consume_s06_grant(fd, request_bytes, plan):
    """One-use pipe from the S06 parent, not an authority stored in a plan."""
    try:
        if fd < 3 or not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ValueError('S06 approval requires an inherited pipe')
        os.set_blocking(fd, False)
        raw = os.read(fd,4097)
        if not raw or len(raw) > 4096 or os.read(fd,1):
            raise ValueError('Missing or oversized S06 approval')
    finally:
        if fd >= 3:
            os.close(fd)
    obj = json.loads(raw)
    if not isinstance(obj,dict) or obj != _s06_grant({k:v for k,v in obj.items() if k!='request_sha256'},request_bytes,plan):
        raise ValueError('S06 approval does not bind the private request')
    return obj


def _features(plan):
    import h4_i12_reuse as h4
    sets = {k: set() for k in ('trace', 'monitor', 'force', 'value')}
    for row in plan['selected']:
        for key in h4.i11_features(row['operation']):
            sets[key].add((row['source'], row['signal']))
    return sets


def timing(plan, params):
    """A bounded estimate, not a native qualification or a guarantee."""
    from s05_prudential import scenario_geometry
    from s05_tcp_preflight import evaluate_tcp_budget
    geo = scenario_geometry(params)
    if not geo['inside']:
        raise ValueError('General private route requires an inside-region scenario')
    sets = _features(plan)
    simultaneous = bool(sets['trace'] and sets['monitor'] and not sets['trace'] & sets['monitor'])
    # Readback allowance covers two nominal cycles, as opposed to assuming
    # the historical 50 ms wait works for a 1 Hz configuration.
    wait = max(.050, 2.0 / params['FREQ'])
    # Allow the original 1.5 s receive window for each requested phase,
    # plus readback and ordinary response/cleanup margin. No timing guarantee.
    windows = 1 if simultaneous else int(bool(sets['trace'])) + int(bool(sets['monitor']))
    from s05_active_runtime import UDP_DRAIN_MAX_S
    drain_reserve = 0.0 if simultaneous else windows * UDP_DRAIN_MAX_S
    reserve = 5.0 + 1.5 * windows + 2 * wait + drain_reserve
    counter_reads = 4 * len(sets['force'])
    first = evaluate_tcp_budget(plan, protocol='exploratory', control_window_s=20,
                                reserve_s=reserve, gap_s=GAP_S, additional_counter_reads=counter_reads)
    active = max(20, math.ceil(first['tcp_minimum_s'] + reserve + 5.0))
    native = max(params['DURATION'], CONNECT_S + DISCOVER_S + active + 5)
    if active > MAX_ACTIVE_S or native > MAX_NATIVE_S:
        raise ValueError('Requested native window exceeds bounded experimental runtime')
    budget = evaluate_tcp_budget(plan, protocol='exploratory', control_window_s=active,
                                 reserve_s=reserve, gap_s=GAP_S, additional_counter_reads=counter_reads)
    if not budget['feasible']:
        raise ValueError('TCP pacing estimate exceeds reserved window')
    return dict(mode='SIMULTANEOUS_DISJOINT' if simultaneous else 'SEQUENTIAL_PHASES',
                active_s=active, native_s=native, outer_s=native+17, readback_s=wait,
                gap_s=GAP_S, budget=budget, udp_drain_reserve_s=drain_reserve, scenario_duration_s=params['DURATION'], counter_probe_count=counter_reads)


def eligibility(s05, plan, catalog):
    """Independent generalized route, NOT an exception in require_private_smoke."""
    from s05_active_bridge import revalidate_plan
    from s05_prudential import scenario_geometry
    if not scenario_geometry(catalog['params'])['inside']:
        raise ValueError('Outside prudential region; general route not admitted')
    if revalidate_plan(s05, plan) != catalog:
        raise ValueError('Plan/catalog identity changed')
    if plan['profile'] not in ('MINIMAL', 'TEST'):
        raise ValueError('Unsupported Debug profile')
    if any(row['source'] != catalog['signals'][row['signal']]['data_source'] for row in plan['selected']):
        raise ValueError('General route supports authenticated producing points only')
    if len({row['signal'] for row in plan['selected']}) != len(plan['selected']):
        raise ValueError('General route needs distinct signal identities')
    return timing(plan, catalog['params'])


def historical_settings(catalog):
    """Only intact positive same-scenario plans; not a whitelist for execution."""
    from s05_prudential import load_catalog
    return sorted([c for c in load_catalog() if c['verified_positive'] and c['raw_evidence_verified']
                   and c['inside_proposed_region'] and c['functional_status'] == 'PASS'
                   and c['scenario_id'] == catalog['scenario_id'] and c['params'] == catalog['params']
                   and c['profile'] == catalog['profile'] and c['config_sha256'] == catalog['archived_config_sha256']],
                  key=lambda c: c['case_id'])


def review(plan, catalog, scope):
    print('\n=== S05 PRIVATE EXPERIMENT — REVIEW ===')
    print(f'{len(catalog["signals"])} recorded signals | {catalog["params"]["FREQ"]} Hz | {plan["profile"]}')
    print('Prudential region: INSIDE — experimental attempt, not a guaranteed PASS.')
    print('Debug: ' + ', '.join(f'{k.upper()}={scope["budget"]["counts"][k]}' for k in ('trace','monitor','force','value')))
    print(f'MONITOR period: {plan["monitor_period_ms"]} ms')
    print('Observation: ' + scope['mode'] + ' (no same-cycle or RT claim).')
    if scope['udp_drain_reserve_s']:
        print(f'Sequential UDP reception continues through OFF; bounded drain reserve: {scope["udp_drain_reserve_s"]:.1f} s.')
    if scope['counter_probe_count']:
        print(f'Semantic evidence: {scope["counter_probe_count"]} paced read-only Counter probes around FORCE/UNFORCE.')
    print(f'Scenario duration: {scope["scenario_duration_s"]} s; private native window: {scope["native_s"]} s; active window: {scope["active_s"]} s.')
    print(f'TCP pacing: 30 ms; estimated margin: {scope["budget"]["margin_s"]:.2f} s (not a guarantee).')
    print('Selected signal operations (authenticated sources):')
    groups = {}
    for item in plan['selected']:
        groups.setdefault(item['operation'], []).append(item['source']+'/'+item['signal'])
    for operation, names in groups.items():
        print('  '+operation.upper()+': '+', '.join(names))
    if plan['force_values']:
        print('Exact FORCE values (restoration checked by original controller):')
        for name, value in plan['force_values'].items():
            print(f'  {name}: {catalog["signals"][name]["expected"]} -> {value}')
    print('UDP expectations include stable downstream FORCE propagation from the scenario DAG.')
    print('Original validator and separate Counter-bounded DAG binary assessment; ownership/ACK/restore checks apply. New runs are exploratory, not ACTIVE/RT-qualified.')


def _registered_root(runs_root):
    import start
    root = assets.physical(runs_root)
    if start.ROOT != ROOT or root != start.registered_results_root():
        raise ValueError('Private registered Benchmark+ S05 results directory required')
    return root


def _save(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write('\n')


def launch(s05, runs_root, plan, catalog, scope, *, prepare_only, display_mode="concise", scenario_name=None, campaign_approval=None):
    """One isolated child after consent. No native invocation in prepare mode."""
    if eligibility(s05, plan, catalog) != scope or display_mode not in ('concise','verbose'):
        raise ValueError('Reviewed timing or display changed')
    if campaign_approval is not None:
        if prepare_only:
            raise ValueError('S06 campaign approval is not used for preparation')
        _s06_grant(campaign_approval, b'', plan)
    if not prepare_only:
        from s05_student_runtime import _require_local_terminal
        _require_local_terminal()
    root = _registered_root(runs_root)
    # The child repeats the full checks and requires its own literal confirmation.
    if scenario_name is None:
        scenario_name = names.legacy_name(s05, plan['scenario'], s05.verify(plan['scenario']))
    names.validate_name(s05, scenario_name, catalog['params'])
    work = names.allocate(root, catalog['params'], identifier=plan['scenario'])
    _save(work/'request.json', dict(plan=plan, params=catalog['params'], scope=scope, display_mode=display_mode, scenario_name=scenario_name))
    env = {'PATH':'/usr/bin:/bin', 'HOME':str(work), 'TMPDIR':str(work),
           'LANG':'C.UTF-8', 'LC_ALL':'C.UTF-8'}
    command = [sys.executable, '-I', '-B', str(ROOT/'s05_general_run.py'), '--worker', str(work)]
    if prepare_only:
        command.append('--prepare-only')
    print('Private experiment directory: '+str(work), flush=True)
    if campaign_approval is None:
        child = subprocess.Popen(command, cwd=work, env=env)
    else:
        grant = _s06_grant(campaign_approval, (work/'request.json').read_bytes(), plan)
        read_fd, write_fd = os.pipe()
        try:
            raw = json.dumps(grant,sort_keys=True).encode('ascii')
            if len(raw)>4096 or os.write(write_fd,raw)!=len(raw):
                raise ValueError('Could not deliver bounded S06 approval')
            os.close(write_fd); write_fd = None
            command += ['--s06-campaign-fd',str(read_fd)]
            child = subprocess.Popen(command,cwd=work,env=env,pass_fds=(read_fd,))
        finally:
            os.close(read_fd)
            if write_fd is not None:
                os.close(write_fd)
    interrupted = False
    while True:
        try:
            rc = child.wait()
            break
        except KeyboardInterrupt:
            interrupted = True
    print('S05_GENERAL_LAUNCHER_RC='+str(rc))
    print('Evidence directory: '+str(work))
    if interrupted or rc:
        print('STOP: preserve evidence; no automatic retry.')
    final_rc = 4 if interrupted else rc
    if campaign_approval is not None:
        return dict(launcher_rc=final_rc,run_dir=str(work),interrupted=interrupted,
                    plan_sha256=plan['plan_sha256'],campaign=campaign_approval['campaign'],
                    index=campaign_approval['index'],count=campaign_approval['count'])
    return final_rc


def _diagnostics(work):
    """Materialize the three pinned original English diagnostic modules."""
    return assets.materialize_diagnostics(work)


def _worker(work, prepare_only, s06_campaign_fd=None):
    work = assets.physical(work)
    root = _registered_root(work.parent)
    if (work.parent != root or not work.name.startswith(names.PREFIX + '_') or not work.is_dir()
            or work.stat().st_uid != os.getuid() or work.stat().st_mode & 0o077
            or {p.name for p in work.iterdir()} != {'request.json'}):
        raise ValueError('Expected fresh owner-private experiment directory')
    if s06_campaign_fd is not None and prepare_only:
        raise ValueError('S06 approval cannot be used in preparation mode')
    if prepare_only:
        assets._offline_guard(work)
    else:
        from s05_student_runtime import _require_local_terminal
        _require_local_terminal()
    # Authenticate candidate and the original static runtime before use.
    import start
    start.check_payload()
    request_path = assets.physical(work/'request.json')
    if not request_path.is_file() or request_path.stat().st_size > REQUEST_MAX:
        raise ValueError('Invalid experiment request')
    request_bytes = request_path.read_bytes()
    request = json.loads(request_bytes)
    if set(request) != {'params','plan','scope','display_mode','scenario_name'} or request['display_mode'] not in ('concise','verbose'):
        raise ValueError('Unexpected request fields')
    grant = None if s06_campaign_fd is None else _consume_s06_grant(s06_campaign_fd,request_bytes,request['plan'])
    private = assets.materialize_runtime(work)
    diagnostic = _diagnostics(work)
    # Original generator and all native dependencies come from the authenticated
    # private static copy; the new policy module stays in the candidate.
    sys.path[:0] = [str(private), str(private/'suite/scenarios/S05_academic'), str(diagnostic)]
    import s05_extreme as original
    assets.verify_runtime(private)
    assets.verify_diagnostics(diagnostic)
    import s05
    import s05_debug_idle_adapter as adapter
    import h4_i12_reuse as h4
    import s05_active_runtime as rt
    import s05_exact33_native as native
    from s05_h4_selection import scenario_catalog
    from validate_s05_binary import validate
    from run_exact33_experiment import _other_marte_processes
    params = s05.normalized_params(request['params'])
    names.validate_name(s05, work.name, params)
    names.validate_name(s05, request['scenario_name'], params)
    plan = request['plan']
    # Recreate only the requested scenario in the private copy. Verify the
    # reconstructed plan against the source before any native operation.
    s05.SCENARIOS = work/'scenarios'
    _, folder, info = s05.generate(params)
    catalog = scenario_catalog(s05, folder.name, plan['profile'])
    scope = eligibility(s05, plan, catalog)
    if scope != request['scope']:
        raise ValueError('Request/timing identity mismatch')
    config_info, config = adapter.checked_source(folder.name, plan['profile'])
    if config_info != info:
        raise ValueError('Scenario identity changed during preparation')
    evidence = work/'evidence'; evidence.mkdir(mode=0o700)
    setup = evidence/'setup'; setup.mkdir(mode=0o700)
    adapter.prepare(folder.name, plan['profile'], str(setup))
    derived = setup/'configuration_debug_idle.marte'
    if derived.read_bytes() != config + adapter.DEBUG_APPEND:
        raise ValueError('Derived configuration mismatch')
    (work/'native_runs').mkdir(mode=0o700)
    _save(evidence/'plan.json', plan)
    _save(evidence/'scope.json', dict(schema='S05_GENERAL_PRIVATE_EXPLORATORY_1', **scope,
          scenario=folder.name, scenario_name=request['scenario_name'], run_name=work.name,
          params=params, profile=plan['profile'], plan_sha256=plan['plan_sha256'],
          original_config_sha256=hashlib.sha256(config).hexdigest(), derived_config_sha256=original.sha(derived),
          historical_results_preserved=True, official_active_pass=False, real_time_qualified=False))
    _save(evidence/'generated_scenario_info.json', info)
    print('GENERAL_PLAN_IDENTITY=PASS')
    print('Scenario: '+request['scenario_name'])
    print('Experiment: '+work.name)
    review(plan, catalog, scope)
    if prepare_only:
        _, oracle = build_phase_catalog(s05, plan, catalog)
        _save(evidence/'dag_observation_oracle.json', oracle)
        print('DAG_OBSERVATION_ORACLE=PREPARED')
        print('GENERAL_PREPARATION=PASS; NATIVE_EXECUTION=NO')
        return 0
    # Technical preflight: no new native code may skip original ownership,
    # environment, binary or runtime isolation checks.
    api = dict(h4=h4, rt=rt, native=native, validate=validate, scenario=folder.name, scenario_name=request['scenario_name'],
               _other_marte_processes=_other_marte_processes)
    original.preflight(api)
    original_env = original.environment(private, work/'native_runs')
    env = {'PATH':'/usr/bin:/bin','HOME':str(work),'TMPDIR':str(work),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8'}
    for key in ('MARTE2_ROOT','MARTE2_COMPONENTS_ROOT','MARTE_TARGET','MARTE_APP',
                'H4_REAL_MARTE_APP','H4_DEBUGSERVICE_SO','H4_TCPLOGGER_SO',
                'MARTE_ACADEMIC_RUNS_ROOT','PYTHONDONTWRITEBYTECODE','LD_LIBRARY_PATH'):
        env[key] = original_env[key]
    if not os.access(env['H4_REAL_MARTE_APP'], os.X_OK) or not os.access(env['MARTE_APP'], os.X_OK):
        raise ValueError('Private MARTe2 executable unavailable')
    estimate = s05.file_size_estimate(dict(params,DURATION=scope['native_s']))
    if shutil.disk_usage(work).free < 2*estimate + 64*1024*1024:
        raise ValueError('Insufficient disk for private run and evidence')
    if grant is None and input('Type '+CONFIRM+' to launch (anything else cancels): ').strip() != CONFIRM:
        print('CANCELLED=YES; NATIVE_EXECUTION=NO')
        return 2
    if grant is not None:
        if request_path.read_bytes() != request_bytes:
            raise ValueError('S06 private request changed after approval')
        _save(evidence/'s06_campaign_grant.json',grant)
        api['s06_campaign_display'] = True
    # Repeat static/plan/derivative checks after the local human decision.
    assets.verify_runtime(private)
    assets.verify_diagnostics(diagnostic)
    if eligibility(s05,plan,catalog) != scope:
        raise ValueError('Reviewed plan or timing changed before launch')
    adapter.verify_prepared(folder.name,plan['profile'],str(setup))
    if not os.access(env['H4_REAL_MARTE_APP'],os.X_OK) or not os.access(env['MARTE_APP'],os.X_OK):
        raise ValueError('Private MARTe2 executable unavailable')
    if shutil.disk_usage(work).free < 2*estimate + 64*1024*1024:
        raise ValueError('Insufficient disk for private run and evidence')
    original.preflight(api)
    return _run(private, work, api, original, derived, evidence, plan, catalog, scope, env, request['display_mode'])


def requested_observations_ok(control, sets):
    """Never rewrite the original controller result; absent phases are N/A."""
    n = len(sets['force'])
    expected_names = {name for _,name in set().union(*sets.values())}
    return (control.get('errors') == [] and
            any(e.get('event')=='FINAL_TCP_OWNERSHIP_VERIFIED' for e in control.get('events',[])) and
            all(control.get(key) == n for key in ('force_ack_count','force_observed_count','unforce_ack_count','restored_count')) and
            all(control.get(key+'_status') == 'TYPED_UDP_OBSERVED_ONLY' for key in ('trace','monitor') if sets[key]) and
            set(control.get('baseline_observed', {})) == expected_names)


def _print_student_summary(result, plan, scope):
    """Explain already-recorded results; do not modify evidence or acceptance."""
    validation = result.get('scientific_validation', {})
    dynamic = result.get('dynamic_scientific_validation', {})
    has_force = bool(plan['force_values'])
    functional = validation.get('FUNCTIONAL_BINARY_STATUS', 'NOT_DEMONSTRATED')
    static = validation.get('SEMANTIC_BINARY_STATUS', 'NOT_DEMONSTRATED')
    dynamic_status = dynamic.get('DYNAMIC_SEMANTIC_BINARY_STATUS',
                                 'NOT_DEMONSTRATED' if has_force else 'NOT_APPLICABLE_NO_FORCE')
    applicable = dynamic_status if has_force else static
    print('\n=== EXPERIMENT SUMMARY ===')
    print('Observation/control workflow: ' + result['status'])
    print('Functional binary validation: ' + functional)
    print('Applicable signal-value validation: ' + applicable +
          (' (FORCE-aware dynamic check)' if has_force else ' (unforced static check)'))
    if has_force:
        print('Unforced static comparison: ' + static + ' (retained for reference)')
        if static == 'FAIL':
            print('The static validator compares against the unforced baseline. FORCE can intentionally change those values.')
        if dynamic_status == 'PASS_BOUNDED_TRANSITIONS':
            print('The dynamic check passed within permitted transition bounds; exact intra-cycle order is not demonstrated.')
        elif dynamic_status == 'PASS':
            print('The applicable dynamic check passed.')
        else:
            print('The applicable dynamic check did not establish a PASS. A FORCE request does not excuse a real mismatch.')
    else:
        if static != 'PASS':
            print('No FORCE was requested. The static check did not establish a PASS.')
        else:
            print('Dynamic validation is not applicable: no FORCE was requested.')
    accepted = (result['status'] == 'EXPLORATORY_COMPLETE' and functional == 'PASS'
                and (applicable in ('PASS', 'PASS_BOUNDED_TRANSITIONS') if has_force else applicable == 'PASS'))
    print('Exploratory result: ' + ('COMPLETE (applicable checks passed)' if accepted
                                    else 'NOT ACCEPTED (see technical results below)'))
    closeout = result.get('closeout', {}).get('status', 'NOT_DEMONSTRATED')
    print('Session closeout: ' + closeout)
    if closeout == 'RESIDUAL_SESSION_TERMINATED':
        print('Owned residual processes were terminated; this is not a normal CLEAN closeout.')
    elif closeout == 'CLOSEOUT_UNVERIFIED':
        print('Session closeout could not be verified. Preserve evidence; do not retry automatically.')
    print('Native evidence closure: ' + ('VERIFIED' if result.get('native_evidence_closed') is True else 'NOT VERIFIED'))
    resources = result.get('resources')
    if not isinstance(resources, dict):
        print('Resource sampling: NOT AVAILABLE')
    else:
        status = resources.get('status', 'NOT_DEMONSTRATED')
        print('Resource sampling: ' + str(status))
        elapsed = resources.get('elapsed_s')
        if type(elapsed) in (int, float):
            print(f'  Sampling elapsed: {elapsed:.3f} s; private native window: {scope["native_s"]} s.')
        if resources.get('duration_limit_reached') is True:
            print('  Sampling duration limit reached: resource measurements do not cover the full experiment.')
        complete = resources.get('complete_process_cpu_intervals')
        valid = resources.get('group_cpu_valid_intervals')
        if type(complete) is int and type(valid) is int and complete < valid:
            print(f'  Complete process CPU coverage: {complete}/{valid} valid group CPU intervals.')
        if resources.get('samples_with_warnings') or resources.get('sampler_errors'):
            print('  Sampler warnings or errors are recorded; consult resource_summary.json.')
        if status == 'DEGRADED':
            print('  DEGRADED means limited diagnostic resource coverage or quality, not an experiment verdict.')
        print('  Resource measurements are diagnostic, not real-time qualification.')
    print('Real-time qualification: NO; official ACTIVE pass: NO.')
    print('=== ORIGINAL TECHNICAL RESULTS ===')


def _run(root, work, api, original, derived, evidence, plan, catalog, scope, env, display_mode):
    """Generalized orchestration of the existing original EXTREME controller.

    The native wire, resolver, observers, pacing and closeout are reused, not
    implemented again. The only changes are input identity, explicit timing,
    phase selection and requested-operation reporting.
    """
    import socket
    import threading
    import time
    from datetime import datetime, timezone
    from s05_diag65_discovery import run_discovery
    from s05_diag65_metrics import ResourceSampler
    from s05_h4_live_view import PacedH4Wire, StudentView
    h4, rt, native = api['h4'], api['rt'], api['native']
    sets = _features(plan)
    result = dict(schema='S05_GENERAL_RESULT_1', status='INCOMPLETE', scenario=plan['scenario'],
                  scenario_name=api.get('scenario_name', plan['scenario']), run_name=work.name,
                  plan_sha256=plan['plan_sha256'], started_utc=datetime.now(timezone.utc).isoformat(),
                  errors=[], native_started=False, discovery_trusted=False, official_active_pass=False,
                  real_time_qualified=False, observation_mode=scope['mode'])
    proc = session = sampler = control = udp = capture = watcher = continuous = journal = None
    launch_time = None
    watch_stop = threading.Event()
    mirror_stop = threading.Event(); mirror = None
    try:
        import s05
        phase_catalog, oracle = build_phase_catalog(s05, plan, catalog)
        _save(evidence/'dag_observation_oracle.json', oracle)
        original.preflight(api)
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.settimeout(.15)
        udp.bind(('127.0.0.1', h4.UDP_PORT))
        command = ['/bin/bash', str(root/'suite/common/marte_runner.sh'),
                   api['scenario']+'_'+plan['profile']+'_GENERAL', str(derived), 'State1', str(scope['native_s'])]
        result['runner_command'] = command
        capture = (evidence/'native_launcher.log').open('xb')
        proc = subprocess.Popen(command, cwd=root, env=env, stdout=capture,
                                stderr=subprocess.STDOUT, start_new_session=True)
        launch_time = time.monotonic()
        result['native_started'] = True
        session = h4.i12_record_private_session(proc)
        if api.get('s06_campaign_display') and display_mode == 'verbose':
            # Presentation cannot change the original native decision.
            try:
                from s05_student_private_launch import _mirror_student_log
                mirror = threading.Thread(target=_mirror_student_log,
                           args=(evidence/'native_launcher.log',mirror_stop,'verbose'),daemon=True)
                mirror.start()
            except (OSError, RuntimeError, ImportError) as exc:
                mirror = None
                print('S06 live display unavailable: '+str(exc),flush=True)
        sampler = ResourceSampler(session, members=h4.i12_session_members, interval_s=.5,
                                  max_duration_s=min(scope['outer_s'], 90.0))
        sampler.start()
        limit = time.monotonic()+CONNECT_S
        while time.monotonic() < limit and proc.poll() is None:
            try:
                control = socket.create_connection(('127.0.0.1', h4.TCP_PORT), timeout=.25)
                break
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(.05)
        if control is None:
            raise ValueError('DebugService not listening within 10 s')
        # Same read-only DISCOVER ordering as the original extreme adapter.
        print('DISCOVER: no mutation before positive private TCP ownership.', flush=True)
        outcome = run_discovery(control, process_alive=lambda:proc.poll() is None, timeout_s=DISCOVER_S)
        result['discovery'] = outcome.result
        (evidence/'discover_raw.bin').write_bytes(outcome.raw)
        _save(evidence/'discovery_result.json', outcome.result)
        if not outcome.result['complete']:
            raise ValueError('DISCOVER_FAILED_NO_ACTIVE_COMMANDS')
        proof = h4.i12_attest_force_tcp_owner(control, proc, session)
        pins = (proof['listener_inode'], proof['accepted_inode'], proof['leader_starttime'])
        result['tcp_owner'] = proof
        result['discovery_trusted'] = True
        def attest():
            fresh = h4.i12_attest_force_tcp_owner(control, proc, session)
            return (fresh['listener_inode'], fresh['accepted_inode'], fresh['leader_starttime']) == pins
        ids, missing = native.map_exact_forcing_and_passive(outcome.chunks, plan, matrix_mode=True)
        if len(ids) != len(plan['selected']) or missing:
            _save(evidence/'mapping_missing.json', missing)
            raise ValueError('Authenticated mapping incomplete; no active commands')
        _save(evidence/'mapping.json', {k[0]+'/'+k[1]:{'canonical':v[0],'id':v[1]} for k,v in ids.items()})
        if sets['force']:
            journal = ForceCycleJournal(plan, counter_binding(outcome.chunks, ids, plan['profile']))
        if not attest():
            raise ValueError('Ownership changed after DISCOVER')
        transport = rt.H4Transport(control, rt.ObservedProcess(proc.pid))
        view = StudentView()
        wire = PacedH4Wire(transport, view if display_mode=='verbose' else StudentView(out=lambda _:None), interval=GAP_S)
        forced = {k:plan['force_values'][k[1]] for k in sets['force']}
        both = continuous = None
        if scope['mode'] == 'SIMULTANEOUS_DISJOINT':
            both = rt.SimultaneousUDP(udp, plan, phase_catalog, {k:v[1] for k,v in ids.items()},
                                      forced, sets['trace'], sets['monitor'])
        elif sets['trace'] or sets['monitor']:
            continuous = rt.ContinuousSequentialUDP(udp, plan, phase_catalog,
                         {k:v[1] for k,v in ids.items()}, forced, sets['trace'], sets['monitor'], evidence)
        def observe(active_ids, forced_values):
            # A generalized route must use its explicit continuous receiver.
            # Empty phases (including VALUE-only) have no UDP observations.
            if active_ids:
                raise ValueError('Unexpected legacy UDP path in generalized experiment')
            return False
        active_start = time.monotonic()
        def track_end():
            while not watch_stop.wait(.05):
                if proc.poll() is not None or time.monotonic() >= active_start + scope['active_s'] + 5:
                    transport.capture.runner_done.set()
                    return
        watcher = threading.Thread(target=track_end, daemon=True); watcher.start()
        result['control'] = native.experiment_protocol(plan, catalog, wire, ids, attest, observe,
                    lambda:time.sleep(scope['readback_s']), active_start+scope['active_s'],
                    event_sink=view.event, matrix_mode=True, simultaneous=both, phase_reporting=True, continuous=continuous, cycle_journal=journal)
        result['requested_observations_complete'] = requested_observations_ok(result['control'], sets)
        result['trace_requested_status'] = result['control']['trace_status'] if sets['trace'] else 'NOT_REQUESTED'
        result['monitor_requested_status'] = result['control']['monitor_status'] if sets['monitor'] else 'NOT_REQUESTED'
        result['status'] = 'EXPLORATORY_COMPLETE' if result['requested_observations_complete'] else 'EXPLORATORY_FAILED'
    except KeyboardInterrupt:
        result['status'] = 'INTERRUPTED'; result['errors'].append('KeyboardInterrupt during trial')
    except Exception as exc:
        result['status'] = 'TRIAL_ERROR'; result['errors'].append(type(exc).__name__+': '+str(exc))
    finally:
        watch_stop.set()
        if watcher is not None:
            watcher.join(timeout=1)
        if continuous is not None and not continuous.closed:
            try: continuous.close()
            except (OSError, RuntimeError, ValueError) as exc:
                result['errors'].append('Sequential receiver closeout: '+str(exc))
        for name, sock in (('TCP',control),('UDP',udp)):
            if sock is not None:
                try: sock.close()
                except OSError as exc: result['errors'].append('Close '+name+': '+str(exc))
        if proc is not None:
            try:
                if result['status'] == 'EXPLORATORY_COMPLETE':
                    while proc.poll() is None and time.monotonic()-launch_time < scope['outer_s']:
                        time.sleep(.25)
                # On failure do not wait out a long newly chosen duration.
                # Only the original authenticated owned-session closeout may
                # signal a group. No broad process-name kill or retry.
                result['closeout'] = h4.i12_shutdown_and_audit_owned_session(proc,session)
                proc.wait(timeout=3)
                result['runner_returncode'] = proc.returncode
            except BaseException as exc:
                result['errors'].append('Closeout: '+type(exc).__name__+': '+str(exc))
        else:
            result['closeout']={'status':'NOT_STARTED'}
        closed = bool(proc is not None and proc.poll() is not None and result['closeout'].get('status') in ('CLEAN','RESIDUAL_SESSION_TERMINATED'))
        try:
            result['postrun_ports_clear'] = h4.i12_tcp_and_udp_ports_clear() is True
            result['postrun_foreign_processes'] = api['_other_marte_processes']()
            if not result['postrun_ports_clear'] or result['postrun_foreign_processes']:
                closed=False; result['errors'].append('Postrun process/ports not clean')
        except Exception as exc:
            closed=False; result['errors'].append('Postrun audit unavailable: '+str(exc))
        result['native_evidence_closed'] = closed
        if sampler is not None:
            try:
                sampler.stop(); result['resources'] = sampler.write(evidence)
                result['resource_sampling_cap_s'] = 90
            except Exception as exc: result['errors'].append('Resource sampler: '+str(exc))
        if capture is not None: capture.close()
        mirror_stop.set()
        if mirror is not None:
            mirror.join(timeout=1)
        if journal is not None:
            try:
                _save(evidence/'force_counter_journal.json', journal.evidence())
            except Exception as exc:
                journal.invalidate('Counter journal evidence could not be saved: '+str(exc))
                result['errors'].append('Counter journal: '+str(exc))
        if closed:
            try:
                nr, validation = original.native_outputs(work, derived, api)
                result['native_run'] = str(nr)
                result['scientific_validation'] = validation
                _save(evidence/'validation_original.json', validation)
                if plan['force_values']:
                    # Original native_outputs authenticates the finalized manifest and config.
                    # Bind this additional read to the original sealed binary, not to observations.
                    pinned = [line.split('  ',1)[0] for line in (nr/'results.sha256').read_text('ascii').splitlines()
                              if line.split('  ',1)[-1] == 's05_output.bin']
                    if len(pinned) != 1:
                        raise ValueError('Missing unique native binary hash')
                    dynamic = validate_dynamic(s05, plan, catalog, nr/'s05_output.bin', validation,
                              journal.evidence() if journal is not None else None, result.get('control'), pinned[0])
                    result['dynamic_scientific_validation'] = dynamic
                    _save(evidence/'validation_dynamic.json', dynamic)
            except Exception as exc: result['errors'].append('Native outputs: '+str(exc))
        if 'control' in result:
            _save(evidence/'controller_result.json', result['control'])
        if result['status']=='EXPLORATORY_COMPLETE' and (not closed or result['closeout'].get('status')!='CLEAN' or result['errors'] or 'scientific_validation' not in result):
            result['status']='EVIDENCE_OR_CLOSEOUT_INCOMPLETE'
        if plan['force_values']:
            result['dynamic_semantic_status'] = result.get('dynamic_scientific_validation',{}).get('DYNAMIC_SEMANTIC_BINARY_STATUS','NOT_DEMONSTRATED')
        else:
            result['dynamic_semantic_status'] = 'NOT_APPLICABLE_NO_FORCE'
        result['ended_utc']=datetime.now(timezone.utc).isoformat()
        _save(evidence/'result.json', result)
        # Keep raw evidence in place; no historical result is overwritten.
        files = sorted(p for p in evidence.rglob('*') if p.is_file())
        if closed: files += sorted(p for p in (work/'native_runs').rglob('*') if p.is_file())
        with (evidence/'evidence.sha256').open('x',encoding='ascii') as f:
            for path in files:
                original.physical(path)
                f.write(original.sha(path)+'  '+path.relative_to(work).as_posix()+'\n')
        _print_student_summary(result, plan, scope)
        print('GENERAL_RESULT='+result['status'])
        validation=result.get('scientific_validation',{})
        print('FUNCTIONAL_BINARY_STATUS='+str(validation.get('FUNCTIONAL_BINARY_STATUS','NOT_DEMONSTRATED')))
        print('SEMANTIC_BINARY_STATUS='+str(validation.get('SEMANTIC_BINARY_STATUS','NOT_DEMONSTRATED')))
        dynamic_status = result.get('dynamic_scientific_validation',{}).get('DYNAMIC_SEMANTIC_BINARY_STATUS',
                         'NOT_DEMONSTRATED' if plan['force_values'] else 'NOT_APPLICABLE_NO_FORCE')
        print('DYNAMIC_SEMANTIC_BINARY_STATUS='+dynamic_status)
        assessment = result.get('dynamic_scientific_validation',{})
        if dynamic_status == 'FAIL' and assessment.get('first_error'):
            print('DYNAMIC_FIRST_ERROR='+json.dumps(assessment['first_error'],sort_keys=True))
        elif dynamic_status == 'NOT_DEMONSTRATED' and assessment.get('reason'):
            print('DYNAMIC_REASON='+assessment['reason'])
        print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO')
        print('Evidence: '+str(evidence/'result.json'))
        if result['errors']: print('Errors: '+repr(result['errors']))
    return 0 if (result['status']=='EXPLORATORY_COMPLETE' and result.get('scientific_validation',{}).get('FUNCTIONAL_BINARY_STATUS')=='PASS'
                 and ((not plan['force_values'] and result.get('scientific_validation',{}).get('SEMANTIC_BINARY_STATUS')=='PASS')
                      or (plan['force_values'] and result.get('dynamic_scientific_validation',{}).get('DYNAMIC_SEMANTIC_BINARY_STATUS') in ('PASS','PASS_BOUNDED_TRANSITIONS')))) else 4


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',required=True,type=Path)
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--s06-campaign-fd',type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    try: sys.exit(_worker(args.worker,args.prepare_only,args.s06_campaign_fd))
    except KeyboardInterrupt:
        print('CANCELLED_OR_INTERRUPTED; preserve private evidence; no retry',file=sys.stderr);sys.exit(4)
    except Exception as exc:
        print('S05_GENERAL_BLOCKED='+type(exc).__name__+': '+str(exc),file=sys.stderr);sys.exit(3)
