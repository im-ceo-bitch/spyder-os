#!/usr/bin/env python3
"""Read-only audit of the exact uniLoader legacy relocation algorithm.
Accepts the GNU readelf -hSWlWs text from the existing review artifact.
Never produces an image or accesses a connected device.
"""
import argparse
import json
import re
from pathlib import Path

SYMBOLS = ('_head', '_start', '_reloc_start', '_reloc_end', '_reloc_size', '__bss_start', '__bss_end', '_stack_end')

def inspect(text):
    if not re.search(r'Machine:\s+AArch64\s*$', text, re.M):
        raise ValueError('Expected an AArch64 readelf report')
    sym = {}
    for line in text.splitlines():
        m = re.match(r'^\s*\d+:\s+([0-9a-fA-F]+)\s+\d+\s+\S+\s+\S+\s+\S+\s+\S+\s+(\S+)\s*$', line)
        if m and m[2] in SYMBOLS:
            value = int(m[1], 16)
            if m[2] in sym and sym[m[2]] != value:
                raise ValueError('Conflicting symbol: ' + m[2])
            sym[m[2]] = value
    if set(sym) != set(SYMBOLS):
        raise ValueError('Missing required relocation symbols')
    loads = []
    for line in text.splitlines():
        m = re.match(r'^\s*LOAD\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+([RWE ]+)\s+(0x[0-9a-fA-F]+)\s*$', line)
        if m:
            loads.append((*[int(m[i], 16) for i in range(1, 6)], m[6].strip().replace(' ', '')))
    if len(loads) != 1:
        raise ValueError('This audit only supports the reviewed single-LOAD ELF')
    _, va, pa, filesz, memsz, flags = loads[0]
    a = sym
    if not (va == pa == a['_head'] == a['_reloc_start'] < a['_start'] < va+filesz <= a['__bss_start'] <= a['__bss_end'] <= a['_stack_end'] == a['_reloc_end'] == va+memsz and a['_reloc_size'] == memsz and 0 < filesz <= memsz):
        raise ValueError('Unexpected ELF or linker layout')
    offset = a['_start'] - va
    copy = a['_reloc_size']
    if copy % 16:
        raise ValueError('Original 16-byte loop does not terminate cleanly')
    # The original loop starts at _start, NOT the start of the PT_LOAD segment.
    # This models the branch that copies memory, not the same-address shortcut.
    end = offset + copy
    return {'schema': 1, 'scope': 'legacy relocated path, static ELF text only',
            'load_base': hex(va), 'start_offset': offset,
            'load_file_bytes': filesz, 'load_memory_bytes': memsz,
            'original_copy_bytes': copy, 'original_copy_end_offset': end,
            'bytes_past_file_end': max(0, end-filesz),
            'bytes_past_memory_end': max(0, end-memsz),
            'candidate_initialized_copy_from_head_bytes': filesz,
            'rwx_segment': all(x in flags for x in 'RWE'),
            'source_load_address_verified': False,
            'physical_handoff_verified': False, 'flash_allowed': False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('readelf_report', type=Path)
    args = p.parse_args()
    if args.readelf_report.stat().st_size > 2_000_000:
        p.error('Report too large')
    print(json.dumps(inspect(args.readelf_report.read_text()), indent=2))

if __name__ == '__main__':
    main()
