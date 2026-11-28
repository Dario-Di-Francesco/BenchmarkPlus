"""Authenticated raw FileWriter reader for the installed S04 R4.2-B ACTIVE adapter.

The native validator is always the admission authority. This module reads the
already admitted, local run BIN/CSV for descriptive charts. It never treats the
historical standalone RAW ZIP as an acceptable live campaign.
"""
from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
import struct

from . import s04_active_adapter as gate
from .s04_adapter import _samples_from_bin, SourceError

FIELDS = ('Counter', 'Time', 'CycleTime', 'SentinelScalarA', 'SentinelScalarB',
          'SentinelVector0', 'SentinelVector1', 'SentinelVector2')
MAX_RAW_BYTES = 16_000_000


def decode_filewriter(binary: bytes, csv_bytes: bytes):
    """Compare the exact 8 UINT32 columns, including all original zero values."""
    if not binary or len(binary) > MAX_RAW_BYTES or len(csv_bytes) > MAX_RAW_BYTES:
        raise gate.ActiveError('ACTIVE_RAW_SIZE_INVALID')
    try:
        values = _samples_from_bin(binary)  # Identical R5.2 header/layout rule.
        rows = tuple(struct.iter_unpack('<8I', binary[232:]))
        content = csv_bytes.decode('utf-8', 'strict')
        reader = csv.reader(io.StringIO(content, newline=''))
        if tuple(next(reader, ())) != FIELDS:
            raise gate.ActiveError('ACTIVE_CSV_FIELDS_MISMATCH')
        count = 0
        for cells in reader:
            if len(cells) != 8 or not all(cell.isascii() and cell.isdecimal()
                                            and (cell == '0' or not cell.startswith('0'))
                                            for cell in cells):
                raise gate.ActiveError('ACTIVE_CSV_ROW_INVALID')
            if count >= len(rows) or tuple(map(int, cells)) != rows[count]:
                raise gate.ActiveError('ACTIVE_BIN_CSV_MISMATCH')
            count += 1
        if count != len(rows) or len(values) != len(rows):
            raise gate.ActiveError('ACTIVE_RAW_RECORD_COUNT_MISMATCH')
    except (UnicodeError, ValueError, struct.error, SourceError, csv.Error) as exc:
        raise gate.ActiveError('ACTIVE_RAW_PARSE_FAILED') from exc
    return rows, values


def _raw_one(context, index: int):
    if type(index) is not int or not 1 <= index <= len(context['rows']):
        raise gate.ActiveError('ACTIVE_RAW_RUN_INDEX_INVALID')
    source = context['root']
    camp = context['campaign'] / f'run_{index:03d}'
    receipt = context['module'].old.get_json(camp / 'receipt.json')
    evidence = gate.physical_dir(receipt['evidence_dir'])
    report = context['module'].old.get_json(evidence / 'h4_i10_result.json')
    original = report.get('original_h4_evidence') or {}
    locator = original.get('run_dir')
    if not isinstance(locator, str) or not locator.startswith('/'):
        raise gate.ActiveError('ACTIVE_ORIGINAL_RUN_LOCATOR_MISSING')
    root = gate.physical_dir(locator)
    if root.parent != source or not root.name.endswith('_S03H4_' +
            (report.get('trace_plan') or {}).get('profile', '') + '_launcher'):
        raise gate.ActiveError('ACTIVE_RAW_RUN_OUTSIDE_REGISTERED_ROOT')
    # Re-read the original manifest that the independently pinned R4.2-B
    # validator already checked. Never trust a fresh self-asserted digest alone.
    manifest = gate.regular(root / 'results.sha256', 80_000)
    entries = {}
    import re
    for line in manifest.decode('ascii').splitlines():
        m = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)', line)
        if not m or m[2] in entries:
            raise gate.ActiveError('ACTIVE_RAW_MANIFEST_INVALID')
        entries[m[2]] = m[1]
    for name in ('s03_output.bin', 's03_output.csv'):
        if name not in entries:
            raise gate.ActiveError('ACTIVE_RAW_NOT_MANIFESTED:' + name)
    binary = gate.regular(root / 's03_output.bin', MAX_RAW_BYTES)
    csv_bytes = gate.regular(root / 's03_output.csv', MAX_RAW_BYTES)
    binsha, csvsha = gate.sha(binary), gate.sha(csv_bytes)
    if binsha != entries['s03_output.bin'] or csvsha != entries['s03_output.csv']:
        raise gate.ActiveError('ACTIVE_RAW_DIGEST_MISMATCH')
    rows, values = decode_filewriter(binary, csv_bytes)
    official = context['module'].old.get_json(evidence / 'h4_active_result.json')
    advertised = (official.get('binary') or {}).get('records')
    if advertised != len(rows) or official.get('csv_equals_binary') is not True:
        raise gate.ActiveError('ACTIVE_OFFICIAL_RAW_REPORT_DISAGREES')
    if context['rows'][index - 1]['binary_records_reported'] != len(rows):
        raise gate.ActiveError('ACTIVE_RAW_RECEIPT_COUNT_DISAGREES')
    return {'index': index, 'rows': rows, 'values': values,
            'binary_sha256': binsha, 'csv_sha256': csvsha,
            'raw_run_dir': str(root), 'force_phases':
                (official.get('binary') or {}).get('force_phases') or {}}


def load_raw(context, selected=None):
    """Called only after the unchanged native R4.2-B validator admitted context."""
    indexes = ([selected] if selected is not None else range(1, len(context['rows']) + 1))
    result = [_raw_one(context, index) for index in indexes]
    if not result:
        raise gate.ActiveError('ACTIVE_NO_VERIFIED_RAW_RUNS')
    return result


def recheck_raw(context, prior):
    """Re-admit input and verify the same BIN/CSV hashes before every publish."""
    gate.recheck(context)
    for item in prior:
        current = _raw_one(context, item['index'])
        if (current['binary_sha256'] != item['binary_sha256'] or
                current['csv_sha256'] != item['csv_sha256'] or
                current['raw_run_dir'] != item['raw_run_dir']):
            raise gate.ActiveError('ACTIVE_RAW_CHANGED_BEFORE_PUBLICATION')
