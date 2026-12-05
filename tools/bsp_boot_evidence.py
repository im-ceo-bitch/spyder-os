#!/usr/bin/env python3
"""Check BSP 002 QEMU evidence and compare loader placements offline, never authorize flashing."""
import argparse
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path
from boot_layout_review import assess
from review_kernel import parse_dtb

MARKERS = ['BEGIN v1', 'PROC_OK', 'SYS_OK', 'DEV_OK', 'PASS', 'HOLD']


def evidence(serial):
    serial = serial.replace("\r\n", "\n")
    if not re.search(r'^\[.*?\] Machine model: linux,dummy-virt\s*$', serial, re.M):
        raise ValueError('Not generic QEMU virt evidence')
    if not re.search(r'^\[.*?\] Run /init as init process\s*$', serial, re.M):
        raise ValueError('Missing PID 1 launch')
    if re.search(r'Kernel panic|Unable to handle kernel|\bOops:', serial, re.I):
        raise ValueError('Kernel error in log')
    observed = re.findall(r'^SPYDER_EARLY:(.+)$', serial, re.M)
    if observed != MARKERS:
        raise ValueError('Missing, repeated or out of order runtime markers')
    return {'machine': 'generic QEMU virt', 'runtime_markers': observed,
            'hardware_markers': re.findall(r'^SPYDER_HW:(.+)$', serial, re.M),
            'regulatory_db_missing': 'cfg80211: failed to load regulatory.db' in serial}


def audit(boot_zip, bsp_zip):
    with zipfile.ZipFile(boot_zip) as boot, zipfile.ZipFile(bsp_zip) as bsp:
        if boot.testzip() or bsp.testzip(): raise ValueError('Corrupt archive')
        r = json.loads(boot.read('kernel-review.json'))
        prior = json.loads(bsp.read('starlte-bsp/kernel-review.json'))
        if r != prior: raise ValueError('Boot evidence review differs from build review')
        image = bsp.read('starlte-bsp/candidate/Image')
        dt = bsp.read('starlte-bsp/candidate/starlte.dtb')
        for name, data in [('Image',image),('starlte.dtb',dt)]:
            if hashlib.sha256(data).hexdigest() != r['files'][name]['sha256'] or len(data) != r['files'][name]['bytes']:
                raise ValueError('Digest or size mismatch: '+name)
        if image[56:60] != b'ARM\x64': raise ValueError('Wrong image format')
        size = struct.unpack_from('<Q',image,16)[0]
        if size != r['image_memory_bytes'] or size < len(image): raise ValueError('Wrong image extent')
        serial = boot.read('serial.log').decode('utf-8')
        if 'Linux version '+r['kernel_version']+' ' not in serial: raise ValueError('Wrong kernel version in log')
        nodes = parse_dtb(dt)
        old = assess(nodes,0x90000000,size)
        new = assess(nodes,0x92000000,size)
        layout = json.loads(boot.read('layout.json'))
        if any(layout.get(k)!=v for k,v in old.items()) or layout.get('kernel_sha256') != r['files']['Image']['sha256']:
            raise ValueError('Layout evidence differs from recomputation')
        return {'schema':1,'kernel_sha256':r['files']['Image']['sha256'], 'qemu_log_sha256':hashlib.sha256(boot.read('serial.log')).hexdigest(),
                'qemu':evidence(serial),'original_loader_layout':old,'alternate_upstream_layout':new,
                'stock_memory_verified':False,'physical_boot_verified':False,'flash_allowed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('boot_zip',type=Path);p.add_argument('bsp_zip',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result = audit(a.boot_zip,a.bsp_zip)
    with a.output.open('x') as f: json.dump(result,f,indent=2);f.write('\n')

if __name__=='__main__': main()
