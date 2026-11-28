"""English S06 ACTIVE reporting over unchanged R5 math and plots.

Context pagination adapted from S06 Dynamic Context R2 (direct Figure output).
Signal timeline adapted from S04 ACTIVE, using verified dynamic S05 columns.
"""
import math
import re
from pathlib import Path
import textwrap
from . import s06_report
from .s06_active_adapter import SEMANTIC_LINEAGES
from .r2_pdf import _stats_rows, _interpretation, _plain, COMPARISON_RUNS_PER_PAGE
from .r2_plots import build_run_figure, build_campaign_figure

VERSION = 'S06-ACTIVE-STATISTICS-DEV-R1.1'
LIMITATIONS = [
    'Raw UINT32 CycleTime; physical unit UNKNOWN; timing NOT QUALIFIED.',
    'MEASUREMENT_ELIGIBILITY=NO; SAME_CYCLE=NOT_VERIFIED.',
    'NATIVE_SESSION_QUALIFICATION=NOT_CLAIMED; HUMAN_ACCEPTANCE=NO.',
    'Every observed zero and outlier is retained. Nominal duration is not measured time.',
    'Known shutdown anomaly is not an official S05 ACTIVE PASS.',
    'Recorded reaped/ports-clear markers do not describe current host ports.',
    'Graph windows are common stable all-FORCE plateaus, not command timestamps.',
    'Before/after counts may include transitions; no same-cycle or latency inference.',
    'Local source/evidence checks do not independently certify historical origin.',
]


SEMANTIC_VERSION = 'S06-ACTIVE-STATISTICS-DEV-R1.2'
SEMANTIC_LIMITATIONS = LIMITATIONS[:6] + LIMITATIONS[8:] + [
    'SEMANTIC is exploratory: no official ACTIVE PASS is issued.',
    'Static semantic FAIL under FORCE is preserved; bounded dynamic PASS is not exact intra-cycle proof.',
    'Nominal, planned active and planned native windows are distinct. Recorded exposure is not nominal duration.',
    'Resource sampler cap 90 s; missing intervals are not measured. No loss-free UDP claim.',
    'Historical and SEMANTIC windows/operation plans must not be mixed as comparable timing or resource samples.',
]

def _presentation(value):
    """Preserve finite FLOAT64 values as exact decimal text for R5 JSON publisher."""
    if isinstance(value,float):
        if not math.isfinite(value):
            raise ValueError('NONFINITE_PRESENTATION_VALUE')
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value,dict):
        return {k:_presentation(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):
        return [_presentation(v) for v in value]
    return value


def build_report(verified, *, index=None):
    report, run_stats, pool, pooled = s06_report.build_report(verified.core,index=index)
    report['schema'] = 'statistics-academic-s06-active-' + ('run' if index is not None else 'campaign') + '-v1'
    semantic = verified.lineage in SEMANTIC_LINEAGES
    report['tool']['version'] = SEMANTIC_VERSION if semantic else VERSION
    if semantic: report['schema'] = report['schema'].removesuffix('-v1') + '-semantic-v2'
    source = report['source']
    source['kind'] = 'S06_DEBUG_ACTIVE_S05'
    source['producer_lineage'] = verified.lineage
    source['producer_root'] = verified.producer
    source['official_validator_sha256'] = source.pop('analyzer_sha256')
    source.pop('repeatability_status',None)
    source['measurement_eligibility'] = 'NO'
    source['raw_cycle_time_unit'] = 'UNKNOWN'
    source['timing_status'] = 'NOT_QUALIFIED'
    source['same_cycle'] = 'NOT_VERIFIED'
    source['native_session_qualification'] = 'NOT_CLAIMED'
    source['human_acceptance'] = 'NO'
    report['interpretation']['warnings'] = SEMANTIC_LIMITATIONS if semantic else LIMITATIONS
    if semantic:
        source['evidence_schema'] = 'S06_SEMANTIC_CAMPAIGN_1'
        source['official_active_pass'] = False
        source['rt_qualified'] = False
        source['comparison_scope'] = 'SEMANTIC_EXTENDED_WINDOW_DESCRIPTIVE_ONLY_NO_DIRECT_HISTORICAL_MIX'
        source['physical_provenance'] = 'ORIGINAL_REGISTERED_PATH_REASSESSMENT'
        source['reassessment_engine_sha256'] = source.pop('official_validator_sha256')
    report['scenario_context'] = _presentation(verified.model)
    report['campaign_classification'] = verified.final_summary
    nominal = verified.model['params']['FREQ'] * verified.model['params']['DURATION']
    report['source']['nominal_records_per_run'] = nominal
    report['source']['nominal_records_basis'] = ('CONFIGURED_SCENARIO_DURATION_ONLY_NOT_EXPECTED_NATIVE_RECORD_COUNT' if semantic else 'CONFIGURED_FREQUENCY_TIMES_REQUESTED_DURATION_NOT_MEASURED')
    by_index = {x['index']:x for x in verified.details}
    for row in report['runs']:
        detail = by_index[row['index']]
        row['active'] = _presentation(detail)
        row['active']['operation_evidence_scope'] = _operation_scope(detail)
        row['observed_records'] = row['series']['sample_count']
        row['nominal_records'] = nominal
        if semantic:
            sem=detail['semantic']
            row['nominal_records_basis']='CONFIGURED_SCENARIO_DURATION_ONLY_NOT_EXPECTED_NATIVE_RECORD_COUNT'
            row['planned_native_records_at_configured_cadence']=verified.model['params']['FREQ']*sem['planned_native_window_s']
        row['official_s05_verdict'] = detail['classification']['official_s05_verdict']
        row['s06_functional_classification'] = detail['classification']['classification']
    report['active_float64_encoding'] = 'Exact integral values as decimal strings; other finite values as round-trip decimal text.'
    return report,run_stats,pool,pooled


class _ActivePages(s06_report._S06Pages):
    """Same R5 page layout with the ACTIVE heading, not the Core label."""
    def text(self,title,rows):
        from matplotlib.figure import Figure
        lines=[]
        for line in rows:
            lines.extend(textwrap.wrap(_plain(str(line)),width=88,break_long_words=True,break_on_hyphens=False) or [''])
        for start in range(0,max(len(lines),1),42):
            fig=Figure(figsize=(8.27,11.69))
            fig.text(.075,.95,'STATISTICS / S06 MARTe DEBUG ACTIVE',fontsize=10,fontweight='bold')
            fig.text(.075,.90,_plain(title)+(' (continued)' if start else ''),fontsize=15,va='top')
            fig.text(.075,.835,'\n'.join(lines[start:start+42]),fontsize=8.5,linespacing=1.45,va='top',fontfamily='DejaVu Sans Mono')
            self.save(fig)


def _block_diagram(model,profile):
    from matplotlib.figure import Figure
    from matplotlib.patches import FancyBboxPatch
    fig=Figure(figsize=(11.69,8.27))
    ax=fig.add_axes([.035,.09,.93,.79]); ax.set_xlim(0,10); ax.set_ylim(0,7); ax.axis('off')
    def node(x,y,w,h,label):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.07',facecolor='#e9f1f8',edgecolor='#315b80'))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=9)
    def arrow(a,b):
        ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','color':'#315b80','lw':1.5})
    node(.2,5.5,1.7,.7,'LinuxTimer'); node(2.4,5.5,1.7,.7,'GAMTimer'); node(.2,3.7,1.7,.8,f"ConstantGAM\n{len(model['roots'])} roots")
    node(4.6,4.2,2.0,1.1,f"DDB pool\nN={model['params']['N']}\nCounter / Time / data")
    node(4.6,2.1,2,.9,f"Copy IOGAMs\nM={model['params']['M']}, P={model['params']['P']}")
    node(.2,.5,2.0,.8,'TimingDataSource\nCycleTime')
    node(7.3,3.7,2.2,.8,'IOGAM_Writer'); node(7.3,1.8,2.2,.8,f"FileWriter BIN\n{len(model['writer_signals'])} signals")
    for a,b in [((1.9,5.85),(2.4,5.85)),((4.1,5.85),(4.6,5.05)),((1.9,4.1),(4.6,4.55)),((5.2,4.2),(5.2,3.0)),((6.0,3.0),(6.0,4.2)),((6.6,4.65),(7.3,4.25)),((2.2,.9),(7.3,3.85)),((8.4,3.7),(8.4,2.6))]:arrow(a,b)
    if profile=='TEST':
        node(7.3,5.7,2.2,.65,'GAMDisplay');arrow((6.6,5.0),(7.3,5.9))
    fig.suptitle('S06 ACTIVE | Simulation block diagram',fontsize=16)
    fig.text(.5,.045,'Authenticated S05 model overview; exact per-GAM wiring follows. DebugService is configured; operations are reported separately.',ha='center',fontsize=9)
    return fig


def chart_campaign_label(campaign_id):
    """Compact heading only; the complete campaign identity remains in JSON and PDF provenance."""
    match = re.fullmatch(r'(S06_ACTIVE_[0-9]{8}T[0-9]{6}Z)_(?:[A-Za-z0-9_-]+_)?([0-9a-f]{8})', campaign_id, re.ASCII)
    return '_'.join(match.groups()) if match else campaign_id


def _timeline(detail,run,campaign_id):
    from matplotlib.figure import Figure
    from matplotlib.ticker import ScalarFormatter
    data=detail['timeline']; counter=data['counter']; signals=data['signals']
    fig=Figure(figsize=(11.69,8.27)); fig.suptitle(f'S06 ACTIVE | {chart_campaign_label(campaign_id)} | run {run.index:03d}',fontsize=12)
    axes=fig.subplots(len(signals)+1,1,squeeze=False)[:,0]
    phases={} if 'semantic' in detail else detail['verdict']['components']['binary'].get('force_phases',{})
    for ax,(name,values) in zip(axes,signals.items()):
        ax.step(counter,values,where='mid',lw=1.1)
        phase=phases.get(name)
        if phase:
            start,end=phase.get('first_forced_record'),phase.get('last_forced_record')
            if type(start) is int and type(end) is int and 1 <= start <= end <= len(counter):
                ax.axvspan(counter[start-1]-.5,counter[end-1]+.5,alpha=.17,label='Verified stable FORCE samples')
                ax.legend(fontsize=7)
            ax.set_title(f"Verified FORCE samples: {phase['samples']} (not command timing)",fontsize=9)
        if 'semantic' in detail:
            windows=(detail['verdict']['dynamic'] or {}).get('mutation_windows',{}).get(name,{})
            for kind,bounds in windows.items():
                ax.axvspan(bounds[0],bounds[1],alpha=.17,label=kind+' Counter bracket')
            if windows: ax.legend(fontsize=7)
        ax.set_ylabel(name,fontsize=9); ax.yaxis.set_major_formatter(ScalarFormatter(useOffset=False));ax.grid(alpha=.25)
    axes[-1].plot(counter,run.samples,lw=.9); axes[-1].set_ylabel('CycleTime (raw)',fontsize=9); axes[-1].grid(alpha=.25)
    axes[-1].set_xlabel('FileWriter Counter (not physical time)')
    fig.subplots_adjust(left=.15,right=.96,top=.87,bottom=.1,hspace=.45)
    return fig



def _operation_scope(detail):
    """Describe the actual original validator's coverage, not a new proof."""
    if 'semantic' in detail:
        return {op: ('NOT_REQUESTED' if not targets else
            'RECORDED_PER_TARGET_EVIDENCE' if set(targets)==set(detail['observed_operations'][op]) else
            'PARTIAL_OR_UNAVAILABLE_PER_TARGET_EVIDENCE') for op,targets in detail['requested_operations'].items()}
    protocol = detail['verdict']['components']['protocol']
    graph = 'graph_schema' in protocol
    coverage = {'trace': 'PER_TARGET_RECORDED_TYPED_UDP_COVERAGE' if graph else 'RECORDED_OPERATION_STATUS_ONLY',
                'monitor': 'PER_TARGET_RECORDED_TYPED_UDP_COVERAGE' if graph else 'RECORDED_OPERATION_STATUS_ONLY',
                'value': 'PER_TARGET_RECORDED_VALUE_PAIRS_VALIDATED',
                'force': 'PER_TARGET_ACK_EFFECT_AND_RESTORATION_VALIDATED'}
    return {op: coverage[op] if names else 'NOT_REQUESTED' for op,names in detail['observed_operations'].items()}


def _active_rows(detail):
    if 'semantic' in detail: return _semantic_rows(detail)
    cls=detail['classification']; comp=detail['verdict']['components']; binary=comp['binary']; protocol=comp['protocol']
    rows=[f"Official S05: {cls['official_s05_verdict']}",f"S06: {cls['classification']}",
          f"Shutdown: {detail['verdict']['shutdown_status']}",f"Original RAW: {detail['original_run']}",
          'Binary ACTIVE status: '+str(binary.get('binary_active_status')),
          'Protocol status: '+str(protocol.get('protocol_components_status'))]
    coverage = _operation_scope(detail)
    for op,names in detail['observed_operations'].items():
        rows.append(f'{op.upper()}: {len(names)} requested targets; {coverage[op]}' if names else op.upper()+': NOT_REQUESTED')
        if names:
            rows.append('  '+', '.join(names[:5])+(' ... (full list in JSON)' if len(names)>5 else ''))
    rows.append('Coverage: '+('typed UDP target coverage checked by graph validator' if 'graph_schema' in protocol else 'recorded status checked by leaf/read-only validator; no independent UDP replay'))
    for key in ('trace_status','value_status','monitor_status','force_ack','force_effect_observed','unforce_ack','restoration_observed','force_and_unforce_observed'):
        if key in protocol or key in detail['controller']:
            rows.append(key+': '+str(protocol.get(key,detail['controller'].get(key))))
    spans=binary.get('force_phases',{})
    rows.append('UNFORCE: restoration verified' if spans else 'UNFORCE: NOT_REQUESTED')
    for key in ('graph_stable_all_force_samples','graph_transition_records','propagated_signals','unforced_signals_verified'):
        if key in binary:
            v=binary[key]
            rows.append(key+': '+(f'{len(v)} signals: '+', '.join(v[:8])+(' ... (full list in JSON)' if len(v)>8 else '') if isinstance(v,list) else str(v)))
    for name,span in spans.items():
        rows.append(f"{name}: baseline={span['baseline']} forced={span['forced_value']} before={span['before_samples']} stable={span['samples']} after={span['after_samples']}")
    if spans:
        rows.append('FORCE/UNFORCE ACK, effect and restored values verified by original validator.')
        if 'graph_schema' in protocol:
            rows.append('All span counts refer to the common stable all-FORCE window, not individual command intervals.')
        else:
            rows.append('Leaf FORCE span: baseline / forced / restored values checked.')
    return rows



def _semantic_rows(detail):
    s=detail['semantic']; v=detail['verdict']; original=v['original']; dynamic=v['dynamic'] or {}
    udp=s['udp']; res=s['resources']; cls=detail['classification']; controller=detail['controller']
    rows=[f"Official S05: {cls['official_s05_verdict']} | S06: {cls['classification']}",
        f"Shutdown: {v['shutdown_status']}; RT qualification: NO",
        'Original sealed native run: '+detail['original_run'],
        f"Nominal scenario: {s['nominal_duration_s']} s | planned active: {s['planned_active_window_s']} s | planned native: {s['planned_native_window_s']} s",
        f"Controller elapsed (recorded): {s['controller_elapsed_s']} s; not native measured duration",
        f"Complete records: {s['observed_records']} | recorded signals: {s['recorded_signals']} | selected: {len(s['selected_signals'])}",
        f"Counter: {original['COUNTER_STATUS']} | Time: {original['TIME_STATUS']} | raw Time span: {s['raw_time_delta_sum']} (physical duration not established)",
        f"Original functional: {original['FUNCTIONAL_BINARY_STATUS']} | static semantic: {original['SEMANTIC_BINARY_STATUS']}",
        f"Dynamic semantic: {v['dynamic_semantic_status']} | exact intra-cycle order: NOT DEMONSTRATED",
        f"TCP pacing: {s['pacing_s']} s | planned Counter probes: {s['counter_probe_count_planned']}",
        f"FORCE requested: {s['force_requested']} | ACK: {s['force_acknowledged']} | observed: {s['force_observed']}",
        f"UNFORCE ACK: {s['unforce_acknowledged']} | restored: {s['restored']}",
        f"UDP mode: {udp['mode']} | receiver frames: {udp.get('reported_receiver_frames')} | loss-free: NOT CLAIMED",
        f"Resource evidence: {res['status']} | 90 s cap | sample span: {res['sampled_span_s'] if res['sampled_span_s'] is not None else 'UNAVAILABLE'}",
        f"Minimum unsampled vs planned native duration: {res['minimum_unsampled_vs_planned_native_s']} s; native alignment unknown"]
    for op,names in detail['requested_operations'].items():
        rows.append(f"{op.upper()}: requested {len(names)}, per-target recorded coverage {len(detail['observed_operations'][op])}; {_operation_scope(detail)[op]}")
    if dynamic:
        rows += [f"{key}: {dynamic[key]}" for key in ('stable_baseline_records','stable_all_forced_records','stable_restored_records','transition_records','ambiguous_float_values','checked_float_values','mismatch_count')]
        rows.append(f"Propagated signals: {len(s['propagated_signals'])}; non-selected: {len(s['propagated_non_selected'])}; direct FORCE overrides inherited value.")
        rows.append('Full authenticated DAG oracle and Counter journal in JSON; brackets are not exact mutation times.')
        for name,target in controller.get('force_targets',{}).items():
            rows.append(f"{target.get('source')}/{name}: baseline VALUE={target.get('baseline')} requested={target.get('requested')} observed={target.get('observed_after_force')} restored={target.get('observed_after_unforce')}; Counter brackets={dynamic.get('mutation_windows',{}).get(name)}")
    else: rows.append('NO_FORCE: static semantic PASS; dynamic not applicable; no journal fabricated.')
    record=udp['controller_record'] or {}
    for phase,info in record.get('phases',{}).items():
        rows.append(f"{phase}: datagrams={info.get('frames')}; observed={info.get('observed_frames')}; residual={info.get('residual_frames')}; quiet={info.get('quiet_verified')}")
    if 'raw_datagram_rows' in udp: rows.append(f"Sequential raw datagram rows: {udp['raw_datagram_rows']}; count agreement: {udp['raw_count_agreement']}")
    if udp['mode']=='SIMULTANEOUS_DISJOINT': rows.append('Disjoint TRACE/MONITOR observations; receiver frame count is not a sum of signal counts.')
    if 'sampler_summary' in res:
        rows.append(f"Sampler-relative CPU coverage (not native-aligned): complete group {res['complete_group_cpu_coverage']['covered_s']} s; host {res['host_cpu_coverage']['covered_s']} s")
        for key in ('sample_count','status','complete_process_cpu_intervals','observed_group_cpu_peak_percent_one_core_basis','group_rss_sum_peak_bytes'):
            rows.append(f"Sampled resources only / {key}: {res['sampler_summary'].get(key)}")
    return rows


def write_campaign_pdf(stream,verified,report,run_stats,pool,pooled,json_digest):
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages
    c=verified.core
    semantic=verified.lineage in SEMANTIC_LINEAGES
    limitations=SEMANTIC_LIMITATIONS if semantic else LIMITATIONS
    with matplotlib.rc_context({'text.usetex':False,'font.family':'DejaVu Sans'}):
        with PdfPages(stream,metadata={'Title':'S06 MARTe Debug ACTIVE Statistics - '+c.campaign_id,'Author':'Statistics Academic','Creator':SEMANTIC_VERSION if semantic else VERSION,'CreationDate':None,'ModDate':None}) as pdf:
            pages=_ActivePages(pdf)
            pages.text('Campaign identity and provenance',[c.campaign_id,'Producer: '+verified.lineage,'Scenario: '+c.scenario,'Profile: '+c.profile,'Purpose: '+c.purpose,'Campaign manifest: '+c.manifest_sha256,'JSON SHA-256: '+json_digest,'Configuration SHA-256: '+c.scenario_config_sha256,*[f'{k}: {v}' for k,v in verified.final_summary.items()],*limitations])
            pages.save(_block_diagram(verified.model,c.profile))
            scenario_json = Path(verified.producer)/'S05_DEBUG_ACTIVE/suite/scenarios/S05_academic/scenarios'/c.scenario/'scenario.json'
            figures,_,_ = render_pages('ACTIVE',c.campaign_id,verified.model,c.profile,c.purpose,verified.snapshots[scenario_json][1],c.scenario_config_sha256,len(c.eligible_runs), semantic=semantic)
            for fig in figures: pages.save(fig)
            pages.text('Pooled descriptive Statistics',_stats_rows(report['series'],report['statistics'])+_interpretation(report['series'],report['statistics'],report['visualization']))
            runs=[(r.index,r.samples) for r in c.eligible_runs]
            for start in range(0,len(runs),COMPARISON_RUNS_PER_PAGE):
                fig,_=build_campaign_figure(runs[start:start+COMPARISON_RUNS_PER_PAGE],pool,pooled,chart_campaign_label(c.campaign_id))
                pages.chart(fig,'Campaign four-panel charts — pooled data includes all admitted runs')
            for run,detail,row in zip(c.eligible_runs,verified.details,report['runs']):
                pages.text(f'Run {run.index:03d} descriptive Statistics',[f"Configured scenario records (not native expectation): {row['nominal_records']}; actual complete records: {row['observed_records']}" if semantic else f"Nominal records (configured): {row['nominal_records']}; observed: {row['observed_records']}"]+_stats_rows(row['series'],row['statistics'])+_interpretation(row['series'],row['statistics'],row['visualization']))
                fig,_=build_run_figure(run.samples,run_stats[run.index],chart_campaign_label(c.campaign_id),run.index)
                pages.chart(fig,f'Run {run.index:03d} — raw CycleTime, unit UNKNOWN')
                pages.text(f'Run {run.index:03d} ACTIVE evidence',_active_rows(detail))
                pages.save(_timeline(detail,run,c.campaign_id))
            pages.text('Scientific limitations',limitations)
            return pages.count


# Adapted from authenticated S06 Dynamic Context R2; direct Figure sink.
MAX_EDGES = 128
MAX_SIGNALS = 160
MAX_INSERT_PAGES = 24


def _clean(value):
    s = str(value).replace('\n', ' ').replace('\r', ' ')
    return ''.join(ch if ch.isprintable() else '?' for ch in s)


def _wrap_rows(rows):
    result=[]
    for row in rows:
        result.extend(textwrap.wrap(_clean(row), width=84, break_long_words=True,
                                   break_on_hyphens=False, replace_whitespace=False) or [''])
    return result


def _chunks(rows, size):
    return [rows[i:i+size] for i in range(0, len(rows), size)] or [[]]


def _page(kind, title, subtitle, lines, part, count):
    from matplotlib.figure import Figure
    fig = Figure(figsize=(8.27, 11.69), facecolor='white')
    fig.text(.075, .956, 'STATISTICS / S06 ' + kind, fontsize=10, color='#2563a0', weight='bold')
    fig.text(.92, .956, f'SUPPLEMENT {part}/{count}', fontsize=9, color='#5f6f85', ha='right')
    fig.text(.075, .915, title, fontsize=17, color='#17263b', weight='bold')
    fig.text(.075, .879, subtitle[:120], fontsize=8.5, color='#5f6f85')
    fig.lines.append(__import__('matplotlib').lines.Line2D([.075,.925],[.855,.855],transform=fig.transFigure,color='#bacbdb'))
    y = .825
    for item in lines:
        if y < .095: raise ValueError('SUPPLEMENT_PAGE_LAYOUT_OVERFLOW')
        fig.text(.085,y,_clean(item),fontsize=8.2,family='DejaVu Sans Mono',color='#17263b')
        y-=.027
    fig.text(.075,.067,'Generated from authenticated S05 configuration; NOT a measurement.',fontsize=8,color='#5f6f85')
    fig.text(.075,.046,'CycleTime raw units UNKNOWN; real-time performance NOT QUALIFIED.',fontsize=8,color='#5f6f85')
    return fig


def render_pages(kind, campaign, scenario, profile, purpose, source_sha, cfg_sha, runs, *, semantic=False):
    """Return individual Figures directly to the existing PdfPages sink."""
    params=scenario['params']
    roots=scenario['roots'];copies=scenario['copies'];writer=scenario['writer_signals']
    edges=[(copy['gam'], source['source'], source['name'], target['source'], target['name'], target['value'])
           for copy in copies for source,target in zip(copy['inputs'],copy['outputs'])]
    # Prudential frontier at FREQ>=1 limits SEMANTIC to <=358 writer signals.
    max_signals,max_edges,max_pages=(360,360,48) if semantic else (MAX_SIGNALS,MAX_EDGES,MAX_INSERT_PAGES)
    if (not roots or len(writer)>max_signals or len(edges)>max_edges or
            len(copies)>max_edges or len(roots)>max_edges):
        raise ValueError('DIAGRAM_EXCEEDS_SAFE_RENDERING_BOUNDS')
    base=[f'Scenario: {scenario.get("archive_name", "S05_"+scenario["scenario_id"])}',
          f'Profile: {profile} | Purpose: {purpose} | Admitted runs: {runs}',
          'LinuxTimer (Counter, Time) -> GAMTimer -> DDB_0',
          'ConstantGAM -> root signals in DDB_0',
          'Root signals (first 12; full schema below): '+', '.join(f'{r["name"]}={r["value"]}' for r in roots[:12]),
          f'IOGAM copy stages: {len(copies)} | FileWriter signals: {len(writer)}',
          'Timings (CycleTime) -> IOGAM_Writer -> FileWriter (binary)',
          '', 'ACTUAL PRODUCER WIRING (input -> GAM -> output / DDB)', '']
    edge_lines=[]
    for gam,input_ds,input_name,output_ds,output_name,val in edges:
        edge_lines.append(f'{input_ds}/{input_name} -> {gam} -> {output_ds}/{output_name}  [expected {val}]')
    diagram_pages=[]
    edge_lines=_wrap_rows(edge_lines)
    intro=_wrap_rows(base)
    first_capacity=26-len(intro)
    if first_capacity<1: raise ValueError('DIAGRAM_OVERVIEW_TOO_LARGE')
    diagram_pages.append(intro+edge_lines[:first_capacity])
    for block in _chunks(edge_lines[first_capacity:],24) if edge_lines[first_capacity:] else []:
        diagram_pages.append(['ACTUAL PRODUCER WIRING (continued)','']+block)
    parameter_lines=[
       'GENERATION PARAMETERS (not observed timings)',
       *[f'{key:15} {params[key]}' for key in ('N','M','P','SEED','CONST_VALUE','FREQ','DURATION')],
       f'Nominal period (us): {scenario["nominal_period_us"]}',
       '',f'Scenario JSON SHA-256: {source_sha}',
       f'Profile config SHA-256: {cfg_sha}',
       '', 'FILEWRITER SIGNALS (configured/expected, not measured)',
       'Name | DataSource | Type | Expected value',
       '']
    for sig in writer:
        value=sig.get('value','not predefined')
        parameter_lines.append(f'{sig["name"]} | {sig["source"]} | {sig["type"]} | {value}')
    params_pages=_chunks(_wrap_rows(parameter_lines),24)
    total=len(diagram_pages)+len(params_pages)
    if total > max_pages: raise ValueError('SUPPLEMENT_PAGINATION_EXCEEDS_LIMIT')
    result=[]
    for k,lines in enumerate(diagram_pages,1):
        result.append(_page(kind,'Simulation block diagram',f'Actual topology | {profile} / {purpose}',lines,k,total))
    for k,lines in enumerate(params_pages,len(diagram_pages)+1):
        result.append(_page(kind,'S05 scenario configuration',f'Authentic producer model | {profile} / {purpose}',lines,k,total))
    return result, len(diagram_pages), len(params_pages)
