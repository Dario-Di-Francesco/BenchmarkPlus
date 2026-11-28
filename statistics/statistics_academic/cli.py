"""Offline single-input CLI. PRE-R1 / NOT RELEASED; no producer execution."""
import argparse
from fractions import Fraction
import sys

from . import __version__
from .evidence_s04 import Evidence, EvidenceError
from .statistics_core import compute_statistics, format_six, sqrt_six
from .report_io import build_report, publish_report, InputBoundary, OutputError


class InvocationError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message): raise InvocationError(message)


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(option_string + ' may occur only once')
        if not values: parser.error(option_string + ' requires a nonempty path')
        setattr(namespace, self.dest, values)


def _parser():
    parser = _Parser(prog='benchmark-statistics', add_help=False, allow_abbrev=False,
                     description='Offline descriptive raw UINT32 statistics; PRE-R1 / NOT RELEASED.')
    actions = parser.add_subparsers(dest='action', required=True)
    analyze = actions.add_parser('analyze', add_help=False, allow_abbrev=False)
    analyze.add_argument('--evidence', required=True, action=_Once)
    analyze.add_argument('--output', required=True, action=_Once)
    actions.add_parser('self-check', add_help=False, allow_abbrev=False)
    return parser


def _self_check():
    result = compute_statistics([0, 2])
    expected = {'P05': '0.100000', 'P25': '0.500000', 'P50': '1.000000',
                'P75': '1.500000', 'P95': '1.900000', 'P99': '1.980000'}
    if (result.count != 2 or result.zero_count != 1 or result.sum != 2
            or format_six(result.mean) != '1.000000' or result.population_std != '1.000000'
            or result.sample_std != '1.414214' or format_six(result.mad_from_median) != '1.000000'
            or {key: format_six(value) for key, value in result.percentiles} != expected
            or [b.count for b in result.histogram] != [1, 0, 0, 0, 0, 0, 0, 0, 0, 1]):
        raise ValueError('local exact-statistics check failed')
    single = compute_statistics([7])
    if (single.sample_std is not None or single.sample_std_availability != 'N_LT_2'
            or len(single.histogram) != 1 or not single.histogram[0].upper_inclusive
            or format_six(Fraction(1, 2_000_000)) != '0.000000'
            or sqrt_six(Fraction(1, 4_000_000_000_000)) != '0.000000'):
        raise ValueError('local boundary check failed')


_DEFAULT_STREAM = object()


def _terminal(text, end='\n', stream=_DEFAULT_STREAM, best_effort=False):
    """Render unencodable characters safely; leave JSON/text constants intact."""
    using_stdout = stream is _DEFAULT_STREAM
    stream = sys.stdout if using_stdout else stream
    try:
        if stream is None:
            raise OSError('stdout unavailable' if using_stdout else 'stderr unavailable')
        text += end
        encoding = getattr(stream, 'encoding', None)
        if encoding:
            try: text = text.encode(encoding, 'backslashreplace').decode(encoding)
            except (LookupError, UnicodeError):
                text = text.encode('ascii', 'backslashreplace').decode('ascii')
        try: stream.write(text)
        except UnicodeEncodeError:
            # Injected/file-like streams need not expose encoding/reconfigure.
            stream.write(text.encode('ascii', 'backslashreplace').decode('ascii'))
        flush = getattr(stream, 'flush', None)
        if flush is not None: flush()
    except Exception as error:
        # Confined to best-effort diagnostics: never replace a known exit
        # category because stderr itself is closed, broken or nonstandard.
        if not best_effort:
            if using_stdout and stream is sys.stdout:
                # CPython retries a buffered stdout flush at shutdown and can
                # replace exit 10 with 120. Retire only the failed current
                # stream from that retry; no close, dup2, descriptor changes,
                # replacement file, or redirection of stderr is performed.
                # An embedding caller may explicitly install a new stdout.
                sys.stdout = None
            if using_stdout and stream is not None:
                raise OSError('stdout write failed: ' + str(error)) from error
            raise
        if stream is not None and stream is sys.stderr:
            # Best-effort must also survive CPython's final stderr flush.
            # Retire only references to this failed object, keeping a separate
            # healthy stdout intact. An embedded alias can share its buffer.
            sys.stderr = None
            if stream is sys.stdout:
                sys.stdout = None
        return False
    return True


def _error(category, message, correction, publication=None):
    _terminal('Error (' + str(category) + '): ' + message + '. ' + correction,
              stream=sys.stderr, best_effort=True)
    if publication is not None and publication['final_may_remain']:
        _terminal('Warning: A final file may remain at ' + repr(publication['output'])
                  + '. It is NOT an accepted successful report of this invocation; '
                    'require verified exit 0 and complete conforming JSON before use.',
                  stream=sys.stderr, best_effort=True)
    return category


def main(argv=None):
    """CLI entry; failed standard streams remain retired after return.

    An embedding caller must install healthy streams to resume output. This
    prevents a shutdown flush from replacing the primary exit category; no
    descriptor or sys.__stdout__/sys.__stderr__ reference is changed.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    publication = {'final_may_remain': False, 'output': None}
    try:
        if args == ['--help']:
            _terminal(_parser().format_help(), end='')
            _terminal('Actions: analyze --evidence PATH --output REPORT.json; self-check; --help; --version.\n'
                  'Use an existing output directory outside the evidence tree and a new report filename.\n'
                  'The report preserves --evidence spelling, which may contain private information.\n'
                  'Example: benchmark-statistics analyze --evidence ./inputs/package.tar --output ./reports/new.json')
            return 0
        if args == ['--version']:
            _terminal('benchmark-statistics ' + __version__ + ' (PRE-R1 / NOT RELEASED)'); return 0
        try: options = _parser().parse_args(args)
        except InvocationError as error:
            return _error(2, str(error), 'Use --help for the exact supported invocation')
        if options.action == 'self-check':
            try: _self_check()
            except (ValueError, TypeError, ArithmeticError, MemoryError) as error:
                return _error(7, 'self-check failed: ' + str(error), 'Check the candidate and runtime')
            _terminal('Self-check: PASS (local exact synthetic mathematics; no evidence or producer needed).')
            return 0
        try:
            options.evidence.encode('utf-8', 'strict')
            if '\x00' in options.evidence: raise EvidenceError(4, 'NUL in evidence path')
            with Evidence(options.evidence) as evidence:
                data = evidence.read_semantics()
            # No consumer, computation, report or success before clean exit.
            boundary = InputBoundary(options.evidence, data.kind)
        except EvidenceError as error:
            return _error(error.category, 'evidence ' + repr(options.evidence) + ': ' + str(error),
                          'Check the supported package, permissions and source consistency')
        except (OSError, UnicodeError) as error:
            return _error(4, 'evidence access failed: ' + str(error), 'Use an unchanged safe UTF-8 input path')
        try:
            stats = compute_statistics(data.samples)
            report = build_report(data, stats)
        except (ValueError, TypeError, ArithmeticError, MemoryError) as error:
            return _error(7, 'required statistics unavailable: ' + str(error), 'Check decoded raw samples and runtime resources')
        publication['output'] = options.output
        try: publish_report(report, options.output, boundary, publication=publication)
        except EvidenceError as error:
            return _error(error.category, str(error), 'Keep the evidence unchanged during analysis', publication)
        except OutputError as error:
            return _error(8, 'output ' + repr(options.output) + ': ' + str(error),
                          'Choose a new file in an existing safe directory outside the evidence tree', publication)
        _terminal('Input: ' + repr(data.supplied_path) + '\nSource acceptance: ' + data.acceptance
              + '\nN=' + str(stats.count) + '; zeros retained=' + str(stats.zero_count)
              + '\nMean=' + report['statistics']['mean'] + '; median=' + report['statistics']['median']
              + '; population std=' + stats.population_std + '; sample std=' + str(stats.sample_std)
              + '\nraw UINT32 values; physical time unit UNKNOWN\nReport: ' + repr(options.output)
              + '\nPERFORMANCE INTERPRETATION: NOT ALLOWED')
        for warning in report['interpretation']['warnings']: _terminal(warning)
        return 0
    except Exception as error:
        return _error(10, 'unexpected internal error: ' + str(error), 'Preserve the input and report this failure', publication)
