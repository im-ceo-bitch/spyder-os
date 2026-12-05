#!/usr/bin/env python3
"""Fail-closed static gate for patched uniLoader; never authorizes flash."""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_bounds(syms, raw_size):
    head, start, end, file_end, file_size, entry, bss = (syms[k] for k in (
        '_head','_reloc_start','_reloc_end','_reloc_file_end','_reloc_file_size','_start','__bss_start'))
    if not (head == start and start <= entry < file_end <= bss <= end):
        raise ValueError('Invalid relocation/entry/BSS ordering')
    if file_size != file_end-start or not 0 < file_size <= raw_size <= bss-start:
        raise ValueError('Relocation would exceed file bytes or flat file exceeds BSS boundary')
    if raw_size != file_size:
        raise ValueError('Flat file size and relocation extent differ; inspect padding')
    return {'file_bytes':raw_size,'copy_bytes':file_size,'memory_bytes':end-start,'entry':hex(entry)}

def verify_literals(sections, syms):
    text = sections['.text']
    for name, expected in (('_rel_stack_base',syms['_reloc_start']),('_rel_stack_size',syms['_reloc_file_size']),('_linked_start',syms['_start'])):
        offset=syms[name]-text['address']
        if offset<0 or offset+8>len(text['data']) or struct.unpack_from('<Q',text['data'],offset)[0]!=expected:
            raise ValueError('Incorrect relocation literal: '+name)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','elf','raw','container','report','output'):
        p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args(); sys.path.insert(0,str(a.repo/'tools'))
    from starlte_boot_container import elf_layout, parse_container
    elf=a.elf.read_bytes(); raw=a.raw.read_bytes(); container=a.container.read_bytes(); report=json.loads(a.report.read_text())
    sections, syms=elf_layout(elf)
    bounds=verify_bounds(syms,len(raw)); verify_literals(sections,syms)
    for key,data in [('loader_binary_sha256',raw),('loader_elf_sha256',elf),('container_sha256',container)]:
        if report.get(key)!=sha(data): raise ValueError('Report hash mismatch: '+key)
    if parse_container(container)['kernel']!=raw or report.get('container_bytes')!=len(container):
        raise ValueError('Container mismatch')
    result={'schema':1,'scope':'static review only','relocation':bounds,'container_bytes':len(container),'container_sha256':sha(container),'flash_allowed':False,'blockers':['Source physical load address and overlap unverified','Actual partition dimensions and live memory map unverified','Recovery and unique-data backup unverified','Power reliability and unlock state unverified','Physical boot not tested']}
    with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print('Patched loader static gate passed. flash_allowed=false')
if __name__=='__main__': main()
