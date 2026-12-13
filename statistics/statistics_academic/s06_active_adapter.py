"""S06 ACTIVE standalone: original-run admission, offline only (DEV).

Reuses the R5 Idle filesystem primitives, Core BIN reader and producer's
unchanged scientific evaluators. Historical closeout is not a live port probe.
"""
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import unicodedata

from .s06_idle_adapter import physical, read_regular, digest, trusted_json, require, IdleEvidenceError, readable_scenario
from .s06_adapter import S06Run, S06Campaign, extract_cycletime, TYPE_LAYOUT

LEGACY_CAMPAIGN = re.compile(r'S06_ACTIVE_[0-9]{8}T[0-9]{6}Z_[0-9a-f]{8}\Z', re.ASCII)
CAMPAIGN = re.compile(r'S06_ACTIVE_[0-9]{8}T[0-9]{6}Z_(?:(?:S05_[0-9a-f]{12}|S05_DEBUG_ACTIVE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)_(?:MINIMAL|TEST)_(?:DEVELOPMENT|ACCEPTANCE|AD_HOC_TEST)_)?[0-9a-f]{8}\Z', re.ASCII)
SEMANTIC_LINEAGES = ('R1.2.0', 'R1.2.0-R13-INTEGRATED')
PORTABLE_R13_PIN = 'R1.2.0-R13-R4-PORTABILITY-DEV'
INTEGRATED_LINEAGES = ('R1.1.13-R6-INTEGRATED', 'R1.1.13-R10-NAMING-INTEGRATED', SEMANTIC_LINEAGES[1])
SHA = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
SCENARIO = re.compile(r'(?:S05_[0-9a-f]{12}|S05_DEBUG_ACTIVE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(?:_[0-9]+)?)\Z', re.ASCII)
NAMESPACE = '.s06_active_r1'
SCOPE = 'S06_PRIVATE_DEV_AUTHENTICATED_RS_FORCE'
S05_REL = 'S05_DEBUG_ACTIVE/suite/scenarios/S05_academic'
PIN_FILE = Path(__file__).with_name('s06_active_pins.json')


@dataclass(frozen=True)
class ActiveCampaign:
    core: S06Campaign
    producer: str
    lineage: str
    model: dict
    details: tuple
    final_summary: dict
    snapshots: dict
    directories: dict


def _read(path, snapshots):
    path = physical(path, directory=False)
    before = path.stat()
    require(before.st_size <= 512 * 1024 * 1024, 'EVIDENCE_FILE_TOO_LARGE')
    raw = read_regular(path)
    after = path.stat()
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(signature(before) == signature(after), 'INPUT_CHANGED:' + path.name)
    identity = (signature(after), digest(raw))
    require(path not in snapshots or snapshots[path] == identity, 'INPUT_CHANGED:' + path.name)
    snapshots[path] = identity
    return raw


def _json(path, snapshots):
    raw = _read(path, snapshots)
    def pairs(items):
        obj = {}
        for key, value in items:
            require(key not in obj, 'DUPLICATE_JSON_KEY:' + key)
            obj[key] = value
        return obj
    def bad_constant(value):
        raise IdleEvidenceError('NONFINITE_JSON:' + value)
    result = json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)
    require(type(result) is dict, 'EXPECTED_JSON_OBJECT:' + path.name)
    return result


def _same_json(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def _tree(root, directories, *, max_depth=3):
    """Physical regular file tree; retain exact directory entry sets."""
    root = physical(root)
    files = {}
    def visit(folder):
        require(len(folder.relative_to(root).parts) <= max_depth, 'UNEXPECTED_EVIDENCE_NESTING')
        physical(folder)
        st = folder.stat()
        children = sorted(folder.iterdir())
        identity = (st.st_dev, st.st_ino, tuple(p.name for p in children))
        require(folder not in directories or directories[folder] == identity, 'DIRECTORY_CHANGED:' + folder.name)
        directories[folder] = identity
        for p in children:
            require(re.fullmatch(r'[A-Za-z0-9._ -]+', p.name, re.ASCII) is not None, 'UNSAFE_EVIDENCE_NAME')
            require(not p.is_symlink(), 'SYMLINK_FORBIDDEN:' + p.name)
            if p.is_dir():
                visit(p)
            else:
                physical(p, directory=False)
                files[p.relative_to(root).as_posix()] = p
    visit(root)
    return files


def _manifest(raw):
    entries = {}
    for row in raw.decode('ascii').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ /-]+)', row, re.ASCII)
        require(match is not None, 'MALFORMED_MANIFEST')
        sha, name = match.groups()
        require(all(x not in ('', '.', '..') for x in name.split('/')) and name not in entries,
                'UNSAFE_OR_DUPLICATE_MANIFEST_ENTRY')
        entries[name] = sha
    require(entries, 'EMPTY_MANIFEST')
    return entries


def _seal(root, manifest_name, snapshots, directories, *, max_depth=3):
    files = _tree(root, directories, max_depth=max_depth)
    raw = _read(root/manifest_name, snapshots)
    entries = _manifest(raw)
    require(set(entries) == set(files) - {manifest_name}, 'MANIFEST_COVERAGE_MISMATCH')
    for name, sha in entries.items():
        require(digest(_read(files[name], snapshots)) == sha, 'MANIFEST_HASH_MISMATCH:' + name)
    return digest(raw)


def _producer(root, snapshots):
    root = physical(root)
    require(not physical(PIN_FILE, directory=False).stat().st_mode & 0o022, 'UNSAFE_PIN_FILE_MODE')
    pins = _json(PIN_FILE, snapshots)
    raw = _read(root/'SHA256SUMS.txt', snapshots)
    matches = [(tag, pin) for tag, pin in pins.items() if pin['manifest_sha256'] == digest(raw)]
    require(len(matches) == 1, 'UNSUPPORTED_PRODUCER_MANIFEST')
    tag, pin = matches[0]
    # The exact derived package manifest has separate pins. Its SEMANTIC
    # campaign schema, registration and scientific admission are still R13.
    if tag in (PORTABLE_R13_PIN, 'R1.2.0-R13-R4-CLOSEOUT-DEV', 'R1.2.0-R13-R4-CLOSEOUT-UX-DEV', 'R1.2.0-R13-R4-CLOSEOUT-UX-FINAL-TECH-DEV', 'R1.2.0-R13-R4-FOLLOWUP-20261213-DEV'):
        tag = SEMANTIC_LINEAGES[1]
    require(_manifest(raw) == pin['files'], 'PRODUCER_MANIFEST_MISMATCH')
    for name, sha in pin['files'].items():
        if tag in INTEGRATED_LINEAGES:
            require(not physical(root/name, directory=False).stat().st_mode & 0o022, 'UNSAFE_PRODUCER_FILE_MODE:' + name)
        require(digest(_read(root/name, snapshots)) == sha, 'PRODUCER_PIN_MISMATCH:' + name)
    return tag, pin


def registered_results(producer, lineage=None, snapshots=None):
    snapshots = {} if snapshots is None else snapshots
    producer = physical(producer)
    if lineage is None:
        lineage, _ = _producer(producer, snapshots)
    source = physical(producer/'S05_DEBUG_ACTIVE')
    if lineage in INTEGRATED_LINEAGES:
        suite = physical(producer.parent.parent)
        require(producer == suite/'scenarios/S06_h4_debug_active', 'PRODUCER_INSTALL_LOCATION_MISMATCH')
        require(not suite.stat().st_mode & 0o022, 'UNSAFE_CENTRAL_SUITE_MODE')
        def registration(path):
            path = physical(path, directory=False)
            require(stat.S_IMODE(path.stat().st_mode) == 0o600, 'UNSAFE_REGISTRATION_MODE')
            raw = _read(path, snapshots)
            require(len(raw) < 1024 and raw.endswith(b'\n') and raw.count(b'\n') == 1, 'REGISTRATION_MALFORMED')
            value = raw[:-1].decode('ascii')
            require(re.fullmatch(r'/[A-Za-z0-9._ -]+(?:/[A-Za-z0-9._ -]+)*', value, re.ASCII) and all(x not in ('.','..') for x in value[1:].split('/')), 'UNSAFE_REGISTRATION_PATH')
            return physical(Path(value))
        require(all(re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII) for p in suite.parts[1:]), 'UNSAFE_SUITE_PATH')
        base = registration(suite/'common/runs_root.path')
        root = registration(source/'suite/common/runs_root.path')
        require(root == base/'S06_DEBUG_ACTIVE' and base != suite and base not in suite.parents and suite not in base.parents, 'REGISTRATION_MISMATCH')
        require(not base.stat().st_mode & 0o022 and stat.S_IMODE(root.stat().st_mode) == 0o700, 'UNSAFE_RESULTS_ROOT')
        ns = root/NAMESPACE
        if ns.exists() or ns.is_symlink():
            ns = physical(ns)
            require(stat.S_IMODE(ns.stat().st_mode) == 0o700, 'UNSAFE_CAMPAIGN_NAMESPACE')
        return root, ns
    root = physical(source/'runs')
    record = _read(source/'suite/common/runs_root.path', snapshots)
    if lineage in ('R1.1.12', 'R1.2.0'):
        require(all(re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII) for p in producer.parts[1:]) and record == (str(root)+'\n').encode('ascii'), 'REGISTRATION_MISMATCH')
    else:
        require(all(all(c in '._ -' or unicodedata.category(c)[0] in ('L','M') or unicodedata.category(c) == 'Nd' for c in p) for p in producer.parts[1:]), 'UNSAFE_PRODUCER_PATH')
        require(record in (b'S06_LOCAL_RUNS_V1\n', (str(root)+'\n').encode('utf-8')), 'REGISTRATION_MISMATCH')
    if lineage == 'R1.2.0':
        require(not root.stat().st_mode & 0o077, 'SEMANTIC_RESULTS_NOT_PRIVATE')
    ns = root/NAMESPACE
    if ns.exists() or ns.is_symlink():
        ns = physical(ns)
        require(stat.S_IMODE(ns.stat().st_mode) == 0o700, 'UNSAFE_CAMPAIGN_NAMESPACE')
    return root, ns


def discover_campaigns(producer):
    _, ns = registered_results(producer)
    if not ns.exists():
        return ()
    return tuple(p for p in sorted(ns.iterdir()) if CAMPAIGN.fullmatch(p.name) and not p.is_symlink() and p.is_dir())


# Isolated Python worker. The finder supplies only original SHA-pinned bytes;
# stdlib imports are allowed, producer path search cannot load unknown code.
# The audit hook blocks side effects during import AND evaluation. This is an
# ordinary-code regression guard, not an OS security sandbox against hostile code.
_PINNED_WORKER = r'''
import hashlib, importlib.abc, importlib.util, json, os, pathlib, sys
from pathlib import Path
request = json.load(sys.stdin)
root = Path(request['root'])
blocked = []
def guard(event, args):
    deny = event.startswith(('socket.', 'subprocess.', 'ctypes.', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork', 'os.kill', 'os.system', 'os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink', 'os.chmod', 'os.chown', 'os.truncate', 'os.utime', 'os.setxattr', 'os.removexattr', 'shutil.'))
    if event == 'open':
        mode, flags = args[1], args[2]
        path = args[0]
        live_path = isinstance(path, (str, bytes)) and os.fsdecode(path).startswith(('/proc/', '/sys/'))
        deny = live_path or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)) or (isinstance(mode, str) and any(c in mode for c in 'wax+'))
    if deny:
        blocked.append(event)
        raise PermissionError('OFFLINE_GUARD:' + event)
sys.addaudithook(guard)
stdlib_paths = tuple(sys.path)
code = {}
for name, rel in request['modules'].items():
    path = root / rel
    if path.resolve(strict=True) != path or path.is_symlink() or path.stat().st_nlink != 1:
        raise ValueError('UNSAFE_MODULE:' + name)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != request['files'][rel]:
        raise ValueError('MODULE_PIN_MISMATCH:' + name)
    code[name] = (str(path), data)
class Pinned(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in code:
            return importlib.util.spec_from_loader(fullname, self, origin=code[fullname][0])
        if fullname.split('.')[0] not in sys.stdlib_module_names:
            raise ImportError('UNPINNED_IMPORT:' + fullname)
        # Avoid producer-directory shadowing of standard library modules.
        return importlib.machinery.PathFinder.find_spec(fullname, list(stdlib_paths) if path is None else path)
    def create_module(self, spec): return None
    def exec_module(self, module):
        filename, data = code[module.__name__]
        module.__file__ = filename
        exec(compile(data, filename, 'exec'), module.__dict__)
sys.meta_path.insert(0, Pinned())
'''

_WORKER = _PINNED_WORKER + r'''import s05
if 'scenario_only' in request:
    model = s05.verify(request['scenario_only'])
    if 'scenario_label' in request:
        import s05_student_names as names, s06_active_engine as engine
        label = engine.scenario_label(dict(s05=s05, names=names), {'scenario':request['scenario_only']}, request['scenario_label'])
        if label != request['scenario_label']:
            raise ValueError('SEMANTIC_SCENARIO_LABEL_MISMATCH')
    if blocked:
        raise RuntimeError('OFFLINE_GUARD_ATTEMPT:' + ','.join(blocked))
    print(json.dumps(model, allow_nan=False))
    sys.exit(0)
import h4_i12_reuse as h4, s05_active_verdict as verdict
from s05_active_runtime import read_plan
from s06_dynamic_policy import require_s06_trial
from s05_h4_debug_evidence import evaluate as verify_debug
results = []
for dirname in request['runs']:
    run = Path(dirname)
    plan, catalog = read_plan(run/'active_plan.json')
    oracle = require_s06_trial(plan, catalog)
    report = verdict.evaluate_run(run)
    checks = verify_debug(plan['scenario'], plan['profile'], run)
    fields = verdict.parse_fields(verdict.read_text(run, 'debug_idle_validation.txt'))
    if not all(n > 0 and fields.get(k) == str(n) for k, n in checks.items()):
        raise ValueError('DEBUG_DERIVATION_MARKER_MISMATCH')
    operations = {op: sorted(f"{r['source']}/{r['signal']}" for r in plan['selected'] if op in h4.i11_features(r['operation'])) for op in ('trace','value','monitor','force')}
    summary = verdict.parse_fields(verdict.read_text(run,'s05_summary.txt'))
    protocol = verdict.controller_json(verdict.read_text(run,'active_session.txt'))
    results.append(dict(plan=plan, model=s05.verify(plan['scenario']), oracle=oracle, operations=operations, assessed=report, fields=summary, controller=protocol))
if blocked:
    raise RuntimeError('OFFLINE_GUARD_ATTEMPT:' + ','.join(blocked))
print(json.dumps(results, allow_nan=False))
'''


def _evaluate(root, pin, runs, *, scenario_only=None, scenario_label=None):
    request = dict(root=str(root), modules=pin['modules'], files=pin['files'], runs=[str(r) for r in runs])
    if scenario_only is not None:
        request['scenario_only'] = scenario_only
        if scenario_label is not None:
            request['scenario_label'] = scenario_label
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', _WORKER],
                            input=json.dumps(request), text=True, capture_output=True,
                            cwd='/', env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'})
    require(result.returncode == 0, 'OFFLINE_VALIDATOR_FAILED:' + result.stderr[-1800:])
    return json.loads(result.stdout)


def check_campaign_name(campaign, meta, lineage):
    """New directory names are bound to sealed scenario/profile/purpose metadata."""
    require(CAMPAIGN.fullmatch(campaign.name), 'CAMPAIGN_NAME_INVALID')
    if not LEGACY_CAMPAIGN.fullmatch(campaign.name):
        require(lineage == 'R1.1.13-R10-NAMING-INTEGRATED', 'NAMED_CAMPAIGN_LINEAGE_MISMATCH')
        prefix = re.match(r'S06_ACTIVE_[0-9]{8}T[0-9]{6}Z_', campaign.name, re.ASCII).group(0)
        require(campaign.name == prefix + meta['scenario'] + '_' + meta['profile'] + '_' +
                meta['purpose'] + '_' + campaign.name.rsplit('_', 1)[1], 'CAMPAIGN_NAME_METADATA_MISMATCH')


def campaign_display_name(campaign, producer):
    """Enrich legacy listings without changing directory keys or admitting runs."""
    try:
        campaign = physical(campaign)
        snapshots = {}
        lineage, pin = _producer(producer, snapshots)
        _, ns = registered_results(producer, lineage, snapshots)
        require(campaign.parent == ns and CAMPAIGN.fullmatch(campaign.name), 'UNREGISTERED_CAMPAIGN')
        entries = _manifest(_read(campaign/'manifest.sha256', snapshots))
        meta = _json(campaign/'campaign.json', snapshots)
        require(entries.get('campaign.json') == digest(_read(campaign/'campaign.json', snapshots)), 'CAMPAIGN_METADATA_HASH_MISMATCH')
        require(SCENARIO.fullmatch(meta['scenario']) and meta['profile'] in ('MINIMAL', 'TEST') and
                meta['purpose'] in ('DEVELOPMENT','ACCEPTANCE','AD_HOC_TEST'), 'CAMPAIGN_METADATA_INVALID')
        check_campaign_name(campaign, meta, lineage)
        if not LEGACY_CAMPAIGN.fullmatch(campaign.name) and not re.fullmatch(r'S05_[0-9a-f]{12}', meta['scenario'], re.ASCII):
            return campaign.name
        scenario = physical(producer/S05_REL/'scenarios'/meta['scenario'])
        _seal(scenario, 'SHA256SUMS.txt', snapshots, {})
        if lineage in SEMANTIC_LINEAGES:
            require(meta.get('schema') == 'S06_SEMANTIC_CAMPAIGN_1', 'SEMANTIC_CAMPAIGN_SCHEMA_MISMATCH')
            label = meta['scenario_name']
            require(re.fullmatch(r'[A-Za-z0-9_-]+', label), 'SEMANTIC_SCENARIO_LABEL_INVALID')
            alias = producer/S05_REL/'student_scenarios'/label
            if alias.exists() or alias.is_symlink():
                _seal(alias, 'SHA256SUMS.txt', snapshots, {})
            model = _evaluate(producer, pin, [], scenario_only=meta['scenario'], scenario_label=label)
        else:
            label = None
            model = _evaluate(producer, pin, [], scenario_only=meta['scenario'])
        for path, identity in snapshots.items():
            _read(path, {path: identity})
        return f'{campaign.name} | {label if label is not None else readable_scenario("ACTIVE", meta["scenario"], model)} | {meta["profile"]} | {meta["purpose"]}'
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IdleEvidenceError):
        return campaign.name + ' [parameters unavailable; not admitted]'


def _closeout(run, launcher, checked, campaign):
    """Recorded-evidence counterpart of producer evaluate_closeout, S06 mode only."""
    plan, report = checked['plan'], checked['assessed']
    fields, oracle = checked['fields'], checked['oracle']
    require(report['run_dir'] == str(run) and report['scenario'] == campaign['scenario'] and report['profile'] == campaign['profile'] and plan['plan_sha256'] == campaign['plan_sha256'] and plan['archived_config_sha256'] == fields.get('SOURCE_CONFIG_SHA256') and fields.get('EXECUTION_MODE') == '--active-s06-once' and report['scope'] == 'S05_DEBUG_ACTIVE_S06_PRIVATE_DEV', 'S06_CONFIRMED_PLAN_NOT_BOUND_TO_RUN')
    require(report['components']['component_status'] == 'PASS', 'ACTIVE_COMPONENTS_NOT_PASS')
    binary, protocol = report['components']['binary'], report['components']['protocol']
    spans = binary.get('force_phases', {})
    require(binary.get('binary_active_status') == 'PASS' and binary.get('normal_s05_functional_status') == 'PASS' and protocol.get('protocol_components_status') == 'PASS' and protocol.get('observed_operations') == checked['operations'] and protocol.get('force_and_unforce_observed') is bool(oracle) and set(spans) == set(oracle), 'S06_SELECTED_OPERATIONS_NOT_VERIFIED')
    require(fields.get('RUNNER_REAPED') == 'YES' and fields.get('CLOSEOUT_PORTS_CLEAR') == 'PASS', 'RECORDED_CLOSEOUT_NOT_VERIFIED')
    for signal, expected in oracle.items():
        span = spans[signal]
        require(span.get('baseline') == expected['baseline'] and span.get('forced_value') == expected['forced_value'] and all(type(span.get(k)) is int and span[k] >= n for k,n in (('before_samples',1),('samples',2),('after_samples',1))), 'FORCE_RESTORATION_NOT_VERIFIED:' + signal)
    if (type(launcher.get('launcher_rc')) is int and launcher['launcher_rc'] == 0 and launcher.get('official_verdict') == report['verdict'] == 'S05_ACTIVE_PASS' and report['reasons'] == [] and report['shutdown_status'] in ('CLEAN','CLEAN_PLANNED_TIMEOUT')):
        classification, anomaly = 'OFFICIAL_S05_ACTIVE_PASS', False
    else:
        known = {'SHUTDOWN_NOT_CLEAN','KNOWN_SHUTDOWN_ERROR_PRESENT'}
        require(type(launcher.get('launcher_rc')) is int and launcher['launcher_rc'] == 1 and launcher.get('official_verdict') == report['verdict'] == 'S05_ACTIVE_FAIL' and set(str(launcher.get('official_reasons','')).split(';')) == known and len(report['reasons']) == 2 and set(report['reasons']) == known and report['shutdown_status'] == 'KNOWN_ANOMALY', 'S05_NOT_EXCLUSIVELY_KNOWN_SHUTDOWN_ANOMALY')
        expected = dict(EXECUTION_MODE='--active-s06-once', SCENARIO_ID=plan['scenario'], PROFILE=plan['profile'], RUN_DIR=str(run), RUNNER_RC='0', RUNNER_REAPED='YES', CLOSEOUT_PORTS_CLEAR='PASS', ACTIVE_CONTROLLER_RC='0', DEBUG_SERVICE_MARKERS_STATUS='PASS', DEBUG_SERVICE_MARKERS_RC='0', ACTIVE_STATUS='OBSERVED_SELECTED_OPERATIONS', FUNCTIONAL_STATUS='PASS', SEMANTIC_STATUS='FAIL' if oracle else 'PASS', MARTE_EXIT_CODE='124', SHUTDOWN_STATUS='KNOWN_ANOMALY', KNOWN_SHUTDOWN_PATTERN_COUNT='3', UNKNOWN_RUNTIME_ERROR_COUNT='0', TIMING_STATUS='NOT_QUALIFIED', MEASUREMENT_ELIGIBILITY='NO', FINAL_RESULT='ACTIVE_OBSERVED_SCIENTIFIC_'+('FAIL' if oracle else 'PASS')+'_SHUTDOWN_KNOWN_ANOMALY')
        for key, value in expected.items():
            require(fields.get(key) == value, 'KNOWN_ANOMALY_CLOSEOUT_INVALID:' + key)
        log = read_regular(run/'run.log').decode('utf-8')
        for marker in ('Application recieved SIGINT.','Application successfully stopped.','Application terminated','Error: pthread_mutex_destroy()','Could not Close the EventSem.','Could not stop the RealTimeApplication. Was it ever started?'):
            require(marker in log, 'KNOWN_ANOMALY_MARKER_MISSING:' + marker)
        classification, anomaly = 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY', True
    return dict(classification=classification, official_s05_verdict=report['verdict'], known_shutdown_anomaly=anomaly, measurement_eligibility='NO', native_session_qualification='NOT_CLAIMED', recovery_policy='NO_AUTOMATIC_RETRY_OR_REPAIR')


def _capture_run(child, root, campaign, snapshots, directories):
    expected = {'original_launcher_report.json','student_active.log','original_file_sha256.json','authenticated_active_verdict.json','s06_functional_classification.json','original_s05_evidence'}
    require({p.name for p in child.iterdir()} == expected, 'RUN_CAPTURE_LAYOUT_MISMATCH')
    launcher = _json(child/'original_launcher_report.json', snapshots)
    run, log = physical(launcher['run_dir']), physical(launcher['log'], directory=False)
    pattern = r'[0-9]{8}_[0-9]{6}(?:_[1-9][0-9]*)?_' + re.escape(campaign['scenario']) + '_' + campaign['profile'] + r'_DEBUG_ACTIVE'
    require(run.parent == root and re.fullmatch(pattern, run.name, re.ASCII) and log.parent == root and re.fullmatch(r'student_active_[A-Za-z0-9._-]+\.log', log.name, re.ASCII), 'ORIGINAL_RUN_OR_LOG_NOT_ATTRIBUTED')
    require(_read(log,snapshots) == _read(child/'student_active.log',snapshots), 'ORIGINAL_LAUNCHER_LOG_MISMATCH')
    hashes = _json(child/'original_file_sha256.json', snapshots)
    captured = _tree(child/'original_s05_evidence', directories)
    original = _tree(run, directories)
    require(set(hashes) == set(original) == set(captured) == {p.name for p in run.iterdir()} == {p.name for p in (child/'original_s05_evidence').iterdir()} and len(hashes) <= 200 and all('/' not in n for n in hashes), 'ORIGINAL_CAPTURE_COVERAGE_MISMATCH')
    require({'results.sha256','s05_active_result.json','s05_output.bin','debug_idle_derivation.json'} <= hashes.keys(), 'ORIGINAL_CAPTURE_INCOMPLETE')
    require(sum(p.stat().st_size for p in original.values()) <= 256 * 1024 * 1024, 'S05_CAPTURE_SIZE_LIMIT')
    for name, sha in hashes.items():
        require(type(sha) is str and SHA.fullmatch(sha) and digest(_read(original[name], snapshots)) == sha == digest(_read(captured[name], snapshots)), 'ORIGINAL_CAPTURE_HASH_MISMATCH:' + name)
    for name in ('active_plan.json','debug_idle_derivation.json','s05_active_result.json'):
        _json(run/name,snapshots)
    return run, log, launcher


def _timeline(raw, writer, binary, plan):
    names = [name for name,_ in writer]
    targets = list(binary.get('force_phases', {}))
    propagated = binary.get('propagated_signals', [])
    # Only two representative series. Full scientific evidence remains in JSON.
    chosen = targets[:1] + ([propagated[0]] if isinstance(propagated,list) and propagated else [])
    if not chosen:
        chosen = [row['signal'] for row in plan['selected']][:2]
    chosen = list(dict.fromkeys(n for n in chosen if isinstance(n,str) and n in names))[:2]
    rec = struct.Struct('<'+''.join(TYPE_LAYOUT[k][1] for _,k in writer))
    indices = [names.index(n) for n in chosen]
    rows = list(rec.iter_unpack(raw[4+38*len(writer):]))
    return dict(counter=[r[0] for r in rows], signals={n:[r[i] for r in rows] for n,i in zip(chosen,indices)})


def load_campaign(campaign, producer):
    producer, campaign = physical(producer), physical(campaign)
    snapshots, directories = {}, {}
    lineage, pin = _producer(producer, snapshots)
    root, namespace = registered_results(producer,lineage,snapshots)
    require(campaign.parent == namespace and CAMPAIGN.fullmatch(campaign.name), 'CAMPAIGN_NOT_REGISTERED')
    require(physical(namespace) == namespace, 'UNSAFE_CAMPAIGN_NAMESPACE')
    if lineage in SEMANTIC_LINEAGES:
        from .s06_active_semantic import load_semantic
        require(LEGACY_CAMPAIGN.fullmatch(campaign.name), 'SEMANTIC_CAMPAIGN_NAME_INVALID')
        result = replace(load_semantic(producer, campaign, root, pin, snapshots, directories), lineage=lineage)
        recheck_before_publish(result)
        return result
    manifest_sha = _seal(campaign,'manifest.sha256',snapshots,directories)
    meta, final = _json(campaign/'campaign.json',snapshots), _json(campaign/'final_summary.json',snapshots)
    require('schema' not in final and 'schema' not in meta, 'HISTORICAL_SCHEMA_MISMATCH')
    count = meta['requested']
    require(type(count) is int and ((meta['purpose']=='DEVELOPMENT' and count==3) or (meta['purpose']=='ACCEPTANCE' and count==10) or (meta['purpose']=='AD_HOC_TEST' and 1<=count<=10)), 'PURPOSE_COUNT_MISMATCH')
    require(meta['measurement_eligibility']==meta['human_acceptance']=='NO' and SCENARIO.fullmatch(meta['scenario']) and meta['profile'] in ('MINIMAL','TEST') and SHA.fullmatch(meta['plan_sha256']), 'CAMPAIGN_METADATA_INVALID')
    check_campaign_name(campaign, meta, lineage)
    require(final['status']=='COMPLETED' and final['abort_reason'] is None, 'CAMPAIGN_INCOMPLETE')
    children = [campaign/f'run_{i:03d}' for i in range(1,count+1)]
    require({p.name for p in campaign.iterdir()} == {'campaign.json','final_summary.json','manifest.sha256',*(p.name for p in children)}, 'CAMPAIGN_LAYOUT_MISMATCH')
    scenario = physical(producer/S05_REL/'scenarios'/meta['scenario'])
    _seal(scenario,'SHA256SUMS.txt',snapshots,directories)
    _json(scenario/'scenario.json',snapshots)
    captured = [_capture_run(p,root,meta,snapshots,directories) for p in children]
    require(len({r for r,_,_ in captured})==len({l for _,l,_ in captured})==count, 'DUPLICATE_ORIGINAL_RUN_OR_LOG')
    assessed = _evaluate(producer,pin,[r for r,_,_ in captured])
    require(len(assessed)==count, 'VALIDATOR_RESULT_COUNT_MISMATCH')
    runs, details = [], []
    model = assessed[0]['model']
    writer = [(s['name'],s['type']) for s in model['writer_signals']]
    for idx, (child, (run,log,launcher), check) in enumerate(zip(children,captured,assessed),1):
        require(check['model']==model, 'SCENARIO_CHANGED_BETWEEN_RUNS')
        report = check['assessed']
        require(_same_json(report, _json(run/'s05_active_result.json',snapshots)) and _same_json(report, _json(child/'authenticated_active_verdict.json',snapshots)), 'OFFICIAL_VERDICT_MISMATCH')
        classification = _closeout(run,launcher,check,meta)
        require(_same_json(classification, _json(child/'s06_functional_classification.json',snapshots)), 'S06_CLASSIFICATION_MISMATCH')
        raw = _read(run/'s05_output.bin',snapshots)
        samples = extract_cycletime(raw,writer)
        binary = report['components']['binary']
        require(len(samples)==binary['records'], 'RAW_COUNT_MISMATCH')
        runs.append(S06Run(idx,classification['classification'],report['shutdown_status'],report['verdict'],'NOT_QUALIFIED',digest(raw),digest(_read(run/'validation.txt',snapshots)),samples))
        details.append(dict(index=idx, original_run=str(run), original_log=str(log), classification=classification, plan=check['plan'], observed_operations=check['operations'], verdict=report, controller=check['controller'], controller_scope='RECORDED_EVIDENCE_VALIDATOR_CHECKS_ONLY', timeline=_timeline(raw,writer,binary,check['plan'])))
    anomalies = sum(x['classification']['known_shutdown_anomaly'] for x in details)
    expected = dict(status='COMPLETED',requested=count,authenticated_passes=count-anomalies,functional_accepted_runs=count,official_s05_passes=count-anomalies,known_shutdown_anomalies=anomalies,abort_reason=None,scientific_campaign_status='FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if anomalies else 'S05_ACTIVE_PASS',official_s05_campaign_status='NOT_PASS' if anomalies else 'PASS',force_unforce_policy=SCOPE,measurement_eligibility='NO',human_acceptance='NO')
    require(_same_json(final,expected), 'CAMPAIGN_FINAL_SUMMARY_MISMATCH')
    core = S06Campaign(str(campaign),campaign.name,str(root),str(producer/'S05_DEBUG_ACTIVE/suite'),meta['profile'],meta['purpose'],meta['scenario'],model['params']['DURATION'],manifest_sha,pin['files']['S05_DEBUG_ACTIVE/s05_active_verdict.py'],model['profiles'][meta['profile']]['sha256'],dict(VERIFICATION_STATUS='LOCAL_READ_ONLY_VERIFIED',CAMPAIGN_LIFECYCLE_STATUS='COMPLETED',EVIDENCE_INTEGRITY_STATUS='VERIFIED',MEASUREMENT_ELIGIBILITY='NO'),tuple(dict(INDEX=r.index,RUN_VERDICT=r.run_verdict) for r in runs),tuple(runs))
    result = ActiveCampaign(core,str(producer),lineage,model,tuple(details),final,snapshots,directories)
    recheck_before_publish(result)
    return result


def recheck_before_publish(verified):
    # Recheck the actual integrated registration before publication. The same
    # registration identities were included in the input snapshot at admission.
    # load_semantic uses the canonical lineage internally until its caller binds
    # the precise integrated identity; its original recheck still checks all files.
    if verified.lineage in INTEGRATED_LINEAGES:
        root, ns = registered_results(Path(verified.producer), verified.lineage, dict(verified.snapshots))
        require(root == Path(verified.core.runs_root) and ns == Path(verified.core.directory).parent, 'REGISTRATION_CHANGED')
    for path, identity in verified.directories.items():
        physical(path)
        st = path.stat()
        require((st.st_dev,st.st_ino,tuple(sorted(p.name for p in path.iterdir())))==identity, 'DIRECTORY_CHANGED:'+path.name)
    for path, identity in verified.snapshots.items():
        _read(path,{path:identity})
