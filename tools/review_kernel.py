#!/usr/bin/env python3
"""Offline inspection of a raw smoke artifact. Does not authorize flashing."""
import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import zlib
from block01_bundle import verify, regular
from bsp_candidate import digest, REQUIRED_CONFIG

MAX_IMAGE = 256 * 1024 * 1024
MAX_DTB = 2 * 1024 * 1024
MAX_CPIO = 1024 * 1024


def bounded_read(p, maximum):
    if p.is_symlink() or not p.is_file() or not 0 < p.stat().st_size <= maximum:
        raise ValueError(f'Invalid file size/type: {p}')
    return p.read_bytes()


def parse_dtb(data):
    if len(data) < 40:
        raise ValueError('Truncated FDT')
    magic, total, start, strings, reserve, version, last, _, nstrings, nstruct = struct.unpack_from('>10I', data)
    end = start + nstruct
    if (magic != 0xd00dfeed or total != len(data) or version != 17 or last > version or
        not 40 <= reserve < start or not 40 <= start <= end <= strings <= strings+nstrings <= total or start % 4):
        raise ValueError('Invalid FDT header')
    names = data[strings:strings+nstrings]
    nodes, stack = {}, []
    i = start
    while i+4 <= end:
        tag, = struct.unpack_from('>I', data, i); i += 4
        if tag == 1:
            stop = data.find(b'\0', i, end)
            if stop < 0: raise ValueError('Unterminated node')
            name = data[i:stop].decode('ascii'); i = (stop+4)&~3
            if '/' in name or (not stack and (name or nodes)) or (stack and not name):
                raise ValueError('Invalid node name')
            stack.append(name); path = '/'.join(stack) or '/'
            if path in nodes: raise ValueError('Duplicate node')
            nodes[path] = {}
        elif tag == 2:
            if not stack: raise ValueError('Unbalanced FDT')
            stack.pop()
        elif tag == 3:
            if not stack or i+8 > end: raise ValueError('Invalid property')
            size, off = struct.unpack_from('>II', data, i); i += 8
            stop = names.find(b'\0', off)
            if stop < 0 or i+size > end: raise ValueError('Invalid property bounds')
            name = names[off:stop].decode('ascii'); path = '/'.join(stack) or '/'
            if name in nodes[path]: raise ValueError('Duplicate property')
            nodes[path][name] = data[i:i+size]; i = (i+size+3)&~3
        elif tag == 4: continue
        elif tag == 9:
            if stack or '/' not in nodes or i != end: raise ValueError('Invalid FDT end')
            return nodes
        else: raise ValueError('Invalid FDT tag')
    raise ValueError('Missing FDT end')


def strings(value):
    if not value: return []
    if not value.endswith(b'\0'): raise ValueError('Malformed DT string list')
    return value[:-1].decode('ascii').split('\0')


def read_cpio(blob):
    obj = zlib.decompressobj(31)
    raw = obj.decompress(blob, MAX_CPIO+1)
    if not obj.eof or obj.unused_data or len(raw)>MAX_CPIO:
        raise ValueError('Invalid or oversized initramfs gzip')
    i = 0; items = {}
    while i+110 <= len(raw):
        if raw[i:i+6] != b'070701': raise ValueError('Invalid newc header')
        fields = [int(raw[j:j+8],16) for j in range(i+6,i+110,8)]
        start=i+110; end=start+fields[11]
        if not start < end <= len(raw) or raw[end-1] != 0: raise ValueError('Invalid newc name')
        name=raw[start:end-1].decode('ascii'); start=(end+3)&~3; end=start+fields[6]
        if end>len(raw) or name in items: raise ValueError('Invalid newc entry')
        items[name]=raw[start:end]; i=(end+3)&~3
        if name=='TRAILER!!!':
            if any(raw[i:]) or set(items)!={'dev','proc','sys','dev/console','init','TRAILER!!!'}:
                raise ValueError('Unexpected archive contents')
            spec=importlib.util.spec_from_file_location('early_build',Path(__file__).resolve().parents[1]/'boot/early/build.py')
            early=importlib.util.module_from_spec(spec); spec.loader.exec_module(early)
            early.validate_elf(items['init'])
            if gzip.decompress(early.archive(items['init']))!=raw: raise ValueError('Unexpected newc metadata')
            return raw,items['init']
    raise ValueError('Missing newc trailer')


def find_embedded(image, expected):
    offsets=[]
    # Raw ARM64 Image contains a compressed built-in initramfs. Bound every decode.
    for m in re.finditer(rb'\x1f\x8b\x08',image):
        try:
            obj=zlib.decompressobj(31)
            decoded=obj.decompress(image[m.start():m.start()+MAX_CPIO],len(expected)+1)
            if obj.eof and decoded==expected: offsets.append(m.start())
        except zlib.error: pass
    if len(offsets)!=1: raise ValueError('Expected one exact embedded gzip initramfs')
    return offsets[0]


def review(root, reviewed, profile="smoke"):
    if profile not in ("smoke", "bsp"): raise ValueError("Unknown review profile")
    manifest=verify(root)
    if digest(regular(reviewed.parent,reviewed.name))!=manifest['reviewed_config']:
        raise ValueError('Reviewed config digest mismatch')
    image=bounded_read(root/'Image',MAX_IMAGE)
    if len(image)<64 or image[56:60]!=b'ARM\x64': raise ValueError('Invalid ARM64 Image')
    _, memsize, flags=struct.unpack_from('<QQQ',image,8)
    if memsize<len(image) or flags&1: raise ValueError('Unexpected ARM64 memory size/endian')
    nodes=parse_dtb(bounded_read(root/'starlte.dtb',MAX_DTB))
    compatible=strings(nodes['/'].get('compatible',b''))
    if compatible[:2]!=['samsung,starlte','samsung,exynos9810']: raise ValueError('Wrong DTB target')
    raw,init=read_cpio(bounded_read(root/'initramfs.cpio.gz',MAX_CPIO))
    offset=find_embedded(image,raw)
    cfg=regular(root,'kernel.config').read_text().splitlines()
    options={k:v for line in cfg if line.startswith('CONFIG_') and '=' in line for k,v in [line.split('=',1)]}
    required=(*REQUIRED_CONFIG,'CONFIG_INITRAMFS_COMPRESSION_GZIP')
    if profile == 'smoke':
        required += ('CONFIG_SERIAL_AMBA_PL011','CONFIG_SERIAL_AMBA_PL011_CONSOLE','CONFIG_ARCH_VEXPRESS','CONFIG_ARM_GIC')
    else:
        required += ('CONFIG_SCSI_UFS_EXYNOS9810','CONFIG_DRM_PANFROST','CONFIG_DRM_S9P_DECON','CONFIG_S9P_ACPM','CONFIG_ARM_S9P_CPUFREQ','CONFIG_PCIE_EXYNOS9810','CONFIG_USB_DWC3_GADGET','CONFIG_TOUCHSCREEN_S6SY761')
    if any(options.get(k)!='y' for k in required): raise ValueError('Missing required '+profile+' configuration')
    version=re.search(rb'Linux version ([^\x00\s]+)',image)
    if not version: raise ValueError('Kernel version banner missing')
    version=version.group(1).decode('ascii')
    if manifest['kernel_commit'][:12] not in version: raise ValueError('Kernel version/commit mismatch')
    return {'schema':1,'target':manifest['target'],'kernel_commit':manifest['kernel_commit'],'kernel_version':version,'review_profile':profile,
            'files':manifest['files'],'reviewed_config_verified':True,'image_memory_bytes':memsize,'image_flags':flags,
            'dt_model':strings(nodes['/'].get('model',b'')),'dt_compatible':compatible,
            'dt_nodes':[{'path':p,'compatible':strings(v.get('compatible',b'')),'status':strings(v.get('status',b'')) or ['okay (implicit)']} for p,v in nodes.items() if 'compatible' in v],
            'embedded_initramfs':{'offset':offset,'uncompressed_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'init_bytes':len(init),'exact_match':True},
            'selected_config':{k:options.get(k,'not set') for k in ['CONFIG_DRM_PANFROST','CONFIG_SCSI_UFS_EXYNOS','CONFIG_USB_DWC3_EXYNOS','CONFIG_BRCMFMAC','CONFIG_SUSPEND','CONFIG_SERIAL_AMBA_PL011_CONSOLE']},
            'flash_allowed':False,'physical_boot_verified':False,'virtual_boot_verified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('directory',type=Path); p.add_argument('--reviewed-config',required=True,type=Path); p.add_argument('--output',required=True,type=Path); p.add_argument('--profile',choices=['smoke','bsp'],default='smoke'); a=p.parse_args()
    try:
        result=review(a.directory,a.reviewed_config,a.profile)
        with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        print('PASS: raw artifact integrity, exact target, embedded initramfs. Not physical boot evidence.')
    except (OSError,ValueError,TypeError,KeyError,struct.error,zlib.error) as e: p.exit(1,f'{e}\n')
if __name__=='__main__': main()
