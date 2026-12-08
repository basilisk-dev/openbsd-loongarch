#!/usr/bin/env python3
"""Decode LoongArch MADT/MCFG firmware snapshots; this is not a hardware test.

Layouts follow ACPI 6.5 MADT types 17..23 and MCFG allocation entries.
Only reads table files; never accesses registers or modifies firmware.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import struct

# Packed ACPI layouts, including the subtable header and version byte.
MADT = {
    17: ('core', '<BBBIII', ('type', 'length', 'version', 'processor_id', 'core_id', 'flags')),
    18: ('lio', '<BBBQHBBII', ('type', 'length', 'version', 'address', 'size', 'cascade0', 'cascade1', 'cascade_map0', 'cascade_map1')),
    19: ('ht', '<BBBQH8B', ('type', 'length', 'version', 'address', 'size', *('cascade'+str(i) for i in range(8)))),
    20: ('eio', '<BBBBBQ', ('type', 'length', 'version', 'cascade', 'node', 'node_map')),
    21: ('msi', '<BBBQII', ('type', 'length', 'version', 'message_address', 'start', 'count')),
    22: ('bio', '<BBBQHHH', ('type', 'length', 'version', 'address', 'size', 'id', 'gsi_base')),
    23: ('lpc', '<BBBQHB', ('type', 'length', 'version', 'address', 'size', 'cascade')),
}


def table(path, signature):
    data = path.read_bytes()
    if len(data) < 36 or len(data) > 1024 * 1024:
        raise ValueError(f'{path}: invalid table size')
    if data[:4] != signature or struct.unpack_from('<I', data, 4)[0] != len(data):
        raise ValueError(f'{path}: signature/length mismatch')
    if sum(data) & 255:
        raise ValueError(f'{path}: checksum mismatch')
    return data, dict(sha256=hashlib.sha256(data).hexdigest(), length=len(data),
        revision=data[8], oem_id=data[10:16].decode('ascii', errors='replace'),
        oem_table_id=data[16:24].decode('ascii', errors='replace'))


def madt(data):
    if len(data) < 44:
        raise ValueError('MADT: truncated fixed header')
    offset = 44
    records = []
    core_ids, processor_ids = set(), set()
    while offset < len(data):
        if len(data) - offset < 2:
            raise ValueError('MADT: truncated subtable header')
        kind, size = data[offset:offset + 2]
        if size < 2 or size > len(data) - offset:
            raise ValueError('MADT: invalid subtable length')
        raw = data[offset:offset + size]
        record = dict(type=kind, length=size, offset=offset)
        if kind in MADT:
            name, fmt, fields = MADT[kind]
            if size < struct.calcsize(fmt):
                raise ValueError(f'MADT: truncated {name} entry')
            record.update(zip(fields, struct.unpack_from(fmt, raw)))
            record['kind'] = name
            if record['version'] != 1:
                record['unsupported_version'] = True
            if size > struct.calcsize(fmt):
                record['extension_hex'] = raw[struct.calcsize(fmt):].hex()
            if kind == 17:
                if record['core_id'] in core_ids or record['processor_id'] in processor_ids:
                    raise ValueError('MADT: duplicate core/processor ID')
                core_ids.add(record['core_id'])
                processor_ids.add(record['processor_id'])
                record['enabled'] = bool(record['flags'] & 1)
        else:
            record.update(kind='unknown', raw_hex=raw.hex())
        records.append(record)
        offset += size
    return records


def mcfg(data):
    if len(data) < 44 or (len(data) - 44) % 16:
        raise ValueError('MCFG: invalid allocation array size')
    records = []
    for offset in range(44, len(data), 16):
        address, segment, first, last, reserved = struct.unpack_from('<QHBBI', data, offset)
        if reserved or first > last or address & ((1 << 20) - 1):
            raise ValueError('MCFG: invalid allocation entry')
        end = address + ((last + 1) << 20)
        if end > 1 << 64:
            raise ValueError('MCFG: address range overflow')
        for prior in records:
            if segment == prior['segment'] and first <= prior['last_bus'] and last >= prior['first_bus']:
                raise ValueError('MCFG: overlapping bus ranges in segment')
        records.append(dict(base=address, base_hex=hex(address), segment=segment,
            first_bus=first, last_bus=last, mapped_start=address + (first << 20),
            mapped_end_exclusive=end))
    return records


def inspect(directory):
    apic, apic_meta = table(directory / 'APIC', b'APIC')
    config, config_meta = table(directory / 'MCFG', b'MCFG')
    topology = madt(apic)
    windows = mcfg(config)
    return dict(scope='firmware inventory only; no device attachment or hardware validation',
        madt=dict(**apic_meta, entries=topology,
            counts=dict(collections.Counter(r['kind'] for r in topology)),
            enabled_cores=sum(r.get('enabled', False) for r in topology)),
        mcfg=dict(**config_meta, allocations=windows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tables', type=Path, required=True,
        help='directory containing APIC and MCFG binary tables')
    args = parser.parse_args()
    try:
        result = inspect(args.tables)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
