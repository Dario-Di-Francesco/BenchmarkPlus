"""Standalone S06 ACTIVE Statistics execution; no producer launch."""
import argparse
import contextlib
import os
from pathlib import Path
import sys
import tempfile
from . import s06_active_adapter as adapter, s06_active_report as reporting
from .report_io import (InputBoundary, publish_report, _open_directory, _check_parent,
                        _identity, _remove_private)
from .r2_pdf_output import preflight_output, publish_pdf
from .r2_portability import require_rendering_dependencies
from .r2_plots import show_campaign, show_run
from .s06_menu import _overlaps


def output_parent(producer,parent):
    parent=adapter.physical(parent)
    source=adapter.physical(producer)
    statistics=Path(__file__).resolve().parents[2]
    adapter.require(not _overlaps(parent,source) and not _overlaps(parent,statistics), 'OUTPUT_OVERLAPS_INPUT_OR_SOURCE')
    lineage, _ = adapter._producer(source, {})
    if lineage in adapter.INTEGRATED_LINEAGES:
        root, _ = adapter.registered_results(source, lineage)
        adapter.require(not _overlaps(parent, source.parent.parent), 'OUTPUT_OVERLAPS_PRODUCER_SUITE')
        adapter.require(not _overlaps(parent, root.parent), 'OUTPUT_OVERLAPS_REGISTERED_RESULTS')
        if lineage in adapter.SEMANTIC_LINEAGES:
            adapter.require(not parent.stat().st_mode & 0o077, 'SEMANTIC_OUTPUT_PARENT_NOT_PRIVATE')
    adapter.require(not parent.stat().st_mode & 0o022,'OUTPUT_PARENT_NOT_PRIVATE')
    return parent


@contextlib.contextmanager
def _render_context(parent):
    # Do not inherit a cache location inside producer or source directories.
    with tempfile.TemporaryDirectory(prefix='.statistics-render-',dir=parent) as cache:
        keys=('MPLCONFIGDIR',)
        old={k:os.environ.get(k) for k in keys}
        os.environ['MPLCONFIGDIR']=cache
        # PdfPages uses its own PDF canvas; do not lock the shared session to Agg.
        try: yield
        finally:
            for k,v in old.items():
                if v is None: os.environ.pop(k,None)
                else: os.environ[k]=v



def _complete_manifest(folder, boundary, verified, files, json_sha):
    """Commit the completion marker last; withdraw only our own marker on failure."""
    payload = ''.join(adapter.digest(adapter.read_regular(f))+'  '+f.name+'\n' for f in files).encode('ascii')
    adapter.require(payload.startswith((json_sha+'  '+files[0].name+'\n').encode('ascii')), 'JSON_CHANGED_BEFORE_MANIFEST')
    manifest = folder/'SHA256SUMS.txt'
    expected = preflight_output(str(manifest), boundary)
    directory_fd, chain = _open_directory(str(folder))
    identity = None
    try:
        adapter.require(chain == expected, 'OUTPUT_PARENT_CHANGED_BEFORE_MANIFEST')
        adapter.recheck_before_publish(verified)
        fd = os.open(manifest.name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC, 0o600, dir_fd=directory_fd)
        with os.fdopen(fd, 'wb') as out:
            identity = _identity(os.fstat(out.fileno()))
            out.write(payload); out.flush(); os.fsync(out.fileno())
        adapter.recheck_before_publish(verified)
        _check_parent(str(folder), expected, directory_fd)
        boundary.check()
        for row in payload.decode('ascii').splitlines():
            sha, name = row.split('  ', 1)
            adapter.require(adapter.digest(adapter.read_regular(folder/name)) == sha, 'OUTPUT_CHANGED')
        adapter.require(adapter.read_regular(manifest) == payload, 'MANIFEST_CHANGED')
        os.fsync(directory_fd)
    except BaseException:
        # The folder is private and newly allocated. Never remove a pre-existing
        # marker or a replacement inode, and preserve the JSON/PDF for diagnosis.
        if identity is not None:
            _remove_private(directory_fd, manifest.name, identity)
            os.fsync(directory_fd)
        raise
    finally:
        os.close(directory_fd)


def execute(producer,campaign,parent,mode,index=None,*,no_gui=False):
    """Return newly published folder only on complete output success."""
    if mode not in (1,2,3) or (mode==1 and (type(index) is not int or index<1)) or (mode!=1 and index is not None):
        raise ValueError('INVALID_MODE_OR_INDEX')
    parent=output_parent(producer,parent)
    verified=adapter.load_campaign(campaign,producer)
    if verified.lineage in adapter.INTEGRATED_LINEAGES:
        # Bind the output protection to the admitted registration before creating
        # a render cache or report. Subsequent publication rechecks remain intact.
        adapter.recheck_before_publish(verified)
        admitted_root=Path(verified.core.runs_root)
        adapter.require(not _overlaps(parent, admitted_root.parent) and
                        not _overlaps(parent, Path(verified.producer).parent.parent),
                        'OUTPUT_OVERLAPS_ADMITTED_INPUT')
        output_parent(producer,parent)
    report,run_stats,pool,pooled=reporting.build_report(verified,index=index)
    folder=None
    try:
        with _render_context(parent):
            if mode==3: require_rendering_dependencies()
            boundary=InputBoundary(str(producer),'DIRECTORY')
            adapter.recheck_before_publish(verified)
            folder=Path(tempfile.mkdtemp(prefix='S06_ACTIVE_REPORTS_',dir=parent))
            j=folder/'STATISTICS_REPORT_EN.json'; p=folder/'STATISTICS_REPORT_EN.pdf'
            json_state={'final_may_remain':False}; pdf_state={'final_may_remain':False}
            preflight_output(str(j),boundary)
            chain=preflight_output(str(p),boundary) if mode==3 else None
            publish_report(report,str(j),boundary,publication=json_state)
            sha=adapter.digest(adapter.read_regular(j))
            if mode==3:
                def writer(stream):
                    reporting.write_campaign_pdf(stream,verified,report,run_stats,pool,pooled,sha)
                    adapter.recheck_before_publish(verified)
                publish_pdf(str(p),boundary,writer,expected_chain=chain,publication=pdf_state)
            adapter.recheck_before_publish(verified)
            files=[j,p] if mode==3 else [j]
            _complete_manifest(folder,boundary,verified,files,sha)
            print('JSON_REPORT='+str(j))
            if mode==3: print('PDF_REPORT='+str(p))
            print(f"Admitted runs: {len(verified.core.eligible_runs)}; selected observations: {report['series']['sample_count']}")
            print(f"Official S05 passes: {verified.final_summary['official_s05_passes']}; known shutdown anomalies: {verified.final_summary['known_shutdown_anomalies']}")
            print('MEASUREMENT_ELIGIBILITY=NO; TIMING_STATUS=NOT_QUALIFIED')
            print('S06_ACTIVE_STATISTICS_STATUS=SUCCESS')
            if mode!=3 and not no_gui:
                c=verified.core
                allowed={r.index:r for r in c.eligible_runs}
                if mode==1: show_run(allowed[index].samples,run_stats[index],reporting.chart_campaign_label(c.campaign_id),index)
                elif show_campaign([(r.index,r.samples) for r in c.eligible_runs],pool,pooled,reporting.chart_campaign_label(c.campaign_id)) and sys.stdin.isatty():
                    while True:
                        try: selection=input('Run index to display (Enter to finish): ').strip()
                        except (KeyboardInterrupt,EOFError): break
                        if not selection: break
                        if selection.isascii() and selection.isdecimal() and int(selection) in allowed:
                            r=allowed[int(selection)];show_run(r.samples,run_stats[r.index],reporting.chart_campaign_label(c.campaign_id),r.index)
                        else: print('Enter an admitted run index.')
        return folder
    except (Exception,KeyboardInterrupt):
        if folder is not None: print('Incomplete or unverified output may remain at: '+str(folder))
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--producer-root',required=True,type=Path)
    parser.add_argument('--output-parent',required=True,type=Path)
    parser.add_argument('--campaign',required=True,type=Path)
    parser.add_argument('--mode',required=True,type=int,choices=(1,2,3))
    parser.add_argument('--index',type=int)
    parser.add_argument('--no-gui',action='store_true')
    args=parser.parse_args(argv)
    try: execute(args.producer_root,args.campaign,args.output_parent,args.mode,args.index,no_gui=args.no_gui)
    except (Exception,KeyboardInterrupt) as exc:
        print('S06_ACTIVE_STATISTICS_STATUS=BLOCKED: '+str(exc));return 3
    return 0


if __name__=='__main__': raise SystemExit(main())
