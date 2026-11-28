"""Authenticated integrated registration and admission adapters for Comparative Statistics."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import types
from tempfile import TemporaryDirectory

import statistics_menu as core_menu
import statistics_s04_idle_menu as idle_menu
from statistics_academic import (h4_adapter as h4, s04_active_adapter as active,
                                 s04_active_menu, s04_active_raw, s04_adapter as core,
                                 s06_adapter as s06, s06_idle_adapter as idle06, s06_menu)

NA = 'NOT_AVAILABLE'


FAMILIES = {'S04': ('S04 Core', 'S04 Debug Idle', 'S04 Debug ACTIVE'),
            'S06': ('S06 Core', 'S06 Debug Idle')}
S06_ACTIVE_LABEL = 'S06 Debug ACTIVE'
S06_ACTIVE_FAMILY = (*FAMILIES['S06'], S06_ACTIVE_LABEL)
ACTIVE_REUSE = Path(__file__).resolve().parents[2] / 'statistics/statistics_academic'
ACTIVE_REUSE_PINS = {'s06_active_adapter.py': '71acf78f7c158f4ee1216c531c14ec86b8e8d79d31e0d3441789b60a1d1119f9', 's06_active_pins.json': 'f608135208cb914e1d901340060dce1ee3beff05fe9e35b1c918342f088c06cc', 's06_active_semantic.py': '42f1649bb20c0519b5f32a8c60d764ab22ecc28d6284ed3b1301ced14acd55bf'}
_ACTIVE_ADAPTER = None
_ACTIVE_SEMANTIC = None


def is_semantic_campaign(campaign):
    """Use the authenticated integrated lineage and schema, not a field collision."""
    lineage = campaign['lineage']
    return (campaign['label'] == S06_ACTIVE_LABEL and
            lineage.get('source_kind') == 'S06_DEBUG_ACTIVE_S05' and
            lineage.get('producer_lineage') == 'R1.2.0-R13-INTEGRATED' and
            lineage.get('evidence_schema') == 'S06_SEMANTIC_CAMPAIGN_1')

ACTIVE_PRODUCER = 'scenarios/S04_h4_debug_active/S04_R42B_TCP_WILDCARD_ISOLATED_CANDIDATE_20261122'
IDLE06_PRODUCER = 'scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE'
ACTIVE06_PRODUCER = 'scenarios/S06_h4_debug_active'
S05_PARAMETERS = ('N', 'M', 'P', 'SEED', 'CONST_VALUE', 'FREQ', 'DURATION')
BASELINE_SHA = 'b14b3fa52f7dbc243bfc050f38e737e6e89d4e95eb498a501229c8737d4b1d72'


def physical(path):
    if not s06_menu._f02(path) or not s06_menu._physical(path):
        raise ValueError('Expected a physical F02 directory: ' + str(path))
    return path


def read(path):
    """Use the R6 regular-reader after refusing symlinked parents and special files."""
    if path.parent.resolve(strict=True) != path.parent:
        raise ValueError('SYMLINKED_INPUT_ANCESTOR')
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('UNSAFE_INPUT_FILE: ' + path.name)
    return core._read_regular(path)


def read_json(path):
    data = json.loads(read(path))
    if not isinstance(data, dict):
        raise ValueError('EXPECTED_OBJ: ' + path.name)
    return data


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def provenance(campaign, manifest, validator, **more):
    return dict(campaign_manifest_sha256=manifest, validator=validator,
                baseline_archive_sha256=BASELINE_SHA,
                campaign_metadata_sha256=digest(read(campaign / 'campaign.json')), **more)


def directory_snapshot(campaign, target=None):
    """Retain S04 Core's native 0700/0600 tree and its two sibling witnesses."""
    result = {}
    for path in (campaign.parent, campaign, *sorted(campaign.rglob('*'))):
        info = path.lstat()
        if info.st_uid != os.geteuid():
            raise ValueError('S04_SNAPSHOT_FOREIGN_OWNER')
        if stat.S_ISDIR(info.st_mode):
            if stat.S_IMODE(info.st_mode) != 0o700 or path.resolve(strict=True) != path:
                raise ValueError('S04_SNAPSHOT_UNSAFE_DIRECTORY')
            relative = path.relative_to(campaign.parent)
            if target is not None:
                (target / relative).mkdir(mode=0o700, exist_ok=True)
            result[str(relative)] = (info.st_dev, info.st_ino, info.st_ctime_ns)
        elif path == campaign or path == campaign.parent:
            raise ValueError('S04_SNAPSHOT_EXPECTED_DIRECTORY')
        else:
            snapshot_file(path, campaign.parent, target, result)
    for suffix in ('.tar.gz', '.tar.gz.sha256'):
        snapshot_file(campaign.with_name(campaign.name + suffix), campaign.parent, target, result)
    return result


def snapshot_file(path, parent, target, result):
    info = path.lstat()
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError('S04_SNAPSHOT_UNSAFE_FILE: ' + path.name)
    data = read(path)
    relative = path.relative_to(parent)
    result[str(relative)] = (info.st_dev, info.st_ino, info.st_ctime_ns, digest(data))
    if target is not None:
        with open(target / relative, 'xb', opener=private_open) as stream:
            stream.write(data)


def private_open(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW, 0o600)


def core_snapshot(campaign, suite, results, scratch):
    """Run the original adapter only against privately copied, independently pinned code."""
    meta = read_json(campaign / 'campaign.json')
    if (meta.get('source_kind', 'S04') != 'S04' or meta.get('suite') != str(suite)
            or meta.get('runs_root') != str(results)):
        raise ValueError('S04_CORE_REGISTERED_ROOT_OR_SUITE_MISMATCH')
    analyzer = read(suite / core.ANALYZER_KEY)
    if (digest(analyzer) != s06.S04_ANALYZER_SHA or
            meta.get('productive_sha256', {}).get(core.ANALYZER_KEY) != s06.S04_ANALYZER_SHA):
        raise ValueError('S04_CORE_ANALYZER_INDEPENDENT_PIN_MISMATCH')
    with TemporaryDirectory(prefix='.s04 replay ', dir=scratch) as stage:
        namespace = Path(stage) / campaign.parent.name
        captured = directory_snapshot(campaign, namespace)
        replay = namespace / campaign.name
        if read(replay / core.ANALYZER_REL) != analyzer:
            raise ValueError('S04_CORE_CAPTURED_ANALYZER_PIN_MISMATCH')
        result = core.load_verified_campaign(str(replay))
        if captured != directory_snapshot(campaign):
            raise ValueError('S04_CORE_ORIGINAL_CHANGED_DURING_REPLAY')
    return result, captured


def binding(config, binary, *, active06=False):
    """Read the known effective R6 timing path; unsupported wiring stays unknown.

    Assignment tokens are scoped to their containing block. A duplicate assignment
    on the path or a second Frequency declaration makes attribution ambiguous.
    """
    signal = 'State1_Thread1_CycleTime'
    source = config.decode('utf-8', 'strict')
    tokens = [m[0] for m in re.finditer(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|[{}=]|[^\s{}="]+', source)
              if not m[0].startswith(('//', '/*'))]
    try:
        def take(block, key):
            indices = []
            depth = 0
            for idx, token in enumerate(block[:-1]):
                if depth == 0 and token.lstrip('+$') == key and block[idx + 1] == '=':
                    indices.append(idx + 2)
                depth += (token == '{') - (token == '}')
            if len(indices) != 1:
                raise ValueError('MISSING_OR_AMBIGUOUS_' + key)
            start, = indices
            if block[start] != '{':
                return block[start].strip('"')
            depth = 1
            for end in range(start + 1, len(block)):
                token = block[end]
                depth += (token == '{') - (token == '}')
                if depth == 0:
                    return block[start + 1:end]
            raise ValueError('UNBALANCED_CONFIGURATION')

        def expect(block, **expected):
            for key, value in expected.items():
                if take(block, key) != value:
                    raise ValueError('UNSUPPORTED_' + key)

        app = take(tokens, 'HelloWorldApp')
        data = take(app, 'Data')
        functions = take(app, 'Functions')
        thread = take(take(take(take(app, 'States'), 'State1'), 'Threads'), 'Thread1')
        execution = take(thread, 'Functions')
        if not isinstance(execution, list) or any(execution.count(name) != 1
                                                  for name in ('GAMTimer', 'IOGAM_Writer')):
            raise ValueError('UNSUPPORTED_THREAD_FUNCTIONS')
        expect(thread, Class='RealTimeThread')
        expect(take(app, 'Scheduler'), Class='GAMScheduler', TimingDataSource='Timings')
        expect(take(data, 'Timings'), Class='TimingDataSource')
        expect(take(data, 'Timer'), Class='LinuxTimer')
        timer = take(functions, 'GAMTimer')
        expect(timer, Class='IOGAM')
        time = take(take(timer, 'InputSignals'), 'Time')
        expect(time, DataSource='Timer', Type='uint32')
        writer = take(functions, 'IOGAM_Writer')
        expect(writer, Class='IOGAM')
        expect(take(take(writer, 'InputSignals'), signal),
               Type='uint32', Alias='State1.Thread1_CycleTime', DataSource='Timings')
        expect(take(take(writer, 'OutputSignals'), signal), Type='uint32', DataSource='FileWriter')
        filewriter = take(data, 'FileWriter')
        expect(filewriter, Class='FileDataSource::FileWriter', FileFormat='binary')
        expect(take(take(filewriter, 'Signals'), signal), Type='uint32')
        filename = take(filewriter, 'Filename')
        if not isinstance(filename, str) or not filename.endswith('/' + binary):
            raise ValueError('FILEWRITER_BINARY_NOT_BOUND')
        if sum(key == 'Frequency' and following == '='
               for key, following in zip(tokens, tokens[1:])) != 1:
            raise ValueError('MISSING_OR_AMBIGUOUS_FREQUENCY')
        result = dict(frequency=take(time, 'Frequency'), timing_binding='VERIFIED_CONFIGURATION_PATH',
                      functions=execution, thread_cpus=take(thread, 'CPUs'))
        try:
            result['diagram'] = diagram_context(tokens, data, functions, execution, take, active06=active06)
        except (IndexError, ValueError, TypeError) as error:
            result['diagram'] = dict(status='DIAGRAM_UNAVAILABLE', reason=str(error))
        return result
    except (IndexError, ValueError) as error:
        return dict(frequency=NA, timing_binding=str(error) or 'UNSUPPORTED_CONFIGURATION',
                    functions=NA, thread_cpus=NA)



def diagram_context(tokens, data, functions, execution, take, *, active06=False):
    """Small, scoped projection of the admitted MARTe configuration; not a new validator.

    Follow the existing Diagram candidates' grouped functional layout. Do not infer
    edges from execution order or profile names. Unknown structures are withheld.
    """
    def children(block):
        depth = 0
        names = []
        for i, token in enumerate(block[:-2]):
            if depth == 0 and block[i+1:i+3] == ['=', '{']:
                names.append(token.lstrip('+$'))
            depth += (token == '{') - (token == '}')
        if len(names) != len(set(names)):
            raise ValueError('AMBIGUOUS_DIAGRAM_BLOCKS')
        return names

    def links(name, side):
        signals = take(take(functions, name), side)
        return [take(take(signals, signal), 'DataSource') for signal in children(signals)]

    classes = {name: take(take(data, name), 'Class') for name in children(data)}
    ddbs = sorted(name for name, cls in classes.items() if cls == 'GAMDataSource'
                  and not (active06 and name == 'Display'))
    if not ddbs:
        raise ValueError('DDB_POOL_UNAVAILABLE')
    pool = set(ddbs)
    constants = [name for name in execution if take(take(functions, name), 'Class') == 'ConstantGAM']
    if len(constants) != 1:
        raise ValueError('UNSUPPORTED_CONSTANT_PRODUCER')
    constant, = constants
    copies = [name for name in execution if re.fullmatch(r'G_[1-9][0-9]*', name)]
    display = 'GAMDisplay' in execution
    expected = {'GAMTimer', 'IOGAM_Writer', constant, *copies}
    if display:
        expected.add('GAMDisplay')
    if set(execution) != expected or len(execution) != len(expected):
        raise ValueError('UNSUPPORTED_DIAGRAM_FUNCTIONS')
    if any(take(take(functions, name), 'Class') != 'IOGAM' for name in expected - {constant}):
        raise ValueError('UNSUPPORTED_DIAGRAM_GAM_CLASS')

    def subset(values, allowed):
        return bool(values) and set(values) <= set(allowed)

    if (set(links('GAMTimer', 'InputSignals')) != {'Timer'} or
            not subset(links('GAMTimer', 'OutputSignals'), pool) or
            not subset(links(constant, 'OutputSignals'), pool)):
        raise ValueError('UNSUPPORTED_TIMER_OR_CONSTANT_PATH')
    for name in copies:
        if not (subset(links(name, 'InputSignals'), pool) and subset(links(name, 'OutputSignals'), pool)):
            raise ValueError('UNSUPPORTED_COPY_PATH')
    writer_in = links('IOGAM_Writer', 'InputSignals')
    if (not subset(writer_in, pool | {'Timings'}) or 'Timings' not in writer_in or
            not (set(writer_in) & pool) or set(links('IOGAM_Writer', 'OutputSignals')) != {'FileWriter'}):
        raise ValueError('UNSUPPORTED_WRITER_PATH')
    display_timing = False
    if display:
        display_in = links('GAMDisplay', 'InputSignals')
        if (not subset(display_in, pool | {'Timings'}) or not (set(display_in) & pool) or
                set(links('GAMDisplay', 'OutputSignals')) != {'Display'} or
                classes.get('Display') not in ({'LoggerDataSource', 'GAMDataSource'} if active06 else {'LoggerDataSource'})):
            raise ValueError('UNSUPPORTED_DISPLAY_PATH')
        display_timing = 'Timings' in display_in
    debug_service = 'DebugService' in children(tokens)
    if debug_service and take(take(tokens, 'DebugService'), 'Class') != 'DebugService':
        raise ValueError('UNSUPPORTED_DEBUG_SERVICE_CLASS')
    return dict(status='CONFIGURATION_DERIVED_GROUPED_VIEW', ddbs=ddbs,
                constant=constant, constant_signals=len(links(constant, 'OutputSignals')),
                copy_gams=copies, copy_outputs=[len(links(name, 'OutputSignals')) for name in copies],
                writer_signals=len(children(take(take(data, 'FileWriter'), 'Signals'))),
                display=display, display_timing=display_timing, debug_service=debug_service,
                **({'display_sink': classes['Display']} if active06 and display else {}))


def config_row(folder, binary, *, expected=None):
    raw = read(folder / 'configuration.marte')
    sha = digest(raw)
    if expected is not None and sha != expected:
        raise ValueError('EFFECTIVE_CONFIGURATION_SHA_MISMATCH')
    return dict(configuration_sha256=sha, **binding(raw, binary))


def runtime_witness(folder, meta, *, consumed=None):
    """Read the runtime witness and optionally retain the exact input digests."""
    def witness_bytes(name):
        path = folder / name
        raw = read(path) if path.is_file() else None
        if consumed is not None:
            consumed[name] = None if raw is None else digest(raw)
        return raw

    recorded = meta.get('marte_app')
    if recorded is None:
        command_bytes = witness_bytes('command.txt')
        if command_bytes is not None:
            command = shlex.split(command_bytes.decode('utf-8'))
            if '-l' in command and command.index('-l') > 0:
                recorded = command[command.index('-l') - 1]
    if not isinstance(recorded, str):
        return NA
    hashes = witness_bytes('hashes.sha256')
    if hashes is None:
        return NA
    matches = re.findall(r'^([0-9a-f]{64})  ' + re.escape(recorded) + r'$', hashes.decode(), re.M)
    return matches[0] if matches and len(set(matches)) == 1 else NA


def result(label, campaign, purpose, profile, duration, native, requested, observed,
           rows, samples, lineage, configs, recheck, *, parameters=None, wiring=NA, protected=()):
    if not samples or any(not values for values in samples.values()):
        raise ValueError('NO_ELIGIBLE_NATIVE_RAW_RUNS')
    return dict(label=label, campaign_id=campaign.name, purpose=purpose, profile=profile,
                duration_seconds=duration, native=native, requested=requested, observed=observed,
                rows=rows, samples=samples, lineage=lineage, configs=configs,
                parameters=parameters or {}, wiring=wiring, recheck=recheck,
                protected=(campaign, *protected), admission='ADMITTED_NATIVE_RAW_DESCRIPTIVE')


def acquire_core(campaign, suite, results, scratch):
    verified, snapshot = core_snapshot(campaign, suite, results, scratch)
    meta = read_json(campaign / 'campaign.json')
    configs = []
    for run in verified.eligible_runs:
        folder = campaign / 'runs' / f'run_{run.run_index:03d}'
        capture = read_json(folder / 'capture.json')
        configs.append(dict(index=run.run_index, **config_row(
            folder, 's03_output.bin', expected=capture['expected_runtime_config_sha256']),
            recorded_runtime_sha256=runtime_witness(folder, meta)))

    def recheck():
        current, now = core_snapshot(campaign, suite, results, scratch)
        if snapshot != now or current.verification != verified.verification:
            raise ValueError('S04_CORE_CHANGED_BEFORE_PUBLICATION')

    lineage = provenance(campaign, verified.manifest_sha256, verified.analyzer_sha256,
                         recorded_runtime_layout=meta.get('runtime_layout', NA),
                         producer_source_sha256=meta['productive_sha256'])
    rows = [dict(row) for row in verified.run_entries]
    for run in verified.eligible_runs:
        rows[run.run_index - 1].update(binary_sha256=run.bin_sha256,
                                       validation_sha256=run.validation_sha256,
                                       validation=run.validation)
    return result('S04 Core', campaign, meta.get('purpose', NA), verified.profile, verified.duration,
                  {k: v for k, v in verified.verification.items() if k != 'RUNS'},
                  verified.verification['RUNS_REQUESTED'], verified.verification['RUNS_OBSERVED'],
                  rows, {r.run_index: r.samples for r in verified.eligible_runs},
                  lineage, configs, recheck)


def acquire_idle(campaign, suite, results):
    validator = idle_menu.authenticated_validator(
        suite / 'scenarios/S04_h4_debug_idle/s04h4_validator_v2.py', results)
    root, meta, pin = h4.read_campaign(str(campaign))
    if meta['suite_root'] != str(suite):
        raise ValueError('S04_IDLE_REGISTERED_SUITE_MISMATCH')
    module = h4.load_validator(str(validator), str(campaign))
    try:
        native = h4.validate(module, root, meta)
    except core.SourceError as error:
        if error.__cause__:
            raise ValueError(f'{error.args[0]}: {error.__cause__}') from error
        raise
    samples = h4.acquire_runs(root, native)

    def run_context(run):
        folder = root / run['run_name']
        consumed = {}
        config = dict(index=run['run_index'], **config_row(folder, 's03_output.bin'),
                      recorded_runtime_sha256=runtime_witness(folder, {}, consumed=consumed))
        return config, consumed

    contexts = [run_context(run) for run in native['runs']]
    configs = [config for config, _ in contexts]
    manifest_path = campaign / 'manifest.sha256'
    manifest_sha = digest(read(manifest_path))

    def recheck():
        idle_menu.authenticated_validator(validator, results)
        if (h4.read_campaign(str(campaign)) != (root, meta, pin) or
                h4.validate(module, root, meta) != native or digest(read(manifest_path)) != manifest_sha):
            raise ValueError('S04_IDLE_CHANGED_BEFORE_PUBLICATION')
        for run, (config, consumed) in zip(native['runs'], contexts):
            current, current_consumed = run_context(run)
            if current['configuration_sha256'] != config['configuration_sha256']:
                raise ValueError('S04_IDLE_CONFIGURATION_CHANGED_BEFORE_PUBLICATION')
            if current != config or current_consumed != consumed:
                raise ValueError('S04_IDLE_RUNTIME_CONTEXT_CHANGED_BEFORE_PUBLICATION')

    lineage = provenance(campaign, manifest_sha, h4.VALIDATOR_SHA256)
    return result('S04 Debug Idle', campaign, meta['purpose'], meta['profile'], meta['duration_seconds'],
                  {k: v for k, v in native.items() if k != 'runs'},
                  native['runs_requested'], native['runs_validated'], native['runs'],
                  samples, lineage, configs, recheck,
                  protected=tuple(root / r['run_name'] for r in native['runs']))


def active_configs(raw):
    configs = []
    for item in raw:
        folder = Path(item['raw_run_dir'])
        entries = core._manifest(read(folder / 'results.sha256'))
        expected = entries.get('configuration.marte')
        if expected is None and 'hashes.sha256' in entries:
            hashes = read(folder / 'hashes.sha256')
            if digest(hashes) != entries['hashes.sha256']:
                raise ValueError('ACTIVE_RUNTIME_HASH_WITNESS_CHANGED')
            config = str(folder / 'configuration.marte')
            matches = set(re.findall(r'^([0-9a-f]{64})  ' + re.escape(config) + r'$', hashes.decode(), re.M))
            if len(matches) == 1:
                expected, = matches
        if expected is not None:
            config = config_row(folder, 's03_output.bin', expected=expected)
        else:
            config = dict(frequency=NA, configuration_sha256=NA, functions=NA, thread_cpus=NA,
                          timing_binding='ACTIVE_EFFECTIVE_CONFIG_BINDING_UNPROVEN')
        runtime = runtime_witness(folder, {}) if 'command.txt' in entries and 'hashes.sha256' in entries else NA
        configs.append(dict(index=item['index'], recorded_runtime_sha256=runtime, **config))
    return configs


def acquire_active(campaign, suite, results):
    producer = suite / ACTIVE_PRODUCER
    evidence_root = physical(results.with_name(results.name + '-h4-active-evidence'))
    for run_dir in campaign.glob('run_*'):
        receipt = read_json(run_dir / 'receipt.json')
        locator = Path(receipt['evidence_dir'])
        if locator.parent != evidence_root or physical(locator) != locator:
            raise ValueError('ACTIVE_EVIDENCE_OUTSIDE_REGISTERED_ROOT')
    try:
        context = active.acquire(results, campaign.name, producer)
    except active.ActiveError as error:
        if error.__cause__:
            raise ValueError(f'{error}: {error.__cause__}') from error
        raise
    raw = s04_active_raw.load_raw(context)
    meta, plan, native = (context[k] for k in ('meta', 'plan', 'native'))
    configs = active_configs(raw)
    trace = plan['configuration']['trace_plan']
    protected = (evidence_root, *(Path(item['raw_run_dir']) for item in raw))
    for item, row in zip(raw, context['rows']):
        row.update(binary_sha256=item['binary_sha256'], csv_sha256=item['csv_sha256'],
                   force_phases=item['force_phases'])
    lineage = provenance(campaign, context['manifest_sha256'], active.R42B_MANIFEST_SHA256,
                         prepared_plan_sha256=context['fingerprints'][str(campaign / 'prepared_plan.json')])
    summary = dict(native_campaign={k: v for k, v in native.items() if k != 'per_run'},
                   orchestration=context['summary'])

    def recheck():
        s04_active_raw.recheck_raw(context, raw)
        if active_configs(raw) != configs:
            raise ValueError('ACTIVE_CONFIGURATION_CHANGED_BEFORE_PUBLICATION')

    return result('S04 Debug ACTIVE', campaign, meta['purpose'], trace.get('profile', NA), trace.get('duration_s', NA),
                  summary, native['runs_requested'], native['runs_validated'], context['rows'],
                  {r['index']: r['values'] for r in raw}, lineage, configs, recheck,
                  parameters={'prepared_plan': plan}, protected=tuple(protected))


def acquire_s06(campaign, suite, debug):
    if debug:
        producer = suite / IDLE06_PRODUCER
        verified = idle06.load_campaign(campaign, producer)
        source, info, variant, writer, _ = idle06.load_source(producer, verified.scenario, verified.profile)
        scenario = source / 'scenarios' / verified.scenario

        def native_recheck():
            idle06.recheck_before_publish(verified, producer)
    else:
        verified = s06.load_campaign(str(campaign))
        meta = s06._context(campaign, suite)
        writer = s06._scenario_model(suite, meta)
        scenario = suite / 'scenarios/S05_academic/scenarios' / verified.scenario
        # _scenario_model has already admitted the complete model archive.
        info = read_json(scenario / 'scenario.json')
        variant = info['profiles'][verified.profile]

        def native_recheck():
            s06.recheck_before_publish(verified)

    wiring_path = scenario / 'wiring.txt'
    wiring_raw = read(wiring_path)
    source_metadata_path = scenario / 'scenario.json'
    model = tuple(digest(read(path)) for path in (source_metadata_path, wiring_path))
    params = {key: info['params'].get(key, NA) for key in S05_PARAMETERS}
    configs = []
    rows = {row['INDEX']: dict(row) for row in verified.run_entries}
    for run in verified.eligible_runs:
        folder = campaign / (f'run_{run.index:03d}' if debug else f'runs/run_{run.index:03d}')
        raw = read(folder / 'configuration.marte')
        execution = binding(raw, 's05_output.bin')
        if execution['frequency'] != NA and execution['frequency'] != str(params['FREQ']):
            execution.update(frequency=NA, timing_binding='S05_MODEL_AND_EFFECTIVE_FREQUENCY_CONTRADICT')
        configs.append(dict(index=run.index, configuration_sha256=digest(raw), **execution,
                            recorded_runtime_sha256=runtime_witness(folder, {} if debug else meta)))
        rows[run.index].update(binary_sha256=run.bin_sha256, validation_sha256=run.validation_sha256,
                               timing_status=run.timing_status)

    def recheck():
        native_recheck()
        if model != tuple(digest(read(path)) for path in (source_metadata_path, wiring_path)):
            raise ValueError('S05_MODEL_CONTEXT_CHANGED_BEFORE_PUBLICATION')

    native = {key: value for key, value in verified.verification.items() if key != 'RUNS'}
    if debug:
        native.update({key: read_json(campaign / filename)
                       for key, filename in (('analysis', 'analysis.json'),
                                             ('orchestration', 'orchestration_summary.json'))})
    requested = native['analysis']['RUNS_REQUESTED'] if debug else native['RUNS_REQUESTED']
    observed = native['analysis']['RUNS_OBSERVED'] if debug else native['RUNS_OBSERVED']
    lineage = provenance(campaign, verified.manifest_sha256, verified.analyzer_sha256,
                         s05_variant_sha256=variant['sha256'], s05_model_sha256=model[0],
                         s05_wiring_sha256=model[1], writer=[list(w) for w in writer])
    return result('S06 Debug Idle' if debug else 'S06 Core', campaign, verified.purpose, verified.profile,
                  verified.duration, native, requested, observed, list(rows.values()),
                  {r.index: r.samples for r in verified.eligible_runs}, lineage, configs, recheck,
                  parameters=params, wiring=wiring_raw.decode('utf-8').splitlines())



def active06_reuse():
    """Load only the authenticated integrated R1.2 adapter and its shared helper."""
    global _ACTIVE_ADAPTER, _ACTIVE_SEMANTIC
    raw = {}
    for name, pin in ACTIVE_REUSE_PINS.items():
        path = ACTIVE_REUSE / name
        info = path.lstat()
        if (info.st_uid != os.geteuid() or info.st_mode & 0o022 or
                digest(data := read(path)) != pin):
            raise ValueError('S06_ACTIVE_REUSE_PIN_MISMATCH: ' + name)
        raw[name] = data
    names = ('statistics_academic.s06_active_adapter', 'statistics_academic.s06_active_semantic')
    if _ACTIVE_ADAPTER is None:
        if any(name in sys.modules for name in names):
            raise ValueError('S06_ACTIVE_UNEXPECTED_PRELOADED_ADAPTER')
        modules = []
        try:
            for name in names:
                module = types.ModuleType(name)
                file = name.rsplit('.', 1)[-1] + '.py'
                module.__file__ = str(ACTIVE_REUSE / file)
                module.__package__ = 'statistics_academic'
                sys.modules[name] = module
                exec(compile(raw[file], module.__file__, 'exec'), module.__dict__)
                modules.append(module)
            if modules[1].a is not modules[0]:
                raise ValueError('S06_ACTIVE_SEMANTIC_ADAPTER_IDENTITY_MISMATCH')
        except BaseException:
            for name in names:
                sys.modules.pop(name, None)
            raise
        _ACTIVE_ADAPTER, _ACTIVE_SEMANTIC = modules
    elif (sys.modules.get(names[0]) is not _ACTIVE_ADAPTER or
          sys.modules.get(names[1]) is not _ACTIVE_SEMANTIC or
          _ACTIVE_SEMANTIC.a is not _ACTIVE_ADAPTER):
        raise ValueError('S06_ACTIVE_REUSE_MODULE_IDENTITY_CHANGED')
    return _ACTIVE_ADAPTER


def registered_active06(producer):
    """Reuse only the integrated producer in its original physical suite location."""
    if producer != Path(__file__).resolve().parents[2] / ACTIVE06_PRODUCER:
        raise ValueError('S06_ACTIVE_INTEGRATED_PRODUCER_LOCATION_MISMATCH')
    return active06_reuse().registered_results(producer)


def acquire_active06(campaign, producer):
    registered_active06(producer)
    adapter = active06_reuse()
    verified = adapter.load_campaign(campaign, producer)
    if verified.lineage not in adapter.INTEGRATED_LINEAGES:
        raise ValueError('S06_ACTIVE_INTEGRATED_LINEAGE_REQUIRED')
    admitted = verified.core
    semantic = verified.lineage in adapter.SEMANTIC_LINEAGES
    if semantic and (verified.lineage != 'R1.2.0-R13-INTEGRATED' or
                     verified.final_summary.get('schema') != 'S06_SEMANTIC_CAMPAIGN_1'):
        raise ValueError('S06_ACTIVE_INTEGRATED_SEMANTIC_IDENTITY_MISMATCH')
    # Every additional presentation byte must be one of the exact inputs
    # already bound by the original adapter. No captured-copy fallback.
    def consumed(path):
        raw = read(path)
        if path not in verified.snapshots or digest(raw) != verified.snapshots[path][1]:
            raise ValueError('S06_ACTIVE_CONTEXT_NOT_BOUND: ' + path.name)
        return raw

    scenario = producer / adapter.S05_REL / 'scenarios' / admitted.scenario
    model_raw = consumed(scenario / 'scenario.json')
    wiring_raw = consumed(scenario / 'wiring.txt')
    params = {k: verified.model['params'][k] for k in S05_PARAMETERS}
    details = {d['index']: d for d in verified.details}
    rows, configs = [], []
    for run in admitted.eligible_runs:
        detail = details[run.index]
        original = Path(detail['original_run'])
        raw = consumed(original / 'configuration.marte')
        execution = binding(raw, 's05_output.bin', active06=True)
        if execution['frequency'] != NA and execution['frequency'] != str(params['FREQ']):
            execution.update(frequency=NA, timing_binding='S05_MODEL_AND_EFFECTIVE_FREQUENCY_CONTRADICT')
        # The upstream adapter authenticates the effective config and all run
        # evidence, not a source-to-compiled-runtime physical-unit proof.
        configs.append(dict(index=run.index, configuration_sha256=digest(raw), **execution,
                            recorded_runtime_sha256=NA))
        classification = detail['classification']
        row = dict(INDEX=run.index, RUN_VERDICT=run.run_verdict,
                         S06_FUNCTIONAL_CLASSIFICATION=classification['classification'],
                         OFFICIAL_S05_VERDICT=run.scientific_verdict,
                         shutdown_status=run.shutdown_status, timing_status=run.timing_status,
                         known_shutdown_anomaly=classification['known_shutdown_anomaly'],
                         sample_count=len(run.samples), zero_count=run.samples.count(0),
                         binary_sha256=run.bin_sha256, validation_sha256=run.validation_sha256,
                         plan_sha256=detail['plan']['plan_sha256'],
                         observed_operations=detail['observed_operations'],
                         operation_evidence_scope='RECORDED_EVIDENCE_VALIDATOR_CHECKS_ONLY',
                         original_run_name=original.name,
                         measurement_eligibility='NO', same_cycle='NOT_VERIFIED',
                         native_session_qualification='NOT_CLAIMED', human_acceptance='NO')
        if semantic:
            # The R1.2 adapter has already authenticated schema, seals, original
            # paths, counts and producer verdicts. Project its admitted details;
            # do not reimplement scientific admission or infer a legacy verdict.
            sem = detail['semantic']
            verdict = detail['verdict']
            static = verdict['original']
            dynamic = verdict['dynamic']
            if sem['observed_records'] != len(run.samples):
                raise ValueError('S06_ACTIVE_ADAPTER_SAMPLE_CONTEXT_MISMATCH')
            row.update(
                operation_evidence_scope=detail['controller_scope'],
                original_work_name=Path(detail['original_work']).name,
                requested_operations=detail['requested_operations'],
                evidence_schema=verified.final_summary['schema'],
                semantic={key: value for key, value in sem.items()
                          if key not in ('counter_journal', 'dag_oracle')},
                static_functional_status=static['FUNCTIONAL_BINARY_STATUS'],
                static_semantic_status=static['SEMANTIC_BINARY_STATUS'],
                counter_status=static['COUNTER_STATUS'], time_status=static['TIME_STATUS'],
                dynamic_semantic_status=verdict['dynamic_semantic_status'],
                dynamic_validation=dynamic if dynamic is not None else 'NOT_APPLICABLE_NO_FORCE',
                counter_journal=sem['counter_journal'] if sem['counter_journal'] is not None else 'NOT_APPLICABLE_NO_FORCE',
                dag_oracle=sem['dag_oracle'],
                force_targets=detail['controller'].get('force_targets', {}),
                official_active_pass=False, rt_qualified=False)
        else:
            row.update(official_reasons=detail['verdict']['reasons'],
                       original_log_name=Path(detail['original_log']).name)
        rows.append(row)
    native = dict(admitted.verification, **verified.final_summary)
    native.update(MEASUREMENT_ELIGIBILITY='NO', TIMING_STATUS='NOT_QUALIFIED',
                  SAME_CYCLE='NOT_VERIFIED', RAW_CYCLE_TIME_UNIT='UNKNOWN',
                  NATIVE_SESSION_QUALIFICATION='NOT_CLAIMED', HUMAN_ACCEPTANCE='NO')
    lineage = dict(source_kind='S06_DEBUG_ACTIVE_S05', producer_lineage=verified.lineage,
                   campaign_manifest_sha256=admitted.manifest_sha256,
                   campaign_metadata_sha256=digest(consumed(campaign/'campaign.json')),
                   official_validator_sha256=admitted.analyzer_sha256,
                   producer_manifest_sha256=digest(consumed(producer/'SHA256SUMS.txt')),
                   active_adapter_sha256=ACTIVE_REUSE_PINS['s06_active_adapter.py'],
                   active_pins_sha256=ACTIVE_REUSE_PINS['s06_active_pins.json'],
                   baseline_archive_sha256=BASELINE_SHA,
                   s05_variant_sha256=admitted.scenario_config_sha256,
                   s05_model_sha256=digest(model_raw), s05_wiring_sha256=digest(wiring_raw),
                   writer=[[s['name'], s['type']] for s in verified.model['writer_signals']])
    if semantic:
        lineage.update(evidence_schema=verified.final_summary['schema'],
                       active_statistics_integration_baseline_sha256='0bb095ee6d268ea8c2055a479b9fc5226e4d7270c27d2588dc52ffda61fd6485',
                       active_semantic_sha256=ACTIVE_REUSE_PINS['s06_active_semantic.py'],
                       reassessment_engine_sha256=lineage.pop('official_validator_sha256'))
        native.update(EXPOSURE_POLICY='EXTENDED_NATIVE_WINDOW_DESCRIPTIVE_ONLY',
                      OFFICIAL_ACTIVE_PASS='NO', RT_QUALIFIED='NO',
                      NOMINAL_DURATION_BASIS='CONFIGURED_SCENARIO_NOT_NATIVE_EXPOSURE',
                      CYCLETIME_RAW_PHYSICAL_UNIT='UNKNOWN')
    def recheck():
        active06_reuse()
        adapter.recheck_before_publish(verified)

    recheck()
    return result(S06_ACTIVE_LABEL, campaign, admitted.purpose, admitted.profile, admitted.duration,
                  native, verified.final_summary['requested'], len(admitted.run_entries), rows,
                  {r.index: r.samples for r in admitted.eligible_runs}, lineage, configs, recheck,
                  parameters=params, wiring=wiring_raw.decode('utf-8').splitlines(),
                  protected=(producer.parent.parent, producer, Path(admitted.runs_root).parent,
                             Path(admitted.runs_root), scenario,
                             *(Path(d['original_run']) for d in verified.details),
                             *(Path(d['original_work']) for d in verified.details if semantic)))


def registered(suite, family):
    main = idle_menu.require_registered_root(str(s06_menu.registered_results(suite)), suite)
    if os.environ.get('MARTE_P4_SUITE_ROOT', str(suite)) != str(suite):
        raise ValueError('Environment suite root conflicts with authenticated suite.')
    if family == 'S04':
        return main, None
    other = idle06.registered_results(suite / IDLE06_PRODUCER)
    return main, physical(other)


def discover(family, root, other):
    if family == 'S04':
        return (core_menu.list_campaigns(root), idle_menu.available_campaigns(root),
                [root / '.s04h4_active_v2' / cid for cid in s04_active_menu._candidates(root)])
    namespace = other / idle06.NAMESPACE
    entries = [p for p in sorted(namespace.iterdir())
               if not p.is_symlink() and p.name.startswith('S06_IDLE_') and
               s06_menu._physical(p)] if namespace.is_dir() and s06_menu._physical(namespace) else []
    return s06_menu.available_campaigns(root), entries


def admit(label, campaign, suite, results, scratch, *, active06_producer=None):
    try:
        if label == 'S04 Core':
            return acquire_core(campaign, suite, results, scratch)
        if label == 'S04 Debug Idle':
            return acquire_idle(campaign, suite, results)
        if label == 'S04 Debug ACTIVE':
            return acquire_active(campaign, suite, results)
        if label == S06_ACTIVE_LABEL:
            if active06_producer is None:
                raise ValueError('S06_ACTIVE_INTEGRATED_PRODUCER_REQUIRED')
            return acquire_active06(campaign, active06_producer)
        if label not in FAMILIES['S06']:
            raise ValueError('UNSUPPORTED_COMPARISON_SCENARIO')
        return acquire_s06(campaign, suite, label == 'S06 Debug Idle')
    except Exception as error:
        raise ValueError(f'{label} / {campaign.name}: {error}') from error
