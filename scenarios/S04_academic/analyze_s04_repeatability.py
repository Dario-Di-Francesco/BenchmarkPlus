#!/usr/bin/env python3
"""S04 Academic: one read-only scientific engine, including verify-campaign.

I1 source candidate only. No execution or syntax verification has been performed.
Hashes attest local byte consistency, never a signature or a real-time result.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shlex
import stat
import sys
import tarfile

sys.dont_write_bytecode = True
H3_SHA = 'e17d06a87546f6e9e78d841d7c3c7ef5e22ff8bd954df3872890237ac8b0024a'
SPEC_SHA = 'd203383f60444f6470045362fb8639c1c8d30cc5653f842f75c664b262d3e710'
STATUSES = ('MODE_STATUS', 'PROFILE_CONFIG_STATUS', 'PROFILE_RUNTIME_STATUS',
            'OBSERVABILITY_STATUS', 'FUNCTIONAL_STATUS', 'SEMANTIC_STATUS')
SHARED = ('MODE',) + STATUSES + ('TIMING_STATUS', 'MEASUREMENT_ELIGIBILITY')
VALIDATION_FIELDS = SHARED + ('OBSERVABILITY_REASON', 'COMPLETE_SAMPLE_COUNT', 'VALIDATION_RESULT')
LAUNCHER_FIELDS = SHARED + ('SCENARIO', 'DURATION', 'RUN_DIR', 'RUNNER_RC',
    'VALIDATOR_RC', 'CSV_EXPORT_RC', 'DEPENDENCY_INTEGRITY_STATUS',
    'PROTECTED_BASELINE_INVARIANCE', 'CSV_EXPORT_STATUS', 'BLOCK_REASON',
    'FINAL_RESULT', 'FINAL_RC', 'PERFORMANCE_MEASUREMENT_AUTHORIZED',
    'S04_AUTHORIZED', 'MD00_AUTHORIZED')
MINIMAL_FIELDS = ('CANONICAL_STRUCTURAL_COMPLETENESS_STATUS', 'MINIMAL_RUNTIME_CONFIG_STATUS')
# S06 local extension: S05 remains the sole scientific authority. No S04/H3
# scientific predicate or binary parser is applied to S05 evidence.
S05_SPEC_SHA = '76ed663226ac8ed4de72bd1375ae4adbee29d1007eae4ca69b4e77c5f3988fde'
S05_MODULE_SHA = '13b9c97b19b87f4a3a824c94efb7e563dff388fcaa32c5a12ef089bff75c76b3'
S05_VALIDATOR_SHA = '7d5be3481f7c00991833f3102d87b7389cf104f1267e02b13fdcba04e131d4b8'
S05_LAUNCHER_SHA = '987b0b836bf524a857ec1b7435fdcd68547c9dd3c934e718107e601421d35734'
S05_REQUIRED_EVIDENCE = frozenset(('command.txt', 'configuration.marte',
    'hashes.sha256', 'run.log', 'runner_summary.txt', 's05_summary.txt',
    'validation.txt', 'results.sha256'))
S05_OPTIONAL_EVIDENCE = frozenset(('s05_output.bin',))
S05_CAMPAIGN_SOURCE = ('orchestrate_s04.sh', 'analyze_s04_repeatability.py',
    's05.py', 'validate_s05_binary.py', 's05_h3_core_entry.sh',
    's05_selected_config.marte')
S05_CAPTURE_FILES = frozenset(('s05_stdout.txt', 's05_stderr.txt',
    's05_rc.txt', 'invocation.json', 'capture.json', 'local_analysis.json'))

EVIDENCE = ('command.txt', 'configuration.marte', 'csv_export.txt', 'hashes.sha256',
    'launcher_summary.txt', 'protected_baseline_after.sha256',
    'protected_baseline_before.sha256', 'protected_baseline_invariance.txt',
    'protected_successor_paths.txt', 'run.log', 'runner_summary.txt',
    's03_output.bin', 's03_output.csv', 's03h3_mode.txt', 'validation.txt', 'results.sha256')
PAIRS = {'0': 'PASS_CLEAN_SHUTDOWN', '10': 'PASS_KNOWN_SHUTDOWN_ANOMALY',
    '11': 'PASS_UNCLASSIFIED_SHUTDOWN_ANOMALY',
    '20': 'FUNCTIONAL_OR_SEMANTIC_NOT_DEMONSTRATED', '21': 'FAIL_REQUIRED_INPUT'}
LABELS = ('Date', 'Scenario', 'Source configuration', 'Runtime configuration',
    'Requested state', 'Requested duration', 'Placeholders replaced',
    'Exit code MARTe', 'Exit code tee', 'Run log', 'Hash', 'Command')
BAR = '=' * 60
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


class EvidenceError(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise EvidenceError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(s):
    return [s.st_dev, s.st_ino]


def fingerprint(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def private_directory(info, label):
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
            stat.S_IMODE(info.st_mode) == 0o700, 'UNSAFE_S04_DIRECTORY:' + label)


def private_file(info, label):
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
            stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1,
            'UNSAFE_S04_FILE:' + label)


def security_metadata(info):
    return (info.st_mode, info.st_uid, info.st_gid, info.st_nlink)


def f02(path):
    require(isinstance(path, str) and path.startswith('/') and path != '/' and
        all(p not in ('', '.', '..') and re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII)
            for p in path[1:].split('/')), 'INVALID_F02_PATH')
    return path


def relative(path):
    require(isinstance(path, str) and not path.startswith('/') and
        all(p not in ('', '.', '..') and re.fullmatch(r'[A-Za-z0-9._ -]+', p, re.ASCII)
            for p in path.split('/')), 'INVALID_RELATIVE_PATH')
    return path


class Tree:
    """Read via pinned directories. Never open a managed symlink or special file."""
    def __init__(self, path):
        self.path = f02(path)
        require(os.path.realpath(path, strict=True) == path, 'NONPHYSICAL_TREE')
        self.fd = os.open('/', DIR_FLAGS)
        try:
            for p in path[1:].split('/'):
                child = os.open(p, DIR_FLAGS, dir_fd=self.fd)
                os.close(self.fd)
                self.fd = child
            self.ident = identity(os.fstat(self.fd))
            self.check()
        except BaseException:
            os.close(self.fd)
            raise

    def close(self):
        os.close(self.fd)

    def check(self):
        require(os.path.realpath(self.path, strict=True) == self.path and
            identity(os.stat(self.path, follow_symlinks=False)) == self.ident and
            identity(os.fstat(self.fd)) == self.ident, 'DIRECTORY_IDENTITY_CHANGED')

    def check_private(self):
        # This applies only to a managed S04 directory, never to RUNS_ROOT.
        self.check()
        opened = os.fstat(self.fd)
        named = os.stat(self.path, follow_symlinks=False)
        private_directory(opened, self.path)
        private_directory(named, self.path)
        require(security_metadata(opened) == security_metadata(named),
                'S04_DIRECTORY_METADATA_CHANGED:' + self.path)

    def check_private_child(self, name):
        # Validate the excluded tmp directory itself without enumerating it.
        require('/' not in relative(name), 'EXPECTED_DIRECT_CHILD')
        self.check_private()
        before = os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        private_directory(before, name)
        fd = os.open(name, DIR_FLAGS, dir_fd=self.fd)
        try:
            opened = os.fstat(fd)
            named = os.stat(name, dir_fd=self.fd, follow_symlinks=False)
            for info in (opened, named):
                private_directory(info, name)
            require(identity(before) == identity(opened) == identity(named) and
                    security_metadata(before) == security_metadata(opened) == security_metadata(named),
                    'S04_CHILD_DIRECTORY_CHANGED:' + name)
            self.check_private()
            return identity(opened)
        finally:
            os.close(fd)

    def parent(self, path):
        parts = relative(path).split('/')
        fd = os.dup(self.fd)
        try:
            for p in parts[:-1]:
                child = os.open(p, DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            return fd, parts[-1]
        except BaseException:
            os.close(fd)
            raise

    def read(self, path, private=False):
        # Generic H3/source reads retain their existing policy. Only managed
        # S04 evidence uses the explicit private read policy below.
        (self.check_private if private else self.check)()
        parent, name = self.parent(path)
        try:
            parent_before = os.fstat(parent)
            if private:
                private_directory(parent_before, os.path.dirname(path) or self.path)
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                require(stat.S_ISREG(before.st_mode), 'NONREGULAR_EVIDENCE:' + path)
                if private:
                    private_file(before, path)
                data = stream.read()
                after = os.fstat(stream.fileno())
                named = os.stat(name, dir_fd=parent, follow_symlinks=False)
                require(fingerprint(before) == fingerprint(after) == fingerprint(named),
                        'EVIDENCE_MUTATED:' + path)
                if private:
                    private_file(after, path)
                    private_file(named, path)
                    require(security_metadata(before) == security_metadata(after) == security_metadata(named),
                            'S04_FILE_METADATA_CHANGED:' + path)
            if private:
                # Reopen only for reading and compare the live parent binding
                # with the retained read descriptor, including Writer callers.
                current_parent, _ = Tree.parent(self, path)
                try:
                    parent_after = os.fstat(parent)
                    current = os.fstat(current_parent)
                    private_directory(parent_after, path)
                    private_directory(current, path)
                    require(identity(parent_before) == identity(parent_after) == identity(current) and
                            security_metadata(parent_before) == security_metadata(parent_after) == security_metadata(current),
                            'S04_READ_PARENT_CHANGED:' + path)
                finally:
                    os.close(current_parent)
            (self.check_private if private else self.check)()
            return data
        finally:
            os.close(parent)

    def read_private(self, path):
        return self.read(path, private=True)

    def inventory(self, prefix=''):
        self.check()
        parent = os.dup(self.fd)
        if prefix:
            os.close(parent)
            pfd, name = self.parent(prefix)
            try:
                parent = os.open(name, DIR_FLAGS, dir_fd=pfd)
            finally:
                os.close(pfd)
        result = []
        try:
            for name in sorted(os.listdir(parent)):
                relative(name)
                if not prefix and name in ('tmp', 'campaign_status.txt'):
                    continue
                s = os.stat(name, dir_fd=parent, follow_symlinks=False)
                path = prefix + '/' + name if prefix else name
                require(not stat.S_ISLNK(s.st_mode), 'SYMLINK_IN_EVIDENCE:' + path)
                if stat.S_ISDIR(s.st_mode):
                    result.extend(self.inventory(path))
                else:
                    require(stat.S_ISREG(s.st_mode), 'SPECIAL_EVIDENCE:' + path)
                    result.append(path)
            self.check()
            return result
        finally:
            os.close(parent)


def fields(data, required=()):
    result = {}
    for line in data.decode('utf-8', errors='strict').splitlines():
        match = re.fullmatch(r'([A-Z][A-Z0-9_]*)=(.*)', line)
        if match:
            key, value = match.groups()
            require(key not in result and value != '', 'DUPLICATE_OR_EMPTY_FIELD:' + key)
            result[key] = value
    require(set(required) <= set(result), 'MISSING_FIELDS:' + ','.join(set(required) - set(result)))
    return result


def hash_lines(data, absolute=False, repeats=False):
    result = {}
    lines = data.decode('ascii').splitlines()
    require(bool(lines), 'EMPTY_HASH_MANIFEST')
    for line in lines:
        match = re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', line)
        require(match is not None, 'MALFORMED_HASH_MANIFEST')
        sha, path = match.groups()
        (f02 if absolute else relative)(path)
        require(path not in result or (repeats and result[path] == sha), 'DUPLICATE_HASH_PATH')
        result[path] = sha
    return result


def run_name(name, profile):
    return re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[0-9]+)?_S03H3_' + profile + '_launcher', name) is not None


def protocol(context):
    if context.get('source_kind') == 'S05':
        return s05_protocol(context)
    require(context['profile'] in ('MINIMAL', 'TEST', 'DIAGNOSTIC'), 'INVALID_PROFILE')
    require(type(context['runs']) is int and context['runs'] > 0 and
            type(context['duration']) is int and context['duration'] > 0, 'INVALID_PROTOCOL')
    purpose = context['purpose']
    require(purpose in ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST'), 'INVALID_PURPOSE')
    if purpose != 'AD_HOC_TEST':
        require((context['runs'], context['duration']) ==
                ((3, 8) if purpose == 'DEVELOPMENT' else (10, 8)), 'PRESET_CHANGED')
    require(context['scope'] == 'LOCAL_ACADEMIC' and context['spec_sha256'] == SPEC_SHA,
            'STOP_SCOPE_UNPROVEN')


def s05_protocol(context):
    """Verify only the S05 campaign identity and frozen-source contract."""
    require(context.get('source_kind') == 'S05', 'INVALID_S05_SOURCE_KIND')
    require(context.get('scope') == 'LOCAL_ACADEMIC' and
            context.get('spec_sha256') == S05_SPEC_SHA, 'S05_SPEC_OR_SCOPE_UNPROVEN')
    require(context.get('profile') in ('MINIMAL', 'TEST', 'DIAGNOSTIC'), 'INVALID_S05_PROFILE')
    require(re.fullmatch(r'S05_(?:[0-9a-f]{12}|CORE_N[0-9]+_M[0-9]+_P[0-9]+_SEED[0-9]+_C-?[0-9]+_F[0-9]+_D[0-9]+_[0-9]{12}(?:_(?:0[1-9]|[1-9][0-9]{1,3}))?)', context.get('scenario', '')) is not None,
            'INVALID_S05_SCENARIO')
    require(context.get('purpose') in ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST'),
            'INVALID_S05_PURPOSE')
    runs, duration = context.get('runs'), context.get('duration')
    require(type(runs) is int and runs > 0 and type(duration) is int and duration > 0,
            'INVALID_S05_COUNTS')
    if context['purpose'] != 'AD_HOC_TEST':
        require(runs == (3 if context['purpose'] == 'DEVELOPMENT' else 10),
                'S05_PRESET_COUNT_CHANGED')
    for key in ('suite', 'runs_root', 'selected_config', 'marte_app'):
        f02(context[key])
    require(os.path.dirname(context['selected_config']).startswith(context['suite'] + '/'),
            'FOREIGN_S05_ARCHIVED_CONFIG')
    require(type(context.get('uid')) is int, 'INVALID_S05_OWNER')
    require(re.fullmatch('[0-9a-f]{64}', context.get('source_config_sha256', '')) is not None,
            'S05_SOURCE_HASH_MISSING')
    productive = context['productive_sha256']
    require(productive.get('scenarios/S05_academic/s05.py') == S05_MODULE_SHA and
            productive.get('scenarios/S05_academic/validate_s05_binary.py') == S05_VALIDATOR_SHA and
            productive.get('launcher/s05_h3_core_entry.sh') == S05_LAUNCHER_SHA and
            productive.get('s05_selected_config.marte') == context['source_config_sha256'] and
            'scenarios/S04_academic/orchestrate_s04.sh' in productive and
            'scenarios/S04_academic/analyze_s04_repeatability.py' in productive,
            'S05_PRODUCTIVE_PIN_UNPROVEN')


def s05_run_name(name, context):
    return re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[0-9]+)?_' +
        re.escape(context['scenario']) + '_' + re.escape(context['profile']), name) is not None


def analyze_s05_run(tree, prefix, context, index):
    """Read-only campaign attribution of an existing S05 scientific verdict."""
    result = {'INDEX': index, 'RUN_VERDICT': 'INCONCLUSIVE',
              'S05_PROVENANCE': 'NO', 'S05_EVIDENCE_INTEGRITY_STATUS': 'INCONCLUSIVE',
              'S05_SCIENTIFIC_VERDICT': 'NOT_DEMONSTRATED',
              'S05_SHUTDOWN_STATUS': 'NOT_DEMONSTRATED', 'S05_ENTRY_RC': 'NOT_AVAILABLE',
              'REASON': 'NOT_EVALUATED'}
    try:
        s05_protocol(context)
        read = lambda name: tree.read(prefix + '/' + name)
        capture = json.loads(read('capture.json'))
        require(capture['context'] == context and capture['index'] == index,
                'S05_CAPTURE_CONTEXT_MISMATCH')
        for path, sha in context['productive_sha256'].items():
            require(digest(tree.read('s04_productive_source/' + os.path.basename(path))) == sha,
                    'S05_PRODUCTIVE_CAPTURE_SHA_MISMATCH:' + path)
        active = Tree(os.path.realpath(os.path.dirname(__file__), strict=True))
        try:
            require(digest(active.read(os.path.basename(__file__))) == context['productive_sha256'][
                'scenarios/S04_academic/analyze_s04_repeatability.py'], 'S05_ANALYZER_IDENTITY_MISMATCH')
        finally:
            active.close()
        run = f02(capture['run_dir'])
        require(os.path.dirname(run) == context['runs_root'] and s05_run_name(os.path.basename(run), context),
                'S05_FOREIGN_RUN_DIR')
        require(capture['source_uid'] == context['uid'], 'S05_FOREIGN_RUN_OWNER')
        name = os.path.basename(run)
        before, after = capture['before'], capture['after']
        require(name not in before and set(after) - set(before) == {name} and
                all(after[n] == before[n] for n in before) and
                after[name] == capture['source_identity'] and
                capture['source_identity'][2] == 'directory', 'S05_SNAPSHOT_DELTA_MISMATCH')
        stdout = read('s05_stdout.txt')
        stderr = read('s05_stderr.txt')
        claims = [line[8:] for line in (stdout + b'\n' + stderr).decode('utf-8').splitlines()
                  if line.startswith('RUN_DIR=')]
        require(claims and len(set(claims)) == 1 and set(claims) == {run} and
                capture['claims'] == claims, 'S05_RUN_DIR_CLAIM_MISMATCH')
        rc = int(read('s05_rc.txt').decode('ascii').strip())
        require(rc in (0, 2, 3, 10), 'S05_ENTRY_RC_INVALID')
        result['S05_ENTRY_RC'] = str(rc)
        # The explicit launcher summary, validator and runner are treated as
        # distinct producers. Their codes are not interchangeable with the
        # analyzer's own 0/10/20 exit vocabulary.
        summary = fields(read('s05_summary.txt'), ('SCENARIO_ID', 'PROFILE',
            'SOURCE_CONFIG_SHA256', 'RUN_DIR', 'RUNNER_RC', 'MARTE_EXIT_CODE',
            'VALIDATOR_RC', 'FUNCTIONAL_STATUS', 'SEMANTIC_STATUS',
            'SHUTDOWN_STATUS', 'TIMING_STATUS', 'MEASUREMENT_ELIGIBILITY',
            'FINAL_RESULT', 'BLOCK_REASON', 'KNOWN_SHUTDOWN_PATTERN_COUNT',
            'UNKNOWN_RUNTIME_ERROR_COUNT'))
        validation = fields(read('validation.txt'), ('SCENARIO', 'BINARY_STATUS',
            'FUNCTIONAL_BINARY_STATUS', 'SEMANTIC_BINARY_STATUS', 'MEASUREMENT_STATUS'))
        require((summary['SCENARIO_ID'], summary['PROFILE'], summary['SOURCE_CONFIG_SHA256'],
                 summary['RUN_DIR']) == (context['scenario'], context['profile'],
                 context['source_config_sha256'], run), 'S05_SUMMARY_IDENTITY_MISMATCH')
        require(validation['SCENARIO'] == context['scenario'] and
                summary['FUNCTIONAL_STATUS'] == validation['FUNCTIONAL_BINARY_STATUS'] and
                summary['SEMANTIC_STATUS'] == validation['SEMANTIC_BINARY_STATUS'] and
                summary['TIMING_STATUS'] == validation['MEASUREMENT_STATUS'] == 'NOT_QUALIFIED' and
                summary['MEASUREMENT_ELIGIBILITY'] == 'NO', 'S05_SCIENCE_RELAY_MISMATCH')
        require(summary['SHUTDOWN_STATUS'] in ('CLEAN', 'NO_ERRORS_REPORTED',
                'KNOWN_ANOMALY', 'NOT_DEMONSTRATED'), 'S05_SHUTDOWN_VOCABULARY')
        require(all(re.fullmatch('[0-9]+', summary[k]) is not None for k in
                ('KNOWN_SHUTDOWN_PATTERN_COUNT','UNKNOWN_RUNTIME_ERROR_COUNT')),
                'S05_SHUTDOWN_COUNTS_INVALID')
        require((summary['SHUTDOWN_STATUS'] != 'KNOWN_ANOMALY' or
                 (summary['MARTE_EXIT_CODE'] == '124' and
                  int(summary['KNOWN_SHUTDOWN_PATTERN_COUNT']) >= 1 and
                  summary['UNKNOWN_RUNTIME_ERROR_COUNT'] == '0')) and
                (summary['SHUTDOWN_STATUS'] not in ('CLEAN','NO_ERRORS_REPORTED') or
                 (summary['MARTE_EXIT_CODE'] == '0' and
                  summary['KNOWN_SHUTDOWN_PATTERN_COUNT'] == '0' and
                  summary['UNKNOWN_RUNTIME_ERROR_COUNT'] == '0')),
                'S05_SHUTDOWN_RC_CONFLICT')
        require(summary['MARTE_EXIT_CODE'] == 'NOT_AVAILABLE' or
                re.fullmatch('[0-9]+', summary['MARTE_EXIT_CODE']) is not None,
                'S05_MARTE_EXIT_INVALID')
        require(all(re.fullmatch('[0-9]+', summary[k]) is not None for k in
                ('RUNNER_RC', 'VALIDATOR_RC')), 'S05_LAUNCHER_CODES_INVALID')
        evidence = set(capture['files'])
        require(S05_REQUIRED_EVIDENCE <= evidence <= S05_REQUIRED_EVIDENCE | S05_OPTIONAL_EVIDENCE,
                'S05_CAPTURE_FILE_SET')
        data = {n: read(n) for n in evidence}
        for n, content in data.items():
            proof = capture['files'][n]
            require(proof['before'] == proof['after'] and proof['sha_before'] ==
                    proof['sha_after'] == proof['sha_copy'] == digest(content),
                    'S05_CAPTURE_MUTATED:' + n)
        outputs = hash_lines(data['results.sha256'])
        require(set(outputs) == evidence - {'configuration.marte', 'results.sha256'} and
                all(digest(data[n]) == sha for n, sha in outputs.items()),
                'S05_RESULT_MANIFEST_MISMATCH')
        if validation['BINARY_STATUS'] == 'PASS':
            require('s05_output.bin' in evidence and
                    summary['VALIDATOR_RC'] == '0' and
                    validation['FUNCTIONAL_BINARY_STATUS'] == 'PASS' and
                    validation['SEMANTIC_BINARY_STATUS'] == 'PASS', 'S05_BINARY_PASS_CONFLICT')
        source = tree.read('s04_productive_source/s05_selected_config.marte')
        expected_cfg = source.replace(b'__MARTE_RUN_DIR__', run.encode('ascii'))
        require(digest(source) == context['source_config_sha256'] and
                data['configuration.marte'] == expected_cfg and
                b'__MARTE_RUN_DIR__' not in expected_cfg, 'S05_RUNTIME_CONFIG_MISMATCH')
        inputs = hash_lines(data['hashes.sha256'], absolute=True, repeats=True)
        require(inputs.get(context['selected_config']) == context['source_config_sha256'],
                'S05_ARCHIVED_INPUT_NOT_BOUND')
        for path, sha in inputs.items():
            if path.startswith(run + '/'):
                leaf = os.path.basename(path)
                require(leaf in evidence and digest(data[leaf]) == sha, 'S05_RUN_HASH_CONFLICT')
            elif path.startswith(context['suite'] + '/'):
                require(capture['suite_input_hashes'].get(path) == sha, 'S05_SUITE_HASH_CONFLICT')
            else:
                raise EvidenceError('S05_FOREIGN_INPUT_HASH')
        require(set(capture['suite_input_hashes']) == {p for p in inputs if p.startswith(context['suite'] + '/')},
                'S05_SUITE_HASH_CLOSURE')
        lines = data['runner_summary.txt'].decode('utf-8').splitlines()
        require(len(lines) == 15 and lines[:3] == [BAR, 'COMMON RUNNER SUMMARY', BAR],
                'S05_RUNNER_HEADER_FORMAT')
        runner = {}
        for label, line in zip(LABELS, lines[3:]):
            require(line.startswith(label + ':'), 'S05_RUNNER_FIELD_ORDER')
            runner[label] = line[len(label)+1:].strip()
        require(runner['Source configuration'] == context['selected_config'] and
                runner['Scenario'] == context['scenario'] + '_' + context['profile'] and
                runner['Requested duration'] == str(context['duration']) + ' seconds' and
                runner['Exit code MARTe'] == summary['MARTE_EXIT_CODE'] and
                runner['Runtime configuration'] == run + '/configuration.marte' and
                runner['Run log'] == run + '/run.log' and
                runner['Hash'] == run + '/hashes.sha256' and
                runner['Command'] == run + '/command.txt', 'S05_RUNNER_BINDING')
        command = shlex.split(data['command.txt'].decode('utf-8'), posix=True)
        require(command == ['timeout', '--foreground', '--signal=INT', '--kill-after=2s',
            str(context['duration']) + 's', context['marte_app'], '-l', 'RealTimeLoader',
            '-f', run + '/configuration.marte', '-s', 'State1'], 'S05_COMMAND_MISMATCH')
        functional, semantic = summary['FUNCTIONAL_STATUS'], summary['SEMANTIC_STATUS']
        require(functional in ('PASS', 'FAIL', 'NOT_DEMONSTRATED') and
                semantic in ('PASS', 'FAIL', 'NOT_DEMONSTRATED'), 'S05_STATUS_INVALID')
        science_fail = 'FAIL' in (functional, semantic)
        science_pass = (functional, semantic, validation['BINARY_STATUS']) == ('PASS','PASS','PASS')
        expected_rc = (0 if (summary['FINAL_RESULT'] == 'PASS' and science_pass and
                 summary['SHUTDOWN_STATUS'] in ('CLEAN', 'NO_ERRORS_REPORTED')) else
                 10 if (summary['FINAL_RESULT'] == 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' and
                 science_pass and summary['SHUTDOWN_STATUS'] == 'KNOWN_ANOMALY') else
                 2 if (summary['FINAL_RESULT'] == 'FAIL' and science_fail) else
                 3 if (summary['FINAL_RESULT'] == 'INCONCLUSIVE' and summary['RUNNER_RC'] != '0') else
                 2 if summary['FINAL_RESULT'] == 'INCONCLUSIVE' else None)
        require(expected_rc == rc and
                (not science_fail or (validation['BINARY_STATUS'] == 'FAIL' and
                 summary['VALIDATOR_RC'] == '2')) and
                (not science_pass or summary['VALIDATOR_RC'] == '0') and
                (not science_fail or rc == 2) and
                (rc not in (0, 10) or summary['RUNNER_RC'] == '0'),
                'S05_FINAL_RESULT_RC_CONFLICT')
        result.update(S05_PROVENANCE='YES', S05_EVIDENCE_INTEGRITY_STATUS='PASS',
            S05_SHUTDOWN_STATUS=summary['SHUTDOWN_STATUS'],
            S05_SCIENTIFIC_VERDICT=('FAIL' if science_fail else 'PASS' if science_pass else 'NOT_DEMONSTRATED'),
            RUN_VERDICT=('FAIL' if science_fail else 'PASS' if science_pass and rc in (0,10) else 'INCONCLUSIVE'),
            REASON=('SCIENTIFIC_FAILURE_REPORTED_BY_S05' if science_fail else
                    'S05_SCIENCE_ACCEPTED_SHUTDOWN_NOT_CLEAN' if rc == 10 else
                    'S05_SCIENCE_ACCEPTED' if science_pass and rc == 0 else
                    'S05_COMPLETE_EVIDENCE_BUT_POSITIVE_RESULT_NOT_DEMONSTRATED'))
    except (EvidenceError, OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
        result.update(S05_PROVENANCE='NO', REASON=str(error),
            S05_EVIDENCE_INTEGRITY_STATUS='FAIL' if isinstance(error, EvidenceError) else 'INCONCLUSIVE')
    return result


def analyze_run(tree, prefix, context, index):
    """P_i first; reliable explicit failure second; complete positive gates third."""
    result = {'INDEX': index, 'P_i': 'UNKNOWN', 'C_FAIL': 'NO', 'C_PASS': 'NO',
              'RUN_VERDICT': 'INCONCLUSIVE', 'OBSERVED_CORRECTNESS_FAIL': 'NO',
              'H3_EVIDENCE_INTEGRITY_STATUS': 'INCONCLUSIVE', 'REASON': 'NOT_EVALUATED'}
    try:
        protocol(context)
        read = lambda name: tree.read(prefix + '/' + name)
        capture = json.loads(read('capture.json'))
        require(capture['context'] == context and capture['index'] == index, 'CAPTURE_CONTEXT_MISMATCH')
        require(context['productive_sha256'].get('launcher/marte_benchmark_launcher_s03h3.sh') == H3_SHA,
                'PRODUCTIVE_H3_IDENTITY')
        for path, sha in context['productive_sha256'].items():
            require(digest(tree.read('s04_productive_source/' + os.path.basename(path))) == sha,
                    'PRODUCTIVE_CAPTURE_SHA_MISMATCH')
        active = Tree(os.path.realpath(os.path.dirname(__file__), strict=True))
        try:
            require(digest(active.read(os.path.basename(__file__))) == context['productive_sha256'][
                'scenarios/S04_academic/analyze_s04_repeatability.py'], 'ANALYZER_IDENTITY_MISMATCH')
        finally:
            active.close()
        v = fields(read('validation.txt'), VALIDATION_FIELDS)
        result['OBSERVED_CORRECTNESS_FAIL'] = 'YES' if any(
            v.get(k) == 'FAIL' for k in STATUSES + (MINIMAL_FIELDS if context['profile'] == 'MINIMAL' else ())) else 'NO'
        l = fields(read('launcher_summary.txt'), LAUNCHER_FIELDS)
        run = f02(capture['run_dir'])
        root = f02(context['runs_root'])
        require(os.path.dirname(run) == root and run_name(os.path.basename(run), context['profile']), 'FOREIGN_RUN')
        claims = capture['claims']
        require(claims and set(claims) == {run}, 'AMBIGUOUS_RUN_DIR_CLAIM')
        stdout = read('h3_stdout.txt')
        stderr = read('h3_stderr.txt')
        actual_claims = [line[8:] for line in (stdout + b'\n' + stderr).decode('utf-8').splitlines()
                         if line.startswith('RUN_DIR=')]
        require(actual_claims == claims and read('runner_summary.txt') in stdout,
                'CAPTURE_STDOUT_BINDING')
        before, after = capture['before'], capture['after']
        name = os.path.basename(run)
        require(name not in before and set(after) - set(before) == {name} and
                all(after[n] == before[n] for n in before) and
                after[name] == capture['source_identity'], 'SNAPSHOT_DELTA_MISMATCH')
        require(capture['source_identity'][2] == 'directory', 'NON_DIRECTORY_RUN')
        require(capture['source_uid'] == context['uid'], 'FOREIGN_RUN_OWNER')
        require(set(capture['files']) == set(EVIDENCE), 'CAPTURE_FILE_SET_MISMATCH')
        data = {n: read(n) for n in EVIDENCE}
        for n, b in data.items():
            proof = capture['files'][n]
            require(proof['before'] == proof['after'] and proof['sha_before'] ==
                proof['sha_after'] == proof['sha_copy'] == digest(b), 'CAPTURE_MUTATED:' + n)
        outputs = hash_lines(data['results.sha256'])
        # Current runner intentionally excludes configuration.marte and itself.
        require(set(outputs) == set(EVIDENCE) - {'configuration.marte', 'results.sha256'}, 'H3_OUTPUT_SET_MISMATCH')
        require(all(digest(data[n]) == sha for n, sha in outputs.items()), 'H3_OUTPUT_SHA_MISMATCH')
        inputs = hash_lines(data['hashes.sha256'], absolute=True, repeats=True)
        source_hashes = capture['suite_input_hashes']
        for path, sha in inputs.items():
            if os.path.dirname(path) == run:
                leaf = os.path.basename(path)
                require(leaf in data and digest(data[leaf]) == sha, 'H3_INPUT_RUN_BINDING')
            else:
                require(path.startswith(context['suite'] + '/') and source_hashes.get(path) == sha,
                        'H3_INPUT_SUITE_BINDING')
        require(all(inputs.get(run + '/' + n) == digest(data[n]) for n in
            set(EVIDENCE) - {'hashes.sha256', 'results.sha256', 'command.txt'}), 'H3_INPUT_CLOSURE_MISSING')
        require(inputs.get(context['suite'] + '/launcher/marte_benchmark_launcher_s03h3.sh') == H3_SHA,
                'H3_PIN_NOT_BOUND')
        require(all(context['suite'] + '/' + name in inputs for name in
                ('common/paths.sh', 'common/environment.sh', 'common/marte_runner.sh')),
                'CORE_INPUT_CLOSURE_MISSING')
        for n in ('protected_baseline_before.sha256', 'protected_baseline_after.sha256'):
            protected = hash_lines(data[n], absolute=True)
            require(len(protected) == 27 and all(source_hashes.get(p) == sha for p, sha in protected.items()),
                    'PROTECTED_SOURCE_MISMATCH')
        require(data['protected_baseline_before.sha256'] == data['protected_baseline_after.sha256'],
                'PROTECTED_BASELINE_CHANGED')
        paths = data['protected_successor_paths.txt'].decode('ascii').splitlines()
        require(len(paths) == 27 and len(set(paths)) == 27 and set(paths) == set(protected), 'PROTECTED_PATH_SET')
        invariant = fields(data['protected_baseline_invariance.txt'],
            ('PROTECTED_BASELINE_INVARIANCE', 'PROTECTED_SUCCESSOR_BASELINE_COUNT'))
        require(invariant['PROTECTED_BASELINE_INVARIANCE'] == 'PASS' and
                invariant['PROTECTED_SUCCESSOR_BASELINE_COUNT'] == '27', 'PROTECTED_REPORT_CONFLICT')
        require(all(v[k] == l[k] for k in SHARED), 'VALIDATOR_LAUNCHER_RELAY_MISMATCH')
        require(l['SCENARIO'] == 'S03H3' and v['MODE'] == context['profile'] and
            l['DURATION'] == str(context['duration']) and l['RUN_DIR'] == run, 'LAUNCHER_CONTEXT_MISMATCH')
        require(all(v[k] in ('PASS', 'FAIL', 'NOT_DEMONSTRATED') for k in STATUSES), 'STATUS_VOCABULARY')
        require(re.fullmatch(r'[A-Z][A-Z0-9_]*', v['OBSERVABILITY_REASON']) is not None and
            ((v['OBSERVABILITY_STATUS'] == 'PASS') == (v['OBSERVABILITY_REASON'] == 'NONE')), 'OBSERVABILITY_CONFLICT')
        require(re.fullmatch(r'(NOT_VALID_|UNASSESSED_)[A-Z0-9_]+', v['TIMING_STATUS']) is not None and
            re.fullmatch(r'[0-9]+', v['COMPLETE_SAMPLE_COUNT']) is not None, 'TIMING_OR_COUNT_FORMAT')
        require(l['VALIDATOR_RC'] in PAIRS and PAIRS[l['VALIDATOR_RC']] == v['VALIDATION_RESULT'], 'VALIDATOR_RC_PAIR')
        rc = int(read('launcher_rc.txt').decode('ascii').strip())
        require(str(rc) == l['FINAL_RC'] and rc in (14, 15, 20, 22, 25, 51, 67, 68, 70, 71), 'LAUNCHER_RC_CONFLICT')
        all_pass = all(v[k] == 'PASS' for k in STATUSES)
        if rc in (14, 15):
            require(all_pass and v['TIMING_STATUS'].startswith('NOT_VALID_' if rc == 14 else 'UNASSESSED_'),
                    'FINAL_RC_TIMING_CONFLICT')
            require(l['FINAL_RESULT'] == ('FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID' if rc == 14
                    else 'FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_UNASSESSED') and
                    l['BLOCK_REASON'] == v['TIMING_STATUS'], 'FINAL_RESULT_CONFLICT')
        elif rc == 25:
            require(not all_pass and l['FINAL_RESULT'] == 'S03H3_CONTRACT_STATUS_NOT_PASS' and
                    l['BLOCK_REASON'] == 'MANDATORY_STATUS_NOT_PASS', 'FINAL_RC_25_CONFLICT')
        elif rc == 20:
            require(l['VALIDATOR_RC'] in ('11', '20', '21') and
                    l['FINAL_RESULT'] == 'S03H3_VALIDATION_INCONCLUSIVE' and
                    l['BLOCK_REASON'] == 'VALIDATOR_RC_' + l['VALIDATOR_RC'], 'FINAL_RC_20_CONFLICT')
        elif rc == 22:
            require(l['FINAL_RESULT'] == 'INCONCLUSIVE_S03H3_CONTRACT' and l['BLOCK_REASON'] != 'NONE',
                    'FINAL_RC_22_CONFLICT')
        else:
            # Operational errors are not correctness evidence.
            raise EvidenceError('H3_OPERATIONAL_CLOSURE_NOT_PROVEN')
        require(all(l[k] == 'NO' for k in ('MEASUREMENT_ELIGIBILITY',
            'PERFORMANCE_MEASUREMENT_AUTHORIZED', 'S04_AUTHORIZED', 'MD00_AUTHORIZED')),
            'GOVERNANCE_CONFLICT')
        mode = fields(data['s03h3_mode.txt'], ('SCENARIO', 'MODE', 'SELECTED_CONFIG_SHA256'))
        require(mode['SCENARIO'] == 'S03H3' and mode['MODE'] == context['profile'], 'MODE_BINDING')
        summary_lines = data['runner_summary.txt'].decode('utf-8').splitlines()
        require(len(summary_lines) == 15 and summary_lines[:3] == [BAR, 'COMMON RUNNER SUMMARY', BAR],
                'RUNNER_HEADER_FORMAT')
        summary = {}
        for label, line in zip(LABELS, summary_lines[3:]):
            require(line.startswith(label + ':'), 'RUNNER_FIELD_ORDER')
            summary[label] = line[len(label) + 1:].strip()
        expected_paths = {'Runtime configuration': 'configuration.marte', 'Run log': 'run.log',
                          'Hash': 'hashes.sha256', 'Command': 'command.txt'}
        require(all(summary[k] == run + '/' + n for k, n in expected_paths.items()), 'RUNNER_PATH_BINDING')
        selected = summary['Source configuration']
        require(selected == context['selected_config'] and inputs.get(selected) == mode['SELECTED_CONFIG_SHA256'],
                'SELECTED_CONFIG_SHA_BINDING')
        require(summary['Scenario'] == 'S03H3_' + context['profile'] + '_launcher' and
                summary['Requested state'] == 'State1' and
                summary['Requested duration'] == str(context['duration']) + ' seconds' and
                re.fullmatch(r'[0-9]+', summary['Placeholders replaced']) is not None and
                re.fullmatch(r'[0-9]+', summary['Exit code MARTe']) is not None and
                summary['Exit code tee'] == '0' and bool(summary['Date']), 'RUNNER_VALUE_CONFLICT')
        configuration = data['configuration.marte'].decode('utf-8')
        require('__MARTE_RUN_DIR__' not in configuration and
                re.findall(r'(?m)^\s*Filename\s*=\s*"([^"]+)"\s*$', configuration) == [run + '/s03_output.bin'],
                'RUNTIME_CONFIGURATION_BINDING')
        require(digest(data['configuration.marte']) == capture['expected_runtime_config_sha256'] and
                int(summary['Placeholders replaced']) == capture['placeholder_count'], 'CONFIGURATION_TRANSFORM_MISMATCH')
        command = shlex.split(data['command.txt'].decode('utf-8'), posix=True)
        expected_command = ['timeout', '--foreground', '--signal=INT', '--kill-after=2s',
            str(context['duration']) + 's', context['marte_app'], '-l', 'RealTimeLoader',
            '-f', run + '/configuration.marte', '-s', 'State1']
        require(command == expected_command, 'COMMAND_BINDING')
        csv = fields(data['csv_export.txt'], ('CSV_EXPORT_STATUS', 'BINARY_PATH', 'BINARY_SHA256',
            'CSV_PATH', 'CSV_SHA256', 'CSV_RECORD_COUNT', 'PRIMARY_EVIDENCE', 'DERIVED_ARTIFACT'))
        require(csv['BINARY_PATH'] == run + '/s03_output.bin' and csv['CSV_PATH'] == run + '/s03_output.csv' and
            csv['BINARY_SHA256'] == digest(data['s03_output.bin']) and
            csv['CSV_SHA256'] == digest(data['s03_output.csv']) and
            csv['PRIMARY_EVIDENCE'] == 's03_output.bin' and csv['DERIVED_ARTIFACT'] == 's03_output.csv' and
            re.fullmatch(r'[0-9]+', csv['CSV_RECORD_COUNT']) is not None, 'CSV_BINDING')
        if context['profile'] == 'MINIMAL':
            require(all(v.get(k) in ('PASS', 'FAIL') for k in MINIMAL_FIELDS), 'MINIMAL_GATE_UNPROVEN')
        result['P_i'] = 'YES'
        result['H3_EVIDENCE_INTEGRITY_STATUS'] = 'PASS'
        failed = [k for k in STATUSES + (MINIMAL_FIELDS if context['profile'] == 'MINIMAL' else ()) if v[k] == 'FAIL']
        if failed:
            result.update(C_FAIL='YES', RUN_VERDICT='FAIL', REASON=','.join(failed))
        elif (all_pass and v['OBSERVABILITY_REASON'] == 'NONE' and all(l[k] == 'PASS' for k in
            ('DEPENDENCY_INTEGRITY_STATUS', 'PROTECTED_BASELINE_INVARIANCE', 'CSV_EXPORT_STATUS')) and
            l['RUNNER_RC'] == l['CSV_EXPORT_RC'] == '0' and l['VALIDATOR_RC'] in ('0', '10') and
            rc in (14, 15) and csv['CSV_EXPORT_STATUS'] == 'PASS' and
            all(v[k] == 'PASS' for k in (MINIMAL_FIELDS if context['profile'] == 'MINIMAL' else ()))):
            result.update(C_PASS='YES', RUN_VERDICT='PASS', REASON='ALL_SCIENTIFIC_GATES_DEMONSTRATED')
        else:
            result['REASON'] = 'POSITIVE_GATES_NOT_DEMONSTRATED'
    except (EvidenceError, OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
        result.update(P_i='NO', REASON=str(error))
        result['H3_EVIDENCE_INTEGRITY_STATUS'] = ('FAIL' if isinstance(error, EvidenceError) and
            str(error) != 'H3_OPERATIONAL_CLOSURE_NOT_PROVEN' else 'INCONCLUSIVE')
    return result


def campaign_run_layout(tree, context):
    """One declared final incomplete run is permitted; complete prefixes stay strict."""
    completion = json.loads(tree.read_private('completion.json'))
    completed = completion['invocations_completed']
    abort_reason = completion['abort_reason']
    require(type(completed) is int and 0 <= completed <= context['runs'] and
            isinstance(abort_reason, str), 'INVALID_COMPLETION_RECORD')
    require(bool(abort_reason.strip()) or (abort_reason == '' and completed == context['runs']),
            'INCOMPLETE_WITHOUT_ABORT_REASON')
    parent, leaf = tree.parent('runs')
    try:
        fd = os.open(leaf, DIR_FLAGS, dir_fd=parent)
        try:
            private_directory(os.fstat(fd), 'runs')
            names = os.listdir(fd)
            require(all(re.fullmatch(r'run_[0-9]{3,}', name) for name in names), 'INVALID_RUN_INDEX')
            names.sort(key=lambda name: int(name[4:]))
            for name in names:
                private_directory(os.stat(name, dir_fd=fd, follow_symlinks=False), name)
        finally:
            os.close(fd)
    finally:
        os.close(parent)
    expected = ['run_' + str(i).zfill(3) for i in range(1, context['runs'] + 1)]
    extra = len(names) == completed + 1
    require(names == expected[:len(names)] and len(names) >= completed and
            (len(names) == completed or (extra and bool(abort_reason) and completed < context['runs'])),
            'INVALID_COMPLETE_PREFIX_OR_PARTIAL_RUN')
    partial = names[-1] if extra else None
    return names, completed, partial, abort_reason


def analyze_campaign(tree, global_status='INCONCLUSIVE', lifecycle='FINALIZATION_INCOMPLETE'):
    context = json.loads(tree.read('campaign.json'))
    protocol(context)
    names, completed, partial, abort_reason = campaign_run_layout(tree, context)
    expected = ['run_' + str(i).zfill(3) for i in range(1, context['runs'] + 1)]
    require(all(re.fullmatch(r'run_[0-9]{3,}', n) for n in names), 'INVALID_RUN_INDEX')
    names.sort(key=lambda name: int(name[4:]))
    runs = [(analyze_s05_run if context.get('source_kind') == 'S05' else analyze_run)(
        tree, 'runs/' + name, context, int(name[4:])) for name in names]
    if partial:
        last = runs[-1]
        last['OBSERVED_PARTIAL_VERDICT'] = last['RUN_VERDICT']
        if context.get('source_kind') == 'S05':
            last['OBSERVED_PARTIAL_PROVENANCE'] = last['S05_PROVENANCE']
            last.update(S05_PROVENANCE='NO', RUN_VERDICT='INCONCLUSIVE')
        else:
            last['OBSERVED_PARTIAL_P_i'] = last['P_i']
            last.update(P_i='UNKNOWN', RUN_VERDICT='INCONCLUSIVE', C_PASS='NO', C_FAIL='NO')
        last['REASON'] = 'DECLARED_FINAL_INCOMPLETE_RUN:' + last['REASON']
    exact = names == expected and not partial and not abort_reason and completed == context['runs']
    ids = []
    snapshots_ok = True
    previous = context['initial_snapshot']
    for name in names:
        if name == partial:
            break
        try:
            cap = json.loads(tree.read('runs/' + name + '/capture.json'))
            ids.append(cap['run_dir'])
            snapshots_ok = snapshots_ok and cap['before'] == previous
            previous = cap['after']
        except (OSError, ValueError, KeyError, EvidenceError):
            snapshots_ok = False
    try:
        final = json.loads(tree.read('final_snapshot.json'))
        if partial:
            # A missing invocation record is expected for a child interrupted
            # before capture. Present records must still agree with the prefix.
            files = tree.inventory()
            invocation_path = 'runs/' + partial + '/invocation.json'
            if invocation_path in files:
                invocation = json.loads(tree.read_private(invocation_path))
                snapshots_ok = snapshots_ok and invocation['before'] == previous and invocation['after'] == final
        else:
            snapshots_ok = snapshots_ok and previous == final
    except (OSError, ValueError, EvidenceError):
        snapshots_ok = False
    protocol_ok = names == expected[:len(names)] and snapshots_ok and len(ids) == len(set(ids))
    exact = exact and protocol_ok
    if not protocol_ok:
        global_status = 'FAIL'
    # An incomplete capture does not erase a concrete mismatch already recorded
    # by the writer. Operational absence/ambiguity alone is not such a mismatch.
    if abort_reason in ('SOURCE_CHANGED_AFTER_CAPTURE', 'COPY_SHA_MISMATCH',
                        'SUITE_INPUT_CHANGED', 'SELECTED_CONFIG_CHANGED',
                        'PRODUCTIVE_SOURCE_CHANGED', 'H3_PIN_MISMATCH') or abort_reason.startswith('SOURCE_MUTATED:'):
        global_status = 'FAIL'
    verified_fail = [r['INDEX'] for r in runs if
        (r['RUN_VERDICT'] == 'FAIL' and
         (context.get('source_kind') != 'S05' or r['S05_PROVENANCE'] == 'YES')) or
                     (r.get('OBSERVED_PARTIAL_VERDICT') == 'FAIL' and
                      (r.get('OBSERVED_PARTIAL_PROVENANCE') == 'YES' if context.get('source_kind') == 'S05'
                       else r.get('OBSERVED_PARTIAL_P_i') == 'YES'))]
    local_field = ('S05_EVIDENCE_INTEGRITY_STATUS' if context.get('source_kind') == 'S05'
                   else 'H3_EVIDENCE_INTEGRITY_STATUS')
    local_ok = all(r[local_field] == 'PASS' for r in runs)
    integrity = ('FAIL' if global_status == 'FAIL' else global_status) if local_ok and exact else (
        'FAIL' if global_status == 'FAIL' or any(r[local_field] == 'FAIL' for r in runs)
        else 'INCONCLUSIVE')
    # H01-O3=B: global damage does not erase reliable local FAIL observations.
    repeatability = 'INCONCLUSIVE'
    if global_status == 'PASS':
        if verified_fail:
            repeatability = 'FAIL'
        elif exact and integrity == 'PASS' and runs and lifecycle == 'COMPLETED' and all(
                r['RUN_VERDICT'] == 'PASS' for r in runs):
            repeatability = 'PASS'
    eligible = repeatability == 'PASS' and lifecycle == 'COMPLETED' and integrity == 'PASS' and exact
    s05 = context.get('source_kind') == 'S05'
    scientific_counts = ({'S05_SCIENTIFIC_PASS_COUNT': sum(r['S05_SCIENTIFIC_VERDICT'] == 'PASS' and
                r['S05_PROVENANCE'] == 'YES' for r in runs),
        'S05_SCIENTIFIC_FAIL_COUNT': sum(r['S05_SCIENTIFIC_VERDICT'] == 'FAIL' and
                r['S05_PROVENANCE'] == 'YES' for r in runs),
        'S05_KNOWN_SHUTDOWN_COUNT': sum(r['S05_SHUTDOWN_STATUS'] == 'KNOWN_ANOMALY' and
                r['S05_PROVENANCE'] == 'YES' for r in runs),
        'TIMING_STATUS': 'NOT_QUALIFIED'} if s05 else {})
    return dict({'PRODUCER': 'S04_ANALYZER', 'REPORT_SCOPE': 'LOCAL_ACADEMIC',
        'REPEATABILITY_STATUS': repeatability, 'CAMPAIGN_LIFECYCLE_STATUS': lifecycle,
        'EVIDENCE_INTEGRITY_STATUS': integrity, 'S04_GLOBAL_INTEGRITY_STATUS': global_status,
        'ACADEMIC_QUALIFICATION_ELIGIBILITY': 'YES' if eligible else 'NO',
        'RUNS_REQUESTED': context['runs'], 'RUNS_OBSERVED': len(runs),
        'INVOCATIONS_COMPLETED': completed, 'PARTIAL_RUN_INDEX': int(partial[4:]) if partial else 0,
        'ABORT_REASON': abort_reason,
        'EXACT_RUN_SET': 'YES' if exact else 'NO',
        'VERIFIED_RUN_FAIL_COUNT': len(verified_fail), 'VERIFIED_RUN_FAIL_INDICES': verified_fail,
        'REPORT_COMPLETENESS': 'COMPLETE' if exact else 'PARTIAL',
        'HISTORICAL_ACCEPTANCE_EQUIVALENCE': 'NO', 'MEASUREMENT_ELIGIBILITY': 'NO',
        'PERFORMANCE_MEASUREMENT_AUTHORIZED': 'NO', 'RUNS': runs}, **scientific_counts)


def check_s04_directories(tree):
    """Check managed boundaries; RUNS_ROOT has no private-owner requirement."""
    tree.check_private()
    namespace_path = os.path.dirname(tree.path)
    require(os.path.basename(namespace_path) == '.s04_academic_campaigns', 'INVALID_S04_NAMESPACE')
    namespace = Tree(namespace_path)
    try:
        namespace.check_private()
        named_campaign = os.stat(os.path.basename(tree.path), dir_fd=namespace.fd, follow_symlinks=False)
        private_directory(named_campaign, tree.path)
        require(identity(named_campaign) == tree.ident, 'CAMPAIGN_NAMESPACE_BINDING_CHANGED')
        tmp_identity = tree.check_private_child('tmp')
        namespace.check_private()
        tree.check_private()
        return (namespace.ident, tree.ident, tmp_identity)
    finally:
        namespace.close()


def verify_products(tree):
    boundary = check_s04_directories(tree)
    inventory = tree.inventory()
    context = json.loads(tree.read_private('campaign.json'))
    protocol(context)
    top_files = {'campaign.json', 'final_snapshot.json', 'completion.json', 'analysis.json',
                 'report.txt', 'manifest.sha256'}
    s05 = context.get('source_kind') == 'S05'
    source_files = {'s04_productive_source/' + n for n in
        (S05_CAMPAIGN_SOURCE if s05 else
         ('orchestrate_s04.sh', 'analyze_s04_repeatability.py', 'marte_benchmark_launcher_s03h3.sh'))}
    local_files = ((set(S05_REQUIRED_EVIDENCE | S05_OPTIONAL_EVIDENCE) |
                    set(S05_CAPTURE_FILES)) if s05 else
                   set(EVIDENCE) | {'h3_stdout.txt', 'h3_stderr.txt', 'launcher_rc.txt',
                                    'invocation.json', 'capture.json', 'local_analysis.json'})
    run_dirs, completed, partial, abort_reason = campaign_run_layout(tree, context)
    expected_files = top_files | source_files | {
        'runs/' + run + '/' + name for run in run_dirs if run != partial
        for name in (local_files - {'s05_output.bin'} if s05 else local_files)}
    if s05:
        # FileWriter need not produce a binary when the scientific run fails.
        for run in run_dirs:
            if run != partial and 'runs/' + run + '/s05_output.bin' in inventory:
                expected_files.add('runs/' + run + '/s05_output.bin')
    if partial:
        partial_prefix = 'runs/' + partial + '/'
        present_partial = {p for p in inventory if p.startswith(partial_prefix)}
        require(present_partial <= {partial_prefix + name for name in local_files}, 'UNAUTHORIZED_PARTIAL_RUN_FILE')
        expected_files |= present_partial
    require(set(inventory) == expected_files, 'UNEXPECTED_OR_MISSING_CAMPAIGN_FILE')
    # Reject extra empty directories as well as unmanifested regular leaves.
    expected_dirs = {'runs', 's04_productive_source'} | {'runs/' + n for n in run_dirs}
    def check_directories(prefix=''):
        tree.check_private()
        parent = os.dup(tree.fd)
        if prefix:
            os.close(parent)
            pfd, leaf = tree.parent(prefix)
            try:
                parent = os.open(leaf, DIR_FLAGS, dir_fd=pfd)
            finally:
                os.close(pfd)
        try:
            pinned = os.fstat(parent)
            private_directory(pinned, prefix or tree.path)
            for name in os.listdir(parent):
                if not prefix and name == 'tmp':
                    tree.check_private_child('tmp')
                    continue
                info = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    path = prefix + '/' + name if prefix else name
                    require(path in expected_dirs and info.st_uid == os.getuid() and
                            stat.S_IMODE(info.st_mode) == 0o700, 'UNEXPECTED_OR_UNSAFE_DIRECTORY')
                    check_directories(path)
            current_parent = os.dup(tree.fd)
            if prefix:
                os.close(current_parent)
                pfd, leaf = tree.parent(prefix)
                try:
                    current_parent = os.open(leaf, DIR_FLAGS, dir_fd=pfd)
                finally:
                    os.close(pfd)
            try:
                current = os.fstat(current_parent)
                private_directory(current, prefix or tree.path)
                private_directory(os.fstat(parent), prefix or tree.path)
                require(identity(pinned) == identity(os.fstat(parent)) == identity(current) and
                        security_metadata(pinned) == security_metadata(os.fstat(parent)) == security_metadata(current),
                        'S04_INVENTORY_DIRECTORY_CHANGED')
            finally:
                os.close(current_parent)
            tree.check_private()
        finally:
            os.close(parent)
    check_directories()
    for path in inventory:
        parent, leaf = tree.parent(path)
        try:
            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600 and
                    info.st_nlink == 1, 'UNSAFE_EVIDENCE_OWNER_OR_MODE')
        finally:
            os.close(parent)
    manifest_bytes = tree.read_private('manifest.sha256')
    manifest = hash_lines(manifest_bytes)
    require(set(manifest) == set(inventory) - {'manifest.sha256'}, 'GLOBAL_MANIFEST_SET_MISMATCH')
    require(all(digest(tree.read_private(p)) == sha for p, sha in manifest.items()), 'GLOBAL_MANIFEST_SHA_MISMATCH')
    parent = Tree(os.path.dirname(tree.path))
    try:
        parent.check_private()
        name = os.path.basename(tree.path) + '.tar.gz'
        archive = parent.read_private(name)
        sidecar_bytes = parent.read_private(name + '.sha256')
        sidecar = hash_lines(sidecar_bytes)
        require(sidecar == {name: digest(archive)}, 'ARCHIVE_SIDECAR_MISMATCH')
        expected = dict(manifest)
        expected['manifest.sha256'] = digest(manifest_bytes)
        with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
            members = tar.getmembers()
            require(len(members) == len(expected) and {m.name for m in members} == set(expected), 'ARCHIVE_SET_MISMATCH')
            for member in members:
                require(member.isfile() and not member.issym() and not member.islnk() and
                        member.mode == 0o600, 'ARCHIVE_MEMBER_TYPE_OR_MODE')
                require(digest(tar.extractfile(member).read()) == expected[member.name], 'ARCHIVE_MEMBER_SHA')
        require(parent.read_private(name + '.sha256') == sidecar_bytes and
                digest(parent.read_private(name)) == digest(archive), 'ARCHIVE_CHANGED_DURING_VERIFICATION')
        parent.check_private()
    finally:
        parent.close()
    check_directories()
    require(tree.inventory() == inventory and tree.read_private('manifest.sha256') == manifest_bytes and
            all(digest(tree.read_private(p)) == sha for p, sha in manifest.items()),
            'CAMPAIGN_CHANGED_DURING_VERIFICATION')
    require(check_s04_directories(tree) == boundary, 'S04_BOUNDARY_CHANGED_DURING_VERIFICATION')
    return 'PASS'


def verify_campaign(tree, terminal_required=True):
    status = 'INCONCLUSIVE'
    reason = 'NOT_VERIFIED'
    lifecycle = 'FINALIZATION_INCOMPLETE'
    result = None
    try:
        status = verify_products(tree)
        reason = 'LOCAL_PRODUCTS_CONSISTENT_NOT_AN_EXTERNAL_SEAL'
    except EvidenceError as error:
        status, reason = 'FAIL', str(error)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        reason = str(error)
    try:
        boundary = check_s04_directories(tree)
        context = json.loads(tree.read_private('campaign.json'))
        completion = json.loads(tree.read_private('completion.json'))
        campaign_run_layout(tree, context)
        intended = 'COMPLETED' if completion['invocations_completed'] == context['runs'] and not completion['abort_reason'] else 'ABORTED'
        if terminal_required:
            terminal_bytes = tree.read_private('campaign_status.txt')
            terminal = fields(terminal_bytes, ('CAMPAIGN_LIFECYCLE_STATUS', 'MANIFEST_SHA256', 'ARCHIVE_SHA256'))
            lifecycle = terminal['CAMPAIGN_LIFECYCLE_STATUS']
            require(lifecycle in ('COMPLETED', 'ABORTED', 'FINALIZATION_INCOMPLETE'), 'INVALID_TERMINAL')
            require(lifecycle != 'COMPLETED' or intended == 'COMPLETED', 'PREMATURE_TERMINAL')
            if status == 'PASS':
                require(terminal['MANIFEST_SHA256'] == digest(tree.read_private('manifest.sha256')), 'TERMINAL_MANIFEST_BINDING')
                parent = Tree(os.path.dirname(tree.path))
                try:
                    parent.check_private()
                    require(terminal['ARCHIVE_SHA256'] == digest(parent.read_private(os.path.basename(tree.path) + '.tar.gz')), 'TERMINAL_ARCHIVE_BINDING')
                finally:
                    parent.close()
        else:
            lifecycle = intended if status == 'PASS' else 'FINALIZATION_INCOMPLETE'
        result = analyze_campaign(tree, status, lifecycle)
        stored = json.loads(tree.read_private('analysis.json'))
        # The sealed report is explicitly provisional; it cannot claim completion.
        recomputed = analyze_campaign(tree)
        require(stored == recomputed, 'STORED_ANALYSIS_MISMATCH')
        for local in recomputed['RUNS']:
            if local['INDEX'] == recomputed['PARTIAL_RUN_INDEX']:
                continue
            stored_local = json.loads(tree.read_private('runs/run_' + str(local['INDEX']).zfill(3) + '/local_analysis.json'))
            require(stored_local == local, 'STORED_LOCAL_ANALYSIS_MISMATCH')
        require(result['EXACT_RUN_SET'] == 'YES' or lifecycle != 'COMPLETED', 'INCOMPLETE_COMPLETED_CAMPAIGN')
        if status == 'PASS':
            require(verify_products(tree) == 'PASS', 'PRODUCTS_CHANGED_BEFORE_RESULT')
        require(check_s04_directories(tree) == boundary, 'S04_BOUNDARY_CHANGED_BEFORE_RESULT')
        if terminal_required:
            require(tree.read_private('campaign_status.txt') == terminal_bytes, 'TERMINAL_CHANGED_BEFORE_RESULT')
    except (OSError, EvidenceError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        previous_result = result
        prior_failure = status == 'FAIL' or (
            result is not None and result.get('EVIDENCE_INTEGRITY_STATUS') == 'FAIL')
        reason = ('PREVIOUSLY_DEMONSTRATED_INTEGRITY_FAILURE; SUBSEQUENT_ERROR=' + str(error)
                  if prior_failure else str(error))
        # Proven damage is monotonic, even if the next read is unavailable.
        status = ('FAIL' if status == 'FAIL' or isinstance(error, EvidenceError) or
                  (result is not None and result.get('EVIDENCE_INTEGRITY_STATUS') == 'FAIL')
                  else 'INCONCLUSIVE')
        try:
            result = analyze_campaign(tree, status, 'FINALIZATION_INCOMPLETE')
        except (OSError, EvidenceError, ValueError, KeyError, TypeError) as local_error:
            result = dict(previous_result) if previous_result is not None else {'PRODUCER': 'S04_ANALYZER'}
            result.update({'REPEATABILITY_STATUS': 'INCONCLUSIVE',
                'CAMPAIGN_LIFECYCLE_STATUS': 'FINALIZATION_INCOMPLETE',
                'EVIDENCE_INTEGRITY_STATUS': status, 'ACADEMIC_QUALIFICATION_ELIGIBILITY': 'NO',
                'MEASUREMENT_ELIGIBILITY': 'NO', 'LOCAL_RECONSTRUCTION_ERROR': str(local_error)})
    result['VERIFICATION_STATUS'] = status
    result['VERIFICATION_REASON'] = reason
    return result


def emit(result):
    for key, value in result.items():
        if isinstance(value, (str, int)):
            print(str(key) + '=' + str(value))
    print('DETAILS_JSON=' + json.dumps(result, sort_keys=True, separators=(',', ':')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('run', 'campaign', 'verify-campaign'))
    parser.add_argument('campaign_dir', help='Existing physical S04 campaign; no files are written')
    parser.add_argument('--index', type=int)
    args = parser.parse_args()
    tree = None
    try:
        tree = Tree(args.campaign_dir)
        if args.operation == 'run':
            require(args.index is not None and args.index > 0, 'POSITIVE_INDEX_REQUIRED')
            context = json.loads(tree.read('campaign.json'))
            analyze = analyze_s05_run if context.get('source_kind') == 'S05' else analyze_run
            result = analyze(tree, 'runs/run_' + str(args.index).zfill(3), context, args.index)
            emit(result)
            return {'PASS': 0, 'FAIL': 10, 'INCONCLUSIVE': 20}[result['RUN_VERDICT']]
        result = verify_campaign(tree)
        emit(result)
        return {'PASS': 0, 'FAIL': 10, 'INCONCLUSIVE': 20}[result['REPEATABILITY_STATUS']]
    except (OSError, EvidenceError, ValueError, KeyError, TypeError) as error:
        emit({'PRODUCER': 'S04_ANALYZER', 'REPEATABILITY_STATUS': 'INCONCLUSIVE',
              'EVIDENCE_INTEGRITY_STATUS': 'INCONCLUSIVE', 'ACADEMIC_QUALIFICATION_ELIGIBILITY': 'NO',
              'MEASUREMENT_ELIGIBILITY': 'NO', 'REASON': str(error)})
        return 20
    finally:
        if tree is not None:
            tree.close()


if __name__ == '__main__':
    sys.exit(main())
