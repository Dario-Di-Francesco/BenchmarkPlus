"""Readable student archive and experiment names, independent of scientific IDs."""
from datetime import datetime
from pathlib import Path
import os
import re
import stat

PREFIX = 'S05_DEBUG_ACTIVE'
FIELDS = (('N','N'), ('M','M'), ('P','P'), ('SEED','SEED'),
          ('C','CONST_VALUE'), ('F','FREQ'), ('D','DURATION'))
STAMP = r'[0-9]{12}'
PATTERN = re.compile(PREFIX + ''.join(r'_'+short+r'(-?[0-9]+)' for short, _ in FIELDS)
                     + r'_(?P<stamp>'+STAMP+r')(?:_(?P<collision>0[1-9]|[1-9][0-9]{1,3}))?', re.ASCII)


COMPACT = re.compile(PREFIX + r'_ID(?P<id>[0-9a-f]{12})_(?P<stamp>'+STAMP+r')(?:_(?P<collision>0[1-9]|[1-9][0-9]{1,3}))?', re.ASCII)

def base_name(params, when=None, *, identifier=None):
    stamp = (when if when is not None else datetime.now()).strftime('%d%m%Y%H%M')
    name = PREFIX + ''.join(f'_{short}{params[key]}' for short, key in FIELDS) + '_' + stamp
    # Leave room for the collision suffix on ordinary Linux filesystems.
    if len(name.encode('ascii')) > 250:
        if identifier is None or not re.fullmatch(r'S05_[0-9a-f]{12}', identifier):
            raise ValueError('Canonical scenario identity required for long descriptive names')
        # A filesystem limit must not change the scientific input domain.
        return PREFIX + '_ID' + identifier[4:] + '_' + stamp
    return name


def _name_match(name):
    m = PATTERN.fullmatch(name) or COMPACT.fullmatch(name)
    if not m:
        raise ValueError('Invalid descriptive S05 name')
    stamp = datetime.strptime(m['stamp'], '%d%m%Y%H%M')
    if m['collision'] is not None and not 1 <= int(m['collision']) <= 9999:
        raise ValueError('Invalid descriptive name collision suffix')
    suffix = '' if m['collision'] is None else f'_{int(m["collision"]):02d}'
    return m, stamp, suffix


def params_from_name(s05, name):
    m, _, _ = _name_match(name)
    if m.re is COMPACT:
        params = s05.verify('S05_' + m['id'])['params']
    else:
        params = s05.normalized_params({key: m.group(i) for i, (_, key) in enumerate(FIELDS, 1)})
    validate_name(s05, name, params)
    return params


def validate_name(s05, name, params):
    if name == legacy_name(s05, 'S05_'+s05.scenario_id(params), {'params': params}):
        return name
    _, stamp, suffix = _name_match(name)
    canonical = base_name(params, stamp, identifier='S05_'+s05.scenario_id(params))
    if name != canonical + suffix:
        raise ValueError('Descriptive name differs from authenticated scenario parameters or is noncanonical')
    return name


def _owned_dir(path):
    if (path.is_symlink() or not path.is_dir() or path.resolve(strict=True) != path.absolute()
            or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077):
        raise ValueError('Student archive directory must be physical and owner-private (0700)')
    return path


def archive_root(s05):
    return s05.SCENARIOS.parent / 'student_scenarios'


def allocate(parent, params, when=None, *, identifier=None):
    _owned_dir(parent)
    name = base_name(params, when, identifier=identifier)
    for i in range(10000):
        target = parent / (name if i == 0 else f'{name}_{i:02d}')
        try:
            target.mkdir(mode=0o700)
        except FileExistsError:
            continue
        return _owned_dir(target)
    raise ValueError('Descriptive name collision limit reached; existing folders preserved')


def _regular_bytes(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
            info.st_uid != os.getuid() or info.st_mode & 0o133):
        raise ValueError('Student scenario member must be a regular file without links')
    return path.read_bytes()


def verify_archive(s05, folder):
    root = _owned_dir(archive_root(s05))
    folder = _owned_dir(Path(folder))
    if folder.parent != root:
        raise ValueError('Unexpected student scenario directory')
    params = params_from_name(s05, folder.name)
    identifier = 'S05_' + s05.scenario_id(params)
    info = s05.verify(identifier)
    if info['params'] != params:
        raise ValueError('Student scenario identity mismatch')
    if {p.name for p in folder.iterdir()} != set(s05.ARCHIVE_FILES):
        raise ValueError('Incomplete or unexpected student scenario members; archive preserved')
    canonical = s05.scenario_folder(identifier)
    for member in s05.ARCHIVE_FILES:
        if _regular_bytes(folder/member) != _regular_bytes(canonical/member):
            raise ValueError('Student scenario archive differs from authenticated source: '+member)
    return identifier, info


def create(s05, params, when=None):
    params = s05.normalized_params(params)
    identifier = 'S05_' + s05.scenario_id(params)
    base_name(params, when, identifier=identifier)
    root = archive_root(s05)
    root.mkdir(mode=0o700, exist_ok=True)
    _owned_dir(root)
    old_mask = os.umask(0o077)
    try:
        _, canonical, info = s05.generate(params)
    finally:
        os.umask(old_mask)
    folder = allocate(root, params, when, identifier=identifier)
    if folder.name.startswith(PREFIX+'_ID'):
        print('Long name: the canonical ID is used in the directory name; all parameters are retained in scenario.json.')
    # Copy the original six files without renaming or changing their contents.
    # Keep the original manifest last as completion marker; never overwrite.
    for member in s05.ARCHIVE_FILES:
        data = _regular_bytes(canonical/member)
        fd = os.open(folder/member, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
    identifier, verified = verify_archive(s05, folder)
    return folder, identifier, verified


def legacy_name(s05, identifier, info):
    """Display-only authenticated legacy identity; never infer a creation date."""
    params = info['params']
    canonical = 'S05_'+s05.scenario_id(params)
    if identifier != canonical:
        raise ValueError('Legacy identity differs from authenticated parameters')
    name = s05.new_scenario_name(params, 'LEGACY_'+canonical[4:])
    if len(name.encode('ascii')) > 250:
        return PREFIX+'_ID'+canonical[4:]+'_LEGACY'
    return name
