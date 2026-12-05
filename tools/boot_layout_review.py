#!/usr/bin/env python3
"""Offline audit of candidate RAM intervals against proposed uniLoader placement.
No hardware access, no relocation decisions, no image creation or flash permission.
"""
import argparse
import json
import struct
from pathlib import Path
from review_kernel import parse_dtb, review


def cell_count(node, key):
    value=node.get(key,b'')
    if len(value)!=4: raise ValueError('Missing cell count: '+key)
    count=int.from_bytes(value,'big')
    if count not in (1,2): raise ValueError('Unsupported cell count')
    return count


def regions(raw, ac, sc):
    width=4*(ac+sc)
    if not raw or len(raw)%width: raise ValueError('Invalid reg length')
    result=[]
    for i in range(0,len(raw),width):
        start=int.from_bytes(raw[i:i+4*ac],'big')
        size=int.from_bytes(raw[i+4*ac:i+width],'big')
        if size==0 or start+size>1<<64: raise ValueError('Invalid interval')
        result.append((start,start+size))
    return result


def overlaps(a,b): return a[0]<b[1] and b[0]<a[1]


def assess(nodes, payload, size):
    if payload<0 or size<=0 or payload+size>1<<64: raise ValueError('Invalid kernel placement')
    root=nodes['/']; res=nodes['/reserved-memory']
    ac,sc=cell_count(root,'#address-cells'),cell_count(root,'#size-cells')
    memory=[r for p,v in nodes.items() if p.count('/')==1 and v.get('device_type')==b'memory\0' for r in regions(v['reg'],ac,sc)]
    ac,sc=cell_count(res,'#address-cells'),cell_count(res,'#size-cells')
    reserved=[(p,r) for p,v in nodes.items() if p.startswith('/reserved-memory/') and p.count('/')==2 and 'reg' in v for r in regions(v['reg'],ac,sc)]
    if not memory or not reserved: raise ValueError('Missing memory inventory')
    span=(payload,payload+size)
    def fmt(r): return {'start':hex(r[0]),'end_exclusive':hex(r[1]),'bytes':r[1]-r[0]}
    return {'schema':1,'scope':'static candidate DTB only; not stock board memory evidence',
            'proposed_payload':fmt(span),'inside_single_ram_bank':any(a<=span[0] and span[1]<=b for a,b in memory),
            'memory_banks':[fmt(r) for r in memory], 'ram_bytes_declared':sum(b-a for a,b in memory),
            'reserved_intersections':[{'node':p,**fmt(r)} for p,r in reserved if overlaps(span,r)],
            'stock_memory_verified':False,'flash_allowed':False,
            'note':'Intersections need review against stock memory and the loader; never relocate automatically.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('candidate',type=Path);p.add_argument('--reviewed-config',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    try:
        r=review(a.candidate,a.reviewed_config,'bsp')
        result=assess(parse_dtb((a.candidate/'starlte.dtb').read_bytes()),0x90000000,r['image_memory_bytes'])
        result['kernel_sha256']=r['files']['Image']['sha256']
        with a.output.open('x') as f: json.dump(result,f,indent=2);f.write('\n')
        print('Layout review recorded; not permission to flash.')
    except (OSError,ValueError,KeyError,struct.error) as e:p.exit(1,f'BLOCKED: {e}\n')
if __name__=='__main__':main()
