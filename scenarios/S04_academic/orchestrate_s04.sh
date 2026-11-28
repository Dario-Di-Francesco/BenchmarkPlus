#!/usr/bin/env bash
# I1 source candidate. The embedded writer is part of this orchestrator only.
set -uo pipefail
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    printf '%s\n' 'S04 must run in its own process; do not source the orchestrator.' >&2
    return 20
fi
if [[ "${1-}" == --help || "${1-}" == -h ]]; then
    printf '%s\n' 'S04 Academic (I1 candidate; execution requires separate authority)' \
      'Usage: orchestrate_s04.sh --purpose DEVELOPMENT|ACCEPTANCE|AD_HOC_TEST --profile MINIMAL|TEST|DIAGNOSTIC [--runs N --duration SECONDS] [--campaign-id ID]' \
      'DEVELOPMENT: 3 x 8 seconds. ACCEPTANCE: 10 x 8 seconds, no official acceptance.' \
      'AD_HOC_TEST requires positive --runs and --duration. Runs are serial; no retry.' \
      'Uses only the active suite, its registered results root and its A/B runtime.' \
      'Reports four independent axes. Real-time measurement eligibility remains NO.'
    exit 0
fi
S04_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)" || exit 20
S04_SUITE="$(cd -- "$S04_DIR/../.." && pwd -P)" || exit 20
# Read only the existing canonical paths interface, never environment.sh here.
python3 -B "$S04_SUITE/benchmark.py" --verify-only || exit 20
source "$S04_SUITE/common/paths.sh" || exit 20
_marte_paths_check_runs || exit 20
exec python3 -I -B - "$S04_DIR" "$S04_SUITE" "$RUNS_ROOT" \
    "$MARTE2_ROOT" "$MARTE2_COMPONENTS_ROOT" "$MARTE_TARGET" "$MARTE_APP" "$@" <<'PY_S04_ORCHESTRATOR'
import argparse
import datetime
import errno
import fcntl
import hashlib
import importlib.util
import io
import json
import os
import re
import secrets
import signal
import stat
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True
directory, suite, runs_root, marte2, components, target, marte_app = sys.argv[1:8]
spec = importlib.util.spec_from_file_location('s04_scientific_engine', directory + '/analyze_s04_repeatability.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
require = engine.require
EvidenceError = engine.EvidenceError
DF = engine.DIR_FLAGS


class Writer(engine.Tree):
    """Retain directory fds and each created file fd; no pathname write reopen."""
    def __init__(self, path):
        super().__init__(path)
        self.owned_dirs = {}
        self.lock_fd = None

    def parent(self, path):
        # Writes never reopen a checked managed parent by pathname.
        parts = engine.relative(path).split('/')
        parent = '/'.join(parts[:-1])
        fd = self.fd if not parent else self.owned_dirs[parent][0]
        return os.dup(fd), parts[-1]

    def check_lock(self):
        require(self.lock_fd is not None, 'LOCK_IDENTITY_UNVERIFIED')
        self.check()
        info = os.fstat(self.lock_fd)
        named = os.stat('.campaign.lock', dir_fd=self.fd, follow_symlinks=False)
        require(stat.S_ISREG(info.st_mode) and stat.S_ISREG(named.st_mode) and
                info.st_uid == named.st_uid == os.getuid() and
                stat.S_IMODE(info.st_mode) == stat.S_IMODE(named.st_mode) == 0o600 and
                info.st_nlink == named.st_nlink == 1, 'LOCK_INVALID')
        require(engine.identity(info) == engine.identity(named), 'LOCK_IDENTITY_UNVERIFIED')

    def acquire_lock(self):
        self.check_owned()
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
        try:
            try:
                self.lock_fd = os.open('.campaign.lock', flags | os.O_CREAT | os.O_EXCL,
                                       0o600, dir_fd=self.fd)
            except FileExistsError:
                # M-01: presence is not occupancy. Existing objects are read-only.
                self.lock_fd = os.open('.campaign.lock', flags, dir_fd=self.fd)
            self.check_lock()
            require(not os.get_inheritable(self.lock_fd), 'LOCK_IDENTITY_UNVERIFIED')
            try:
                fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    raise EvidenceError('LOCK_BUSY') from error
                raise EvidenceError('LOCK_TECHNICAL_ERROR:' + str(error)) from error
            self.check_lock()
        except OSError as error:
            raise EvidenceError('LOCK_IDENTITY_UNVERIFIED:' + str(error)) from error

    def check_owned(self):
        self.check()
        if self.lock_fd is not None:
            self.check_lock()
        for name, (fd, ident) in self.owned_dirs.items():
            parent, leaf = self.parent(name)
            try:
                info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                require(stat.S_ISDIR(info.st_mode) and engine.identity(info) == ident ==
                        engine.identity(os.fstat(fd)) and info.st_uid == os.getuid() and
                        stat.S_IMODE(info.st_mode) == 0o700, 'OWNED_DIRECTORY_CHANGED:' + name)
            finally:
                os.close(parent)

    def mkdir(self, name, reuse=False):
        self.check_owned()
        parent, leaf = self.parent(name)
        try:
            try:
                os.mkdir(leaf, 0o700, dir_fd=parent)
            except FileExistsError:
                require(reuse, 'DIRECTORY_COLLISION:' + name)
            fd = os.open(leaf, DF, dir_fd=parent)
            info = os.fstat(fd)
            require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                    'UNSAFE_DIRECTORY_OWNER_OR_MODE:' + name)
            self.owned_dirs[name] = (fd, engine.identity(info))
            self.check_owned()
        finally:
            os.close(parent)

    def create(self, name):
        self.check_owned()
        parent, leaf = self.parent(name)
        try:
            fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=parent)
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
                    stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1, 'UNSAFE_NEW_FILE')
            return fd, engine.identity(info)
        finally:
            os.close(parent)

    def finish(self, name, fd, ident):
        os.fsync(fd)
        self.check_owned()
        parent, leaf = self.parent(name)
        try:
            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode) and engine.identity(info) == ident ==
                    engine.identity(os.fstat(fd)) and info.st_uid == os.getuid() and
                    stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1, 'CREATED_FILE_CHANGED:' + name)
            os.fsync(parent)
        finally:
            os.close(parent)

    def write(self, name, data):
        fd, ident = self.create(name)
        try:
            with os.fdopen(os.dup(fd), 'wb') as stream:
                stream.write(data)
                stream.flush()
            self.finish(name, fd, ident)
        finally:
            os.close(fd)

    def json(self, name, value):
        self.write(name, (json.dumps(value, indent=2, sort_keys=True) + '\n').encode('utf-8'))

    def close(self):
        # No unlink, rename, truncate or explicit unlock; close the sole owner FD.
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None
        for fd, _ in self.owned_dirs.values():
            os.close(fd)
        super().close()


def snapshot(root):
    root.check()
    result = {}
    for name in sorted(os.listdir(root.fd)):
        if name == '.s04_academic_campaigns':
            continue
        engine.relative(name)
        s = os.stat(name, dir_fd=root.fd, follow_symlinks=False)
        kind = 'directory' if stat.S_ISDIR(s.st_mode) else ('symlink' if stat.S_ISLNK(s.st_mode) else 'other')
        result[name] = engine.identity(s) + [kind]
    root.check()
    return result


def source_file(tree, name):
    """Capture bytes twice, recording identity and hashes without writing source."""
    parent, leaf = tree.parent(name)
    try:
        before = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid(), 'UNSAFE_SOURCE_FILE:' + name)
        first = tree.read(name)
        second = tree.read(name)
        after = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        require(engine.fingerprint(before) == engine.fingerprint(after) and first == second, 'SOURCE_MUTATED:' + name)
        sha = engine.digest(first)
        return first, {'before': engine.fingerprint(before), 'after': engine.fingerprint(after),
                       'sha_before': sha, 'sha_after': sha, 'sha_copy': sha}
    finally:
        os.close(parent)


def display_run_log(log_bytes, profile, index, total):
    """UX only: replay an already captured run log; never write or classify evidence."""
    title = 'S04 ' + profile + ' RUN ' + str(index) + '/' + str(total)
    try:
        print('\n===== ' + title + ' -- run.log START =====', flush=True)
        sys.stdout.write(log_bytes.decode('utf-8', errors='replace'))
        if log_bytes and not log_bytes.endswith(b'\n'):
            sys.stdout.write('\n')
        print('===== ' + title + ' -- run.log END =====', flush=True)
    except (OSError, UnicodeError):
        # A disconnected display must not change scientific results or stored evidence.
        pass


def interrupted(signum, frame):
    raise EvidenceError('INTERRUPTED_SIGNAL_' + str(signum))



# S06 uses the existing S04 campaign writer and its S05 scientific-evidence adapter.
# The original H3/S04 main branch below remains unchanged.
def s05_plan(args):
    require(re.fullmatch(r'S05_(?:[0-9a-f]{12}|CORE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)', args.scenario or '') is not None,
            'INVALID_S05_SCENARIO_ID')
    require(args.duration is None, 'S05_ARCHIVED_DURATION_NOT_OVERRIDABLE')
    if args.purpose == 'AD_HOC_TEST':
        require(args.runs is not None and args.runs > 0, 'S05_AD_HOC_REQUIRES_POSITIVE_RUNS')
        count = args.runs
    else:
        require(args.runs is None, 'S05_PRESET_RUNS_OVERRIDE_FORBIDDEN')
        count = 3 if args.purpose == 'DEVELOPMENT' else 10
    # Only the byte-identical S05 module may supply scenario/profile semantics.
    script_rel = 'scenarios/S05_academic/s05.py'
    s05 = suite + '/' + script_rel
    require(os.path.isfile(s05) and not os.path.islink(s05), 'S05_MODULE_UNAVAILABLE')
    require(engine.digest(open(s05, 'rb').read()) ==
            '13b9c97b19b87f4a3a824c94efb7e563dff388fcaa32c5a12ef089bff75c76b3',
            'S05_R1_MODULE_PIN_MISMATCH')
    module_spec = importlib.util.spec_from_file_location('s05_original', s05)
    require(module_spec is not None and module_spec.loader is not None, 'S05_MODULE_UNAVAILABLE')
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    info = module.verify(args.scenario)
    source = module.scenario_folder(args.scenario) / module.PROFILE_FILES[args.profile]
    require(not source.is_symlink() and source.is_file(), 'S05_SOURCE_UNAVAILABLE')
    source_path = engine.f02(str(source))
    require(os.path.realpath(source_path, strict=True) == source_path, 'S05_SOURCE_NOT_PHYSICAL')
    selected_sha = info['profiles'][args.profile]['sha256']
    require(engine.digest(source.read_bytes()) == selected_sha, 'S05_SOURCE_SHA_MISMATCH')
    launcher = suite + '/launcher/s05_h3_core_entry.sh'
    require(os.path.isfile(launcher) and not os.path.islink(launcher), 'S05_INTAKE_UNAVAILABLE')
    require(engine.digest(open(launcher, 'rb').read()) ==
            '987b0b836bf524a857ec1b7435fdcd68547c9dd3c934e718107e601421d35734',
            'S05_V05D_LAUNCHER_PIN_MISMATCH')
    return {'scenario': args.scenario, 'profile': args.profile, 'purpose': args.purpose,
            'runs': count, 'duration': info['params']['DURATION'],
            'selected_config': source_path, 'source_config_sha256': selected_sha,
            'module_sha256': engine.digest(open(s05, 'rb').read()),
            'intake_sha256': engine.digest(open(launcher, 'rb').read()),
            'parameters': info['params'],
            'timing_status': 'NOT_QUALIFIED', 'measurement_eligibility': 'NO'}


def s05_one_shot_command(plan):
    """Future single child invocation: never pass a repeat count to S05."""
    return [sys.executable, '-B', suite + '/scenarios/S05_academic/s05.py',
            'run-once', '--scenario', plan['scenario'], '--profile', plan['profile']]


def s05_run_name(name, scenario, profile):
    return re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[0-9]+)?_' +
                        re.escape(scenario) + '_' + re.escape(profile), name) is not None


def s05_claimed_run_dir(stdout, stderr, before, after, plan):
    """Strict evidence attribution for the future S05 branch. Read-only helper."""
    lines = (stdout + '\n' + stderr).splitlines()
    claims = [line[8:] for line in lines if line.startswith('RUN_DIR=')]
    require(bool(claims) and len(set(claims)) == 1, 'S05_RUN_DIR_MISSING_OR_CONFLICTING')
    claimed = engine.f02(claims[0])
    name = os.path.basename(claimed)
    require(os.path.dirname(claimed) == runs_root and
            s05_run_name(name, plan['scenario'], plan['profile']), 'S05_FOREIGN_RUN_DIR')
    require(name not in before and set(after) - set(before) == {name} and
            all(after[n] == before[n] for n in before) and
            after[name][2] == 'directory', 'S05_AMBIGUOUS_RUN_DELTA')
    return claimed



def s05_campaign(args):
    """S06: S05 one-shot children, S04's existing Writer, seal and analyzer."""
    plan = s05_plan(args)
    require(args.campaign_id is None, 'S06_CUSTOM_CAMPAIGN_ID_UNSUPPORTED')
    previous_umask = os.umask(0o077)
    suite_tree = engine.Tree(suite)
    root = Writer(runs_root)
    namespace = None
    campaign = None
    runtime = None
    lock_owned = False
    try:
        require(not (suite == runs_root or suite.startswith(runs_root + '/') or
                     runs_root.startswith(suite + '/')), 'SUITE_RESULTS_OVERLAP')
        for item in (marte2, components, marte_app):
            engine.f02(item)
            require(os.path.realpath(item, strict=True) == item, 'UNPROVEN_RUNTIME_PATH')
        require(target == 'x86-linux' and
                marte2 == suite + '/runtime/MARTe2' and
                components == suite + '/runtime/MARTe2-components' and
                marte_app == marte2 + '/Build/x86-linux/App/MARTeApp.ex',
                'S05_REQUIRES_SUITE_BUNDLED_CORE_RUNTIME')
        require(not (suite + '/runtime' == runs_root or
                 runs_root.startswith(suite + '/runtime/')), 'RUNTIME_RESULTS_OVERLAP')
        runtime = engine.Tree(suite + '/runtime')
        binaries = ('MARTe2/Build/x86-linux/App/MARTeApp.ex',
            'MARTe2/Build/x86-linux/Core/MARTe2.so',
            'MARTe2-components/Build/x86-linux/Components/GAMs/ConstantGAM/ConstantGAM.so',
            'MARTe2-components/Build/x86-linux/Components/GAMs/IOGAM/IOGAM.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/LinuxTimer/LinuxTimer.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/FileDataSource/FileDataSource.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/LoggerDataSource/LoggerDataSource.so')
        for item in binaries:
            runtime.read(item)
        require(os.access(marte_app, os.X_OK), 'RUNTIME_APP_NOT_EXECUTABLE')
        # The unchanged S05 launcher depends on these original H3 helpers.
        for name, sha in (
                ('common/marte_runner.sh', 'e8abcfbc64520721151c656d3fcb88109e913c3361ec1299fb6962445ca47bd1'),
                ('common/paths.sh', '1049079ae1a43f3f49ec82dee3088e7bf6a138954bc44ae0b0b362896c1a7157')):
            require(engine.digest(suite_tree.read(name)) == sha, 'S05_H3_HELPER_PIN_MISMATCH:' + name)
        root.mkdir('.s04_academic_campaigns', reuse=True)
        namespace = Writer(runs_root + '/.s04_academic_campaigns')
        namespace.acquire_lock()
        lock_owned = True
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        cid = ('S06_CORE_' + stamp + '_' + plan['scenario'] + '_' + plan['profile'] +
               '_' + plan['purpose'] + '_' + secrets.token_hex(4))
        require(not any(os.path.lexists(namespace.path + '/' + cid + suffix)
                for suffix in ('', '.tar.gz', '.tar.gz.sha256')), 'S06_CAMPAIGN_COLLISION')
        namespace.mkdir(cid)
        campaign = Writer(namespace.path + '/' + cid)
        print('CAMPAIGN_DIR=' + campaign.path, flush=True)
        for name in ('runs', 'tmp', 's04_productive_source'):
            campaign.mkdir(name)
        productive = ('scenarios/S04_academic/orchestrate_s04.sh',
            'scenarios/S04_academic/analyze_s04_repeatability.py',
            'scenarios/S05_academic/s05.py',
            'scenarios/S05_academic/validate_s05_binary.py',
            'launcher/s05_h3_core_entry.sh')
        productive_sha = {}
        for name in productive:
            data = suite_tree.read(name)
            campaign.write('s04_productive_source/' + os.path.basename(name), data)
            productive_sha[name] = engine.digest(data)
        selected = suite_tree.read(plan['selected_config'][len(suite) + 1:])
        require(engine.digest(selected) == plan['source_config_sha256'], 'S05_SELECTED_CONFIG_CHANGED')
        campaign.write('s04_productive_source/s05_selected_config.marte', selected)
        productive_sha['s05_selected_config.marte'] = plan['source_config_sha256']
        context = {'source_kind':'S05', 'scenario':plan['scenario'],
            'profile':plan['profile'], 'purpose':plan['purpose'],
            'runs':plan['runs'], 'duration':plan['duration'],
            'suite':suite, 'runs_root':runs_root, 'marte_app':marte_app,
            'uid':os.getuid(), 'scope':'LOCAL_ACADEMIC',
            'spec_sha256':engine.S05_SPEC_SHA,
            'selected_config':plan['selected_config'],
            'source_config_sha256':plan['source_config_sha256'],
            'productive_sha256':productive_sha,
            'initial_snapshot':snapshot(root), 'campaign_id':cid,
            'runtime_layout':'A'}
        engine.protocol(context)
        campaign.json('campaign.json', context)
        completed = 0
        abort_reason = ''
        for number in range(1, plan['runs'] + 1):
            try:
                root.check_owned()
                namespace.check_owned()
                campaign.check_owned()
                for name in productive:
                    require(engine.digest(suite_tree.read(name)) == productive_sha[name],
                            'PRODUCTIVE_SOURCE_CHANGED')
                require(engine.digest(suite_tree.read(plan['selected_config'][len(suite) + 1:])) ==
                        context['source_config_sha256'], 'SELECTED_CONFIG_CHANGED')
                require(s05_plan(args)['parameters'] == plan['parameters'],
                        'S05_ARCHIVE_CHANGED_BETWEEN_RUNS')
                before = snapshot(root)
                require(before == (context['initial_snapshot'] if number == 1 else previous_after),
                        'INTER_RUN_SNAPSHOT_CHANGED')
                run_prefix = 'runs/run_' + str(number).zfill(3)
                campaign.mkdir(run_prefix)
                tmp = 'tmp/s05_run_' + str(number).zfill(3)
                campaign.mkdir(tmp)
                clean = {'PATH':'/usr/bin:/bin', 'LANG':'C.UTF-8', 'LC_ALL':'C.UTF-8',
                    'MARTE2_ROOT':marte2, 'MARTE2_COMPONENTS_ROOT':components,
                    'MARTE_TARGET':target, 'MARTE_APP':marte_app,
                    'MARTE_ACADEMIC_RUNS_ROOT':runs_root,
                    'PYTHONDONTWRITEBYTECODE':'1',
                    'TMPDIR':campaign.path + '/' + tmp}
                outfd,outid = campaign.create(run_prefix + '/s05_stdout.txt')
                errfd,errid = campaign.create(run_prefix + '/s05_stderr.txt')
                try:
                    try:
                        with os.fdopen(os.dup(outfd),'wb') as out, os.fdopen(os.dup(errfd),'wb') as err:
                            child = subprocess.Popen(s05_one_shot_command(plan),
                                cwd=suite, env=clean, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=err, close_fds=True)
                            try:
                                rc = child.wait()
                            except BaseException:
                                # Only the child we started; never search or kill external PIDs.
                                child.send_signal(signal.SIGINT)
                                child.wait()
                                raise
                    finally:
                        campaign.finish(run_prefix + '/s05_stdout.txt', outfd, outid)
                        campaign.finish(run_prefix + '/s05_stderr.txt', errfd, errid)
                finally:
                    os.close(outfd)
                    os.close(errfd)
                campaign.write(run_prefix + '/s05_rc.txt', (str(rc) + '\n').encode('ascii'))
                stdout = campaign.read(run_prefix + '/s05_stdout.txt').decode('utf-8', errors='strict')
                stderr = campaign.read(run_prefix + '/s05_stderr.txt').decode('utf-8', errors='strict')
                claims = [line[8:] for line in (stdout + '\n' + stderr).splitlines()
                          if line.startswith('RUN_DIR=')]
                after = snapshot(root)
                campaign.json(run_prefix + '/invocation.json', {'before':before, 'after':after,
                    'claims':claims, 'producer':'S05_ONE_SHOT', 'rc':rc, 'environment':clean})
                source_path = s05_claimed_run_dir(stdout, stderr, before, after, plan)
                basename = os.path.basename(source_path)
                source = engine.Tree(source_path)
                try:
                    source_info = os.fstat(source.fd)
                    require(engine.identity(source_info) == after[basename][:2] and
                            source_info.st_uid == os.getuid(), 'S05_FOREIGN_RUN_IDENTITY')
                    source_inventory = source.inventory()
                    expected_files = set(engine.S05_REQUIRED_EVIDENCE | engine.S05_OPTIONAL_EVIDENCE)
                    require(set(source_inventory) >= set(engine.S05_REQUIRED_EVIDENCE) and
                            set(source_inventory) <= expected_files and
                            set(os.listdir(source.fd)) == set(source_inventory),
                            'UNEXPECTED_OR_MISSING_S05_EVIDENCE')
                    proofs = {}
                    for name in sorted(source_inventory):
                        data, proof = source_file(source, name)
                        campaign.write(run_prefix + '/' + name, data)
                        require(engine.digest(campaign.read(run_prefix + '/' + name)) ==
                                proof['sha_copy'], 'COPY_SHA_MISMATCH')
                        proofs[name] = proof
                    input_hashes = engine.hash_lines(source.read('hashes.sha256'),
                                                     absolute=True, repeats=True)
                    suite_hashes = {}
                    for path, sha in input_hashes.items():
                        if path.startswith(suite + '/'):
                            rel = path[len(suite) + 1:]
                            actual = engine.digest(suite_tree.read(rel))
                            require(actual == sha, 'SUITE_INPUT_CHANGED')
                            suite_hashes[path] = actual
                        else:
                            require(os.path.dirname(path) == source_path and
                                    os.path.basename(path) in source_inventory,
                                    'S05_FOREIGN_INPUT_HASH_PATH')
                    require(engine.digest(suite_tree.read(plan['selected_config'][len(suite) + 1:])) ==
                            context['source_config_sha256'], 'SELECTED_CONFIG_CHANGED')
                    capture = {'context':context, 'index':number, 'run_dir':source_path,
                        'claims':claims, 'before':before, 'after':after,
                        'source_identity':after[basename], 'source_uid':source_info.st_uid,
                        'files':proofs, 'suite_input_hashes':suite_hashes,
                        'placeholder_count':selected.count(b'__MARTE_RUN_DIR__'),
                        'expected_runtime_config_sha256':engine.digest(
                            selected.replace(b'__MARTE_RUN_DIR__',source_path.encode('ascii')))}
                    for name in sorted(source_inventory):
                        data, proof = source_file(source, name)
                        require(proof == proofs[name], 'SOURCE_CHANGED_AFTER_CAPTURE')
                    require(source.inventory() == source_inventory and snapshot(root) == after,
                            'SOURCE_OR_ROOT_CHANGED_AFTER_CAPTURE')
                    campaign.json(run_prefix + '/capture.json', capture)
                finally:
                    source.close()
                local = engine.analyze_s05_run(campaign, run_prefix, context, number)
                campaign.json(run_prefix + '/local_analysis.json', local)
                require(local['S05_PROVENANCE'] == 'YES',
                        'LOCAL_S05_PROVENANCE_UNPROVEN:' + local['REASON'])
                completed += 1
                previous_after = after
                print('S06_RUN=' + str(number) + '/' + str(plan['runs']) +
                    ' S05_RC=' + str(rc) + ' SCIENCE=' + local['S05_SCIENTIFIC_VERDICT'] +
                    ' RUN_VERDICT=' + local['RUN_VERDICT'], flush=True)
                display_run_log(campaign.read(run_prefix + '/run.log'), plan['profile'],
                                number, plan['runs'])
                if local['RUN_VERDICT'] == 'FAIL':
                    print('S06_SCIENTIFIC_FAIL_RECORDED=YES; CONTINUE_POLICY=SCIENTIFIC_ONLY', flush=True)
                else:
                    require(local['RUN_VERDICT'] == 'PASS', 'S05_OPERATIONAL_OR_INCONCLUSIVE_RUN')
            except (OSError, ValueError, EvidenceError, KeyError, TypeError) as error:
                abort_reason = str(error)
                print('ABORT_REASON=' + abort_reason, file=sys.stderr, flush=True)
                break
        campaign.json('final_snapshot.json', snapshot(root))
        campaign.json('completion.json', {'invocations_completed':completed,
                                          'abort_reason':abort_reason})
        preliminary = engine.analyze_campaign(campaign)
        campaign.json('analysis.json', preliminary)
        campaign.write('report.txt', (
            'S06 Core provisional academic repeatability reconstruction\n'
            'FINAL_STATE_SOURCE=READ_ONLY_RECONSTRUCTION_AND_TERMINAL\n'
            'CAMPAIGN_LIFECYCLE_STATUS=FINALIZATION_INCOMPLETE\n'
            'ACADEMIC_QUALIFICATION_ELIGIBILITY=NO\n'
            'MEASUREMENT_ELIGIBILITY=NO\n'
            'KNOWN_LIMITATIONS=UNQUALIFIED_REAL_TIME_AND_KNOWN_SHUTDOWN_ANOMALIES\n').encode('ascii'))
        paths = campaign.inventory()
        manifest = ''.join(engine.digest(campaign.read(p)) + '  ' + p + '\n' for p in paths)
        campaign.write('manifest.sha256', manifest.encode('ascii'))
        archive_name = cid + '.tar.gz'
        fd,ident = namespace.create(archive_name)
        try:
            with os.fdopen(os.dup(fd),'wb') as stream:
                with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                    for path in paths + ['manifest.sha256']:
                        data = campaign.read(path)
                        info = tarfile.TarInfo(path)
                        info.size = len(data)
                        info.mode = 0o600
                        tar.addfile(info, io.BytesIO(data))
                stream.flush()
            namespace.finish(archive_name, fd, ident)
        finally:
            os.close(fd)
        archive_sha = engine.digest(namespace.read(archive_name))
        namespace.write(archive_name + '.sha256', (
            archive_sha + '  ' + archive_name + '\n').encode('ascii'))
        verification = engine.verify_campaign(campaign, terminal_required=False)
        require(verification['VERIFICATION_STATUS'] == 'PASS',
                'S06_FINAL_PRODUCTS_NOT_VERIFIED:' + verification['VERIFICATION_REASON'])
        namespace.check_owned()
        campaign.check_owned()
        require(engine.verify_products(campaign) == 'PASS',
                'S06_FINAL_REVERIFICATION_FAILED')
        terminal = ('CAMPAIGN_LIFECYCLE_STATUS=' + ('ABORTED' if abort_reason else 'COMPLETED') +
            '\nMANIFEST_SHA256=' + engine.digest(campaign.read('manifest.sha256')) +
            '\nARCHIVE_SHA256=' + archive_sha + '\n')
        campaign.write('campaign_status.txt', terminal.encode('ascii'))
        final = engine.verify_campaign(campaign)
        engine.emit(final)
        workflow_rc = 20 if abort_reason or final['VERIFICATION_STATUS'] != 'PASS' else 0
        print('PRODUCER=S06_ORCHESTRATOR\nORCHESTRATOR_WORKFLOW_RC=' +
              str(workflow_rc), flush=True)
        return workflow_rc
    except (OSError, ValueError, EvidenceError, KeyError, TypeError, tarfile.TarError) as error:
        print('PRODUCER=S06_ORCHESTRATOR\nREPEATABILITY_STATUS=INCONCLUSIVE\n' +
              ('CAMPAIGN_CREATED=NO\n' if campaign is None else
               'CAMPAIGN_CREATED=YES\nCAMPAIGN_LIFECYCLE_STATUS=FINALIZATION_INCOMPLETE\n') +
              'EVIDENCE_INTEGRITY_STATUS=INCONCLUSIVE\n'
              'MEASUREMENT_ELIGIBILITY=NO\nSTOP_REASON=' + str(error),
              file=sys.stderr, flush=True)
        if lock_owned:
            print('LOCK_FILE_RETAINED=YES\nFLOCK_RELEASE_ON_DESCRIPTOR_CLOSE=YES', file=sys.stderr)
        return 20
    finally:
        os.umask(previous_umask)
        for item in (campaign, namespace, runtime, root, suite_tree):
            if item is not None:
                item.close()


def main():
    parser = argparse.ArgumentParser(description='S04 Academic: serial public H3 orchestration')
    parser.add_argument('--purpose', required=True, choices=('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST'))
    parser.add_argument('--profile', required=True, choices=('MINIMAL', 'TEST', 'DIAGNOSTIC'))
    parser.add_argument('--runs', type=int)
    parser.add_argument('--duration', type=int)
    parser.add_argument('--campaign-id')
    parser.add_argument('--scenario', help='S06: an already archived S05 scenario (Phase 3 offline)')
    args = parser.parse_args(sys.argv[8:])
    if args.scenario is not None:
        try:
            return s05_campaign(args)
        except (OSError, ValueError, EvidenceError, KeyError, TypeError) as error:
            print('S06_PLAN_ERROR=' + str(error), file=sys.stderr)
            return 20
    if args.purpose == 'AD_HOC_TEST':
        require(args.runs is not None and args.duration is not None and args.runs > 0 and args.duration > 0,
                'AD_HOC_REQUIRES_POSITIVE_RUNS_AND_DURATION')
        count, duration = args.runs, args.duration
    else:
        require(args.runs is None and args.duration is None, 'PRESET_OVERRIDES_FORBIDDEN')
        count, duration = (3 if args.purpose == 'DEVELOPMENT' else 10), 8
    previous_umask = os.umask(0o077)
    suite_tree = engine.Tree(suite)
    root = Writer(runs_root)
    namespace = None
    campaign = None
    runtime = None
    lock_owned = False
    cid = None
    try:
        require(not (suite == runs_root or suite.startswith(runs_root + '/') or runs_root.startswith(suite + '/')),
                'SUITE_RESULTS_OVERLAP')
        for p in (marte2, components, marte_app):
            engine.f02(p)
            require(os.path.realpath(p, strict=True) == p, 'UNPROVEN_RUNTIME_PATH')
        require(target == 'x86-linux', 'STOP_SCOPE_UNPROVEN')
        # Positive A/B admission: exact local runtime layout, never an external fallback.
        a_runtime = suite + '/runtime'
        b_runtime = os.path.dirname(suite) + '/build-b/runtime'
        runtime_path = os.path.dirname(marte2)
        require(runtime_path == a_runtime or
                (os.path.basename(suite) == 'benchmark' and runtime_path == b_runtime), 'STOP_SCOPE_UNPROVEN')
        require(marte2 == runtime_path + '/MARTe2' and components == runtime_path + '/MARTe2-components' and
                marte_app == marte2 + '/Build/x86-linux/App/MARTeApp.ex', 'STOP_SCOPE_UNPROVEN')
        require(not (runtime_path == runs_root or runtime_path.startswith(runs_root + '/') or
                     runs_root.startswith(runtime_path + '/')), 'RUNTIME_RESULTS_OVERLAP')
        runtime = engine.Tree(runtime_path)
        binaries = ('MARTe2/Build/x86-linux/App/MARTeApp.ex', 'MARTe2/Build/x86-linux/Core/MARTe2.so',
            'MARTe2-components/Build/x86-linux/Components/GAMs/ConstantGAM/ConstantGAM.so',
            'MARTe2-components/Build/x86-linux/Components/GAMs/IOGAM/IOGAM.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/LinuxTimer/LinuxTimer.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/FileDataSource/FileDataSource.so',
            'MARTe2-components/Build/x86-linux/Components/DataSources/LoggerDataSource/LoggerDataSource.so')
        for p in binaries:
            # Availability/integrity observation, not identity of loaded modules (H-02 removed).
            runtime.read(p)
        require(os.access(marte_app, os.X_OK), 'RUNTIME_APP_NOT_EXECUTABLE')
        h3_relative = 'launcher/marte_benchmark_launcher_s03h3.sh'
        h3 = suite_tree.read(h3_relative)
        require(engine.digest(h3) == engine.H3_SHA, 'H3_PIN_MISMATCH')
        config_rel = {
            'MINIMAL': 'configurations/generated/S03H3/from_patcher/smoke_s03h3_execution_profiles_minimal_from_s03h1_test.marte',
            'TEST': 'configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_test_from_s02.marte',
            'DIAGNOSTIC': 'configurations/generated/S03H1/from_patcher/smoke_s03h1_execution_profiles_diagnostic_from_s02.marte',
        }[args.profile]
        selected = suite_tree.read(config_rel)
        root.mkdir('.s04_academic_campaigns', reuse=True)
        namespace = Writer(runs_root + '/.s04_academic_campaigns')
        namespace.acquire_lock()
        lock_owned = True
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        cid = (args.campaign_id or 'S04_CORE_' + stamp + '_' + str(duration) + 'X' +
               str(count) + '_' + args.profile + '_' + secrets.token_hex(4))
        match = re.fullmatch(
            r'S04_CORE_[0-9]{8}T[0-9]{6}Z_([1-9][0-9]*)X([1-9][0-9]*)_' +
            args.profile + r'_[0-9a-f]{8}', cid)
        require(match is not None and (int(match.group(1)), int(match.group(2))) ==
                (duration, count), 'INVALID_CAMPAIGN_ID')
        # Both final archive names must be vacant even before campaign creation.
        require(not any(os.path.lexists(namespace.path + '/' + cid + suffix) for suffix in
            ('', '.tar.gz', '.tar.gz.sha256')), 'CAMPAIGN_OR_ARCHIVE_COLLISION')
        namespace.mkdir(cid)
        campaign = Writer(namespace.path + '/' + cid)
        print('CAMPAIGN_DIR=' + campaign.path, flush=True)
        for name in ('runs', 'tmp', 's04_productive_source'):
            campaign.mkdir(name)
        productive = ('scenarios/S04_academic/orchestrate_s04.sh',
                      'scenarios/S04_academic/analyze_s04_repeatability.py', h3_relative)
        productive_sha = {}
        for name in productive:
            data = suite_tree.read(name)
            campaign.write('s04_productive_source/' + os.path.basename(name), data)
            productive_sha[name] = engine.digest(data)
        context = {'profile': args.profile, 'purpose': args.purpose, 'runs': count, 'duration': duration,
            'suite': suite, 'runs_root': runs_root, 'marte_app': marte_app, 'uid': os.getuid(),
            'scope': 'LOCAL_ACADEMIC', 'spec_sha256': engine.SPEC_SHA,
            'selected_config': suite + '/' + config_rel, 'productive_sha256': productive_sha,
            'initial_snapshot': snapshot(root), 'campaign_id': cid,
            'runtime_layout': 'A' if runtime_path == a_runtime else 'B'}
        engine.protocol(context)
        campaign.json('campaign.json', context)
        completed = 0
        abort_reason = ''
        for number in range(1, count + 1):
            try:
                root.check_owned()
                namespace.check_owned()
                campaign.check_owned()
                require(engine.digest(suite_tree.read(h3_relative)) == engine.H3_SHA, 'H3_PIN_MISMATCH')
                for name in productive:
                    require(engine.digest(suite_tree.read(name)) == productive_sha[name], 'PRODUCTIVE_SOURCE_CHANGED')
                before = snapshot(root)
                require(before == (context['initial_snapshot'] if number == 1 else previous_after),
                        'INTER_RUN_SNAPSHOT_CHANGED')
                run_prefix = 'runs/run_' + str(number).zfill(3)
                tmp = 'tmp/h3_run_' + str(number).zfill(3)
                campaign.mkdir(run_prefix)
                campaign.mkdir(tmp)
                clean = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
                    'MARTE2_ROOT': marte2, 'MARTE2_COMPONENTS_ROOT': components, 'MARTE_TARGET': target,
                    'MARTE_APP': marte_app, 'MARTE_ACADEMIC_RUNS_ROOT': runs_root,
                    'TMPDIR': campaign.path + '/' + tmp}
                outfd, outid = campaign.create(run_prefix + '/h3_stdout.txt')
                errfd, errid = campaign.create(run_prefix + '/h3_stderr.txt')
                try:
                    child = subprocess.Popen(['/bin/bash', suite + '/' + h3_relative, 'S03H3', str(duration), args.profile],
                        cwd=suite, env=clean, stdout=outfd, stderr=errfd, close_fds=True, umask=previous_umask)
                    try:
                        rc = child.wait()
                    except BaseException:
                        # Forward a caught interruption only to our active child; no PID discovery.
                        child.send_signal(signal.SIGINT)
                        child.wait()
                        raise
                    campaign.finish(run_prefix + '/h3_stdout.txt', outfd, outid)
                    campaign.finish(run_prefix + '/h3_stderr.txt', errfd, errid)
                finally:
                    os.close(outfd)
                    os.close(errfd)
                campaign.write(run_prefix + '/launcher_rc.txt', (str(rc) + '\n').encode('ascii'))
                stdout = campaign.read(run_prefix + '/h3_stdout.txt').decode('utf-8', errors='strict')
                stderr = campaign.read(run_prefix + '/h3_stderr.txt').decode('utf-8', errors='strict')
                claims = [line[8:] for line in (stdout + '\n' + stderr).splitlines() if line.startswith('RUN_DIR=')]
                after = snapshot(root)
                campaign.json(run_prefix + '/invocation.json', {'before': before, 'after': after,
                    'claims': claims, 'producer': 'S03H3_LAUNCHER', 'rc': rc, 'environment': clean})
                require(claims and len(set(claims)) == 1, 'MISSING_OR_CONFLICTING_RUN_DIR')
                source_path = engine.f02(claims[0])
                basename = os.path.basename(source_path)
                require(os.path.dirname(source_path) == runs_root and engine.run_name(basename, args.profile), 'FOREIGN_RUN_DIR')
                require(basename not in before and set(after) - set(before) == {basename} and
                        all(after[n] == before[n] for n in before) and after[basename][2] == 'directory', 'AMBIGUOUS_RUN_DELTA')
                source = engine.Tree(source_path)
                try:
                    source_info = os.fstat(source.fd)
                    require(engine.identity(source_info) == after[basename][:2] and source_info.st_uid == os.getuid(), 'FOREIGN_RUN_IDENTITY')
                    source_inventory = source.inventory()
                    require(set(source_inventory) == set(engine.EVIDENCE) and
                            set(os.listdir(source.fd)) == set(engine.EVIDENCE), 'UNEXPECTED_OR_MISSING_H3_EVIDENCE')
                    files = {}
                    for name in engine.EVIDENCE:
                        data, proof = source_file(source, name)
                        campaign.write(run_prefix + '/' + name, data)
                        require(engine.digest(campaign.read(run_prefix + '/' + name)) == proof['sha_copy'], 'COPY_SHA_MISMATCH')
                        files[name] = proof
                    inputs = engine.hash_lines(source.read('hashes.sha256'), absolute=True, repeats=True)
                    source_hashes = {}
                    for path, sha in inputs.items():
                        if path.startswith(suite + '/'):
                            relative = path[len(suite) + 1:]
                            actual = engine.digest(suite_tree.read(relative))
                            require(actual == sha, 'SUITE_INPUT_CHANGED')
                            source_hashes[path] = actual
                        else:
                            require(os.path.dirname(path) == source_path and os.path.basename(path) in engine.EVIDENCE,
                                    'FOREIGN_INPUT_HASH_PATH')
                    require(suite_tree.read(config_rel) == selected, 'SELECTED_CONFIG_CHANGED')
                    capture = {'context': context, 'index': number, 'run_dir': source_path, 'claims': claims,
                        'before': before, 'after': after, 'source_identity': after[basename],
                        'source_uid': source_info.st_uid, 'files': files, 'suite_input_hashes': source_hashes,
                        'placeholder_count': selected.count(b'__MARTE_RUN_DIR__'),
                        'expected_runtime_config_sha256': engine.digest(selected.replace(b'__MARTE_RUN_DIR__', source_path.encode('ascii')))}
                    for name in engine.EVIDENCE:
                        data, proof = source_file(source, name)
                        require(proof == files[name], 'SOURCE_CHANGED_AFTER_CAPTURE')
                    require(source.inventory() == source_inventory and snapshot(root) == after, 'SOURCE_OR_ROOT_CHANGED_AFTER_CAPTURE')
                    campaign.json(run_prefix + '/capture.json', capture)
                finally:
                    source.close()
                local = engine.analyze_run(campaign, run_prefix, context, number)
                campaign.json(run_prefix + '/local_analysis.json', local)
                # An attributed scientific FAIL is retained; operational/provenance defects abort.
                require(local['P_i'] == 'YES', 'LOCAL_PROVENANCE_NOT_DEMONSTRATED:' + local['REASON'])
                # Read the authenticated campaign copy only, after the run's validation.
                # Display is separate from scientific evidence and final campaign verdict.
                log_bytes = campaign.read(run_prefix + '/run.log')
                completed += 1
                previous_after = after
                display_run_log(log_bytes, args.profile, number, count)
            except (OSError, ValueError, EvidenceError, KeyError, TypeError) as error:
                abort_reason = str(error)
                print('ABORT_REASON=' + abort_reason, file=sys.stderr, flush=True)
                break
        campaign.json('final_snapshot.json', snapshot(root))
        campaign.json('completion.json', {'invocations_completed': completed, 'abort_reason': abort_reason})
        preliminary = engine.analyze_campaign(campaign)
        campaign.json('analysis.json', preliminary)
        # This sealed report is provisional; only the final separate terminal may close the workflow.
        campaign.write('report.txt', ('S04 Academic provisional scientific reconstruction\n'
            'FINAL_STATE_SOURCE=READ_ONLY_RECONSTRUCTION_AND_TERMINAL\n'
            'CAMPAIGN_LIFECYCLE_STATUS=FINALIZATION_INCOMPLETE\n'
            'ACADEMIC_QUALIFICATION_ELIGIBILITY=NO\n'
            'MEASUREMENT_ELIGIBILITY=NO\n'
            'KNOWN_LIMITATIONS=UNQUALIFIED_REAL_TIME_AND_KNOWN_SHUTDOWN_ANOMALIES\n').encode('ascii'))
        paths = campaign.inventory()
        manifest = ''.join(engine.digest(campaign.read(p)) + '  ' + p + '\n' for p in paths)
        campaign.write('manifest.sha256', manifest.encode('ascii'))
        archive_name = cid + '.tar.gz'
        fd, ident = namespace.create(archive_name)
        try:
            with os.fdopen(os.dup(fd), 'wb') as stream:
                with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                    for path in paths + ['manifest.sha256']:
                        data = campaign.read(path)
                        info = tarfile.TarInfo(path)
                        info.size = len(data)
                        info.mode = 0o600
                        tar.addfile(info, io.BytesIO(data))
                stream.flush()
            namespace.finish(archive_name, fd, ident)
        finally:
            os.close(fd)
        archive_sha = engine.digest(namespace.read(archive_name))
        namespace.write(archive_name + '.sha256', (archive_sha + '  ' + archive_name + '\n').encode('ascii'))
        verified = engine.verify_campaign(campaign, terminal_required=False)
        require(verified['VERIFICATION_STATUS'] == 'PASS', 'FINAL_PRODUCTS_NOT_VERIFIED:' + verified['VERIFICATION_REASON'])
        lifecycle = 'ABORTED' if abort_reason else 'COMPLETED'
        # The persistent flock remains held through terminal publication and reporting.
        namespace.check_owned()
        campaign.check_owned()
        # Recheck every mandatory product while the flock is still held.
        require(engine.verify_products(campaign) == 'PASS', 'FINAL_REVERIFICATION_FAILED')
        terminal = 'CAMPAIGN_LIFECYCLE_STATUS=' + lifecycle + '\nMANIFEST_SHA256=' + engine.digest(campaign.read('manifest.sha256')) + '\nARCHIVE_SHA256=' + archive_sha + '\n'
        campaign.write('campaign_status.txt', terminal.encode('ascii'))
        # No campaign writes after the terminal. Derive displayed axes without modifying reports.
        final = engine.verify_campaign(campaign)
        engine.emit(final)
        workflow_rc = 20 if abort_reason or final['VERIFICATION_STATUS'] != 'PASS' else 0
        print('PRODUCER=S04_ORCHESTRATOR\nORCHESTRATOR_WORKFLOW_RC=' + str(workflow_rc), flush=True)
        return workflow_rc
    except (OSError, ValueError, EvidenceError, KeyError, TypeError, tarfile.TarError) as error:
        display_reason = str(error)
        cause = error.__cause__
        if (display_reason.startswith('LOCK_IDENTITY_UNVERIFIED:') and isinstance(cause, OSError) and
                cause.errno in (errno.EACCES, errno.ENOSPC, errno.EROFS, errno.EMFILE, errno.ENFILE, errno.EIO)):
            display_reason = 'LOCK_TECHNICAL_ERROR:' + str(cause)
        print('PRODUCER=S04_ORCHESTRATOR\nREPEATABILITY_STATUS=INCONCLUSIVE\n' +
              ('CAMPAIGN_CREATED=NO\n' if campaign is None else
               'CAMPAIGN_CREATED=YES\nCAMPAIGN_LIFECYCLE_STATUS=FINALIZATION_INCOMPLETE\n') +
              'EVIDENCE_INTEGRITY_STATUS=INCONCLUSIVE\n'
              'ACADEMIC_QUALIFICATION_ELIGIBILITY=NO\nMEASUREMENT_ELIGIBILITY=NO\n'
              'STOP_REASON=' + display_reason, file=sys.stderr, flush=True)
        if lock_owned:
            print('LOCK_FILE_RETAINED=YES\nFLOCK_RELEASE_ON_DESCRIPTOR_CLOSE=YES', file=sys.stderr)
        return 20
    finally:
        # Close handles only. Never remove partial campaigns, archives or H3 temporaries.
        for item in (campaign, namespace, runtime, root, suite_tree):
            if item is not None:
                item.close()


for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, interrupted)
try:
    sys.exit(main())
except (OSError, ValueError, EvidenceError) as error:
    print('PRODUCER=S04_ORCHESTRATOR\nSTOP_REASON=' + str(error), file=sys.stderr)
    sys.exit(20)
PY_S04_ORCHESTRATOR
