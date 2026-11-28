"""S03-H4 R4.2 guided console interactions, adapted to the real S05 catalog.

Source: BENCHMARK_PLUS_ACTIVE_DDB1_ENGLISH_PORTABLE_R4_2_20261122,
CANDIDATE/tools/h4_active_student_one_run_R1_7_INTERACTIVE.py:
_guided_header, _guided_read, _guided_select_count,
_guided_select_unique_names, _guided_confirm_names,
i10_choose_operation, choose_view_interactively,
choose_monitor_period_interactively.

Adaptations: dynamic S05 names/types; no DDB/FileWriter selection screen;
NO paging/truncation, including catalogs with >99 names; validate FORCE
eligibility using S05 canonical catalog for all R/S; no access to original H4 launcher.
All functions in this module are offline console-only, never launch MARTe2.
"""

import h4_i12_reuse as h4


def _header(subtitle):
    print('\n' + '=' * 60)
    print(' MARTe Debug ACTIVE — S05 / S03-H4 R4.2 guided console')
    print('=' * 60)
    print(' ' + subtitle)


def _read(prompt):
    try:
        value = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print('\n Cancelled. MARTe2 was not started.')
        return None
    if value.lower() in ('0', 'q'):
        print(' Cancelled. MARTe2 was not started.')
        return None
    return value


def _confirm(prompt):
    while True:
        choice = _read(prompt)
        if choice is None:
            return None
        if choice.lower() == 'y':
            return True
        if choice.lower() in ('', 'n'):
            return False
        print(' Invalid confirmation. Enter y, N, or 0 to cancel.')


def select_count(signals):
    """Original R4.2 count logic, with scenario-specific maximum."""
    _header('Select number of distinct signals:')
    print(' Available signals: ' + str(len(signals)))
    print(' Minimum: 1; maximum: ' + str(len(signals)))
    print('   0 - Cancel, do not start MARTe2')
    while True:
        value = _read(' Number of signals [1]: ')
        if value is None:
            return None
        if value == '':
            return 1
        if value.isascii() and value.isdecimal() and len(value) <= 8 and 1 <= int(value) <= len(signals):
            return int(value)
        print(' Invalid quantity. Enter a whole number from 1 to '
              + str(len(signals)) + ', or 0 to cancel.')


def select_unique_names(signals, count):
    """Full unpaginated catalog on EACH signal choice, removing chosen names.

    R4.2 renumbers the remaining catalog after each selection. S05 adapts
    the two-digit entry cap, since large scenarios can exceed 99 signals.
    """
    if type(count) is not int or not 1 <= count <= len(signals):
        raise ValueError('Invalid guided signal count')
    remaining = list(signals)
    chosen = []
    while len(chosen) < count:
        _header('Select signal ' + str(len(chosen) + 1) + ' of ' + str(count) + ':')
        for number, name in enumerate(remaining, 1):
            dtype = signals[name]['type']
            print(f'   {number:>3} - {name:28s} {dtype}' +
                  (' [default]' if number == 1 else ''))
        print('   0 - Cancel, do not start MARTe2')
        while True:
            value = _read(' Signal [1]: ')
            if value is None:
                return None
            index = 1 if value == '' else (int(value) if value.isascii() and value.isdecimal() and len(value) <= 8 else -1)
            if 1 <= index <= len(remaining):
                name = remaining.pop(index - 1)
                chosen.append(name)
                print(' Signal selected: ' + name + '\n')
                break
            print(' Invalid choice. Select a displayed number, or 0 to cancel.')
    return tuple(chosen)


def confirm_names(names):
    _header('Selected signals — confirm before choosing operations:')
    for idx, name in enumerate(names, 1):
        print('   ' + str(idx) + ' - ' + name)
    print('   0 - Cancel, do not start MARTe2')
    return _confirm(' Confirm selected signals? [y/N]: ')


def choose_operation(name, force_permitted):
    """Preserve the R4.2 fifteen I11 combinations, retry disabled options."""
    _header('Select operation for ' + name + ':')
    options = {str(number): (operation, features)
               for number, operation, features in h4.I11_MENU}
    for number, operation, features in h4.I11_MENU:
        display = ' + '.join(part.upper() for part in features)
        suffix = ' [default]' if operation == 'combined' else ''
        if not force_permitted and 'force' in features:
            suffix += ' [not available for this signal]'
        print(' ' + str(number) + ' - ' + display + suffix)
    print(' 0 - Cancel, do not start MARTe2')
    while True:
        value = _read(' Operation [5]: ')
        if value is None:
            return None
        if value == '':
            value = '5'
        if value in options:
            op, features = options[value]
            if 'force' in features and not force_permitted:
                print(' FORCE is not permitted for this S05 signal or an additional target.'
                      ' Choose an operation without FORCE.')
                continue
            print(' Operation selected: ' + ' + '.join(x.upper() for x in features))
            return op
        print(' Invalid operation. Use a displayed number from 1-15, or 0 to cancel.')


def confirm_operations(operations):
    _header('Review selected operations (automatic S05 sources):')
    for name, op in operations.items():
        display = ' + '.join(x.upper() for x in h4.i11_features(op))
        print('   ' + name + ' : ' + display)
    print(' Sources: assigned automatically from the authenticated S05 scenario.')
    print('   0 - Cancel, do not start MARTe2')
    return _confirm(' Confirm selected operations? [y/N]: ')


def choose_view():
    """Original R4.2 CONCISE / VERBOSE choices, no source prompt."""
    _header('Select display mode:')
    print('   1 - CONCISE: main MARTe Debug results; launcher log retained')
    print('   2 - VERBOSE [default]: show launcher/debug log after the run')
    print('   0 - Cancel, do not start MARTe2')
    while True:
        value = _read(' Choice [2]: ')
        if value is None:
            return None
        if value == '1':
            print(' Display selected: CONCISE (full launcher log is retained)\n')
            return 'concise'
        if value in ('', '2'):
            print(' Display selected: VERBOSE\n')
            return 'verbose'
        print(' Invalid selection. Enter 1, 2, or 0.')


def choose_monitor_period():
    """Original R4.2 fixed choices, if MONITOR is present."""
    print('\n Select MONITOR polling period:')
    print(' 1 - 100 ms')
    print(' 2 - 250 ms')
    print(' 3 - 500 ms [default]')
    print(' 4 - 1000 ms')
    print(' 0 - Cancel before starting MARTe2')
    choices = {'1': 100, '2': 250, '3': 500, '4': 1000, '': 500}
    while True:
        value = _read(' Monitor period [3]: ')
        if value is None:
            return None
        if value in choices:
            return choices[value]
        print(' Invalid period; select 1, 2, 3, 4 or 0.')
