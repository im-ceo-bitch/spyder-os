#!/usr/bin/env python3
"""Build a pinned, offline starlte review candidate; never talks to a phone."""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO/'tools'), str(REPO/'platform/boot')]
import starlte_boot_container as container
from review_kernel import parse_dtb, read_cpio
from verify_elf_004 import validate as validate_elf
from build_local_review_004 import INPUTS, extract_pinned, sha, run
from build_init import build as build_init

TEXT = 0x85000000
KERNEL = 0x92000000
RAMDISK = 0x84000000
BOOT_SIZE = 57671680  # physical readback length in owner screenshot
STOCK_RAM = [(0x80000000,0xbc800000),(0xc0000000,0xe0000000),(0xe1900000,0xff800000),(0x880000000,0x900000000)]
# Fixed reservations from the uploaded TWRP map. Dynamic firmware regions unresolved.
STOCK_FIXED = [(0x80000000,0x80001000),(0xaf800000,0xb1800000),(0xb8000000,0xb8200000),
               (0xc0000000,0xc0080000),(0xe1900000,0xe3700000),(0xf0000000,0xf9200000),
               (0xf9200000,0xfb200000),(0xfb200000,0xfda00000),(0xfda00000,0xff608000),(0xff800000,0x100000000)]
# Nonempty dummy ramdisk and ~301KB stock DTB; reserve an extra margin for each.
SBOOT_WINDOWS = [(0x89000000,0x89100000),(0x8a000000,0x8a100000)]


def fdt_replace(blob, path, key, replacement):
    """Modify exactly one existing FDT property; preserve all other properties."""
    original = parse_dtb(blob)
    if path not in original or key not in original[path]: raise ValueError('Missing property')
    h=list(struct.unpack_from('>10I',blob)); i=h[2]; end=i+h[9]; names=blob[h[3]:h[3]+h[8]]; stack=[]
    while i<end:
        tag=struct.unpack_from('>I',blob,i)[0]; i+=4
        if tag==1:
            stop=blob.index(0,i,end); stack.append(blob[i:stop].decode('ascii')); i=(stop+4)&~3
        elif tag==2: stack.pop()
        elif tag==3:
            size,off=struct.unpack_from('>II',blob,i); i+=8
            name=names[off:names.index(0,off)].decode('ascii'); stop=(i+size+3)&~3
            if ('/'.join(stack) or '/')==path and name==key:
                data=replacement+bytes(-len(replacement)%4); delta=len(data)-(stop-i)
                new=bytearray(blob[:i]+data+blob[stop:]); h[1]+=delta; h[3]+=delta; h[9]+=delta
                struct.pack_into('>10I',new,0,*h); struct.pack_into('>I',new,i-8,len(replacement))
                original[path][key]=replacement
                if parse_dtb(bytes(new))!=original: raise ValueError('Unexpected FDT property delta')
                return bytes(new)
            i=stop
        elif tag==4: pass
        elif tag==9: break
        else: raise ValueError('Unknown FDT tag')
    raise ValueError('Property not found')


def correct_dtb(blob, root_device=None):
    if sha_bytes(blob) != '5ee417a581a553c5a6486165e26fd163631cd64ac2f7fd6785ed49f9e9b36f9b':
        raise ValueError('Expected pinned Platform 006 corrected DTB')
    nodes=parse_dtb(blob)
    reg=nodes['/memory@80000000']['reg']; old=bytes.fromhex('00000000e19000001e700000'); new=bytes.fromhex('00000000e19000001df00000')
    if reg.count(old)!=1: raise ValueError('Unexpected memory bank')
    blob=fdt_replace(blob,'/memory@80000000','reg',reg.replace(old,new))
    if root_device is not None:
        if len(root_device)>=64 or not re.fullmatch(r'/dev/(?:mmcblk[0-9]+p[1-9][0-9]*|sd[a-z][1-9][0-9]*)',root_device):
            raise ValueError('Require an explicit partition device path')
        args=nodes['/chosen']['bootargs'].rstrip(b'\0')
        if b'spyder.root=' in args: raise ValueError('Unexpected existing root device')
        blob=fdt_replace(blob,'/chosen','bootargs',args+b' spyder.root='+root_device.encode()+b'\0')
    return blob


def sha_bytes(data): return hashlib.sha256(data).hexdigest()


def overlap(a,b): return a[0]<b[1] and b[0]<a[1]


def audit_spans(spans, candidate_dtb, reference_dtb):
    report={}
    for name,(a,b) in spans.items():
        if b<=a or not any(x<=a and b<=y for x,y in STOCK_RAM): raise ValueError('Not in stock RAM: '+name)
        if any(overlap((a,b),v) for v in STOCK_FIXED+SBOOT_WINDOWS): raise ValueError('Stock fixed/S-Boot overlap: '+name)
        result=container.span_audit(candidate_dtb,reference_dtb,a,b-a)
        if not result['static_pass']: raise ValueError('Candidate/reference reservation overlap: '+name)
        report[name]={'start':hex(a),'end_exclusive':hex(b),'bytes':b-a,'candidate_reference_static_pass':True}
    for i,(n,a) in enumerate(spans.items()):
        for m,b in list(spans.items())[i+1:]:
            if overlap(a,b): raise ValueError('Live range overlap: '+n+'/'+m)
    return report


def elf_geometry(data):
    fields=struct.unpack_from('<16sHHIQQQIHHHHHH',data)
    entry,phoff,phsize,phnum=fields[4],fields[5],fields[9],fields[10]
    if entry!=TEXT or phsize!=56: raise ValueError('Unexpected loader entry')
    end=TEXT
    for i in range(phnum):
        t,f,o,v,p,fs,ms,al=struct.unpack_from('<IIQQQQQQ',data,phoff+i*phsize)
        if t==1: end=max(end,v+ms)
    return end


def build(source,reference,bsp,out,root_device=None):
    if out.exists() or out.is_symlink() or out.resolve().is_relative_to(REPO): raise ValueError('Output must be new and outside repository')
    for tool in ('clang','ld.lld','llvm-objcopy','llvm-ar','make','patch','readelf','gzip'):
        if not shutil.which(tool): raise ValueError('Missing '+tool)
    for name,path in [('source',source),('reference',reference),('bsp',bsp)]:
        if sha(path)!=INPUTS[name]: raise ValueError('Unreviewed '+name)
    out.mkdir(parents=True); log=out/'build.log'
    for name,path in [('source',source),('reference',reference),('bsp',bsp)]: extract_pinned(path,out/name,INPUTS[name])
    s=out/'source/galaxy-s9plus-mainline-linux-main/bootloader/uniLoader'; b=out/'bsp/starlte-bsp/candidate'
    expected=json.loads((REPO/'devices/starlte/uniloader-source.json').read_text())['files']
    actual={f.relative_to(s).as_posix():sha(f) for f in s.rglob('*') if f.is_file()}
    if expected!=actual: raise ValueError('Unexpected source inventory')
    patches=[REPO/'platform/boot/patches/uniloader-bounded-relocation.review.patch',REPO/'platform/boot/patches/uniloader-noload-004.patch',HERE/'handoff.patch']
    if [sha(p) for p in patches[:2]]!=['be4f9f06ffb6a8ec2e20d86ca3cd79ee4e94c55048f54746a46f4bb7f8a25395','50d93e0a45f4a4fa2dd2ef8980336ca4fd963f04ddc9b1ad65c60ba18c5c502e']:
        raise ValueError('Unexpected base patch')
    for p in patches: run(['patch','-p1','--fuzz=0','--batch','--forward'],cwd=s,log=log,stdin=p.read_bytes())
    corrected=correct_dtb((REPO/'platform/devices/samsung/starlte/review/rkp-006.dtb.review-only').read_bytes(),root_device)
    img=(b/'Image').read_bytes()
    if sha_bytes(img)!=container.IMAGE_HASH or img[56:60]!=b'ARMd': raise ValueError('Unexpected BSP Image')
    off,size,flags=struct.unpack_from('<QQQ',img,8)
    if size<len(img) or off>KERNEL or (KERNEL-off)%0x200000 or not(flags&8) or flags&1: raise ValueError('Invalid ARM64 Image geometry')
    initdir=out/'init'; build_init(REPO,initdir,'clang'); rd=(initdir/'initramfs.cpio.gz').read_bytes()
    _,init=read_cpio(rd)
    if b'SPYDER008:PID1_ALIVE' not in init or b'SPYDER_ROOT:EXEC_INIT' not in init: raise ValueError('Missing new PID1 markers')
    (s/'blob/Image').write_bytes(img); (s/'blob/dtb').write_bytes(corrected); (s/'blob/ramdisk').write_bytes(rd)
    env=dict(os.environ,LC_ALL='C',TZ='UTC',SOURCE_DATE_EPOCH='1796428800')
    cmd=['make','ARCH=aarch64','LLVM=1','CROSS_COMPILE=aarch64-linux-gnu-','GIT_VERSION_TAG=bcee6014fc2e-spyder008','BUILD_DATE=2026-12-05']
    run(cmd+['spyder_starlte_008_defconfig'],cwd=s,log=log,env=env)
    config=set((s/'.config').read_text().splitlines())
    required={'CONFIG_POSITION_INDEPENDENT=y','CONFIG_EXYNOS_9810=y','CONFIG_SAMSUNG_STARLTE=y','CONFIG_TEXT_BASE=0x85000000','CONFIG_PAYLOAD_ENTRY=0x92000000','CONFIG_RAMDISK_ENTRY=0x84000000','CONFIG_LIBFDT=y','# CONFIG_RAMDISK_NO_COPY is not set'}
    if not required<=config: raise ValueError('Unexpected resolved config')
    run(cmd+['-j4'],cwd=s,log=log,env=env)
    elf=(s/'uniLoader.o').read_bytes(); raw=(s/'uniLoader').read_bytes(); validated=validate_elf(elf,raw,img,corrected)
    # Validate external ramdisk also appears exactly once in the loader bytes.
    if raw.count(rd)!=1: raise ValueError('External initramfs embedding mismatch')
    donor=out/'reference/ztos-device-samsung-starlte-main/prebuilts/boot/ztos-starlte-boot.img'
    ref,dt_info,ref_dtb=container.inspect_reference(donor.read_bytes())
    spans=audit_spans({'loader':(TEXT,elf_geometry(elf)), 'kernel':(KERNEL,KERNEL+size),'ramdisk':(RAMDISK,RAMDISK+len(rd))},corrected,ref_dtb)
    built=container.pack(ref,raw); parsed=container.parse_container(built)
    if parsed['kernel']!=raw or parsed['dt']!=ref['dt'] or parsed['addresses']!=ref['addresses'] or len(built)>BOOT_SIZE: raise ValueError('Container roundtrip or size failed')
    review=out/'review'; review.mkdir()
    (review/'starlte-container-008-REVIEW-ONLY.bin').write_bytes(built)
    (review/'initramfs.cpio.gz').write_bytes(rd); (review/'starlte.dtb.review-only').write_bytes(corrected)
    report={'schema':1,'target':'SM-G960F/starlte','flash_allowed':False,'physical_boot_verified':False,
            'container_sha256':sha_bytes(built),'container_bytes':len(built),'physical_boot_partition_bytes':BOOT_SIZE,
            'headroom_bytes':BOOT_SIZE-len(built),'elf':validated,'spans':spans,'root_device':root_device,
            'rootfs_present':False,'external_init_sha256':sha_bytes(rd),'kernel_rebuilt':False,
            'kernel_source_commit':'8cd9520d35a6c38db6567e97dd93b1f11f185dc6','source_inputs':INPUTS,
            'patches':{p.name:sha(p) for p in patches},'remaining':['Physical handoff and Linux/PID1 unverified','Dynamic firmware regions and pstore ownership unresolved','Qt ARM64 rootfs not built or installed','Actual GPU/UFS/input/USB/power unverified','Battery unreliable']}
    (review/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (review/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(review.iterdir()) if p.is_file()))
    print(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','reference','bsp','output'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--root-device',help='Optional reviewed external rootfs partition, disabled by default')
    a=p.parse_args(); build(a.source,a.reference,a.bsp,a.output.resolve(),a.root_device)
