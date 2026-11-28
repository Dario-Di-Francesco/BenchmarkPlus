"""Minimal S05 typed decoder for H4's existing UDP frame (OFFLINE ONLY).

S03-H4's wire header/entry structures are reused byte-for-byte. Its hardcoded
uint32 payload interpretation is adapted narrowly to S05 uint32 or float64.
No native UDP socket exists in this module and decoded data is NOT a scientific
PASS or a SAME_CYCLE synchronization claim.
"""
import math
import struct

import h4_i12_reuse as h4
from s05_debug_active_session import ActiveError, exact_float64_decimal

MAGIC = 0xDA7A57AD
HEADER = struct.Struct('<IIQI')    # Original I12 MAGIC, seq, timestamp, count
ENTRY = struct.Struct('<IQI')      # Original I12 id, timestamp, byte length
MAX_ENTRIES = 512
MAX_FRAME_BYTES = 1024 * 1024


def decode_s05_udp(packet, selected_ids, catalog, plan, forced_phase=None):
    """Decode selected pairs in existing H4 framing, checking size and type.

    `forced_phase` is None for normal baseline, or a mapping of exact selected
    source/signal pair to the expected float64 integer value during forcing.
    Every observed value is checked against its phase oracle where one exists.
    The generalized route supplies a separate DAG-aware phase catalog; legacy
    callers retain their original baseline catalog.
    """
    if type(packet) is not bytes or len(packet) > MAX_FRAME_BYTES or len(packet) < HEADER.size:
        raise ActiveError('Malformed/bounded UDP frame')
    selections = {(entry['source'],entry['signal']):entry for entry in plan['selected']}
    if (type(selected_ids) is not dict or set(selected_ids) != set(selections) or
            any(type(x) is not int or x < 0 or x > 0xffffffff for x in selected_ids.values()) or
            len(set(selected_ids.values())) != len(selected_ids)):
        raise ActiveError('UDP signal IDs missing, duplicate or invalid')
    if forced_phase is not None and (type(forced_phase) is not dict or
                                      not set(forced_phase).issubset(selections)):
        raise ActiveError('Unknown forced-phase UDP target')
    forced_phase = forced_phase or {}
    lookup = {sid:key for key,sid in selected_ids.items()}
    magic, sequence, timestamp, count = HEADER.unpack_from(packet)
    if magic != MAGIC or not (1 <= count <= MAX_ENTRIES):
        raise ActiveError('Invalid H4 UDP magic or count')
    offset, decoded = HEADER.size, {}
    for _ in range(count):
        if len(packet) - offset < ENTRY.size:
            raise ActiveError('Truncated H4 UDP entry')
        sid, sample_time, size = ENTRY.unpack_from(packet,offset)
        offset += ENTRY.size
        if sid not in lookup:
            raise ActiveError('UDP contains unselected signal ID')
        point,name = lookup[sid]
        row = catalog['signals'][name]
        n = row['elements']
        dtype = row['type']
        itemsize, fmt = (8,'d') if dtype == 'float64' else (4,'I') if dtype == 'uint32' else (None,None)
        if (itemsize is None or size != itemsize*n or size > len(packet)-offset or n != 1):
            raise ActiveError('UDP size, element count or dtype unsupported')
        numbers = struct.unpack_from('<'+fmt*n,packet,offset)
        offset += size
        if dtype == 'float64' and any(not math.isfinite(x) for x in numbers):
            raise ActiveError('Non-finite float64 UDP data')
        expected = row['expected']
        if (point,name) in forced_phase:
            if dtype != 'float64':
                raise ActiveError('FORCE observation is not float64')
            expected = exact_float64_decimal(str(forced_phase[(point,name)]))
        if expected is not None and numbers != (expected,):
            raise ActiveError(
                f'Wrong UDP value for selected phase/target: {point}/{name}; '
                f'expected={expected!r}; observed={numbers[0]!r}; '
                f'signal_id={sid}; sequence={sequence}; sample_timestamp={sample_time}')
        decoded[(point,name)] = tuple(numbers)
    if offset != len(packet):
        raise ActiveError('Trailing UDP frame bytes')
    return {'sequence':sequence, 'timestamp':timestamp, 'values':decoded,
            'observed_pairs':len(decoded), 'scientific_pass_claimed':False}
