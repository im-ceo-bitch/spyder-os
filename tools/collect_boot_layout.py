#!/usr/bin/env python3
"""Collect only layout metadata from an authorized SM-G960F, read-only, no root.
No reboot, partition contents, raw FDT, serial numbers, or full system logs.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path


def query(adb, *args):
    try:
        p = subprocess.run([adb,*args],capture_output=True,timeout=10)
        if p.returncode == 0 and not p.stderr and len(p.stdout)<=65536:
            return p.stdout
    except (OSError,subprocess.TimeoutExpired):
        pass
    return None


def collect(adb):
    def text(*args):
        b=query(adb,*args)
        return b.decode('ascii',errors='replace').strip() if b is not None else ''
    if text('get-state') != 'device': raise ValueError('Connect exactly one authorized ADB device')
    if text('shell','getprop','ro.product.model') != 'SM-G960F' or text('shell','getprop','ro.product.device') != 'starlte':
        raise ValueError('Expected SM-G960F/starlte')
    def read_cells(path):
        b=query(adb,'exec-out','cat',path)
        if not b or len(b)%4 or len(b)>4096: return None
        return [int.from_bytes(b[i:i+4],'big') for i in range(0,len(b),4)]
    def children(path, pattern):
        names=text('shell','ls','-1',path).splitlines()
        return {n:read_cells(path+'/'+n+'/reg') for n in names if re.fullmatch(pattern,n)}
    dt={}
    for base in ('/proc/device-tree','/sys/firmware/devicetree/base'):
        mem=children(base,r'memory(?:@[0-9a-fA-F,]+)?')
        if not any(v is not None for v in mem.values()): continue
        res=base+'/reserved-memory'
        dt={'source':base,'address_cells':read_cells(base+'/#address-cells'),'size_cells':read_cells(base+'/#size-cells'),
            'memory_reg_cells':mem,'reserved_address_cells':read_cells(res+'/#address-cells'),
            'reserved_size_cells':read_cells(res+'/#size-cells'),
            'reserved_reg_cells':children(res,r'[a-zA-Z0-9_-]+@[0-9a-fA-F,]+')}
        break
    sizes={}
    for name,dev in {'BOOT':'sda10','RECOVERY':'sda11','DTB':'sda8','DTBO':'sda9'}.items():
        b=text('shell','cat','/sys/class/block/'+dev+'/size')
        sizes[name]=int(b)*512 if re.fullmatch(r'[0-9]{1,14}',b) and int(b)>0 else None
    # No raw properties exported except validated state tokens.
    lock=text('shell','getprop','ro.boot.flash.locked')
    return {'schema':1,'model':'SM-G960F','device':'starlte','source':'existing Android ADB, read only',
            'flash_locked':lock if lock in ('0','1') else None,'partition_sizes_bytes':sizes,
            'device_tree_layout':dt or None,'flash_allowed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--adb',default='adb');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    try:
        data=collect(a.adb)
        with a.output.open('x') as f:json.dump(data,f,indent=2);f.write('\n')
    except (OSError,ValueError) as e:p.exit(1,str(e)+'\n')
    print('Report written; null means unavailable. No device writes performed.')

if __name__=='__main__': main()
