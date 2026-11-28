"""Standard-library startup/dependency diagnostics; no installer or GUI.

Reference versions describe the accepted Ubuntu Phase 2 environment, not a
promise of compatibility for every newer or older package combination.
"""
import importlib
import sys

VERSION = 'Statistics Academic R2 Phase 3 portability candidate (2026-11-17)'
REFERENCE = 'Ubuntu 22.04.5 x86-64; Python 3.10.12; Matplotlib 3.5.1; NumPy 1.21.5'


def python_status(version=None):
    version = sys.version_info if version is None else version
    # Declared candidate scope, not a measured universal technical minimum.
    return tuple(version[:2]) >= (3, 10)


def rendering_status(importer=None):
    """Probe required imports/APIs without pyplot or report output creation."""
    importer = importlib.import_module if importer is None else importer
    records = []
    for name in ('numpy', 'matplotlib'):
        try:
            module = importer(name)
            version = str(getattr(module, '__version__', 'UNKNOWN'))
            if name == 'matplotlib':
                for module_name, attributes in (
                        ('matplotlib.figure', ('Figure',)),
                        ('matplotlib.backends.backend_pdf', ('PdfPages',)),
                        ('matplotlib.ticker', ('AutoMinorLocator', 'MaxNLocator'))):
                    api = importer(module_name)
                    for attribute in attributes:
                        if not callable(getattr(api, attribute, None)):
                            raise RuntimeError('required API unavailable: ' + module_name + '.' + attribute)
            else:
                if not callable(getattr(module, 'asarray', None)):
                    raise RuntimeError('required NumPy array API unavailable')
            records.append((name, 'IMPORT_OK', version))
        except Exception as exc:
            records.append((name, 'UNAVAILABLE_OR_INCOMPATIBLE', str(exc)))
    return records


def rendering_problem(records):
    failures = [name + ': ' + detail for name, state, detail in records
                if state != 'IMPORT_OK']
    if not failures:
        return None
    return ('Rendering dependencies unavailable or incompatible (' + '; '.join(failures) + '). '
            'Select a Python environment with working Matplotlib and NumPy; '
            'use --check-dependencies to inspect it. No automatic installation is performed.')


def require_rendering_dependencies():
    problem = rendering_problem(rendering_status())
    if problem:
        raise RuntimeError(problem)


def check_dependencies():
    print(VERSION)
    print('TARGET_REFERENCE=' + REFERENCE)
    print('PYTHON_EXECUTABLE=' + sys.executable)
    print('PYTHON_VERSION=' + '.'.join(str(x) for x in sys.version_info[:3]))
    if not python_status():
        print('PYTHON_STATUS=BELOW_DECLARED_BASELINE; use Python 3.10 or newer within the stated candidate scope.')
        print('DEPENDENCY_CHECK=FAILED; no analysis was attempted.')
        return 2
    print('PYTHON_STATUS=WITHIN_DECLARED_BASELINE')
    print('JSON_ANALYSIS=STANDARD_LIBRARY_ONLY')
    records = rendering_status()
    for name, state, detail in records:
        print(name.upper() + '_STATUS=' + state + '; detail=' + detail)
    problem = rendering_problem(records)
    if problem:
        print(problem)
        print('DEPENDENCY_CHECK=FAILED; JSON-only analysis remains available.')
        return 6
    print('DEPENDENCY_CHECK=PASS_IMPORT_SMOKE_ONLY')
    print('Headless PDF: use MPLBACKEND=Agg; no graphical session is required.')
    print('Interactive charts additionally require a working GUI backend and desktop session.')
    print('Import success is not target-machine qualification or real-time certification.')
    return 0
