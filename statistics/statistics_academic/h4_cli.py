"""Small separate H4 CLI. Core commands and all fourteen P3 modules stay intact."""
import argparse
import hashlib
import os
from pathlib import Path
import sys

from . import h4_adapter as adapter
from . import h4_report
from .evidence_s04 import EvidenceError
from .report_io import InputBoundary, OutputError, iter_json_bytes, publish_report
from .r2_pdf_output import preflight_output, publish_pdf
from .r2_portability import (python_status, require_rendering_dependencies,
                             rendering_status, rendering_problem)
from .s04_adapter import SourceError


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _finish(code, reason, pdf_requested=False, state='NONE', message=None, native_reason=None):
    if message:
        print((f'Error ({code}): ' if code else '') + message)
    print('REASON=' + reason)
    if native_reason is not None:
        print('VALIDATOR_REASON=' + native_reason)
    print('PDF_REQUESTED=' + ('YES' if pdf_requested else 'NO'))
    print('H4_PUBLICATION_STATE=' + state)
    return code


def _preflight(path, root, meta, boundary):
    # Recorded paths are lexical exclusion rules only, never filesystem targets.
    if not isinstance(path, str) or not os.path.isabs(path):
        raise OutputError('ABSOLUTE_OUTPUT_REQUIRED')
    for forbidden in (str(root), meta['results_root'], meta['suite_root']):
        if adapter.overlaps(path, forbidden):
            raise OutputError('OUTPUT_IN_PROTECTED_ROOT')
    return preflight_output(path, boundary)


def execute(args):
    """Phase and real publisher flags decide errors; never roll back final names."""
    requested = args.pdf is not None
    json_publication = {'final_may_remain': False}
    pdf_publication = {'final_may_remain': False}
    json_confirmed = False
    phase = 'input'
    try:
        if args.mode == 'h4-run' and (type(args.index) is not int or args.index < 1):
            return _finish(2, 'RUN_INDEX_INVALID', requested,
                           message='Choose a positive integer run index.')
        root, meta, metadata_sha = adapter.read_campaign(args.campaign)
        phase = 'validator_source'
        module = adapter.load_validator(args.validator, args.campaign)
        phase = 'admission'
        native = adapter.validate(module, root, meta)
        selected = args.index if args.mode == 'h4-run' else None
        if selected is not None and selected > native['runs_requested']:
            return _finish(2, 'RUN_INDEX_INVALID', requested,
                           message='Choose a run index within this admitted campaign.')
        samples = adapter.acquire_runs(root, native, selected)
        phase = 'calculation'
        report, stats, pool, pooled = h4_report.build_report(
            Path(args.campaign), root, meta, metadata_sha, native, samples, selected)
        # Local source is no longer snapshotted to a separate directory.
        # Recheck all native evidence after decoding, before publishing either report.
        second_root, second_meta, second_sha = adapter.read_campaign(args.campaign)
        if second_root != root or second_meta != meta or second_sha != metadata_sha:
            raise SourceError('CAMPAIGN_CHANGED_DURING_ANALYSIS')
        if adapter.validate(module, root, meta) != native:
            raise SourceError('CAMPAIGN_CHANGED_DURING_ANALYSIS')
        phase = 'preflight'
        boundary = InputBoundary(str(root), 'DIRECTORY')
        _preflight(args.json, root, meta, boundary)  # Mandatory even without PDF.
        pdf_chain = None
        if requested:
            if args.json == args.pdf:
                raise OutputError('JSON_AND_PDF_MUST_DIFFER')
            pdf_chain = _preflight(args.pdf, root, meta, boundary)
            phase = 'dependencies'
            require_rendering_dependencies()
        phase = 'json'
        publish_report(report, args.json, boundary, publication=json_publication)
        json_confirmed = True
        if requested:
            phase = 'pdf'
            digest = hashlib.sha256()
            for block in iter_json_bytes(report):
                digest.update(block)
            def writer(stream):
                h4_report.write_pdf(stream, report, samples, stats, pool, pooled, digest.hexdigest())
            publish_pdf(args.pdf, boundary, writer, expected_chain=pdf_chain, publication=pdf_publication)
        return _finish(0, 'SUCCESS', requested, 'JSON_AND_PDF' if requested else 'JSON_ONLY',
                       message='H4 descriptive report saved. Real-time measurements are NOT QUALIFIED.')
    except (Exception, KeyboardInterrupt) as error:
        # Observed commits always take precedence over the exception's class.
        if json_confirmed:
            if pdf_publication['final_may_remain']:
                return _finish(12, 'PDF_FINAL_UNVERIFIED', requested, 'PDF_FINAL_UNVERIFIED',
                               'JSON was saved; a PDF file may exist but could not be confirmed. Check it before use.')
            return _finish(12, 'PDF_PUBLICATION_FAILED', requested, 'JSON_ONLY',
                           'JSON was saved; the PDF was not published by this operation.')
        if json_publication['final_may_remain']:
            return _finish(9, 'JSON_FINAL_UNVERIFIED', requested, 'JSON_FINAL_UNVERIFIED',
                           'JSON may already exist, but saving could not be confirmed. PDF was not attempted.')
        if isinstance(error, KeyboardInterrupt):
            return _finish(130, 'INTERRUPTED', requested, message='Analysis was interrupted; success was not confirmed.')
        if phase == 'validator_source':
            return _finish(4, 'VALIDATOR_IDENTITY_FAILED', requested,
                           message='The approved H4 validator was not found or does not match the required version.')
        if isinstance(error, SourceError) or phase in ('input', 'admission') or isinstance(error, EvidenceError):
            reason = str(error.args[0]) if isinstance(error, SourceError) and error.args else 'EVIDENCE_UNAVAILABLE'
            messages = {
                'ONLY_REGISTERED_LOCAL_CAMPAIGNS_SUPPORTED': 'Select a new local campaign from the Benchmark+ registered results directory.',
                'CAMPAIGN_CHANGED_DURING_ANALYSIS': 'The campaign changed while it was being analyzed. Finish the producer before retrying.',
                'HUMAN_ACCEPTANCE_UNSUPPORTED': 'The campaign has an unsupported acceptance status (expected NO).',
                'NATIVE_VALIDATION_FAILED': 'The H4 campaign did not pass the native validator (it may be incomplete or modified).',
            }
            native_reason = error.args[1] if reason == 'NATIVE_VALIDATION_FAILED' and len(error.args) > 1 else None
            return _finish(3, reason, requested,
                           message=messages.get(reason, 'Local H4 evidence could not be read or verified. No report was published.'),
                           native_reason=native_reason)
        if phase == 'dependencies' and isinstance(error, RuntimeError):
            return _finish(6, 'PDF_DEPENDENCIES_UNAVAILABLE', requested,
                           message='PDF libraries are unavailable. Ask your instructor to check the required packages.')
        if phase in ('preflight', 'json') and isinstance(error, (OutputError, OSError, ValueError)):
            return _finish(8, 'OUTPUT_UNAVAILABLE', requested,
                           message='Choose a new report filename in a private output folder.')
        return _finish(10, 'INTERNAL_FAILURE', requested,
                       message='The report could not be completed. Ask your instructor to check this candidate.')


def main(argv=None):
    parser = _Parser(description='Offline H4 descriptive statistics from completed local campaigns. No input writes.',
                     allow_abbrev=False)
    parser.add_argument('--version', action='version', version=h4_report.VERSION)
    parser.add_argument('--check-dependencies', action='store_true')
    commands = parser.add_subparsers(dest='mode', parser_class=_Parser)
    for name in ('h4-run', 'h4-campaign'):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument('campaign', help='Absolute physical locally registered V2 campaign directory')
        if name == 'h4-run':
            command.add_argument('index', type=int, help='Positive run index; the entire campaign is validated')
        command.add_argument('json', help='New absolute JSON filename in an existing private output folder')
        command.add_argument('--validator', required=True, help='Explicit absolute path to the approved external validator')
        if name == 'h4-campaign':
            command.add_argument('--pdf', help='New absolute campaign PDF filename; no graphical session needed')
        else:
            command.set_defaults(pdf=None)
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return _finish(0 if error.code == 0 else 2, 'INFORMATION' if error.code == 0 else 'ARGUMENTS_INVALID')
    except ValueError:
        pdf_requested = '--pdf' in (argv if argv is not None else sys.argv[1:])
        return _finish(2, 'ARGUMENTS_INVALID', pdf_requested,
                       message='Check the command syntax with --help and supply the external --validator path.')
    if args.check_dependencies and args.mode is not None:
        return _finish(2, 'ARGUMENTS_INVALID', args.pdf is not None,
                       message='Use --check-dependencies without an analysis command.')
    if not python_status():
        return _finish(2, 'PYTHON_BASELINE_UNAVAILABLE', message='Use Python 3.10 or newer.')
    if args.check_dependencies:
        records = rendering_status()
        for name, state, detail in records:
            print(name.upper() + '=' + state + '; ' + detail)
        problem = rendering_problem(records)
        return _finish(6 if problem else 0, 'PDF_DEPENDENCIES_UNAVAILABLE' if problem else 'DEPENDENCIES_AVAILABLE',
                       message=problem or 'Rendering imports available; this is not target-machine or real-time qualification.')
    if args.mode is None:
        return _finish(2, 'ARGUMENTS_INVALID', message='Select h4-run or h4-campaign; see --help.')
    return execute(args)


if __name__ == '__main__':
    raise SystemExit(main())
