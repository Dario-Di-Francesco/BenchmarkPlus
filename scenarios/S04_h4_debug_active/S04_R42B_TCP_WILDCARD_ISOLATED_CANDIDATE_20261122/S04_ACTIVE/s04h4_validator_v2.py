#!/usr/bin/env python3
"""S04-H4 V2.1: profile-aware read-only validation of R0/R1/V2 DEBUG_IDLE campaigns.

Accepts an explicit local results-root (also extracted archive copies). Rebase recorded
absolute Ubuntu paths ONLY after checking they are lexically within the recorded
results root. Neither the input campaign nor any source file is modified.
No network, MARTe2 execution, real-time qualification or Human acceptance.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import sys

EXPECTED = ('Counter','Time','State1_Thread1_CycleTime','SentinelScalarA','SentinelScalarB','SentinelVector')
CSV_COLS = ('Counter','Time','CycleTime','SentinelScalarA','SentinelScalarB','SentinelVector0','SentinelVector1','SentinelVector2')
SENTINELS = (324508639,610839776,16909060,286397204,555885348)
RC = 14
FINAL = 'FUNCTIONAL_AND_SEMANTIC_PASS_TIMING_NOT_VALID'
ID_RE = re.compile(r'^S04H4_ORCH_R([01])_\d{8}T\d{6}Z_[0-9a-f]{8}$')
STANDALONE_RE = re.compile(r'^S04H4_STANDALONE_V2_\d{8}T\d{6}Z_[0-9a-f]{8}$')
NEW_STANDALONE_RE = re.compile(
    r'^S04_DEBUG_IDLE_\d{8}T\d{6}Z_([1-9][0-9]*)X([1-9][0-9]*)_'
    r'(MINIMAL|TEST|DIAGNOSTIC)_[0-9a-f]{8}$')
PROFILES = ('MINIMAL', 'TEST', 'DIAGNOSTIC')
EXPECTED_PROFILE_CONFIG_SHA256 = {
    'MINIMAL':'15acdebfcd9e63773a78e1adeaa50d2be725fc1753741247eab92665fbd66925',
    'TEST':'aeb9805d06a6d6e8d6645d26f9bef5a4a6659ceb581965e98d8876906aaa6f38',
    'DIAGNOSTIC':'98b234eb37e32757eb8f810cf6d73d6fc415946115ffa130ee24c5db2c734027',
}
MAN_LINE_RE = re.compile(r'^([0-9a-f]{64})  (.+)$')
BASIC_RUN_FILES = {'configuration.marte','command.txt','csv_export.txt','hashes.sha256',
 'launcher_summary.txt','protected_baseline_after.sha256','protected_baseline_before.sha256',
 'protected_baseline_invariance.txt','protected_successor_paths.txt','run.log','runner_summary.txt',
 's03_output.bin','s03_output.csv','s03h4_mode.txt','validation.txt','results.sha256'}

class Invalid(Exception): pass

def ensure(condition, reason):
    if not condition: raise Invalid(reason)

def regular(path, *, limit=5_000_000):
    """Use O_NOFOLLOW and fstat to reject symlinks and file races for one read."""
    try: fd=os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as e: raise Invalid('FILE_ACCESS:'+str(path.name)+':'+str(e)) from e
    try:
        st=os.fstat(fd)
        ensure(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=limit, 'NOT_REGULAR_OR_SIZE:'+path.name)
        b=bytearray()
        while len(b)<=limit:
            chunk=os.read(fd, 65536)
            if not chunk: break
            b.extend(chunk)
        ensure(len(b)<=limit, 'FILE_TOO_LARGE:'+path.name)
        end=os.fstat(fd)
        ensure((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
               (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns),
               'FILE_CHANGED_DURING_READ:'+path.name)
        return bytes(b)
    finally: os.close(fd)

def directory(p):
    ensure(p.is_dir() and not p.is_symlink(), 'INVALID_DIRECTORY:'+p.name)
    return p

def get_json(p):
    try: return json.loads(regular(p).decode('utf-8'))
    except (ValueError,UnicodeDecodeError) as e: raise Invalid('INVALID_JSON:'+p.name) from e

def get_text(p):
    try: return regular(p).decode('utf-8')
    except UnicodeDecodeError as e: raise Invalid('INVALID_UTF8:'+p.name) from e

def manifest_check(folder, manifest_name, expected):
    content=get_text(folder/manifest_name)
    entries={}
    for line in content.splitlines():
        m=MAN_LINE_RE.fullmatch(line)
        ensure(m is not None, 'MANIFEST_SYNTAX:'+manifest_name)
        digest,name=m.groups()
        parts=PurePosixPath(name).parts
        ensure(parts and all(x not in ('..','.','') for x in parts) and not name.startswith('/'),
               'MANIFEST_UNSAFE_PATH:'+name)
        ensure(name not in entries, 'MANIFEST_DUPLICATE:'+name)
        entries[name]=digest
    ensure(set(entries)==set(expected),'MANIFEST_SET_MISMATCH:'+manifest_name)
    for name,h in entries.items():
        target=folder.joinpath(*PurePosixPath(name).parts)
        actual=hashlib.sha256(regular(target)).hexdigest()
        ensure(actual==h, 'MANIFEST_DIGEST_MISMATCH:'+name)
    return len(entries)

def no_symlink_tree(folder):
    for current, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs+files:
            p=Path(current)/name
            ensure(not p.is_symlink(), 'SYMLINK_IN_EVIDENCE:'+str(p))

def status_lines(text):
    d={}
    for line in text.splitlines():
        if '=' in line and not line.startswith(('[', ' ')):
            k,v=line.split('=',1)
            if k.isupper() and k.replace('_','').isalnum(): d.setdefault(k,set()).add(v)
    return d

def status(d,key,value,where):
    ensure(d.get(key)=={str(value)}, 'STATUS_CONFLICT:'+where+':'+key+':'+repr(d.get(key)))

def rebase(recorded_path,recorded_root,local_root,profile,kind='RUN'):
    ensure(isinstance(recorded_path,str) and recorded_path.startswith('/'), 'NON_ABSOLUTE_'+kind)
    parts=PurePosixPath(recorded_path).parts
    ensure('..' not in parts and '.' not in parts and '\x00' not in recorded_path, 'UNSAFE_'+kind+'_PATH')
    base=PurePosixPath(recorded_root)
    try: suffix=PurePosixPath(recorded_path).relative_to(base)
    except ValueError as e: raise Invalid('FOREIGN_'+kind+'_PATH') from e
    ensure(len(suffix.parts)==1 and re.fullmatch(r'\d{8}_\d{6}_S03H4_'+re.escape(profile)+r'_launcher',suffix.name) is not None,
           'INVALID_'+kind+'_DIRECTORY_NAME')
    return directory(local_root/suffix.name)

def allowed_boundary_sample_count(observed, duration):
    # The H4 launcher stops after the nominal duration. One last 10-Hz
    # sample may have already been committed before the stop signal takes
    # effect. Never accept fewer than the nominal count or more than one
    # extra sample; the native per-run validator must also have passed.
    nominal = duration * 10
    return type(observed) is int and nominal <= observed <= nominal + 1


def binary_records(p, duration):
    b=regular(p)
    ensure(len(b)>=232 and (len(b)-232)%32==0,'BINARY_LENGTH_OR_ALIGNMENT')
    ensure(struct.unpack_from('<I',b,0)[0]==6,'BINARY_SIGNAL_COUNT')
    for i,(name,count) in enumerate(zip(EXPECTED,(1,1,1,1,1,3))):
        off=4+i*38
        ensure(b[off:off+2]==bytes.fromhex('0408'),'BINARY_TYPE:'+name)
        raw=b[off+2:off+34]
        ensure(raw.split(b'\x00',1)[0].decode('ascii')==name and
               raw[len(name):].strip(b'\x00')==b'', 'BINARY_SIGNAL_NAME:'+name)
        ensure(struct.unpack_from('<I',b,off+34)[0]==count,'BINARY_ELEMENTS:'+name)
    recs=list(struct.iter_unpack('<8I',b[232:]))
    ensure(allowed_boundary_sample_count(len(recs), duration),
           'BINARY_RECORD_COUNT_OUTSIDE_NOMINAL_PLUS_ONE_BOUNDARY')
    for i,r in enumerate(recs):
        ensure(r[0]==i+1,'BINARY_COUNTER:'+str(i))
        if i > 0:
            # S03 scientific parser accepts any nondecreasing logical Time sequence;
            # the first record is not required to start at zero.
            ensure(r[1] >= recs[i-1][1], 'BINARY_TIME_REGRESSION:'+str(i))
        ensure(r[3:]==SENTINELS,'BINARY_SENTINEL:'+str(i))
    ensure(any(r[2]!=0 for r in recs[2:]),'BINARY_CYCLE_TIME_UNOBSERVED')
    return recs,hashlib.sha256(b).hexdigest()

def csv_records(path, recs):
    b=regular(path)
    try:
        rows=list(csv.reader(io.StringIO(b.decode('ascii'),newline='')))
        ensure(tuple(rows[0])==CSV_COLS, 'CSV_SCHEMA')
        ensure(len(rows)==len(recs)+1,'CSV_ROW_COUNT')
        for i,(row,rec) in enumerate(zip(rows[1:],recs)):
            ensure(len(row)==8 and all(re.fullmatch(r'\d+',x) for x in row), 'CSV_VALUE_SYNTAX:'+str(i))
            ensure(tuple(map(int,row))==rec,'CSV_BINARY_MISMATCH:'+str(i))
    except (UnicodeDecodeError,IndexError) as e: raise Invalid('CSV_FORMAT') from e
    return hashlib.sha256(b).hexdigest()

def check_one(root, meta_root, run_entry, index, duration, profile, seen):
    inv=get_json(run_entry/'invocation.json')
    ensure(inv.get('index')==index,'INVOCATION_INDEX')
    ensure(inv.get('launcher_rc')==RC and inv.get('launcher_final_result')==FINAL and
           inv.get('run_directory_attributed') is True,'INVOCATION_STATUS')
    path=inv.get('run_directory')
    rd=rebase(path,meta_root,root,profile)
    ensure(rd.name not in seen,'DUPLICATE_RUN_DIRECTORY')
    seen.add(rd.name)
    ensure(get_text(run_entry/'launcher_rc.txt')=='14\n','LAUNCHER_RC_FILE')
    stdout=get_text(run_entry/'launcher_stdout.txt')
    ensure(get_text(run_entry/'launcher_stderr.txt')=='','UNEXPECTED_LAUNCHER_STDERR')
    sd=status_lines(stdout)
    for k,val in {'MODE':profile,'DEBUG_IDLE_STATUS':'PASS','FUNCTIONAL_STATUS':'PASS',
        'SEMANTIC_STATUS':'PASS','TIMING_STATUS':'NOT_VALID_PRIORITY_NOT_APPLIED',
        'MEASUREMENT_ELIGIBILITY':'NO','CSV_EXPORT_STATUS':'PASS',
        'DEPENDENCY_INTEGRITY_STATUS':'PASS','PROTECTED_BASELINE_INVARIANCE':'PASS',
        'FINAL_RESULT':FINAL,'FINAL_RC':RC,'RUN_DIR':path}.items():
        status(sd,k,val,'STDOUT')
    if 'DURATION' in sd: status(sd,'DURATION',duration,'STDOUT')
    statuses={}
    for fname in ('validation.txt','launcher_summary.txt'):
        statuses[fname]=status_lines(get_text(rd/fname))
    vd=statuses['validation.txt']; ld=statuses['launcher_summary.txt']
    for k,val in {'MODE':profile,'DEBUG_IDLE_STATUS':'PASS','FUNCTIONAL_STATUS':'PASS',
       'SEMANTIC_STATUS':'PASS','TIMING_STATUS':'NOT_VALID_PRIORITY_NOT_APPLIED',
       'MEASUREMENT_ELIGIBILITY':'NO','MODE_STATUS':'PASS','PROFILE_CONFIG_STATUS':'PASS',
       'PROFILE_RUNTIME_STATUS':'PASS','OBSERVABILITY_STATUS':'PASS',
       'BINARY_PARSER_BINARY_STATUS':'PASS','HASH_VERIFICATION_STATUS':'PASS'
       }.items(): status(vd,k,val,'VALIDATION')
    ensure(vd.get('VALIDATION_RESULT') in ({'PASS_CLEAN_SHUTDOWN'},
           {'PASS_KNOWN_SHUTDOWN_ANOMALY'}), 'SHUTDOWN_STATUS_UNEXPECTED')
    for k,val in {'SCENARIO':'S03H4','MODE':profile,'DURATION':duration,
        'RUN_DIR':path,'DEBUG_IDLE_STATUS':'PASS','FUNCTIONAL_STATUS':'PASS',
        'SEMANTIC_STATUS':'PASS','TIMING_STATUS':'NOT_VALID_PRIORITY_NOT_APPLIED',
        'PROTECTED_BASELINE_INVARIANCE':'PASS', 'FINAL_RC':RC}.items():
        if k=='FINAL_RC': continue  # H4 launcher summary does not print FINAL_RC.
        status(ld,k,val,'LAUNCHER_SUMMARY')
    mode=status_lines(get_text(rd/'s03h4_mode.txt'))
    status(mode,'SCENARIO','S03H4','MODE_FILE')
    status(mode,'MODE',profile,'MODE_FILE')
    status(mode,'SELECTED_CONFIG_SHA256',EXPECTED_PROFILE_CONFIG_SHA256[profile],'MODE_FILE')
    status(status_lines(get_text(rd/'protected_baseline_invariance.txt')),
           'PROTECTED_BASELINE_INVARIANCE','PASS','BASELINE')
    ensure(regular(rd/'protected_baseline_before.sha256')==
           regular(rd/'protected_baseline_after.sha256'), 'BASELINE_CHANGED')
    ensure(set(p.name for p in rd.iterdir())==BASIC_RUN_FILES,'RUN_FILE_SET_MISMATCH')
    manifest_check(rd,'results.sha256',BASIC_RUN_FILES-{'results.sha256','configuration.marte'})
    # hashes.sha256 includes external original-suite paths absent from exports;
    # independently check all entries under the recorded run directory, not external entries.
    hd={}
    for ln in get_text(rd/'hashes.sha256').splitlines():
        m=MAN_LINE_RE.fullmatch(ln)
        ensure(m is not None,'RUN_HASH_FORMAT')
        h,name=m.groups()
        ensure(name not in hd or hd[name]==h,'RUN_HASH_CONFLICT')
        hd[name]=h
        if name.startswith(path+'/'):
            rel=name[len(path)+1:]
            ensure('/' not in rel and rel in BASIC_RUN_FILES,'RUN_HASH_UNSAFE_PATH')
            ensure(hashlib.sha256(regular(rd/rel)).hexdigest()==h,'RUN_HASH_DIGEST:'+rel)
    ensure(path+'/configuration.marte' in hd, 'RUNTIME_CONFIGURATION_HASH_NOT_FOUND')
    records,bsha=binary_records(rd/'s03_output.bin',duration)
    # Bind all three native count assertions to the independently parsed
    # binary count, not to a guessed exact stop-time count. The binary/CSV,
    # run hashes, status and campaign manifests remain independently checked.
    for name in ('COMPLETE_SAMPLE_COUNT','BINARY_PARSER_COMPLETE_SAMPLE_COUNT',
                 'BINARY_PARSER_COUNTER_LAST'):
        status(vd,name,len(records),'VALIDATION')
    csha=csv_records(rd/'s03_output.csv',records)
    export=status_lines(get_text(rd/'csv_export.txt'))
    for k,val in {'BINARY_SHA256':bsha,'CSV_SHA256':csha,'CSV_RECORD_COUNT':len(records),
       'BINARY_PATH':path+'/s03_output.bin','CSV_PATH':path+'/s03_output.csv',
       'CSV_EXPORT_STATUS':'PASS'}.items():status(export,k,val,'CSV_EXPORT')
    log=get_text(rd/'run.log')
    ensure('Failed to change the thread priority' in log,
           'PRIORITY_WARNING_NOT_FOUND')
    # The S03-H4 native validator checks that DIAGNOSTIC emits six signal
    # observations per sample, while MINIMAL and TEST must not emit them.
    observed=len(re.findall(r'^\[Information - LoggerBroker\.cpp:[0-9]+\]: '
                            r'(Counter|Time|State1_Thread1_CycleTime|SentinelScalarA|SentinelScalarB|SentinelVector) '
                            r'\[[0-9]+:[0-9]+\]:',log,re.MULTILINE))
    ensure(observed==(6*len(records) if profile=='DIAGNOSTIC' else 0),
           'PROFILE_LOGGER_OBSERVABILITY_MISMATCH')
    return {'run_index':index,'run_name':rd.name,'samples':len(records),
            'binary_sha256':bsha,'csv_sha256':csha,'functional':'PASS',
            'semantic':'PASS','debug_idle':'PASS','profile':profile,'shutdown':next(iter(vd['VALIDATION_RESULT'])),
            'timing':'NOT_VALID_PRIORITY_NOT_APPLIED'}

def validate_campaign(results_root, campaign_id):
    root=directory(Path(results_root))
    ensure(re.fullmatch(r'[A-Za-z0-9._ -]+',root.name) is not None, 'RESULTS_ROOT_NAME')
    historical=ID_RE.fullmatch(campaign_id)
    standalone=STANDALONE_RE.fullmatch(campaign_id)
    new_standalone=NEW_STANDALONE_RE.fullmatch(campaign_id)
    ensure(historical is not None or standalone is not None or new_standalone is not None,
           'CAMPAIGN_ID_SYNTAX')
    version=historical.group(1) if historical else '2'
    ns_name=('.s04h4_orchestrator_r'+version) if historical else '.s04h4_standalone_v2'
    ns=directory(root/ns_name)
    camp=directory(ns/campaign_id)
    no_symlink_tree(camp)
    meta=get_json(camp/'campaign.json')
    summ=get_json(camp/'orchestration_summary.json')
    ensure(meta.get('campaign_id')==campaign_id,'CAMPAIGN_ID_MISMATCH')
    ensure(meta.get('scenario')=='S03H4' and meta.get('mode')=='DEBUG_IDLE' and
           meta.get('profile') in PROFILES,'CAMPAIGN_SCENARIO')
    stage={'0':'ORCHESTRATOR_ONLY_R0','1':'ORCH_AND_VALIDATOR_R1','2':'S04_H4_STANDALONE_V2'}[version]
    ensure(meta.get('stage')==stage,'CAMPAIGN_STAGE')
    ensure(meta.get('measurement_eligibility')=='NO','CAMPAIGN_MEASUREMENT_CLAIM')
    recorded_root=meta.get('results_root')
    ensure(isinstance(recorded_root,str) and recorded_root.startswith('/') and
           '..' not in PurePosixPath(recorded_root).parts, 'RECORDED_RESULTS_ROOT')
    ensure(isinstance(meta.get('suite_root'),str) and meta['suite_root'].startswith('/') and
           '..' not in PurePosixPath(meta['suite_root']).parts,'RECORDED_SUITE_ROOT')
    count=meta.get('count');duration=meta.get('duration_seconds')
    if new_standalone is not None:
        ensure(type(duration) is int and type(count) is int and
               (int(new_standalone.group(1)), int(new_standalone.group(2)),
                new_standalone.group(3)) == (duration, count, meta['profile']),
               'CAMPAIGN_NAME_METADATA_MISMATCH')
    if version == '2':
        ensure(meta.get('purpose') in ('DEVELOPMENT','ACCEPTANCE','AD_HOC_TEST'), 'PURPOSE_NOT_ATTESTED')
        if meta['purpose'] != 'AD_HOC_TEST':
            ensure((count,duration)==((3,8) if meta['purpose']=='DEVELOPMENT' else (10,8)),
                   'PURPOSE_PRESET_MISMATCH')
        ensure(type(count) is int and 1<=count<=100 and type(duration) is int and 5<=duration<=60,
               'RUN_SCOPE')
    else:
        ensure(meta.get('profile')=='MINIMAL' and type(count) is int and 1<=count<=3 and
               type(duration) is int and 1<=duration<=8,'LEGACY_RUN_SCOPE')
    ensure(summ.get('status')=='COMPLETED' and summ.get('abort_reason') is None and
           summ.get('requested')==count and summ.get('completed')==count,'CAMPAIGN_INCOMPLETE')
    ensure(summ.get('measurement_eligibility')=='NO','SUMMARY_MEASUREMENT_CLAIM')
    expected_names={'campaign.json','orchestration_summary.json','manifest.sha256'} | {
        'run_'+str(i).zfill(3) for i in range(1,count+1)}
    ensure(set(p.name for p in camp.iterdir())==expected_names,'CAMPAIGN_FILES_MISMATCH')
    manifest_expected={'campaign.json','orchestration_summary.json'}
    for i in range(1,count+1):
        run=directory(camp/('run_'+str(i).zfill(3)))
        ensure(set(p.name for p in run.iterdir())=={
          'invocation.json','launcher_rc.txt','launcher_stderr.txt','launcher_stdout.txt','tmp'},
          'INVOCATION_FILE_SET')
        directory(run/'tmp')
        ensure(not any((run/'tmp').iterdir()),'TEMP_NOT_EMPTY')
        manifest_expected.update({'run_'+str(i).zfill(3)+'/'+name for name in
             ('invocation.json','launcher_rc.txt','launcher_stderr.txt','launcher_stdout.txt')})
    checked=manifest_check(camp,'manifest.sha256',manifest_expected)
    seen=set();runs=[]
    for i in range(1,count+1):
        runs.append(check_one(root,recorded_root,camp/('run_'+str(i).zfill(3)),i,duration,meta['profile'],seen))
    return {'campaign_id':campaign_id,'campaign_status':'PASS_LOCAL_FUNCTIONAL_SEMANTIC_REPEATABILITY',
        'runs_requested':count,'runs_validated':len(runs),'profile':meta['profile'],'duration_seconds':duration,
        'total_samples':sum(x['samples'] for x in runs),'campaign_manifest_entries':checked,
        'run_results_manifests':'PASS','binary_csv_independent_crosscheck':'PASS',
        'debug_idle':'PASS','timing_valid':'NO','measurement_eligibility':'NO',
        'historical_human_acceptance':'NO','source_origin_independently_attested':'NO',
        'external_suite_hashes_reauthenticated_from_archive':'NO','runs':runs}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results-root',required=True)
    p.add_argument('--campaign',required=True,help='Campaign directory name under the registered namespace')
    p.add_argument('--json',action='store_true',help='Emit JSON instead of key/value summary')
    a=p.parse_args()
    try:
        report=validate_campaign(a.results_root,a.campaign)
        if a.json: print(json.dumps(report,indent=2,sort_keys=True))
        else:
            print('S04_H4_VALIDATOR=PASS')
            print('CAMPAIGN_ID='+report['campaign_id'])
            for run in report['runs']:
                print('RUN_'+str(run['run_index'])+'_VALIDATION=PASS SAMPLES='+str(run['samples']))
            print('RUNS_VALIDATED='+str(report['runs_validated'])+'/'+str(report['runs_requested']))
            print('CAMPAIGN_VALIDATION='+report['campaign_status'])
            print('TIMING_VALID=NO')
            print('MEASUREMENT_ELIGIBILITY=NO')
            print('HUMAN_ACCEPTANCE=NO')
        return 0
    except (Invalid,OSError,ValueError,UnicodeError,struct.error) as err:
        print('S04_H4_VALIDATOR=FAIL',file=sys.stderr)
        print('VALIDATOR_REASON='+str(err),file=sys.stderr)
        print('MEASUREMENT_ELIGIBILITY=NO',file=sys.stderr)
        return 22

if __name__=='__main__': sys.exit(main())
