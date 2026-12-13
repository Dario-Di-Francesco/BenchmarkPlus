"""Integrated R2.5.1 comparative report entry point for authenticated Benchmark+ sources."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PIN = 'ced4714d984ddafd27752269d81346791b323934a9b9188df40a9343444f6194'
REFERENCE = PACKAGE_ROOT / 'reference/R8_SHA256SUMS.txt'
SUITE_ROOT = PACKAGE_ROOT.parent
# Explicit R10 naming and R14 SEMANTIC Statistics derivatives of the authenticated R8 inputs.
NAMING_PINS = {'statistics/statistics_academic/s06_active_adapter.py': 'f25293ff5fc3d467c984bf7c42ea9c69e9d34b60e90cb5e2a2b53f23b6f6d79e', 'statistics/statistics_academic/s06_active_cli.py': '63fc0503d51b0b9845150fc6167c5541943c22086e68e37cc4a9b1e48de7233a', 'statistics/statistics_academic/s06_active_menu.py': '9108919226f3caf513dfd1f1c983c8c0d4450d363a154c4656fd192391848fa4', 'statistics/statistics_academic/s06_active_pins.json': '2ef7df53620193a0fffe98e781f0b7bf3c3fa50ef61b14d7a3028d73fa36fe9a', 'statistics/statistics_academic/s06_idle_adapter.py': '35efb27dc0b9a5dc9956c00cc1802c0bef8642e37bd8baa34bfb9666a29ec36d', 'statistics/statistics_academic/s06_idle_menu.py': '6acd7c0df5dec8c4b1a6e912e5f904f07dfc45490f7f8a5f06558360cb6def75', 'statistics/statistics_academic/s06_active_report.py': 'e6f26c35ce9c3610aa955ac69c58b98b44fe0cd64ffe302149dde858b76ce6dc', 'statistics/statistics_academic/s06_active_semantic.py': '42f1649bb20c0519b5f32a8c60d764ab22ecc28d6284ed3b1301ced14acd55bf', 'statistics/statistics_academic/s04_active_adapter.py': '5ee8148767d5379bafcd47c82dfbde21c5b0d66db2b178af337c47ec544cde7e', 'statistics/statistics_academic/s04_active_report.py': '7bbfcff7792031ec920ff6c205923f52e66397df8165120334ee006cceec5ddb'}


def safe_directory(value, *, private=False):
    path = Path(value)
    if (not path.is_absolute() or path == Path('/') or path.resolve(strict=True) != path
            or any(not re.fullmatch(r'[A-Za-z0-9._ -]+', part) for part in path.parts[1:])):
        raise ValueError('Expected an absolute physical F02 directory: ' + value)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & (0o077 if private else 0o022)):
        raise ValueError('Directory owner or access mode refused: ' + value)
    return path


def reference_path(reference_manifest):
    """Use only the packaged, independently authenticated R8 reference."""
    path = Path(reference_manifest) if reference_manifest is not None else REFERENCE
    if path != REFERENCE or path.resolve(strict=True) != path:
        raise ValueError('R8_REFERENCE_MANIFEST_UNSAFE')
    safe_directory(str(path.parent))
    return path


def pinned_suite(suite, reference_manifest=None):
    """Recheck the fixed R8 Statistics inputs and the current strict suite verifier."""
    if suite != SUITE_ROOT:
        raise ValueError('COMPARATIVE_SUITE_LOCATION_MISMATCH')
    manifest = reference_path(reference_manifest)
    manifest_info = manifest.lstat()
    if (not stat.S_ISREG(manifest_info.st_mode) or manifest_info.st_nlink != 1
            or manifest_info.st_uid != os.geteuid() or manifest_info.st_mode & 0o022):
        raise ValueError('R8_MANIFEST_UNSAFE')
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST_PIN:
        raise ValueError('R8_MANIFEST_PIN_MISMATCH')
    pins = dict(line.split('  ', 1)[::-1] for line in data.decode('ascii').splitlines())
    pins.update(NAMING_PINS)
    required = {name for name in pins if name.startswith('statistics/statistics_academic/') and name.endswith('.py')}
    required.update(('launcher/statistics_menu.py', 'launcher/statistics_s04_idle_menu.py',
                     'statistics/statistics_academic/s06_active_pins.json'))
    for prefix, expected in (('statistics', {'statistics_academic'}),
                             ('statistics/statistics_academic',
                              {Path(rel).name for rel in required if rel.startswith('statistics/')})):
        folder = suite / prefix
        safe_directory(str(folder))
        for item in folder.iterdir():
            if item.name not in expected and (item.suffix in ('.py', '.pyc', '.so') or item.is_dir()):
                raise ValueError('UNPINNED_R8_IMPORT_CANDIDATE: ' + item.name)
    for name in sorted(required):
        path = suite / name
        info = path.lstat()
        if (path.resolve(strict=True) != path or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or info.st_uid != os.geteuid() or info.st_mode & 0o022
                or hashlib.sha256(path.read_bytes()).hexdigest() != pins[name]):
            raise ValueError('R8_CODE_PIN_MISMATCH: ' + name)
    # The normal Benchmark+ parent already invokes the strict verifier. Reuse it
    # again here, including direct diagnostic entry and pre-publication recheck.
    result = subprocess.run([sys.executable, '-I', '-B', str(suite / 'benchmark.py'), '--verify-only'],
                            cwd=suite, capture_output=True, text=True, check=False, timeout=60)
    if result.returncode != 0 or 'R4_SUITE_INTEGRITY=PASS' not in result.stdout.splitlines():
        raise ValueError('COMPARATIVE_SUITE_INTEGRITY_REFUSED: ' + (result.stderr or result.stdout).strip())
    return data


def display_pdf(pdf):
    """Follow the R6 ACTIVE direct viewer order and optional xdg-open fallback."""
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        print('PDF_VIEWER=NO_GRAPHICAL_SESSION')
        return
    try:
        info = pdf.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            print('PDF_VIEWER=UNSAFE_OUTPUT_REFUSED')
            return
        with pdf.open('rb') as stream:
            if stream.read(5) != b'%PDF-':
                print('PDF_VIEWER=INVALID_PDF')
                return
    except OSError as error:
        print(f'PDF_VIEWER=READ_REFUSED ({error})')
        return
    options = dict(cwd=pdf.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, close_fds=True)
    for name in ('evince', 'atril', 'okular', 'xpdf', 'zathura', 'mupdf', 'xdg-open'):
        program = shutil.which(name)
        if not program or not os.path.isabs(program):
            continue
        try:
            if name == 'xdg-open':
                subprocess.Popen([program, str(pdf)], start_new_session=True, **options)
                print('PDF_VIEWER=XDG_OPEN_REQUESTED_WINDOW_NOT_VERIFIED')
            else:
                print('Opening the saved PDF. Control returns after the attached viewer process exits.', flush=True)
                child = subprocess.Popen([program, str(pdf)], **options)
                print(f'PDF_VIEWER_PROCESS_EXIT={child.wait()}; window closure not independently verified.')
            return
        except OSError:
            continue
        except KeyboardInterrupt:
            print('PDF_VIEWER_WAIT_INTERRUPTED; saved PDF preserved.')
            return
    print('PDF_VIEWER=NOT_AVAILABLE; saved PDF preserved.')


def load_suite(suite, cache, reference_manifest=None):
    pinned_suite(suite, reference_manifest)
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(cache)
    sys.path[:0] = [str(Path(__file__).absolute().parent), str(suite / 'statistics')]
    # Load only the two pinned launcher helpers directly. No launcher directory
    # remains on the import search path during native evidence checks.
    import importlib.util
    for name in ('statistics_menu', 'statistics_s04_idle_menu'):
        spec = importlib.util.spec_from_file_location(name, suite / 'launcher' / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    import sources
    import report
    return sources, report


def describe_selection(campaign, nominal):
    from report import report_value

    print(f"  {campaign['label']} / {campaign['campaign_id']}")
    print(f"    purpose={campaign['purpose']} profile={campaign['profile']} "
          f"duration={campaign['duration_seconds']}s "
          f"runs requested/observed/eligible={campaign['requested']}/{campaign['observed']}/{len(campaign['samples'])}")
    print(f"    frequency={nominal['frequency_hz']} Hz | theoretical period={nominal['theoretical_period_ms']} ms")
    print(f"    producer parameters={report_value(campaign['parameters']) if campaign['parameters'] else 'NOT_AVAILABLE'}")
    print(f"    native campaign conditions={{{', '.join(f'{key}={value}' for key, value in campaign['native'].items() if isinstance(value, (str, int)))}}}")
    wiring = campaign['wiring']
    if isinstance(wiring, list):
        print('    verified wiring:')
        for line in wiring:
            print('      ' + line)
    print(f"    execution={[(c['index'], c['functions'], c['thread_cpus'], c['timing_binding']) for c in campaign['configs']]}")


def select_and_report(args, suite, work, sources, report):
    from statistics_menu import quit_or_number

    reference = reference_path(getattr(args, 'reference_manifest', None))
    print('Comparative Statistics - select comparison')
    print('1) S04 - Core vs Debug Idle vs Debug ACTIVE')
    two_way = getattr(args, 's06_two_way', False)
    print('2) S06 - Core vs Debug Idle' if two_way else
          '2) S06 - Core vs Debug Idle vs Debug ACTIVE')
    print('0) Back')
    selection = quit_or_number('Comparison (0 to return): ', 2)
    if selection is None:
        print('COMPARATIVE_STATUS=BACK')
        return 0
    concise = False
    if args.select_report_format:
        print('Select report format')
        print('1) Concise - On-screen summary table')
        print('2) Extended - Full PDF report')
        print('0) Back')
        chosen_format = quit_or_number('Report format (0 to return): ', 2)
        if chosen_format is None:
            print('COMPARATIVE_STATUS=BACK')
            return 0
        concise = chosen_format == 1
    # The student workflow keeps the same physical HOME admission in both
    # formats. An explicit diagnostic output path retains its prior behavior.
    home = safe_directory(str(Path.home())) if args.select_report_format or args.reports_root is None else None
    with_active06 = selection == 2 and not two_way
    family = 'S04' if selection == 1 else 'S06'
    producer = safe_directory(str(suite / sources.ACTIVE06_PRODUCER)) if with_active06 else None
    if family == 'S06':
        missing = []
        idle_record = suite / sources.IDLE06_PRODUCER / 'suite/common/runs_root.path'
        if not idle_record.exists() and not idle_record.is_symlink():
            missing.append('S06 Debug Idle')
        if with_active06:
            active_record = producer / 'S05_DEBUG_ACTIVE/suite/common/runs_root.path'
            if not active_record.exists() and not active_record.is_symlink():
                missing.append('S06 Debug ACTIVE')
        if missing:
            print('COMPARATIVE_STATUS=NO_CAMPAIGNS | ' + ', '.join(missing))
            return 3
    root, other = sources.registered(suite, family)
    registration = [suite / 'common/runs_root.path']
    if other is not None:
        registration.append(suite / sources.IDLE06_PRODUCER / 'suite/common/runs_root.path')
    protected = [suite, PACKAGE_ROOT, root]
    if reference is not None:
        protected.append(reference.parent)
    if other is not None:
        protected.append(other)
    protected.append(root.with_name(root.name + '-h4-active-evidence'))
    active_registration = None
    if with_active06:
        # Only this authenticated integrated producer may be contained in the suite.
        if producer != suite / sources.ACTIVE06_PRODUCER:
            raise ValueError('S06_ACTIVE_INTEGRATED_PRODUCER_LOCATION_MISMATCH')
        protected.append(producer)
        active_registration = sources.registered_active06(producer)
        if active_registration[0] != root / 'S06_DEBUG_ACTIVE':
            raise ValueError('S06_ACTIVE_CENTRAL_REGISTRATION_MISMATCH')
        protected.append(active_registration[0])
        registration.append(producer / 'S05_DEBUG_ACTIVE/suite/common/runs_root.path')
    registration_boundaries = [report.InputBoundary(str(path), 'FILE') for path in registration]
    registration_bytes = [sources.read(path) for path in registration]
    output = None
    if not concise:
        if args.reports_root is None:
            output = home / 'Benchmark Comparative Statistics Reports'
        else:
            output = safe_directory(str(Path(args.reports_root)), private=True)
        for path in protected:
            if path == output or path in output.parents or output in path.parents:
                raise ValueError('COMPARATIVE_OUTPUT_OVERLAPS_INPUT: ' + str(path))
    listings = sources.discover(family, root, other)
    labels = sources.FAMILIES[family]
    if with_active06:
        labels = sources.S06_ACTIVE_FAMILY
        listings = (*listings, sources.active06_reuse().discover_campaigns(producer))
    pairs = tuple(zip(labels, listings))
    missing = [label for label, listing in pairs if not listing]
    if missing:
        print('COMPARATIVE_STATUS=NO_CAMPAIGNS | ' + ', '.join(missing))
        return 3
    selection = []
    for label, listing in pairs:
        print(f'\n{label} | campaign directories (not yet admitted)')
        for number, campaign in enumerate(listing, 1):
            display = campaign.name
            if label == 'S06 Debug Idle':
                display = sources.idle06.campaign_display_name(campaign, suite / sources.IDLE06_PRODUCER)
            elif label == sources.S06_ACTIVE_LABEL:
                display = sources.active06_reuse().campaign_display_name(campaign, producer)
            print(f'{number}) {display}')
        print('0) Back')
        choice = quit_or_number('Campaign (0 to return): ', len(listing))
        if choice is None:
            print('COMPARATIVE_STATUS=CANCELLED')
            return 0
        selection.append((label, listing[choice - 1]))

    # Native verification is read-only. Confirm the actual admitted context
    # before calculating or publishing a report.
    campaigns = [sources.admit(label, path, suite, root, work, active06_producer=producer)
                 if with_active06 and label == sources.S06_ACTIVE_LABEL else
                 sources.admit(label, path, suite, root, work) for label, path in selection]
    print('\nSelected campaigns and admitted context')
    for campaign in campaigns:
        describe_selection(campaign, report.nominal(campaign['configs']))
    semantic_campaigns = [c for c in campaigns if sources.is_semantic_campaign(c)]
    if semantic_campaigns:
        print('SEMANTIC: extended native exposure differs from configured duration. Per-campaign descriptive statistics only; no matched-window, cross-campaign pooling or causal timing/resource comparison.')
        for campaign in semantic_campaigns:
            for row in campaign['rows']:
                sem = row['semantic']
                print(f"    Run {row['INDEX']}: configured={sem['nominal_duration_s']}s; planned active={sem['planned_active_window_s']}s; planned native={sem['planned_native_window_s']}s; actual records={row['sample_count']}; selected/recorded={len(sem['selected_signals'])}/{sem['recorded_signals']}")
    paths = [p for p in protected if p.exists()]
    paths += [p for campaign in campaigns for p in campaign['protected']]
    boundaries = report.Boundaries(paths, output)
    preview = args.design_preview
    if concise:
        question = 'Display the offline descriptive summary? [y/N]: '
    elif preview:
        print('DESIGN PREVIEW ONLY: numerical overlay assumes a common RAW scale; red lines assume 1 RAW unit = 1 microsecond. Neither is verified.')
        question = 'Publish the conditional layout preview (not a qualified comparison)? [y/N]: '
    else:
        print('Common RAW scale is unverified. The report will use separate axes.')
        question = 'Publish the offline descriptive comparison? [y/N]: '
    if input(question).strip().lower() != 'y':
        print('COMPARATIVE_STATUS=CANCELLED')
        return 0

    def recheck():
        pinned_suite(suite, reference)
        if (sources.registered(suite, family) != (root, other) or
                [sources.read(path) for path in registration] != registration_bytes):
            raise ValueError('REGISTRATION_CHANGED_BEFORE_OUTPUT')
        if with_active06 and sources.registered_active06(producer) != active_registration:
            raise ValueError('S06_ACTIVE_REGISTRATION_CHANGED_BEFORE_OUTPUT')
        for boundary in registration_boundaries:
            boundary.check()
        for campaign in campaigns:
            try:
                campaign['recheck']()
            except Exception as error:
                raise ValueError(f"{campaign['label']} / {campaign['campaign_id']}: {error}") from error

    if concise:
        from layout import show_summary
        projected, _, _ = report.project_campaigns(campaigns)

        def check_inputs():
            recheck()
            boundaries.check()

        show_summary(report.report_value(projected), check_inputs)
        print('COMPARATIVE_STATUS=DISPLAYED_CONCISE_SUMMARY')
        return 0

    prepared = report.prepare(family, campaigns, design_preview=preview)
    created = None
    if args.reports_root is None and not output.exists() and not output.is_symlink():
        recheck()
        boundaries.check()
        try:
            output.mkdir(mode=0o700)
            created = output.lstat()
        except FileExistsError:
            pass
    try:
        output = safe_directory(str(output), private=True)
        folder = report.publish(output, boundaries, prepared, recheck)
    except (Exception, KeyboardInterrupt):
        if created is not None:
            try:
                current = output.lstat()
                if (current.st_dev, current.st_ino) == (created.st_dev, created.st_ino):
                    output.rmdir()  # Leave any complete bundle or concurrent output intact.
            except OSError:
                pass
        raise
    print('COMPARATIVE_STATUS=' + ('PUBLISHED_CONDITIONAL_DESIGN_PREVIEW' if preview else 'PUBLISHED_DESCRIPTIVE'))
    print('Saved report bundle:', folder)
    if not args.no_viewer:
        display_pdf(folder / 'comparison.pdf')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--suite-root', required=True, help='Physical installed Benchmark+ suite containing this component')
    parser.add_argument('--reports-root',
                        help='Existing private report directory outside the suite and evidence; defaults to a dedicated HOME directory')
    parser.add_argument('--reference-manifest',
                        help='Packaged R8 reference manifest (fixed identity)')
    parser.add_argument('--design-preview', action='store_true', help='Explicit conditional layout only; does not verify the common RAW scale or nominal mapping')
    parser.add_argument('--s06-two-way', action='store_true', help='Explicit legacy diagnostic mode: selection 2 compares Core and Idle only')
    parser.add_argument('--select-report-format', action='store_true',
                        help='Offer Concise and Extended as in the student menu')
    parser.add_argument('--no-viewer', action='store_true', help='Keep the saved report and return without display')
    args = parser.parse_args(argv)
    try:
        suite = safe_directory(args.suite_root)
        reference = reference_path(args.reference_manifest)
        # No report/cache write in an input tree; no manual producer paths.
        with TemporaryDirectory(prefix='comparative-r2-', dir='/tmp') as temporary:
            work = Path(temporary).resolve()
            os.environ['MPLCONFIGDIR'] = str(work)
            sources, report = load_suite(suite, work, reference)
            return select_and_report(args, suite, work, sources, report)
    except (KeyboardInterrupt, EOFError):
        print('\nCOMPARATIVE_STATUS=CANCELLED')
        return 0
    except Exception as error:
        print('COMPARATIVE_STATUS=REFUSED | ' + str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
