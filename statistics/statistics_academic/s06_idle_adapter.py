"""S06 MARTe Debug IDLE R0.4.1: read-only admission bridge into S06 Core Statistics.

All native S05 science is rechecked with its SHA-pinned ORIGINAL validator.
No MARTe2, DebugService, shell execution or campaign rewriting.
The original S06 Core chart/math/report stack remains unchanged.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tarfile

from .s06_diagram import simulation_context
from .s06_adapter import (CORE_SHA, S06Run, S06Campaign, extract_cycletime)

S05_PINS = {
    's05.py': '5309a54107a1118d888a3a7bab671f002011e3c4ca0f7f05c6545181c9434143',
    'validate_s05_binary.py': '7d5be3481f7c00991833f3102d87b7389cf104f1267e02b13fdcba04e131d4b8',
    's05_debug_idle_adapter.py': '2afdeb7ac026a0dcaf98acc9ce0b1e90fa47d7e7b676944580ef13d3cdb65232',
    's05_h4_debug_evidence.py': 'c4d9d15c53bbbb56cc5c261756845bf2616cb7731fd933302f08956db7f05eb6',
}
SCENARIO = re.compile(r'(?:S05_[0-9a-f]{12}|S05_DEBUG_IDLE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)\Z', re.ASCII)
NAME = re.compile(r'S06_IDLE_[A-Za-z0-9_]+\Z', re.ASCII)
S05_FILE = re.compile(r'[A-Za-z0-9._-]+\Z', re.ASCII)
MANIFEST_FILE = re.compile(r'[A-Za-z0-9._ /-]+\Z', re.ASCII)
SHA = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
PROFILES = {'MINIMAL', 'TEST', 'DIAGNOSTIC'}
PURPOSES = {'DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST'}
NAMESPACE = '.s06_idle_v1'

def registered_results(s05):
    """Read-only admission of installer-registered S06 Debug IDLE results."""
    s05 = physical(s05)
    suite = physical(s05.parents[2])
    require(s05 == suite / 'scenarios/S06_h4_debug_idle/S05_DEBUG_IDLE',
            'S06_PRODUCER_INSTALL_LOCATION_MISMATCH')
    encoded = read_regular(s05 / 'suite/common/runs_root.path')
    shared = read_regular(suite / 'common/runs_root.path')
    require(encoded.count(b'\n') == 1 and encoded.endswith(b'\n') and
            len(encoded) < 1024 and shared.count(b'\n') == 1 and
            shared.endswith(b'\n') and len(shared) < 1024,
            'S06_EXTERNAL_RESULTS_REGISTRATION_MALFORMED')
    base = physical(Path(shared[:-1].decode('ascii')))
    root = physical(Path(encoded[:-1].decode('ascii')))
    require(root == base / 'S06_DEBUG_IDLE' and
            suite not in root.parents and root not in suite.parents,
            'S06_EXTERNAL_RESULTS_REGISTRATION_MISMATCH')
    require(stat.S_IMODE(root.stat().st_mode) == 0o700,
            'S06_EXTERNAL_RESULTS_NOT_PRIVATE')
    return root



class IdleEvidenceError(Exception):
    """No authenticated eligible evidence can be established."""


class IdleVersionError(IdleEvidenceError):
    """The producer/scientific verifier is not the pinned R0.4.1 version."""


def require(ok, code):
    if not ok:
        raise IdleEvidenceError(code)


def physical(path, *, directory=True):
    path = Path(path)
    try:
        require(path.is_absolute() and str(path.resolve(strict=True)) == str(path), 'PHYSICAL_ABSOLUTE_PATH_REQUIRED')
        st = path.lstat()
    except (OSError, RuntimeError) as exc:
        raise IdleEvidenceError('PHYSICAL_PATH_MISSING_OR_UNSAFE:' + str(path)) from exc
    require((stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
            and st.st_uid == os.geteuid() and (directory or st.st_nlink == 1), 'NON_PRIVATE_OR_LINKED_PATH')
    return path


def read_regular(path):
    """No-follow, stable-descriptor read: reject symlink and hardlink before trusting bytes."""
    path = Path(path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as f:
            before = os.fstat(f.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                    and before.st_uid == os.geteuid(), 'UNSAFE_SOURCE_FILE:' + path.name)
            data = f.read()
            after = os.fstat(f.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                'SOURCE_CHANGED_DURING_READ:' + path.name)
        return data
    except (OSError, ValueError) as exc:
        raise IdleEvidenceError('SOURCE_UNAVAILABLE:' + str(path)) from exc


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def trusted_json(path):
    def pairs(values):
        out = {}
        for key, value in values:
            require(key not in out, 'DUPLICATE_JSON_KEY:' + str(key))
            out[key] = value
        return out
    try:
        value = json.loads(read_regular(path), object_pairs_hook=pairs)
    except (UnicodeError, ValueError) as exc:
        raise IdleEvidenceError('INVALID_JSON:' + str(path)) from exc
    require(type(value) is dict, 'EXPECTED_JSON_OBJECT:' + str(path))
    return value


def fields(path):
    try:
        rows = read_regular(path).decode('ascii').splitlines()
    except UnicodeError as exc:
        raise IdleEvidenceError('NON_ASCII_STATUS_FILE') from exc
    out = {}
    for row in rows:
        require('=' in row, 'STATUS_FIELD_MALFORMED:' + path.name)
        k, v = row.split('=', 1)
        require(k and k not in out, 'STATUS_FIELD_DUPLICATE:' + path.name)
        out[k] = v
    return out


def manifest(path, *, native=False):
    data = read_regular(path)
    try:
        rows = data.decode('ascii').splitlines()
    except UnicodeError as exc:
        raise IdleEvidenceError('MANIFEST_NOT_ASCII') from exc
    found = {}
    for row in rows:
        require('  ' in row, 'MANIFEST_ENTRY_MALFORMED')
        sha, name = row.split('  ', 1)
        require(SHA.fullmatch(sha) and ((S05_FILE if native else MANIFEST_FILE).fullmatch(name)),
                'MANIFEST_ENTRY_INVALID')
        p = Path(name)
        require(not p.is_absolute() and '..' not in p.parts and name not in found and name not in ('manifest.sha256','campaign_status.txt'),
                'MANIFEST_NAME_UNSAFE_OR_DUPLICATE')
        found[name] = sha
    require(found, 'EMPTY_MANIFEST')
    return found, data


def load_source(s05_root, scenario, profile):
    s05 = physical(s05_root)
    require(s05.name == 'S05_DEBUG_IDLE', 'S05_DEBUG_IDLE_ROOT_REQUIRED')
    source_dir = physical(s05 / 'suite/scenarios/S05_academic')
    for name, sha in S05_PINS.items():
        if digest(read_regular(source_dir / name)) != sha:
            raise IdleVersionError('R041_TRUSTED_SOURCE_SHA_MISMATCH:' + name)
    suite = Path(__file__).absolute().parents[2]
    if digest(read_regular(suite/'statistics/statistics_academic/statistics_core.py')) != CORE_SHA:
        raise IdleVersionError('STATISTICS_CORE_PIN_MISMATCH')
    # Compile SHA-authenticated S05 source, not user-provided campaign code or pyc.
    code = read_regular(source_dir/'s05.py')
    spec = importlib.util.spec_from_loader('_statistics_s06_idle_pinned_s05', loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(source_dir/'s05.py')
    exec(compile(code, module.__file__, 'exec'), module.__dict__)
    try:
        info = module.verify(scenario)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        raise IdleEvidenceError('S05_SCENARIO_VERIFICATION_FAILED:' + str(exc)) from exc
    try:
        variant = info['profiles'][profile]
        writer = tuple((item['name'], item['type']) for item in info['writer_signals'])
        duration = info['params']['DURATION']
    except (KeyError, TypeError, ValueError) as exc:
        raise IdleEvidenceError('S05_SCENARIO_METADATA_UNREADABLE') from exc
    return source_dir, info, variant, writer, duration


def readable_scenario(kind, scenario, info):
    """A legacy display label, never a replacement archive identity or invented date."""
    if not re.fullmatch(r'S05_[0-9a-f]{12}', scenario, re.ASCII):
        return scenario
    params = info['params']
    require(kind in ('IDLE', 'ACTIVE') and all(type(params[key]) is int for key in
            ('N', 'M', 'P', 'SEED', 'CONST_VALUE', 'FREQ', 'DURATION')), 'INVALID_LABEL_PARAMETERS')
    return (f'S05_DEBUG_{kind}_N{params["N"]}_M{params["M"]}_P{params["P"]}'
            f'_SEED{params["SEED"]}_C{params["CONST_VALUE"]}_F{params["FREQ"]}'
            f'_D{params["DURATION"]}_LEGACY_{scenario[4:]}')


def campaign_display_name(campaign, s05_root):
    """Show sealed metadata and verified archive parameters; full admission is still pending."""
    try:
        campaign = physical(campaign)
        require(campaign.parent == physical(registered_results(s05_root)/NAMESPACE), 'UNREGISTERED_CAMPAIGN')
        expected, _ = manifest(campaign/'manifest.sha256')
        raw = read_regular(campaign/'campaign.json')
        require(expected.get('campaign.json') == digest(raw), 'CAMPAIGN_METADATA_HASH_MISMATCH')
        meta = json.loads(raw)
        scenario, profile, purpose = meta['scenario'], meta['profile'], meta['purpose']
        require(meta['campaign_id'] == campaign.name and meta['s05_root'] == str(s05_root) and
                meta['s05_results_root'] == str(campaign.parent.parent) and SCENARIO.fullmatch(scenario) and
                profile in PROFILES and purpose in PURPOSES, 'CAMPAIGN_METADATA_INVALID')
        if not re.fullmatch(r'S05_[0-9a-f]{12}', scenario, re.ASCII):
            return campaign.name
        _, info, variant, _, duration = load_source(s05_root, scenario, profile)
        require(meta['scenario_profile_sha256'] == variant['sha256'] and meta['duration_seconds'] == duration,
                'CAMPAIGN_LABEL_SOURCE_MISMATCH')
        return f'{campaign.name} | {readable_scenario("IDLE", scenario, info)} | {profile} | {purpose}'
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IdleEvidenceError):
        return campaign.name + ' [parameters unavailable; not admitted]'


def check_campaign_tree(root):
    expected, manifest_bytes = manifest(root/'manifest.sha256')
    actually = set()
    for parent, dirs, files in os.walk(root, topdown=True, followlinks=False):
        for d in dirs:
            physical(Path(parent)/d)
        for fn in files:
            path = Path(parent)/fn
            rel = path.relative_to(root).as_posix()
            if rel not in ('manifest.sha256','campaign_status.txt'):
                actually.add(rel)
            physical(path, directory=False)
    require(actually == set(expected), 'S06_MANIFEST_FILE_SET_MISMATCH')
    for rel, sha in expected.items():
        require(digest(read_regular(root/rel)) == sha, 'S06_MANIFEST_SHA_MISMATCH:' + rel)
    return expected, manifest_bytes


def check_archive(root, expected, manifest_bytes):
    """Stream TAR through a stable no-follow file descriptor; never extract."""
    archive = root.parent / (root.name + '.tar.gz')
    sidecar = root.parent / (root.name + '.tar.gz.sha256')
    sealed = dict(expected, **{'manifest.sha256': digest(manifest_bytes)})
    try:
        fd = os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as source:
            before = os.fstat(source.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                    and before.st_nlink == 1, 'S06_TAR_NOT_PRIVATE_REGULAR')
            checksum = hashlib.sha256()
            for block in iter(lambda: source.read(1 << 20), b''):
                checksum.update(block)
            archive_sha = checksum.hexdigest()
            require(read_regular(sidecar) == (archive_sha + '  ' + archive.name + '\n').encode('ascii'),
                    'S06_ARCHIVE_SIDECAR_MISMATCH')
            source.seek(0)
            with tarfile.open(fileobj=source, mode='r:gz') as tar:
                members = tar.getmembers()
                require(len(members) == len(sealed) and {m.name for m in members} == set(sealed),
                        'S06_TAR_MEMBER_SET_MISMATCH')
                for member in members:
                    require(member.isfile() and member.mode == 0o600
                            and member.size == (root/member.name).stat().st_size,
                            'S06_TAR_UNSAFE_MEMBER')
                    stream = tar.extractfile(member)
                    require(stream is not None, 'S06_TAR_MEMBER_MISSING')
                    item_sha = hashlib.sha256()
                    for chunk in iter(lambda: stream.read(1 << 20), b''):
                        item_sha.update(chunk)
                    require(item_sha.hexdigest() == sealed[member.name],
                            'S06_TAR_CONTENT_MISMATCH:' + member.name)
            after = os.fstat(source.fileno())
            require((before.st_dev, before.st_ino, before.st_size,
                     before.st_mtime_ns, before.st_ctime_ns) ==
                    (after.st_dev, after.st_ino, after.st_size,
                     after.st_mtime_ns, after.st_ctime_ns),
                    'S06_ARCHIVE_CHANGED_DURING_VERIFICATION')
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise IdleEvidenceError('S06_ARCHIVE_UNREADABLE_OR_UNSAFE') from exc
    return archive_sha


def native_validate(source_dir, scenario, binary):
    """Run only the pinned original S05 READ-ONLY scientific validator, never MARTe2."""
    # -I excludes even the trusted sibling module. Supply ONLY the already
    # SHA-authenticated source dir, without inheriting PYTHONPATH or site modules.
    runner = ('import runpy,sys; '
              'sys.pycache_prefix="/dev/null/s06_idle_statistics_no_cache"; '
              'sys.path.insert(0,sys.argv[1]); '
              'script=sys.argv[2]; sys.argv=[script,*sys.argv[3:]]; '
              'runpy.run_path(script,run_name="__main__")')
    p = subprocess.run([sys.executable, '-I', '-B', '-c', runner, str(source_dir),
                        str(source_dir/'validate_s05_binary.py'), scenario, str(binary)],
                       cwd=source_dir, capture_output=True,
                       text=True, encoding='utf-8', errors='replace', check=False,
                       env={'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1',
                            'PYTHONNOUSERSITE':'1','LANG':'C.UTF-8'})
    require(p.returncode in (0, 2), 'ORIGINAL_S05_VALIDATOR_UNAVAILABLE')
    entries = {}
    for row in p.stdout.splitlines():
        require('=' in row, 'ORIGINAL_VALIDATOR_OUTPUT_MALFORMED')
        k, v = row.split('=', 1)
        require(k and k not in entries, 'ORIGINAL_VALIDATOR_OUTPUT_DUPLICATE')
        entries[k] = v
    require(entries.get('SCENARIO') == scenario and entries.get('BINARY_STATUS') in ('PASS','FAIL')
            and entries.get('MEASUREMENT_STATUS') == 'NOT_QUALIFIED', 'ORIGINAL_VALIDATOR_INCONSISTENT')
    require((p.returncode == 0) == (entries['BINARY_STATUS'] == 'PASS'), 'ORIGINAL_VALIDATOR_RC_MISMATCH')
    return entries


def check_run(root, idx, context, original_source, variant, writer, duration, scenario, profile):
    folder = physical(root/f'run_{idx:03d}')
    inventory = {p.name: digest(read_regular(p)) for p in folder.iterdir() if p.is_file()}
    require(len(inventory) == len(list(folder.iterdir())), 'UNEXPECTED_NESTED_RUN_ENTRY')
    cap = trusted_json(folder/'capture.json')
    inv = trusted_json(folder/'invocation.json')
    local = trusted_json(folder/'local_analysis.json')
    source_names = cap.get('source_file_sha256')
    require(type(source_names) is dict and source_names, 'ORIGINAL_S05_CAPTURE_MISSING')
    require(cap.get('source_kind') == 'S05_DEBUG_IDLE' and cap.get('original_s05_science_preserved') is True
            and cap.get('source_run_dir_attributed') is True, 'ORIGINAL_S05_CAPTURE_UNATTRIBUTED')
    require(all(S05_FILE.fullmatch(x) and SHA.fullmatch(y) for x,y in source_names.items()),
            'CAPTURE_SHA_FORMAT_INVALID')
    require(all(inventory.get(name) == sha for name,sha in source_names.items()), 'CAPTURE_S05_ORIGINAL_CHANGED')
    native, _ = manifest(folder/'results.sha256', native=True)
    require({'s05_output.bin','s05_summary.txt','run.log','validation.txt','debug_idle_validation.txt',
             'configuration_debug_idle.marte','debug_idle_derivation.json','command.txt'} <= set(native),
            'ORIGINAL_S05_NATIVE_EVIDENCE_MISSING')
    # configuration.marte is captured in capture.json, not in the producer's results.sha256;
    # it is independently verified below against the derived runtime configuration.
    require(set(native) <= set(source_names) and all(source_names[k] == v for k,v in native.items()),
            'NATIVE_S05_MANIFEST_MISMATCH')
    require(inv.get('index') == idx and inv.get('scenario') == scenario and inv.get('profile') == profile
            and inv.get('run_directory_attributed') is True and inv.get('scientific_validator_reimplemented') is False
            and inv.get('measurement_eligibility') == 'NO', 'INVOCATION_IDENTITY_MISMATCH')
    actual_original = cap.get('source_run_dir')
    require(type(actual_original) is str and actual_original.startswith(str(context['s05_results_root'])+'/')
            and inv.get('reported_run_dir') == actual_original, 'FOREIGN_OR_MISMATCHED_S05_RUN_DIR')
    require(re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[1-9][0-9]*)?_' + re.escape(scenario) + '_' + profile + '_DEBUG_IDLE',
                         Path(actual_original).name, re.ASCII), 'ORIGINAL_RUN_NAME_INVALID')
    # Recheck the exact immutable S05 -> H4 configuration derivation and
    # Debug IDLE log marker witness, against captured run bytes, not originals.
    profile_source = read_regular(original_source/'scenarios'/scenario/variant['filename'])
    debug_append = (b'\n+DebugService = {\n'
                    b'    Class = DebugService\n'
                    b'    ControlPort = 8080\n'
                    b'    UdpPort = 8081\n'
                    b'    LogPort = 0\n'
                    b'    StreamIP = "127.0.0.1"\n'
                    b'}\n')
    require(digest(debug_append) == 'f6e6e9c118dfdd526b35762d071686cc74cf51e9ed169050417f3dc4b2dd2e36',
            'DEBUG_APPEND_SOURCE_PIN_MISMATCH')
    derived = profile_source + debug_append
    require(read_regular(folder/'configuration_debug_idle.marte') == derived,
            'DEBUG_IDLE_DERIVED_CONFIG_MISMATCH')
    require(read_regular(folder/'configuration.marte') == derived.replace(
            b'__MARTE_RUN_DIR__', actual_original.encode('ascii')),
            'DEBUG_IDLE_RUNTIME_CONFIG_MISMATCH')
    expected_derivation = {
        'schema':'S05-DEBUG-IDLE-OFFLINE-R0', 'scenario_id':scenario, 'profile':profile,
        'source_file':variant['filename'], 'source_sha256':digest(profile_source),
        'derived_file':'configuration_debug_idle.marte', 'derived_sha256':digest(derived),
        'debug_append_sha256':digest(debug_append),
        'debug_origin':'S03-H4-R4.1.1-canonical-append',
        'marte_executed':False, 'debug_idle_verified':False, 'timing_qualified':False,
    }
    require(trusted_json(folder/'debug_idle_derivation.json') == expected_derivation,
            'DEBUG_IDLE_DERIVATION_METADATA_MISMATCH')
    # The runner writes Bash printf %q arguments, including escaped F02 spaces.
    try:
        command = read_regular(folder/'command.txt').decode('utf-8').removesuffix('\n')
        require('\n' not in command and '\r' not in command, 'DEBUG_IDLE_COMMAND_MALFORMED')
        argv = shlex.split(command)
    except (UnicodeError, ValueError) as exc:
        raise IdleEvidenceError('DEBUG_IDLE_COMMAND_MALFORMED') from exc
    wrapper = Path(context['s05_root'])/'suite/launcher/h4_marte_app_wrapper.sh'
    expected_command = ['timeout', '--foreground', '--signal=INT', '--kill-after=2s',
                        f'{duration}s', str(wrapper), '-l', 'RealTimeLoader',
                        '-f', actual_original + '/configuration.marte', '-s', 'State1']
    require(argv == expected_command, 'DEBUG_IDLE_WRAPPER_COMMAND_MISSING')
    log = read_regular(folder/'run.log').decode('utf-8', errors='replace')
    marker_counts = (
        len(re.findall(r'>> INIT optimized BROKER', log)),
        len(re.findall(r'>> registering HelloWorldApp\.Data\.', log)),
        len(re.findall(r">> GAM lookup '[^\n']+': FOUND", log)),
    )
    summary = fields(folder/'s05_summary.txt')
    validation = fields(folder/'validation.txt')
    debug = fields(folder/'debug_idle_validation.txt')
    rc = inv.get('s05_exit_code')
    require(type(rc) is int and rc in (0, 2, 10), 'S05_RC_INVALID')
    verdict = 'PASS' if rc in (0, 10) else 'FAIL'
    shutdown = inv.get('shutdown_status')
    require(shutdown in ('CLEAN','NO_ERRORS_REPORTED') if rc == 0 else
            (shutdown == 'KNOWN_ANOMALY' if rc == 10 else
             shutdown in ('CLEAN','NO_ERRORS_REPORTED','KNOWN_ANOMALY','NOT_DEMONSTRATED')),
            'SHUTDOWN_RC_INCONSISTENT')
    require(inv.get('status') == ('SCIENTIFIC_'+verdict) and local.get('RUN_VERDICT') == verdict
            and local.get('S05_SCIENTIFIC_VERDICT') == verdict
            and local.get('S05_PROVENANCE') == 'YES' and local.get('SOURCE_KIND') == 'S05_DEBUG_IDLE'
            and local.get('S05_SHUTDOWN_STATUS') == shutdown and local.get('MEASUREMENT_ELIGIBILITY') == 'NO'
            and local.get('DEBUG_IDLE_STATUS') == inv.get('debug_idle_status'),
            'S05_LOCAL_VERDICT_CONTRADICTION')
    expected_result = ('PASS' if rc == 0 else 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if rc == 10 else 'FAIL')
    require(inv.get('final_result') == expected_result and summary.get('FINAL_RESULT') == expected_result
            and summary.get('EXECUTION_MODE') == 'DEBUG_IDLE' and summary.get('SCENARIO_ID') == scenario
            and summary.get('PROFILE') == profile and summary.get('RUN_DIR') == actual_original
            and summary.get('SOURCE_CONFIG_SHA256') == variant['sha256']
            and summary.get('SHUTDOWN_STATUS') == shutdown and summary.get('MEASUREMENT_ELIGIBILITY') == 'NO',
            'NATIVE_S05_SUMMARY_CONTRADICTION')
    require(debug.get('DEBUG_IDLE_STATUS') == inv.get('debug_idle_status') == summary.get('DEBUG_IDLE_STATUS')
            and debug.get('DEBUG_IDLE_ASSESSMENT') == 'H4_LOG_MARKERS_ONLY'
            and all(debug.get(k) == str(v) for k,v in zip(
                ('DEBUG_BROKER_INIT_LINES','DEBUG_REGISTER_LINES','DEBUG_GAM_FOUND_LINES'), marker_counts))
            and (debug.get('DEBUG_IDLE_STATUS') == 'PASS') == all(marker_counts),
            'DEBUG_IDLE_MARKER_WITNESS_CONTRADICTION')
    require(validation.get('SCENARIO') == scenario and validation.get('BINARY_STATUS') == verdict
            and validation.get('MEASUREMENT_STATUS') == 'NOT_QUALIFIED'
            and summary.get('VALIDATOR_RC') == ('0' if verdict == 'PASS' else '2'),
            'S05_SCIENTIFIC_WITNESS_CONTRADICTION')
    # Independent offline re-run of ORIGINAL pinned S05 validator on byte-checked captured BIN.
    original = native_validate(original_source, scenario, folder/'s05_output.bin')
    for field in ('SCENARIO','BINARY_STATUS','FUNCTIONAL_BINARY_STATUS','SEMANTIC_BINARY_STATUS',
                  'HEADER_STATUS','RECORD_LAYOUT_STATUS','COMPLETE_SAMPLE_COUNT','FIRST_ERROR_CODE'):
        require(validation.get(field) == original.get(field), 'NATIVE_S05_RECHECK_CONTRADICTION:' + field)
    binbytes = read_regular(folder/'s05_output.bin')
    samples = None
    if verdict == 'PASS':
        require(summary.get('FUNCTIONAL_STATUS') == 'PASS' and summary.get('SEMANTIC_STATUS') == 'PASS'
                and inv.get('debug_idle_status') == 'PASS' and debug.get('DEBUG_IDLE_STATUS') == 'PASS'
                and validation.get('FUNCTIONAL_BINARY_STATUS') == 'PASS'
                and validation.get('SEMANTIC_BINARY_STATUS') == 'PASS', 'S05_PASS_EVIDENCE_INCOMPLETE')
        samples = extract_cycletime(binbytes, writer)
        require(str(len(samples)) == validation.get('COMPLETE_SAMPLE_COUNT'), 'S05_SAMPLES_COUNT_MISMATCH')
    else:
        require('FAIL' in (validation.get('FUNCTIONAL_BINARY_STATUS'), validation.get('SEMANTIC_BINARY_STATUS')),
                'SCIENTIFIC_FAIL_NOT_PROVEN')
    row = {'INDEX': idx, 'RUN_VERDICT': verdict, 'S05_SCIENTIFIC_VERDICT': verdict,
           'S05_SHUTDOWN_STATUS': shutdown,
           'DEBUG_IDLE_STATUS': inv.get('debug_idle_status'), 'S05_EXIT_CODE': rc,
           'ELIGIBLE': verdict == 'PASS',
           'REASON': 'NATIVE_S05_SCIENCE_FAIL' if verdict != 'PASS' else ''}
    accepted = S06Run(index=idx, run_verdict=verdict, shutdown_status=shutdown,
                      scientific_verdict=verdict, timing_status='NOT_QUALIFIED',
                      bin_sha256=digest(binbytes), validation_sha256=digest(read_regular(folder/'validation.txt')),
                      samples=tuple(samples)) if samples is not None else None
    return row, accepted


def load_campaign(campaign, s05_root):
    """Admit one complete R0.4.1 campaign; never rely only on a token or folder name."""
    root = physical(campaign)
    s05 = physical(s05_root)
    require(root.parent == physical(registered_results(s05)/NAMESPACE) and NAME.fullmatch(root.name),
            'S06_IDLE_ROOT_OR_NAME_MISMATCH')
    context = trusted_json(root/'campaign.json')
    scenario = context.get('scenario')
    profile = context.get('profile')
    purpose = context.get('purpose')
    count = context.get('count')
    require(context.get('campaign_id') == root.name and context.get('mode') == 'DEBUG_IDLE'
            and context.get('source') == 'S05_DEBUG_IDLE_R1_1' and context.get('s05_root') == str(s05)
            and context.get('s05_results_root') == str(registered_results(s05))
            and context.get('measurement_eligibility') == 'NO'
            and context.get('scientific_validator') == 'ORIGINAL_S05_UNCHANGED'
            and context.get('retry_policy') == 'NO_AUTOMATIC_RETRY'
            and context.get('run_policy') == 'CONTINUE_AUTHENTIC_SCIENTIFIC_FAIL'
            and context.get('human_acceptance') == 'NO', 'S06_IDLE_CAMPAIGN_IDENTITY_INVALID')
    require(type(scenario) is str and SCENARIO.fullmatch(scenario) and profile in PROFILES
            and purpose in PURPOSES and type(count) is int and 1 <= count <= 10000,
            'S06_IDLE_METADATA_INVALID')
    source_dir, info, variant, writer, duration = load_source(s05, scenario, profile)
    require(context.get('scenario_profile_sha256') == variant['sha256']
            and context.get('duration_seconds') == duration, 'S05_PROFILE_OR_DURATION_MISMATCH')
    expected, manifest_bytes = check_campaign_tree(root)
    terminal = fields(root/'campaign_status.txt')
    require(terminal.get('CAMPAIGN_LIFECYCLE_STATUS') == 'COMPLETED'
            and terminal.get('MANIFEST_SHA256') == digest(manifest_bytes),
            'S06_IDLE_NOT_TERMINAL_COMPLETED')
    archive_sha = check_archive(root, expected, manifest_bytes)
    require(terminal.get('ARCHIVE_SHA256') == archive_sha, 'S06_TERMINAL_ARCHIVE_MISMATCH')
    dirs = {p.name for p in root.iterdir() if p.is_dir()}
    require(dirs == {f'run_{n:03d}' for n in range(1, count+1)}, 'S06_RUN_SET_MISSING_OR_DUPLICATE')
    summary = trusted_json(root/'orchestration_summary.json')
    analysis = trusted_json(root/'analysis.json')
    completion = trusted_json(root/'completion.json')
    require(summary.get('orchestration_status') == 'COMPLETED' and summary.get('requested') == count
            and summary.get('attributed_runs') == count and summary.get('measurement_eligibility') == 'NO'
            and summary.get('abort_reason') is None and summary.get('s05_science_preserved') is True
            and completion.get('invocations_completed') == count and completion.get('abort_reason') is None
            and analysis.get('RUNS_REQUESTED') == count and analysis.get('RUNS_OBSERVED') == count
            and analysis.get('MEASUREMENT_ELIGIBILITY') == 'NO'
            and analysis.get('TIMING_STATUS') == 'NOT_QUALIFIED', 'S06_COMPLETION_CONTRADICTION')
    rows, selected = [], []
    for idx in range(1, count+1):
        entry, run = check_run(root, idx, context, source_dir, variant, writer, duration, scenario, profile)
        rows.append(entry)
        if run: selected.append(run)
    fails = sum(row['RUN_VERDICT']=='FAIL' for row in rows)
    anomalies = sum(row['S05_SHUTDOWN_STATUS']=='KNOWN_ANOMALY' for row in rows)
    science = 'FAIL' if fails else 'PASS'
    require(summary.get('scientific_campaign_status') == science
            and summary.get('scientific_failures') == fails
            and summary.get('known_shutdown_anomalies') == anomalies
            and analysis.get('REPEATABILITY_STATUS') == science
            and analysis.get('S05_SCIENTIFIC_VERDICT') == science
            and analysis.get('SCIENTIFIC_FAILURES') == fails
            and analysis.get('KNOWN_SHUTDOWN_ANOMALIES') == anomalies,
            'S06_SCIENTIFIC_CAMPAIGN_CONTRADICTION')
    require(selected, 'NO_SCIENTIFIC_PASS_RUNS')
    verification = dict(VERIFICATION_STATUS='PASS', CAMPAIGN_LIFECYCLE_STATUS='COMPLETED',
                        EVIDENCE_INTEGRITY_STATUS='PASS_LOCAL_SEALED_IDLE',
                        REPEATABILITY_STATUS=science, MEASUREMENT_ELIGIBILITY='NO',
                        TIMING_STATUS='NOT_QUALIFIED', DEBUG_IDLE_MODE='YES')
    return S06Campaign(str(root), root.name, str(s05/'runs'), str(s05), profile, purpose,
                       scenario, duration, digest(manifest_bytes),
                       'ORIGINAL_S05_VALIDATOR_R041_SHA256:' + S05_PINS['validate_s05_binary.py'],
                       variant['sha256'], verification, tuple(rows), tuple(selected),
                       simulation_context=simulation_context(info))


def recheck_before_publish(campaign, s05_root):
    refreshed = load_campaign(campaign.directory, s05_root)
    require(refreshed == campaign, 'S06_IDLE_EVIDENCE_CHANGED_BEFORE_REPORT')
