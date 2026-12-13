#!/usr/bin/env python3
"""S06 ACTIVE serial campaigns using the authenticated S05 SEMANTIC general route.
One reviewed campaign approval; independently sealed source results for every run.
No native qualification, official ACTIVE PASS, automatic retry or repair.
"""
from __future__ import annotations
import argparse
import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import platform

import s06_active_display as presentation

HERE = Path(__file__).absolute().parent
PACKAGE = HERE.parent
SOURCE = PACKAGE / 'S05_DEBUG_ACTIVE'
NAMESPACE = '.s06_active_r1'
PURPOSES = ('DEVELOPMENT', 'ACCEPTANCE', 'AD_HOC_TEST')
MAX_RUNS = 10
SCHEMA = "S06_SEMANTIC_CAMPAIGN_1"
APPROVAL = 'RUN S06 ACTIVE CAMPAIGN'
REFERENCE_PINS = {
    's04h4_engine_v2.py': '02232baa9a2146db34d1a3a60b51077feb7db3449b1f8e7ffdd166bdf64e9f23',
    's04h4_validator_v2.py': '300000786298b3848d3ccc23922e9530955f2bc13a2916be196f4fcc59fa2daa',
}


class Stop(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda:stream.read(1024*1024),b''): h.update(data)
    return h.hexdigest()


def verify_package():
    """Verify all packaged hashes; user-generated scenario/run files are separate."""
    require(PACKAGE.is_dir() and not PACKAGE.is_symlink() and
            PACKAGE.resolve(strict=True) == PACKAGE, 'NONPHYSICAL_PACKAGE_ROOT')
    require(all(re.fullmatch(r'[A-Za-z0-9._ -]+',component,re.ASCII) and component not in ('.','..')
                for component in PACKAGE.parts[1:]), 'S05_SEMANTIC_REQUIRES_PHYSICAL_ASCII_PATH')
    manifest = PACKAGE / 'SHA256SUMS.txt'
    require(manifest.is_file() and not manifest.is_symlink(), 'MISSING_PACKAGE_MANIFEST')
    seen = set()
    for row in manifest.read_text(encoding='ascii').splitlines():
        m = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ /-]+)', row, re.ASCII)
        require(m is not None, 'MALFORMED_PACKAGE_MANIFEST')
        hash_value, name = m.groups()
        rel = Path(name)
        require(not rel.is_absolute() and all(part not in ('', '.', '..') for part in rel.parts)
                and name not in seen, 'UNSAFE_OR_DUPLICATE_PACKAGE_PATH')
        seen.add(name)
        path = PACKAGE / rel
        require(path.is_file() and not path.is_symlink() and
                path.resolve(strict=True) == path and digest(path) == hash_value,
                'PACKAGE_IDENTITY_MISMATCH:' + name)
    require(len(seen) >= 100 and {'S05_DEBUG_ACTIVE/SHA256SUMS.txt','S05_DEBUG_ACTIVE/STUDENT_RUNTIME_SHA256SUMS.txt','S05_DEBUG_ACTIVE/s05_general_run.py','S06_ACTIVE/start.py','S06_ACTIVE/s06_active_engine.py','S06_ACTIVE/s06_active_standalone.py','S06_ACTIVE/s06_active_display.py'} <= seen, 'INCOMPLETE_PACKAGE_MANIFEST')
    application=SOURCE/'SHA256SUMS.txt'
    runtime=SOURCE/'STUDENT_RUNTIME_SHA256SUMS.txt'
    require(len(application.read_text('ascii').splitlines())==88 and len(runtime.read_text('ascii').splitlines())==59 and digest(runtime)=='ad03d725168d075379a72d7c961d2cf698b728fe653c8d0d1ba271d414cfc0a2','S05_SEMANTIC_MANIFEST_CONTRACT_MISMATCH')
    require(all('S05_DEBUG_ACTIVE/'+row.split('  ',1)[1] in seen for row in application.read_text('ascii').splitlines()),'S05_APPLICATION_MEMBER_NOT_PINNED')
    for name, expected in REFERENCE_PINS.items():
        path = HERE / 'reference_s04' / name
        require(digest(path) == expected, 'S04_REFERENCE_PIN_MISMATCH:' + name)
    return len(seen)


def load_source():
    """Authenticate the sibling producer before importing its reusable APIs."""
    verify_package()
    spec = importlib.util.spec_from_file_location('s05_active_bound_start',SOURCE/'start.py')
    require(spec is not None and spec.loader is not None,'SOURCE_START_UNAVAILABLE')
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    entry.check_payload()
    for dirname in (str(SOURCE),str(SOURCE/'suite/scenarios/S05_academic')):
        if dirname not in sys.path:
            sys.path.insert(0,dirname)
    import s05
    import s05_general_run as general
    import s05_student_names as names
    import s05_student_runtime as assets
    from s05_active_runtime import read_plan
    require(s05.suite_root()==SOURCE/'suite','S05_SUITE_MISMATCH')
    for mod in (general,names,assets):
        require(Path(mod.__file__).resolve().parent==SOURCE,'S05_IMPORT_ROOT_MISMATCH')
    return dict(start=entry,s05=s05,general=general,names=names,assets=assets,
                read_plan=read_plan,scope=general.eligibility,launch=general.launch)


def registered_root(source):
    return source['general']._registered_root(source['start'].registered_results_root())


def scenario_label(source, plan, label=None):
    """Keep canonical scientific ID separate from the verified readable alias."""
    s05,names=source['s05'],source['names']
    info=s05.verify(plan['scenario'])
    if label is None:
        return names.legacy_name(s05,plan['scenario'],info)
    names.validate_name(s05,label,info['params'])
    archive=names.archive_root(s05)/label
    if archive.exists() or archive.is_symlink():
        require(names.verify_archive(s05,archive)==(plan['scenario'],info),'NAMED_SCENARIO_IDENTITY_CHANGED')
    else:
        require(label==names.legacy_name(s05,plan['scenario'],info),'UNVERIFIED_SCENARIO_LABEL')
    return label


def run_count(purpose, runs):
    require(purpose in PURPOSES, 'UNKNOWN_PURPOSE')
    if purpose == 'DEVELOPMENT':
        require(runs is None, 'CANNOT_OVERRIDE_DEVELOPMENT_COUNT')
        return 3
    if purpose == 'ACCEPTANCE':
        require(runs is None, 'CANNOT_OVERRIDE_ACCEPTANCE_COUNT')
        return 10
    require(type(runs) is int and 1 <= runs <= MAX_RUNS,
            'AD_HOC_COUNT_MUST_BE_1_TO_10')
    return runs


def checked_plan(source, plan_file):
    root=registered_root(source)
    path=Path(plan_file)
    require(path.is_absolute() and path.parent==root/'plans' and path.resolve(strict=True)==path
            and path.is_file() and not path.is_symlink() and path.stat().st_nlink==1
            and path.stat().st_uid==os.getuid(),'UNSAFE_OR_UNREGISTERED_S05_PLAN')
    plan,catalog=source['read_plan'](str(path))
    require(path.name==f"{plan['scenario']}_{plan['profile']}_{plan['plan_sha256'][:16]}.json",'PLAN_FILENAME_MISMATCH')
    return plan,catalog


def preflight(source, plan_file, label=None):
    verify_package()
    source['start'].check_payload()
    plan,catalog=checked_plan(source,plan_file)
    require(plan.get('duration_sufficient') is True,'S05_PLAN_DURATION_INSUFFICIENT')
    scope=source['scope'](source['s05'],plan,catalog)
    from s05_dag_oracle import build_phase_catalog
    _,oracle=build_phase_catalog(source['s05'],plan,catalog)
    sets=source['general']._features(plan)
    return dict(schema=SCHEMA,scenario=plan['scenario'],scenario_name=scenario_label(source,plan,label),
                profile=plan['profile'],plan_sha256=plan['plan_sha256'],
                source_config_sha256=plan['archived_config_sha256'],
                duration_seconds=plan['duration_s'],frequency_hz=catalog['params']['FREQ'],
                params=catalog['params'],scope=scope,force_scope='S05_SEMANTIC_PRUDENTIAL_DAG',
                execution_mode='S05_GENERAL_PRIVATE_EXPLORATORY_1',
                operations={k:sorted('/'.join(x) for x in v) for k,v in sets.items()},
                measurement_eligibility='NO',native_executed=False,
                official_active_pass=False,real_time_qualified=False)


def snapshot(root):
    """Reuse the same direct-child metadata concept as S06 IDLE/S04 H4."""
    result = {}
    for item in root.iterdir():
        if item.name == NAMESPACE:
            continue
        require(re.fullmatch(r'[A-Za-z0-9._ -]+', item.name, re.ASCII) is not None,
                'UNSAFE_S05_RUNS_ENTRY')
        st = item.lstat()
        require(not stat.S_ISLNK(st.st_mode), 'SYMLINK_IN_S05_RUNS_ROOT')
        result[item.name] = (st.st_dev, st.st_ino, st.st_mode, st.st_ctime_ns)
    return result


def namespace_and_lock(root):
    ns = root / NAMESPACE
    if not ns.exists():
        ns.mkdir(mode=0o700)
    require(not ns.is_symlink() and ns.resolve(strict=True) == ns and
            ns.stat().st_uid == os.getuid() and stat.S_IMODE(ns.stat().st_mode) == 0o700,
            'UNSAFE_S06_CAMPAIGN_NAMESPACE')
    fd = os.open(ns / 'campaign.lock', os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and
                stat.S_IMODE(s.st_mode) == 0o600, 'UNSAFE_S06_CAMPAIGN_LOCK')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Stop('CONCURRENT_S06_ACTIVE_CAMPAIGN_BLOCKED') from exc
    except BaseException:
        os.close(fd)
        raise
    return ns, fd


def new_json(folder, name, content):
    path = folder / name
    with path.open('x', encoding='utf-8') as stream:
        json.dump(content, stream, sort_keys=True, indent=2)
        stream.write('\n')
    return path


def capture_file(source, destination):
    """Copy with no overwrite/symlink, then compare before/after SHA identity."""
    require(source.is_file() and not source.is_symlink() and
            source.stat().st_uid == os.getuid() and
            source.stat().st_nlink == 1 and source.stat().st_size <= 512 * 1024 * 1024,
            'UNSAFE_EVIDENCE_FILE:' + source.name)
    before = digest(source)
    with source.open('rb') as reader, destination.open('xb') as writer:
        shutil.copyfileobj(reader, writer, length=1024 * 1024)
    require(before == digest(source) == digest(destination),
            'EVIDENCE_CHANGED_DURING_CAPTURE:' + source.name)
    return before


def read_json(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=32*1024*1024,
            'MISSING_OR_OVERSIZED_JSON:'+path.name)
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'DUPLICATE_JSON_KEY:'+key)
            result[key]=value
        return result
    value=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique)
    require(type(value) is dict,'JSON_OBJECT_REQUIRED:'+path.name)
    return value


def sealed_members(work):
    """Authenticate the producer's finalized evidence at its original physical path."""
    manifest=work/'evidence/evidence.sha256'
    require(manifest.is_file() and manifest.resolve(strict=True)==manifest and manifest.stat().st_nlink==1
            and manifest.stat().st_size<=2*1024*1024,'S05_GENERAL_MANIFEST_MISSING')
    rows={}
    for line in manifest.read_text('ascii').splitlines():
        match=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._ /-]+)',line,re.ASCII)
        require(match is not None,'MALFORMED_S05_GENERAL_MANIFEST')
        sha,name=match.groups(); rel=Path(name)
        require(not rel.is_absolute() and all(p not in ('','.','..') for p in name.split('/'))
                and rel.parts[0] in ('evidence','native_runs') and name not in rows
                and name!='evidence/evidence.sha256','UNSAFE_S05_GENERAL_MANIFEST_MEMBER')
        path=work/rel
        require(path.is_file() and path.resolve(strict=True)==path and path.stat().st_nlink==1
                and path.stat().st_uid==os.getuid() and digest(path)==sha,'S05_GENERAL_EVIDENCE_MISMATCH:'+name)
        rows[name]=sha
    actual=set()
    for folder in (work/'evidence',work/'native_runs'):
        require(folder.is_dir() and folder.resolve(strict=True)==folder,'UNSAFE_GENERAL_EVIDENCE_ROOT')
        for p in folder.rglob('*'):
            require(not p.is_symlink() and (p.is_file() or p.is_dir()),'UNSAFE_GENERAL_EVIDENCE_TREE')
            if p.is_file() and p!=manifest: actual.add(p.relative_to(work).as_posix())
    require(actual==set(rows),'S05_GENERAL_MANIFEST_INCOMPLETE')
    return rows


def capture_run(work,out):
    rows=sealed_members(work)
    target=out/'original_s05_evidence'; target.mkdir(mode=0o700)
    require(len(rows)<=500 and sum((work/n).stat().st_size for n in rows)<=256*1024*1024,
            'S05_GENERAL_EVIDENCE_EXCEEDS_CAPTURE_LIMIT; original preserved')
    entries={}
    for name,expected in rows.items():
        destination=target/name; destination.parent.mkdir(parents=True,exist_ok=True)
        entries[name]=capture_file(work/name,destination)
        require(entries[name]==expected,'S05_GENERAL_CAPTURE_MISMATCH')
    for name in ('request.json','evidence/evidence.sha256'):
        entries[name]=capture_file(work/name,target/name)
    require(rows==sealed_members(work),'S05_GENERAL_MANIFEST_CHANGED_DURING_CAPTURE')
    return entries


def verify_delta(root,before,after,result,source,request):
    work=Path(result.get('run_dir') or '')
    require(work.is_absolute() and work.parent==root and work.is_dir() and work.resolve(strict=True)==work
            and work.stat().st_uid==os.getuid() and not work.stat().st_mode&0o077,'S05_GENERAL_RUN_NOT_ATTRIBUTED')
    source['names'].validate_name(source['s05'],work.name,request['params'])
    require(set(after)-set(before)=={work.name} and all(after.get(k)==v for k,v in before.items()),
            'S05_RESULTS_ROOT_MUTATED_OR_UNEXPECTED_DELTA')
    return work


def runtime_shutdown(run, expected_duration, expected_scenario):
    """Retain the strict prior S06 shutdown boundary, never an official PASS."""
    summary=(run/'runner_summary.txt').read_text(encoding='utf-8',errors='strict')
    def field(name):
        values=re.findall(r'^'+re.escape(name)+r':[ 	]*(.+)$',summary,re.M)
        require(len(values)==1,'RUNNER_SUMMARY_FIELD_MISSING_OR_DUPLICATE:'+name)
        return values[0].strip()
    require(field('Scenario')==expected_scenario and field('Requested duration')==f'{expected_duration} seconds'
            and field('Runtime configuration')==str(run/'configuration.marte') and field('Exit code tee')=='0',
            'RUNNER_SUMMARY_IDENTITY_OR_TEE_FAILURE')
    rc=field('Exit code MARTe')
    log=(run/'run.log').read_text(encoding='utf-8',errors='replace')
    # Same exact marker vocabulary used by the original S05 launcher; no
    # blanket acceptance of runtime errors or nonzero exits.
    normal=(r'^\[Information - RealTimeLoader\.cpp:[0-9]+\]: Started application in state State1\s*$',
            r'^\[Information - MARTeApp\.cpp:[0-9]+\]: Application starting\s*$',
            r'^\[Information - FileWriter\.cpp:[0-9]+\]: Going to open file with name ',
            r'^\[Information - Bootstrap\.cpp:[0-9]+\]: Application recieved SIGINT\.\s*$',
            r'^\[Information - Bootstrap\.cpp:[0-9]+\]: Application successfully stopped\.\s*$',
            r'^\[NoError - MARTeApp\.cpp:[0-9]+\]: Application terminated\s*$')
    require(all(re.search(p,log,re.M) for p in normal),'RUNTIME_START_OR_STOP_MARKER_MISSING')
    known=(r'^\[FatalError - RealTimeApplication\.cpp:[0-9]+\]: Could not stop the RealTimeApplication\. Was it ever started\?\s*$',
           r'^\[FatalError - MemoryMapAsyncOutputBroker\.cpp:[0-9]+\]: Could not Close the EventSem\.\s*$',
           r'^\[OSError - EventSem\.cpp:[0-9]+\]: Error: pthread_mutex_destroy\(\)\s*$')
    counts=[len(re.findall(p,log,re.M)) for p in known]
    errors=len(re.findall(r'^\[(?:FatalError|OSError|Error|InitialisationEr) ',log,re.M))
    require(errors==sum(counts) and not re.search(r'Failed dlopen|Failed CreateByName|Failed to Initialise object|Failed to initialise the ObjectRegistryDatabase|Could not Initialise the loader|client exceeded rate limit',log),
            'UNKNOWN_RUNTIME_ERROR_OR_RATE_LIMIT')
    if counts==[1,1,1] and rc=='124': return 'KNOWN_ANOMALY'
    require(counts==[0,0,0] and rc in ('0','124'),'UNEXPECTED_RUNTIME_SHUTDOWN')
    return 'CLEAN_PLANNED_TIMEOUT' if rc=='124' else 'CLEAN'


def verify_generator_metadata(generated, archived):
    """Only the Python interpreter version is provenance, not scientific identity.

    Compare every other key/value (including configuration hashes), retaining
    both original documents. Do not repair or rewrite either one.
    """
    require(type(generated) is dict and type(archived) is dict and
            set(generated)==set(archived), 'S05_PRIVATE_GENERATOR_METADATA_MISMATCH')
    versions={}
    for key, info in (('generated',generated),('archived',archived)):
        value=info.get('python_version')
        require(type(value) is str and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:[A-Za-z0-9.+-]*)',value,re.ASCII),
                'S05_PRIVATE_GENERATOR_METADATA_MISMATCH')
        versions[key]=value
    def scientific_bytes(info):
        return json.dumps({k:v for k,v in info.items() if k!='python_version'},
                          sort_keys=True, separators=(',',':'), allow_nan=False)
    require(scientific_bytes(generated)==scientific_bytes(archived),
            'S05_PRIVATE_GENERATOR_METADATA_MISMATCH')
    return versions


def evaluate_closeout(source,work,result,request,plan,catalog,approval):
    """Reassess using S05 validators, never convert a nonzero S05 exit to PASS."""
    rows=sealed_members(work)
    require(result.get('launcher_rc')==0 and result.get('interrupted') is False,'S05_GENERAL_NONZERO_OR_INTERRUPTED')
    require(result.get('plan_sha256')==request['plan_sha256'] and
            all(result.get(k)==approval[k] for k in ('campaign','index','count')),'S06_LAUNCHER_IDENTITY_MISMATCH')
    evidence=work/'evidence'; original=read_json(evidence/'result.json')
    grant=read_json(evidence/'s06_campaign_grant.json')
    require(grant==source['general']._s06_grant(approval,(work/'request.json').read_bytes(),plan),'S06_CAMPAIGN_GRANT_MISMATCH')
    expected_request=dict(plan=plan,params=request['params'],scope=request['scope'],display_mode=read_json(work/'request.json').get('display_mode'),scenario_name=request['scenario_name'])
    require(expected_request['display_mode'] in ('concise','verbose') and read_json(work/'request.json')==expected_request,'S05_PRIVATE_REQUEST_MISMATCH')
    require(read_json(evidence/'plan.json')==plan,'S05_GENERAL_PLAN_CHANGED')
    scope=read_json(evidence/'scope.json')
    require(all(scope.get(k)==v for k,v in request['scope'].items()) and
            all(scope.get(k)==v for k,v in {'schema':'S05_GENERAL_PRIVATE_EXPLORATORY_1','scenario':plan['scenario'],
                    'scenario_name':request['scenario_name'],'run_name':work.name,'params':catalog['params'],
                    'profile':plan['profile'],'plan_sha256':plan['plan_sha256'],
                    'original_config_sha256':plan['archived_config_sha256'],
                    'official_active_pass':False,'real_time_qualified':False}.items()),'S05_GENERAL_SCOPE_MISMATCH')
    require(original.get('schema')=='S05_GENERAL_RESULT_1' and original.get('status')=='EXPLORATORY_COMPLETE'
            and original.get('errors')==[] and original.get('scenario')==plan['scenario']
            and original.get('scenario_name')==request['scenario_name'] and original.get('run_name')==work.name
            and original.get('plan_sha256')==plan['plan_sha256'] and original.get('observation_mode')==request['scope']['mode'],
            'S05_GENERAL_RESULT_IDENTITY_OR_STATUS')
    for key in ('native_started','discovery_trusted','native_evidence_closed','postrun_ports_clear','requested_observations_complete'):
        require(original.get(key) is True,'S05_GENERAL_EVIDENCE_NOT_VERIFIED:'+key)
    require(original.get('official_active_pass') is False and original.get('real_time_qualified') is False
            and original.get('runner_returncode')==0 and original.get('postrun_foreign_processes')==[]
            and original.get('tcp_owner',{}).get('status')=='OWNED_LOOPBACK_TCP_ESTABLISHED','S05_GENERAL_AUTHORITY_OR_OWNERSHIP_MISMATCH')
    close=original.get('closeout',{})
    require(close.get('status')=='CLEAN' and close.get('ports_clear') is True and close.get('remaining_pids')==[]
            and close.get('residual_pids_before_closeout')==[],'S05_GENERAL_CLOSEOUT_NOT_CLEAN')
    control=read_json(evidence/'controller_result.json')
    require(control==original.get('control') and control.get('scenario')==plan['scenario']
            and control.get('plan_sha256')==plan['plan_sha256'] and control.get('complete_observation') is True
            and source['general'].requested_observations_ok(control,source['general']._features(plan)),
            'S05_SELECTED_OPERATIONS_NOT_VERIFIED')
    from s05_dag_oracle import build_phase_catalog
    _,oracle=build_phase_catalog(source['s05'],plan,catalog)
    require(read_json(evidence/'dag_observation_oracle.json')==oracle,'S05_DAG_ORACLE_MISMATCH')
    generator_versions=verify_generator_metadata(read_json(evidence/'generated_scenario_info.json'),
                                                 source['s05'].verify(plan['scenario']))
    runs=list((work/'native_runs').iterdir())
    require(len(runs)==1 and runs[0].is_dir() and runs[0].resolve(strict=True)==runs[0],'S05_NATIVE_RUN_NOT_UNIQUE')
    run=runs[0]
    require(original.get('native_run')==str(run) and re.fullmatch(r'[0-9]{8}_[0-9]{6}(?:_[1-9][0-9]*)?_'+re.escape(plan['scenario'])+'_'+plan['profile']+'_GENERAL',run.name,re.ASCII),
            'S05_NATIVE_RUN_NOT_ATTRIBUTED')
    # Reuse the exact original sealed native output audit, not a rewritten path
    # or an inferred summary. Import the pinned historical diagnostic module.
    import importlib.util
    from validate_s05_binary import validate
    diag=SOURCE/'diagnostic_sources/s05_extreme.py'
    require(digest(diag)==source['assets'].DIAGNOSTIC_PINS[diag.name],'S05_DIAGNOSTIC_PIN_MISMATCH')
    spec=importlib.util.spec_from_file_location('s06_pinned_native_output_audit',diag)
    auditor=importlib.util.module_from_spec(spec);spec.loader.exec_module(auditor)
    from s05_debug_idle_adapter import checked_source,DEBUG_APPEND,verify_prepared
    _,config=checked_source(plan['scenario'],plan['profile'])
    derived=evidence/'setup/configuration_debug_idle.marte'
    require(derived.read_bytes()==config+DEBUG_APPEND and digest(derived)==scope['derived_config_sha256'],'S05_DERIVED_CONFIGURATION_MISMATCH')
    verify_prepared(plan['scenario'],plan['profile'],str(evidence/'setup'))
    checked_run,static=auditor.native_outputs(work,derived,dict(validate=validate,scenario=plan['scenario']))
    require(checked_run==run and static==read_json(evidence/'validation_original.json')==original.get('scientific_validation')
            and static.get('FUNCTIONAL_BINARY_STATUS')=='PASS','S05_ORIGINAL_BINARY_NOT_VERIFIED')
    if plan['force_values']:
        from s05_binary_dag import validate_dynamic
        journal=read_json(evidence/'force_counter_journal.json')
        binary=run/'s05_output.bin'; pin=rows[binary.relative_to(work).as_posix()]
        dynamic=validate_dynamic(source['s05'],plan,catalog,binary,static,journal,control,pin)
        require(dynamic==read_json(evidence/'validation_dynamic.json')==original.get('dynamic_scientific_validation')
                and dynamic.get('DYNAMIC_SEMANTIC_BINARY_STATUS') in ('PASS','PASS_BOUNDED_TRANSITIONS')
                and dynamic.get('rt_qualified') is False and dynamic.get('official_active_pass') is False,
                'S05_DYNAMIC_SEMANTIC_NOT_VERIFIED')
        semantic=dynamic['DYNAMIC_SEMANTIC_BINARY_STATUS']
    else:
        require(static.get('SEMANTIC_BINARY_STATUS')=='PASS' and not (evidence/'validation_dynamic.json').exists(),
                'S05_UNFORCED_STATIC_SEMANTIC_NOT_VERIFIED')
        dynamic=None; semantic='NOT_APPLICABLE_NO_FORCE'
    require(original.get('dynamic_semantic_status')==semantic,'S05_SEMANTIC_STATUS_MISMATCH')
    shutdown=runtime_shutdown(run,request['scope']['native_s'],plan['scenario']+'_'+plan['profile']+'_GENERAL')
    require(rows==sealed_members(work),'S05_GENERAL_EVIDENCE_CHANGED_DURING_REASSESSMENT')
    return dict(s06_classification='FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if shutdown=='KNOWN_ANOMALY' else 'FUNCTIONAL_PASS_SEMANTIC_EXPLORATORY',
                official_s05_verdict='NOT_ISSUED_EXPLORATORY',known_shutdown_anomaly=shutdown=='KNOWN_ANOMALY',
                generator_python_versions=generator_versions,
                assessed=dict(schema='S06_SEMANTIC_REASSESSMENT_1',scenario=plan['scenario'],plan_sha256=plan['plan_sha256'],
                      original=static,dynamic=dynamic,dynamic_semantic_status=semantic,shutdown_status=shutdown,
                      original_native_run=str(run),rt_qualified=False,official_active_pass=False))


def manifest_campaign(folder):
    entries = []
    for item in sorted(folder.rglob('*')):
        require(not item.is_symlink(), 'CAMPAIGN_SYMLINK_FORBIDDEN')
        if item.is_file():
            rel = item.relative_to(folder).as_posix()
            require(rel != 'manifest.sha256', 'DUPLICATE_CAMPAIGN_MANIFEST')
            entries.append(f'{digest(item)}  {rel}\n')
    manifest = folder / 'manifest.sha256'
    with manifest.open('x', encoding='ascii') as dest:
        dest.writelines(entries)
    for row in manifest.read_text(encoding='ascii').splitlines():
        sha, rel = row.split('  ', 1)
        require(digest(folder / rel) == sha, 'CAMPAIGN_MANIFEST_RECHECK_FAILED')
    return digest(manifest)


def verify_native_host_environment():
    require(sys.platform=='linux' and platform.machine()=='x86_64','NATIVE_HOST_MUST_BE_LINUX_X86_64')
    from s05_student_runtime import BLOCKED_ENV
    for key in BLOCKED_ENV:
        require(not os.environ.get(key),'INHERITED_RUNTIME_OVERRIDE:'+key)


def verify_host_prerequisites():
    """Read-only basic host admission; not a native loader or performance test."""
    verify_package()
    load_source()
    verify_native_host_environment()
    release=platform.freedesktop_os_release()
    require(release.get('ID')=='ubuntu' and release.get('VERSION_ID')=='22.04' and os.geteuid()!=0,'UBUNTU_22_04_NORMAL_USER_REQUIRED')
    require(sys.version_info >= (3, 10), 'PYTHON_3_10_OR_NEWER_REQUIRED')
    for name in ('bash', 'python3', 'timeout', 'tee', 'sha256sum', 'cut', 'sed',
                 'head', 'grep', 'date', 'dirname', 'cat', 'env', 'sleep',
                 'mkdir', 'cp', 'rm', 'stat'):
        require(shutil.which(name) is not None, 'MISSING_HOST_TOOL:' + name)
    for name in ('/proc/self/stat', '/proc/net/tcp', '/proc/net/udp'):
        require(os.access(name, os.R_OK), 'UNREADABLE_LINUX_PROC_ENTRY:' + name)
    require(os.path.isfile('/lib64/ld-linux-x86-64.so.2'), 'MISSING_X86_64_ELF_INTERPRETER')
    for path in (SOURCE, SOURCE / 'suite/common', SOURCE / 'suite/scenarios/S05_academic/scenarios'):
        require(os.access(path, os.R_OK | os.W_OK | os.X_OK), 'PACKAGE_STATE_PATH_NOT_WRITABLE:' + str(path))
    for path in (SOURCE / 'suite/launcher').glob('*.sh'):
        require(os.access(path, os.R_OK | os.X_OK), 'LAUNCHER_NOT_EXECUTABLE:' + path.name)
    app = SOURCE / 'suite/runtime/MARTe2/Build/x86-linux/App/MARTeApp.ex'
    require(os.access(app, os.R_OK | os.X_OK), 'MARTe_APP_NOT_EXECUTABLE')
    print('S06_ACTIVE_HOST_PREREQUISITES=PASS_BASIC_READ_ONLY')
    print('S06_ACTIVE_NATIVE_LOADER_AND_SECOND_HOST_QUALIFICATION=NOT_TESTED')
    print('S06_ACTIVE_NATIVE_EXECUTED=NO')
    return 0

def show_captured_run(child, index, count, display_mode, authenticated):
    """Best-effort stdout replay, never an acceptance or safety input."""
    try:
        presentation.render_run(child, index, count, display_mode,
                                authenticated=authenticated)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        print('S06_ACTIVE_DISPLAY_WARNING=' + type(exc).__name__ + ':' + str(exc),
              file=sys.stderr, flush=True)


def show_campaign_summary(folder, status, count, completed, official_passes,
                          anomalies, abort_reason, classification):
    try:
        presentation.render_summary(folder, status, count, completed,
                                    official_passes, anomalies, abort_reason,
                                    classification)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        print('S06_ACTIVE_DISPLAY_WARNING=' + type(exc).__name__ + ':' + str(exc),
              file=sys.stderr, flush=True)



def execute(source,plan_path,requested,purpose,count,confirmation,display_mode='FULL'):
    require(os.environ.get('S06_ACTIVE_NATIVE_GO')=='YES' and confirmation==APPROVAL,
            'NATIVE_ACTIVE_REQUIRES_SEPARATE_HUMAN_GO')
    require(display_mode in presentation.MODES,'UNSUPPORTED_DISPLAY_MODE')
    require(run_count(purpose,count if purpose=='AD_HOC_TEST' else None)==count,'CAMPAIGN_COUNT_MISMATCH')
    verify_native_host_environment()
    source['assets']._require_local_terminal()
    root=registered_root(source)
    require(root.resolve(strict=True)==root,'UNSAFE_S05_RESULTS_ROOT')
    os.umask(0o077)
    ns,lockfd=namespace_and_lock(root)
    try:
        cid='S06_ACTIVE_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+secrets.token_hex(4)
        folder=ns/cid;folder.mkdir(mode=0o700)
        print('S06_ACTIVE_CAMPAIGN_DIR='+str(folder),flush=True)
        new_json(folder,'campaign.json',dict(requested=count,purpose=purpose,**requested,human_acceptance='NO'))
        completed=known=0; abort=None
        for index in range(1,count+1):
            child=folder/f'run_{index:03d}';child.mkdir(mode=0o700)
            try:
                fresh=preflight(source,plan_path,requested['scenario_name'])
                require(fresh==requested,'S05_IDENTITY_CHANGED_BETWEEN_RUNS')
                plan,catalog=checked_plan(source,plan_path)
                require(plan['plan_sha256']==requested['plan_sha256'],'CONFIRMED_PLAN_CHANGED')
                before=snapshot(root)
                approval=dict(confirmation=confirmation,plan_sha256=requested['plan_sha256'],campaign=cid,index=index,count=count)
                print(f'\n============ RUN {index}/{count} ============',flush=True)
                result=source['launch'](source['s05'],root,plan,catalog,fresh['scope'],prepare_only=False,
                      display_mode='concise' if display_mode=='CONCISE' else 'verbose',scenario_name=fresh['scenario_name'],campaign_approval=approval)
                new_json(child,'original_launcher_report.json',result)
                work=verify_delta(root,before,snapshot(root),result,source,fresh)
                if (work/'evidence/evidence.sha256').is_file():
                    hashes=capture_run(work,child)
                    new_json(child,'original_file_sha256.json',hashes)
                checked=evaluate_closeout(source,work,result,fresh,plan,catalog,approval)
                versions=checked['generator_python_versions']
                if versions['generated'] != versions['archived']:
                    print('S06_GENERATOR_PYTHON_PROVENANCE=ARCHIVED:'+versions['archived']+
                          ';GENERATED:'+versions['generated']+';SCIENTIFIC_METADATA_MATCH=YES',flush=True)
                new_json(child,'authenticated_active_verdict.json',checked['assessed'])
                new_json(child,'s06_functional_classification.json',dict(classification=checked['s06_classification'],
                    official_s05_verdict=checked['official_s05_verdict'],known_shutdown_anomaly=checked['known_shutdown_anomaly'],
                    measurement_eligibility='NO',native_session_qualification='NOT_CLAIMED',
                    recovery_policy='NO_AUTOMATIC_RETRY_OR_REPAIR',rt_qualified=False,official_active_pass=False))
                completed+=1;known+=checked['known_shutdown_anomaly']
                print(f'S06_ACTIVE_RUN={index}/{count} CLASSIFICATION='+checked['s06_classification']+' OFFICIAL_ACTIVE_PASS=NO',flush=True)
                show_captured_run(child,index,count,display_mode,authenticated=True)
            except (Stop,OSError,ValueError,KeyError,TypeError,RuntimeError,ImportError,KeyboardInterrupt) as exc:
                abort=f'RUN_{index}:{type(exc).__name__}:{exc}'
                new_json(child,'abort.json',dict(reason=abort,auto_retry=False,auto_cleanup=False))
                print('S06_ACTIVE_ABORT='+abort,file=sys.stderr,flush=True)
                show_captured_run(child,index,count,display_mode,authenticated=False)
                break
        status='COMPLETED' if abort is None and completed==count else 'ABORTED'
        classification=('INCOMPLETE' if status=='ABORTED' else 'FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if known else 'FUNCTIONAL_PASS_SEMANTIC_EXPLORATORY')
        new_json(folder,'final_summary.json',dict(schema=SCHEMA,status=status,requested=count,authenticated_passes=0,
                functional_accepted_runs=completed,official_s05_passes=0,known_shutdown_anomalies=known,
                abort_reason=abort,scientific_campaign_status=classification,official_s05_campaign_status='NOT_PASS',
                force_unforce_policy=requested['force_scope'],measurement_eligibility='NO',human_acceptance='NO',
                rt_qualified=False,official_active_pass=False))
        manifest=manifest_campaign(folder)
        show_campaign_summary(folder,status,count,completed,0,known,abort,classification)
        print('S06_ACTIVE_ORCHESTRATION='+status)
        print(f'S06_ACTIVE_RUNS_FUNCTIONALLY_ACCEPTED={completed}/{count}')
        print(f'S06_ACTIVE_RUNS_OFFICIALLY_PASSED=0/{count}')
        print('S06_ACTIVE_KNOWN_SHUTDOWN_ANOMALIES='+str(known))
        print('S06_ACTIVE_FUNCTIONAL_CLASSIFICATION='+classification)
        print('S06_ACTIVE_MANIFEST_SHA256='+manifest)
        print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO; MEASUREMENT_ELIGIBILITY=NO')
        return 0 if status=='COMPLETED' else 20
    finally:
        os.close(lockfd)


def workflow(plan_file, purpose, runs=None, execute_requested=False, confirmation=None, display_mode='FULL', label=None, prepare_only=False):
    try:
        count = run_count(purpose, runs)
        require(display_mode in presentation.MODES, 'UNSUPPORTED_DISPLAY_MODE')
        source = load_source()
        pre = preflight(source, Path(plan_file),label)
        print('S06_ACTIVE_PREFLIGHT=PASS')
        print('S06_ACTIVE_SCENARIO=' + pre['scenario'])
        print('S06_ACTIVE_PROFILE=' + pre['profile'])
        print('S06_ACTIVE_FREQUENCY_HZ=' + str(pre['frequency_hz']))
        print('S06_ACTIVE_DURATION_SECONDS=' + str(pre['duration_seconds']))
        print('S06_ACTIVE_PURPOSE=' + purpose)
        print('S06_ACTIVE_SERIAL_RUNS=' + str(count))
        print('S06_ACTIVE_PLAN_SHA256=' + pre['plan_sha256'])
        print('S06_ACTIVE_FORCE_SCOPE=' + pre['force_scope'])
        print('S06_ACTIVE_TIMING_STATUS=NOT_QUALIFIED')
        print('S06_ACTIVE_SCENARIO_NAME='+pre['scenario_name'])
        print('S06_ACTIVE_NATIVE_WINDOW_SECONDS='+str(pre['scope']['native_s']))
        print('S06_ACTIVE_ACTIVE_WINDOW_SECONDS='+str(pre['scope']['active_s']))
        print('S06_ACTIVE_TCP_GAP_MS='+str(pre['scope']['budget']['command_gap_ms']))
        print('S06_ACTIVE_COUNTER_PROBES='+str(pre['scope']['counter_probe_count']))
        print('RT_QUALIFIED=NO; OFFICIAL_ACTIVE_PASS=NO')
        if prepare_only:
            require(not execute_requested,'PREPARATION_IS_OFFLINE_ONLY')
            plan,catalog=checked_plan(source,Path(plan_file))
            return source['launch'](source['s05'],registered_root(source),plan,catalog,pre['scope'],
                prepare_only=True,display_mode='concise',scenario_name=pre['scenario_name'])
        if not execute_requested:
            print('S06_ACTIVE_NATIVE_EXECUTED=NO')
            print('S06_ACTIVE_STATUS=OFFLINE_PREVIEW_ONLY')
            return 0
        return execute(source, Path(plan_file), pre, purpose, count, confirmation,
                       display_mode=display_mode)
    except (Stop, OSError, ValueError, KeyError, TypeError, RuntimeError,
            ImportError) as exc:
        print('S06_ACTIVE_STATUS=BLOCKED', file=sys.stderr)
        print('S06_ACTIVE_REASON=' + str(exc), file=sys.stderr)
        return 20


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify package without native execution')
    parser.add_argument('--host-check', action='store_true', help='Read-only basic host prerequisites; no native execution')
    parser.add_argument('--plan-file', type=Path)
    parser.add_argument('--scenario-name',help='Verified descriptive archive name')
    parser.add_argument('--prepare-only',action='store_true',help='Materialize and validate one private request offline')
    parser.add_argument('--purpose', choices=PURPOSES, default='DEVELOPMENT')
    parser.add_argument('--runs', type=int)
    parser.add_argument('--execute', action='store_true',
                        help='Requires separate native authorization and literal approval')
    parser.add_argument('--confirmed', help='Literal interactive campaign authority phrase')
    parser.add_argument('--display', choices=presentation.MODES, default='FULL',
                        help='Read-only log display: FULL (default), CONCISE, VERBOSE')
    options = parser.parse_args(argv)
    if options.host_check:
        if options.check or options.execute or options.prepare_only or options.plan_file is not None or options.confirmed is not None:
            parser.error("--host-check is read-only and cannot be combined with execution or plan options")
        try:
            return verify_host_prerequisites()
        except (Stop, OSError, ValueError) as exc:
            print("S06_ACTIVE_HOST_PREREQUISITES=FAIL:" + str(exc), file=sys.stderr)
            return 20
    if options.check:
        require(not options.execute and not options.prepare_only and options.plan_file is None, 'CHECK_IS_READ_ONLY')
        try:
            seen = verify_package()
            print('S06_ACTIVE_PACKAGE_INTEGRITY=PASS')
            print('S06_ACTIVE_MANIFEST_ITEMS=' + str(seen))
            print('S06_ACTIVE_NATIVE_EXECUTED=NO')
            return 0
        except (Stop, OSError, ValueError) as exc:
            print('S06_ACTIVE_PACKAGE_INTEGRITY=FAIL:' + str(exc), file=sys.stderr)
            return 20
    if options.plan_file is None:
        parser.error('--plan-file required except with --check')
    return workflow(options.plan_file, options.purpose, options.runs,
                    options.execute, options.confirmed, options.display,options.scenario_name,options.prepare_only)


if __name__ == '__main__':
    sys.exit(main())
