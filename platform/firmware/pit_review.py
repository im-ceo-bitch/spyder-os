#!/usr/bin/env python3
"""Inspect raw Samsung PIT metadata offline. No device I/O or archive extraction.
Layout reference: Heimdall libpit.h/libpit.cpp, 28-byte header, 132-byte entries.
The block-size-or-offset field is ambiguous; never infer byte sizes or flash approval.
"""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

TARGETS = ('BOOT', 'RECOVERY', 'DTB', 'DTBO')
MAX_BYTES = 1024 * 1024

def parse(data):
    if not 28 <= len(data) <= MAX_BYTES:
        raise ValueError('Invalid PIT size')
    magic, count = struct.unpack_from('<II', data)
    end = 28 + 132 * count
    if magic != 0x12349876 or not 1 <= count <= 1024 or end > len(data):
        raise ValueError('Invalid PIT header or truncated entries')
    # Accept raw entries and common zero padding. Other trailer formats need review.
    if any(data[end:]):
        raise ValueError('Unrecognized nonzero PIT trailer')
    found = {key: [] for key in TARGETS}
    for i in range(count):
        pos = 28 + i * 132
        fields = struct.unpack_from('<9I', data, pos)
        raw_name = data[pos+36:pos+68]
        name = raw_name.split(b'\0', 1)[0].decode('ascii', errors='strict')
        if not name:
            continue
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', name):
            raise ValueError('Unrecognized partition name')
        if name in found:
            found[name].append({'binary_type': fields[0], 'device_type': fields[1], 'identifier': fields[2],
                                'block_size_or_offset_raw': fields[5], 'block_count_raw': fields[6]})
    return {'schema': 1, 'scope': 'offline PIT metadata, unverified target identity and block units',
            'sha256': hashlib.sha256(data).hexdigest(), 'entry_count': count,
            'partitions': found, 'partition_sizes_bytes': {name: None for name in TARGETS},
            'missing': [n for n, rows in found.items() if not rows],
            'ambiguous': [n for n, rows in found.items() if len(rows) > 1],
            'flash_allowed': False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pit', type=Path)
    args = p.parse_args()
    if not args.pit.is_file() or args.pit.stat().st_size > MAX_BYTES:
        p.error('Invalid PIT input')
    print(json.dumps(parse(args.pit.read_bytes()), indent=2))

if __name__ == '__main__':
    main()
