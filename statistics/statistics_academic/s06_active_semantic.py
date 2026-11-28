"""SEMANTIC R1.2.0 admission. Reuse the frozen producer's read-only reassessment.
No native launcher, scientific validator, or statistical engine is duplicated.
"""
import csv
import io
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys

from . import s06_active_adapter as a
from .s06_adapter import S06Run, S06Campaign, extract_cycletime, TYPE_LAYOUT

SCHEMA = 'S06_SEMANTIC_CAMPAIGN_1'
VERDICT_SCHEMA = 'S06_SEMANTIC_REASSESSMENT_1'
LINEAGE = 'R1.2.0'

# Reuse the original isolated, SHA-pinned importer and audit guard. The only
# dynamic file import in evaluate_closeout is the pinned native-output auditor;
# load its authenticated source bytes rather than any ambient .pyc.
WORKER = a._PINNED_WORKER + r'''
import s05, s05_general_run as general, s05_student_names as names
import s05_student_runtime as assets, s06_active_engine as engine
from s05_active_runtime import read_plan
source = dict(s05=s05, general=general, names=names, assets=assets)
def pinned_spec(name, location, *args, **kwargs):
    if name == 's06_pinned_native_output_audit':
        if str(location) != code[name][0]: raise ValueError('AUDITOR_PATH_MISMATCH')
        return importlib.util.spec_from_loader(name, Pinned(), origin=code[name][0])
    raise ValueError('UNEXPECTED_DYNAMIC_FILE_IMPORT:' + name)
importlib.util.spec_from_file_location = pinned_spec
meta = request['meta']
results = []
for index, row in enumerate(request['runs'], 1):
    work = Path(row['work'])
    plan, catalog = read_plan(str(work/'evidence/plan.json'))
    model = s05.verify(plan['scenario'])
    scope = general.eligibility(s05, plan, catalog)
    label = engine.scenario_label(source, plan, meta['scenario_name'])
    names.validate_name(s05, work.name, model['params'])
    operations = {k:sorted('/'.join(x) for x in v) for k,v in general._features(plan).items()}
    expected = dict(schema=engine.SCHEMA, scenario=plan['scenario'], scenario_name=label,
        profile=plan['profile'], plan_sha256=plan['plan_sha256'], source_config_sha256=plan['archived_config_sha256'],
        duration_seconds=plan['duration_s'], frequency_hz=catalog['params']['FREQ'], params=catalog['params'],
        scope=scope, force_scope='S05_SEMANTIC_PRUDENTIAL_DAG', execution_mode='S05_GENERAL_PRIVATE_EXPLORATORY_1',
        operations=operations, measurement_eligibility='NO', native_executed=False,
        official_active_pass=False, real_time_qualified=False, requested=meta['requested'],
        purpose=meta['purpose'], human_acceptance='NO')
    if meta != expected: raise ValueError('SEMANTIC_CAMPAIGN_PLAN_MISMATCH')
    approval = dict(confirmation=engine.APPROVAL, plan_sha256=plan['plan_sha256'],
        campaign=request['campaign_id'], index=index, count=meta['requested'])
    # Original engine verifies the request, grant, native config, sealed evidence,
    # original static and dynamic validators, journal and exact shutdown markers.
    checked = engine.evaluate_closeout(source,work,row['launcher'],meta,plan,catalog,approval)
    results.append(dict(checked=checked,plan=plan,model=model,scope=scope,operations=operations))
if blocked: raise RuntimeError('OFFLINE_GUARD_ATTEMPT:' + ','.join(blocked))
print(json.dumps(results, allow_nan=False))
'''


def _evaluate(producer, pin, campaign, meta, captured):
    req = dict(root=str(producer), modules=pin['modules'], files=pin['files'],
               campaign_id=campaign.name, meta=meta,
               runs=[dict(work=str(work),launcher=launcher) for work,launcher in captured])
    result = subprocess.run([sys.executable,'-I','-S','-B','-c',WORKER],
        input=json.dumps(req), text=True, capture_output=True, cwd='/',
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'}, timeout=600)
    a.require(result.returncode == 0, 'SEMANTIC_REASSESSMENT_FAILED:'+result.stderr[-2200:])
    return json.loads(result.stdout)


def _capture(child, root, snapshots, directories):
    a.require({p.name for p in child.iterdir()} == {'original_launcher_report.json',
        'original_file_sha256.json','authenticated_active_verdict.json',
        's06_functional_classification.json','original_s05_evidence'}, 'SEMANTIC_RUN_CAPTURE_LAYOUT')
    launcher = a._json(child/'original_launcher_report.json',snapshots)
    work = a.physical(launcher['run_dir'])
    a.require(work.parent == root and not work.stat().st_mode & 0o077,
              'SEMANTIC_ORIGINAL_RUN_NOT_REGISTERED_OR_PRIVATE')
    copied = a._tree(child/'original_s05_evidence',directories,max_depth=4)
    hashes = a._json(child/'original_file_sha256.json',snapshots)
    original = {'request.json': a.physical(work/'request.json',directory=False)}
    for dirname in ('evidence','native_runs'):
        original.update({dirname+'/'+k:v for k,v in a._tree(work/dirname,directories,max_depth=3).items()})
    a.require(set(hashes)==set(original)==set(copied),'SEMANTIC_CAPTURE_COVERAGE_MISMATCH')
    manifest = 'evidence/evidence.sha256'
    rows = a._manifest(a._read(original[manifest],snapshots))
    a.require(set(rows)==set(original)-{manifest,'request.json'} and len(rows)<=500,
              'SEMANTIC_EVIDENCE_MANIFEST_COVERAGE')
    a.require(sum(original[n].stat().st_size for n in rows)<=256*1024*1024,'SEMANTIC_CAPTURE_SIZE_LIMIT')
    for name,p in original.items():
        h = hashes[name]
        a.require(isinstance(h,str) and a.SHA.fullmatch(h) and
            a.digest(a._read(p,snapshots))==h==a.digest(a._read(copied[name],snapshots)) and
            (name not in rows or rows[name]==h),'SEMANTIC_CAPTURE_HASH_MISMATCH:'+name)
    verdict = a._json(child/'authenticated_active_verdict.json',snapshots)
    a.require(verdict.get('schema')==VERDICT_SCHEMA,'SEMANTIC_REASSESSMENT_SCHEMA_MISMATCH')
    # Native manifest coverage is independently checked as well as replayed by S05.
    native = a.physical(verdict['original_native_run'])
    a.require(native.parent==work/'native_runs','SEMANTIC_NATIVE_RUN_PATH_MISMATCH')
    native_files=a._tree(native,directories)
    native_rows=a._manifest(a._read(native/'results.sha256',snapshots))
    # Original runner excludes configuration.marte; the enclosing evidence seal
    # covers it and evaluate_closeout verifies its exact original RUN_DIR bytes.
    a.require(set(native_rows)==set(native_files)-{'results.sha256','configuration.marte'},'SEMANTIC_NATIVE_MANIFEST_COVERAGE')
    for n,h in native_rows.items():
        a.require(a.digest(a._read(native_files[n],snapshots))==h,'SEMANTIC_NATIVE_HASH_MISMATCH:'+n)
    return work,launcher


def _resources(work, result, snapshots, native_s):
    ev=work/'evidence'
    names=('resource_samples.jsonl','resource_samples.csv','resource_summary.json')
    present=[n for n in names if (ev/n).is_file()]
    out=dict(status='UNAVAILABLE' if not present else 'INCOMPLETE',present_files=present,
        cap_s=90,planned_native_window_s=native_s,whole_native_window_coverage='NOT_ESTABLISHED',
        minimum_unsampled_vs_planned_native_s=max(0,native_s-90), sampled_span_s=None,
        warning='Sampler-relative timestamps; no exact alignment to native start/end; no extrapolation.')
    if len(present)!=3: return out
    try:
        summary=a._json(ev/names[2],snapshots)
        rows=[json.loads(x) for x in a._read(ev/names[0],snapshots).decode('utf-8').splitlines()]
        tab=list(csv.DictReader(io.StringIO(a._read(ev/names[1],snapshots).decode('utf-8'))))
        if not (summary.get('schema')=='S05_DIAG65_RESOURCES_V1' and summary==result.get('resources') and
            result.get('resource_sampling_cap_s')==90 and summary.get('max_duration_s')==90 and
            len(rows)==len(tab)==summary.get('sample_count') and rows):
            return out
        ts=[r['elapsed_s'] for r in rows]; mono=[r['monotonic_s'] for r in rows]
        if not (all(type(t) in (int,float) and math.isfinite(t) and t>=0 for t in ts+mono) and
            all(x<y for x,y in zip(mono,mono[1:])) and all(x<=y for x,y in zip(ts,ts[1:])) and
            all(float(t['elapsed_s'])==r['elapsed_s'] and t['utc']==r['utc'] for r,t in zip(rows,tab)) and
            ts[-1]==summary['elapsed_s']): return out
        span=ts[-1]-ts[0]
        # Sampled CPU intervals are measured only in the sampler's own clock.
        # Do not claim native-aligned coverage or interpolate missing values.
        intervals=list(zip(rows,rows[1:]))
        def metric_coverage(valid):
            covered=[]; missing=[]
            for first,last in intervals:
                bounds=[first['elapsed_s'],last['elapsed_s']]
                (covered if valid(last) else missing).append(bounds)
            return dict(covered_s=sum(y-x for x,y in covered),missing_sampler_intervals=missing)
        group=metric_coverage(lambda row: row.get('process_cpu_interval_complete') is True and row.get('observed_group_cpu_percent') is not None)
        host=metric_coverage(lambda row: row.get('host_cpu_percent') is not None)
        out.update(status='SAMPLED_PARTIAL_NATIVE_WINDOW',sample_count=len(rows),
            first_sampler_elapsed_s=ts[0],last_sampler_elapsed_s=ts[-1],sampled_span_s=span,
            minimum_unsampled_vs_planned_native_s=max(0,native_s-min(span,90)),
            sampler_summary=summary,missing_interval_alignment='UNKNOWN',
            complete_group_cpu_coverage=group,host_cpu_coverage=host,
            samples_with_warnings=sum(bool(r.get('warnings')) for r in rows))
    except (ValueError,KeyError,TypeError,AttributeError):
        out['status']='UNVERIFIED_RESOURCE_METADATA'
    return out


def _udp(control,scope,work,snapshots):
    mode=scope['mode']; key='continuous_udp' if mode=='SEQUENTIAL_PHASES' else 'simultaneous_udp'
    evidence=control.get(key)
    out=dict(mode=mode,loss_free_claimed=False,controller_record=evidence,
        coverage_scope='RECORDED_CONTROLLER_EVIDENCE_NOT_INDEPENDENT_UDP_REPLAY')
    # In sequential mode the raw log has one line per received datagram, not
    # one per signal, and is not the mirrored console. Simultaneous frame count
    # is the receiver total, not the sum of per-signal observation counts.
    path=work/'evidence/udp_received.jsonl'
    if mode=='SEQUENTIAL_PHASES' and path.is_file():
        raw=a._read(path,snapshots); lines=raw.splitlines(); count=len(lines)
        out.update(raw_datagram_rows=count,reported_receiver_frames=evidence.get('frames_received') if isinstance(evidence,dict) else None)
        malformed=0
        for line in lines:
            try:
                row=json.loads(line)
                if not (isinstance(row,dict) and isinstance(row['phase'],str) and isinstance(row['state'],str) and
                        isinstance(row['sender'],list) and len(row['sender'])==2 and
                        type(row['receive_offset_s']) in (int,float) and math.isfinite(row['receive_offset_s']) and row['receive_offset_s']>=0 and
                        isinstance(row['packet_hex'],str) and re.fullmatch(r'(?:[0-9a-fA-F]{2})*',row['packet_hex'])):
                    malformed+=1
            except (ValueError,KeyError,TypeError): malformed+=1
        out['malformed_datagram_rows']=malformed
        out['raw_count_agreement']='YES' if not malformed and count==out['reported_receiver_frames'] else 'NO_OR_UNAVAILABLE'
    elif mode=='SIMULTANEOUS_DISJOINT' and isinstance(evidence,dict):
        out['reported_receiver_frames']=evidence.get('frames')
    else:
        out['reported_receiver_frames']=None
    return out


def _detail(work, launcher, check, index, classification, raw, writer, snapshots):
    plan,scope,model=check['plan'],check['scope'],check['model']
    verdict=check['checked']['assessed']; static=verdict['original']; dynamic=verdict['dynamic']
    ev=work/'evidence'; control=a._json(ev/'controller_result.json',snapshots)
    original=a._json(ev/'result.json',snapshots)
    oracle=a._json(ev/'dag_observation_oracle.json',snapshots)
    journal=a._json(ev/'force_counter_journal.json',snapshots) if plan['force_values'] else None
    a.require(journal is not None or not (ev/'force_counter_journal.json').exists(),'UNEXPECTED_NO_FORCE_JOURNAL')
    propagated=[n for n,v in oracle['signals'].items() if not v['directly_forced'] and v['expected_while_forced']!=v['baseline']]
    # Reuse the established timeline decoder; no legacy plateau or phase is fabricated.
    timeline=a._timeline(raw,writer,dict(force_phases={n:{} for n in plan['force_values']},propagated_signals=propagated),plan)
    record=struct.Struct('<'+''.join(TYPE_LAYOUT[k][1] for _,k in writer))
    # Time column is reported as raw uint32 increments, not converted to a physical duration.
    times=[r[1] for r in record.iter_unpack(raw[4+38*len(writer):])]
    span=sum((y-x)%(2**32) for x,y in zip(times,times[1:]))
    selected=sorted({row['source']+'/'+row['signal'] for row in plan['selected']})
    udp=_udp(control,scope,work,snapshots)
    observed={k:[] for k in check['operations']}
    for op in ('trace','monitor'):
        rec=udp['controller_record'] or {}
        if scope['mode']=='SEQUENTIAL_PHASES':
            observed[op]=sorted('/'.join(v) for v in rec.get('phases',{}).get(op.upper(),{}).get('seen',[]))
        else:
            observed[op]=sorted({v['source']+'/'+v['signal'] for v in rec.get('signals',[]) if v.get('operation')==op.upper() and v.get('frames',0)>0})
    observed['value']=[n for n in check['operations']['value'] if n.split('/')[-1] in control.get('baseline_observed',{})]
    observed['force']=[n for n in check['operations']['force'] if control.get('force_targets',{}).get(n.split('/')[-1],{}).get('force_value_matches') is True]
    return dict(index=index,original_run=verdict['original_native_run'],original_work=str(work),
        classification=classification,plan=plan,scope=scope,requested_operations=check['operations'],
        observed_operations=observed,controller=control,verdict=verdict,
        controller_scope='RECORDED_S05_EXPLORATORY_OBSERVATIONS_REASSESSED',timeline=timeline,
        semantic=dict(nominal_duration_s=model['params']['DURATION'],planned_active_window_s=scope['active_s'],
            planned_native_window_s=scope['native_s'],controller_elapsed_s=control.get('elapsed_s'),
            observed_records=len(times),recorded_signals=len(writer),selected_signals=selected,
            recorded_signal_identities=[s['source']+'/'+s['name'] for s in model['writer_signals']],
            counter_first=timeline['counter'][0],counter_last=timeline['counter'][-1],
            raw_time_first=times[0],raw_time_last=times[-1],raw_time_delta_sum=span,
            exposure_basis='OBSERVED_COMPLETE_RECORDS_AND_RAW_TIME; PHYSICAL_DURATION_NOT_ESTABLISHED',
            counter_probe_count_planned=scope['counter_probe_count'],pacing_s=scope['gap_s'],
            counter_journal=journal,dag_oracle=oracle,propagated_signals=propagated,
            propagated_non_selected=[n for n in propagated if not oracle['signals'][n]['selected']],
            propagation_basis='AUTHENTICATED_DAG_STABLE_ALL_FORCE_BOUNDED_DYNAMIC_VALIDATION' if dynamic else 'NOT_APPLICABLE_NO_FORCE',
            udp=udp,resources=_resources(work,original,snapshots,scope['native_s']),
            force_requested=len(plan['force_values']),force_acknowledged=control.get('force_ack_count'),
            force_observed=control.get('force_observed_count'),unforce_acknowledged=control.get('unforce_ack_count'),
            restored=control.get('restored_count')))


def load_semantic(producer,campaign,root,pin,snapshots,directories):
    manifest_sha=a._seal(campaign,'manifest.sha256',snapshots,directories,max_depth=6)
    meta,final=a._json(campaign/'campaign.json',snapshots),a._json(campaign/'final_summary.json',snapshots)
    a.require(meta.get('schema')==final.get('schema')==SCHEMA,'SEMANTIC_CAMPAIGN_SCHEMA_MISMATCH')
    count=meta['requested'];purpose=meta['purpose']
    a.require(type(count) is int and ((purpose=='DEVELOPMENT' and count==3) or (purpose=='ACCEPTANCE' and count==10) or (purpose=='AD_HOC_TEST' and 1<=count<=10)),'PURPOSE_COUNT_MISMATCH')
    a.require(final.get('status')=='COMPLETED' and final.get('abort_reason') is None,'SEMANTIC_CAMPAIGN_INCOMPLETE_NO_POOL:'+str(final.get('abort_reason')))
    a.require(re.fullmatch(r'S05_[0-9a-f]{12}',meta['scenario']) and meta['profile'] in ('MINIMAL','TEST') and a.SHA.fullmatch(meta['plan_sha256']),'SEMANTIC_CAMPAIGN_IDENTITY')
    children=[campaign/f'run_{i:03d}' for i in range(1,count+1)]
    a.require({p.name for p in campaign.iterdir()}=={'campaign.json','final_summary.json','manifest.sha256',*(p.name for p in children)},'SEMANTIC_CAMPAIGN_LAYOUT')
    scenario=producer/a.S05_REL/'scenarios'/meta['scenario']
    a._seal(scenario,'SHA256SUMS.txt',snapshots,directories)
    label=meta['scenario_name']; a.require(re.fullmatch(r'[A-Za-z0-9_-]+',label),'SEMANTIC_SCENARIO_LABEL_INVALID')
    alias=producer/a.S05_REL/'student_scenarios'/label
    if alias.exists() or alias.is_symlink(): a._seal(alias,'SHA256SUMS.txt',snapshots,directories)
    captured=[_capture(p,root,snapshots,directories) for p in children]
    a.require(len({w for w,_ in captured})==count,'SEMANTIC_DUPLICATE_RUN')
    checked=_evaluate(producer,pin,campaign,meta,captured)
    a.require(len(checked)==count,'SEMANTIC_REASSESSMENT_COUNT')
    model=checked[0]['model'];writer=[(x['name'],x['type']) for x in model['writer_signals']]
    runs=[];details=[]
    for i,(child,(work,launcher),check) in enumerate(zip(children,captured,checked),1):
        a.require(check['model']==model,'SEMANTIC_MODEL_CHANGED')
        assessment=check['checked']; verdict=assessment['assessed']
        a.require(a._same_json(verdict,a._json(child/'authenticated_active_verdict.json',snapshots)), 'SEMANTIC_VERDICT_MISMATCH')
        cls=dict(classification=assessment['s06_classification'],official_s05_verdict=assessment['official_s05_verdict'],known_shutdown_anomaly=assessment['known_shutdown_anomaly'],measurement_eligibility='NO',native_session_qualification='NOT_CLAIMED',recovery_policy='NO_AUTOMATIC_RETRY_OR_REPAIR',rt_qualified=False,official_active_pass=False)
        a.require(a._same_json(cls,a._json(child/'s06_functional_classification.json',snapshots)), 'SEMANTIC_CLASSIFICATION_MISMATCH')
        native=Path(verdict['original_native_run']);raw=a._read(native/'s05_output.bin',snapshots); samples=extract_cycletime(raw,writer)
        static=verdict['original'];dynamic=verdict['dynamic']
        a.require(len(samples)==static['COMPLETE_SAMPLE_COUNT'] and len(writer)==static['EXPECTED_SIGNAL_COUNT'] and (dynamic is None or len(samples)==dynamic['checked_records']),'SEMANTIC_RAW_COUNT_MISMATCH')
        runs.append(S06Run(i,cls['classification'],verdict['shutdown_status'],cls['official_s05_verdict'],'NOT_QUALIFIED',a.digest(raw),a.digest(a._read(work/'evidence/validation_original.json',snapshots)),samples))
        details.append(_detail(work,launcher,check,i,cls,raw,writer,snapshots))
    anomalies=sum(x['classification']['known_shutdown_anomaly'] for x in details)
    expected=dict(schema=SCHEMA,status='COMPLETED',requested=count,authenticated_passes=0,functional_accepted_runs=count,official_s05_passes=0,known_shutdown_anomalies=anomalies,abort_reason=None,scientific_campaign_status='FUNCTIONAL_PASS_KNOWN_SHUTDOWN_ANOMALY' if anomalies else 'FUNCTIONAL_PASS_SEMANTIC_EXPLORATORY',official_s05_campaign_status='NOT_PASS',force_unforce_policy='S05_SEMANTIC_PRUDENTIAL_DAG',measurement_eligibility='NO',human_acceptance='NO',rt_qualified=False,official_active_pass=False)
    a.require(a._same_json(final,expected),'SEMANTIC_FINAL_SUMMARY_MISMATCH')
    core=S06Campaign(str(campaign),campaign.name,str(root),str(producer/'S05_DEBUG_ACTIVE/suite'),meta['profile'],purpose,meta['scenario'],model['params']['DURATION'],manifest_sha,pin['files']['S06_ACTIVE/s06_active_engine.py'],model['profiles'][meta['profile']]['sha256'],dict(VERIFICATION_STATUS='LOCAL_READ_ONLY_VERIFIED',CAMPAIGN_LIFECYCLE_STATUS='COMPLETED',EVIDENCE_INTEGRITY_STATUS='VERIFIED',MEASUREMENT_ELIGIBILITY='NO'),tuple(dict(INDEX=r.index,RUN_VERDICT=r.run_verdict) for r in runs),tuple(runs))
    result=a.ActiveCampaign(core,str(producer),LINEAGE,model,tuple(details),final,snapshots,directories)
    a.recheck_before_publish(result)
    return result
