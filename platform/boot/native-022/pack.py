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
KERNEL = 0x85200000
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


def set_status(blob,path):
    nodes=parse_dtb(blob)
    if 'status' in nodes[path]: return fdt_replace(blob,path,'status',b'disabled\0')
    h=list(struct.unpack_from('>10I',blob)); i=h[2]; end=i+h[9]; names=blob[h[3]:h[3]+h[8]]; stack=[]
    off=next((j for j in range(len(names)) if (j==0 or names[j-1]==0) and names[j:j+7]==b'status\0'),None)
    if off is None: raise ValueError('status string missing')
    while i<end:
        tag=struct.unpack_from('>I',blob,i)[0]; i+=4
        if tag==1:
            stop=blob.index(0,i,end); stack.append(blob[i:stop].decode('ascii')); i=(stop+4)&~3
            if ('/'.join(stack) or '/')==path:
                data=b'disabled\0'; prop=struct.pack('>III',3,len(data),off)+data+bytes(-len(data)%4)
                new=bytearray(blob[:i]+prop+blob[i:]); h[1]+=len(prop); h[3]+=len(prop); h[9]+=len(prop); struct.pack_into('>10I',new,0,*h)
                nodes[path]['status']=data
                if parse_dtb(bytes(new))!=nodes: raise ValueError('Unexpected status delta')
                return bytes(new)
        elif tag==2: stack.pop()
        elif tag==3: size=struct.unpack_from('>I',blob,i)[0]; i+=8; i=(i+size+3)&~3
        elif tag==4: pass
        elif tag==9: break
        else: raise ValueError('Unknown FDT token')
    raise ValueError('Missing node '+path)

def correct_dtb(blob):
    nodes=parse_dtb(blob)
    if nodes['/']['compatible'] != b'samsung,starlte\0samsung,exynos9810\0': raise ValueError('Wrong board')
    # RKP is a 32 MiB stock reservation, not 24 MiB. Preserve all DRAM banks.
    key='/reserved-memory/rkp@af800000'
    if key not in nodes:
        found=[k for k,v in nodes.items() if k.startswith('/reserved-memory/') and v.get('reg')==bytes.fromhex('00000000af80000001800000')]
        if len(found)!=1: raise ValueError('RKP reservation missing or ambiguous')
        key=found[0]
    old=nodes[key]['reg']; expected=bytes.fromhex('00000000af80000001800000')
    if old==expected: blob=fdt_replace(blob,key,'reg',bytes.fromhex('00000000af80000002000000'))
    elif old!=bytes.fromhex('00000000af80000002000000'): raise ValueError('Unexpected RKP size')
    nodes=parse_dtb(blob)
    gates='/clock-gates'
    if nodes[gates].get('s9p,dump-registers'): blob=fdt_replace(blob,gates,'s9p,dump-registers',b'')
    # Drop USB-only clock and power register operations, retain I2C and watchdog.
    nodes=parse_dtb(blob); prop=nodes[gates]['s9p,gate-registers']; cells=struct.unpack('>'+str(len(prop)//4)+'I',prop)
    keep=[v for v in cells if v not in (0x1a242064,0x1100206c,0x11002008)]
    if len(keep)!=len(cells): blob=fdt_replace(blob,gates,'s9p,gate-registers',struct.pack('>'+str(len(keep))+'I',*keep))
    prop=parse_dtb(blob)[gates]['s9p,or-registers']; pairs=list(struct.iter_unpack('>II',prop)); keep=[pair for pair in pairs if pair!=(0x14060704,1)]
    if len(keep)!=len(pairs): blob=fdt_replace(blob,gates,'s9p,or-registers',b''.join(struct.pack('>II',*v) for v in keep))
    nodes=parse_dtb(blob)
    for compat in (b'arm,mali-bifrost',b'samsung,exynos9810-decon',b'samsung,exynos9810-g3d-clock',b'samsung,exynos9810-g3d-pd',b'snps,dwc3'):
        found=[k for k,v in nodes.items() if compat in v.get('compatible',b'').split(b'\0')]
        if len(found)!=1: raise ValueError('Ambiguous node '+repr(compat))
        blob=set_status(blob,found[0])
    from profile import verify_dtb
    verify_dtb(blob)
    args=b'console=tty0 loglevel=8 ignore_loglevel initcall_debug nokaslr maxcpus=1 cpuidle.off=1 clk_ignore_unused pd_ignore_unused initcall_blacklist=s9p_acpm_init,s9p_cpufreq_modinit s3c2410_wdt.tmr_atboot=1 s3c2410_wdt.tmr_margin=60 panic=10 spyder.root=/dev/sda18\0'
    return fdt_replace(blob,'/chosen','bootargs',args)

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


def build(candidate, out, allow_old_fixture=False, dt_repair=False):
    if out.exists() or out.is_symlink() or out.resolve().is_relative_to(REPO): raise ValueError('Output must be new outside repository')
    manifest=json.loads((candidate/'bsp-manifest.json').read_text())
    if manifest['target']!='SM-G960F/starlte' or manifest['kernel_commit']!='8cd9520d35a6c38db6567e97dd93b1f11f185dc6': raise ValueError('Wrong candidate')
    for n in ('Image','starlte.dtb','kernel.config'):
        f=candidate/n; m=manifest['files'][n]
        if f.is_symlink() or f.stat().st_size!=m['bytes'] or sha(f)!=m['sha256']: raise ValueError('Artifact mismatch: '+n)
    if dt_repair:
        if sha(candidate/'Image')!=container.IMAGE_HASH or sha(candidate/'starlte.dtb')!=container.DTB_HASH or sha(candidate/'kernel.config')!='ffcd7c3995f018461301ccc924ae2ffbc07626e6af5b32f391de5bd8a3c13ccb': raise ValueError('DT repair requires exact previous BSP')
    if not allow_old_fixture and not dt_repair:
        from profile import verify_config, verify_dtb
        verify_config(candidate/'kernel.config')
        verify_dtb((candidate/'starlte.dtb').read_bytes())
    img=(candidate/'Image').read_bytes(); off,size,flags=struct.unpack_from('<QQQ',img,8)
    if img[56:60]!=b'ARMd' or size<len(img) or size>0x3470000 or off>KERNEL or (KERNEL-off)%0x200000 or flags&1 or not flags&8 or size%4096: raise ValueError('Unsupported Image geometry')
    corrected=correct_dtb((candidate/'starlte.dtb').read_bytes())
    out.mkdir(parents=True); log=out/'build.log'
    extract_pinned(HERE/'uniloader-source.zip',out/'source',INPUTS['source'])
    s=out/'source/galaxy-s9plus-mainline-linux-main/bootloader/uniLoader'
    expected=json.loads((REPO/'devices/starlte/uniloader-source.json').read_text())['files']
    actual={f.relative_to(s).as_posix():sha(f) for f in s.rglob('*') if f.is_file()}
    if actual!=expected: raise ValueError('Source inventory mismatch')
    patches=[REPO/'platform/boot/patches/uniloader-bounded-relocation.review.patch',REPO/'platform/boot/patches/uniloader-noload-004.patch',HERE/'handoff.patch',HERE/'inplace.patch']
    for patch in patches:
        data=patch.read_bytes()
        if patch.name=='inplace.patch': data=data.replace(b'SPYDER_KERNEL_FOOTPRINT',hex(size).encode())
        run(['patch','-p1','--fuzz=0','--batch','--forward'],cwd=s,log=log,stdin=data)
    # Match the physically proven in-place handoff, with build-specific diagnostics.
    for path in ('arch/aarch64/load-kernel.c','main/main.c'):
        f=s/path; f.write_text(f.read_text().replace('SPYDER019:', 'SPYDER022:'))
    initdir=out/'init'; build_init(REPO,initdir,'clang'); rd=(initdir/'initramfs.cpio.gz').read_bytes()
    _,init=read_cpio(rd)
    if b'SPYDER022:PID1_ALIVE' not in init or b'SPYDER_ROOT:EXEC_INIT' not in init or b'SPYDER022:POST_SWITCH_RW_OK' not in init: raise ValueError('Missing init bridge')
    for n,data in [('Image',img),('dtb',corrected),('ramdisk',rd)]: (s/'blob'/n).write_bytes(data)
    env=dict(os.environ,LC_ALL='C',TZ='UTC',SOURCE_DATE_EPOCH='1796428800')
    cmd=['make','ARCH=aarch64','LLVM=1','CROSS_COMPILE=aarch64-linux-gnu-','GIT_VERSION_TAG=bcee6014fc2e-spyder022','BUILD_DATE=2026-12-06']
    run(cmd+['spyder_starlte_008_defconfig'],cwd=s,log=log,env=env)
    run(cmd+['-j4'],cwd=s,log=log,env=env)
    elf=(s/'uniLoader.o').read_bytes(); raw=(s/'uniLoader').read_bytes(); validated=validate_elf(elf,raw,img,corrected)
    if raw.count(rd)!=1 or raw[KERNEL-TEXT:KERNEL-TEXT+len(img)]!=img or any(raw[KERNEL-TEXT+len(img):KERNEL-TEXT+size]): raise ValueError('Payload position or padding mismatch')
    header=(HERE/'reference-header.bin').read_bytes(); table=(HERE/'reference-dtbh.bin').read_bytes()
    if sha_bytes(header)!=REFERENCE_HEADER_SHA or sha_bytes(table)!=REFERENCE_DTBH_SHA: raise ValueError('Reference envelope mismatch')
    di,ref_dtb=container.inspect_dtbh(table)
    end=elf_geometry(elf)
    spans=audit_spans({'loader_prefix':(TEXT,KERNEL),'kernel':(KERNEL,KERNEL+size),'loader_suffix':(KERNEL+size,end),'ramdisk':(RAMDISK,RAMDISK+len(rd))},corrected,ref_dtb)
    eh=struct.unpack_from('<16sHHIQQQIHHHHHH',elf)
    for i in range(eh[12]):
        _,typ,fl,v,o,sz,*_=struct.unpack_from('<IIQQQQIIQQ',elf,eh[6]+i*eh[11])
        if fl&2 and sz and overlap((v,v+sz),(KERNEL,KERNEL+size)) and (v!=KERNEL or sz!=len(img)): raise ValueError('ELF runtime collision')
    built=container.pack({'header':header,'dt':table},raw); parsed=container.parse_container(built)
    if parsed['kernel']!=raw or parsed['dt']!=table or len(built)>BOOT_SIZE: raise ValueError('Container roundtrip/size failed')
    review=out/'review'; review.mkdir(); name='FIXTURE-NOT-FOR-FLASH.bin' if allow_old_fixture else ('starlte-container-022-dt-repair-REVIEW-ONLY.bin' if dt_repair else 'starlte-container-022-REVIEW-ONLY.bin')
    (review/name).write_bytes(built); (review/'starlte.dtb.review-only').write_bytes(corrected); (review/'initramfs.cpio.gz').write_bytes(rd)
    report={'target':'SM-G960F/starlte','profile':'minimal-022-runtime-rw-dev','fixture_only':allow_old_fixture,'kernel_rebuilt':not (dt_repair or allow_old_fixture),'dt_repair_only':dt_repair,'flash_allowed':False,'physical_boot_verified':False,'kernel_config_sha256':sha(candidate/'kernel.config'),'kernel_image_sha256':sha(candidate/'Image'),'container_bytes':len(built),'container_sha256':sha_bytes(built),'headroom_bytes':BOOT_SIZE-len(built),'root_device':'/dev/sda18','rootfs_installed':False,'spans':spans,'elf':validated,'kernel_source_commit':manifest['kernel_commit']}
    (review/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (review/'SHA256SUMS.txt').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(review.iterdir())))
    print(json.dumps(report,indent=2))

REFERENCE_HEADER_SHA='fb3a3dc9d00b3be6f92d1ec5cc79b1a8ef34846103b476b7a8c740a27ba4a792'
REFERENCE_DTBH_SHA='d851c191424789f46ade8ab43ba50aa62c8f65c57d2684db6f9e14c061dcfeab'
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--candidate',type=Path,required=True); a.add_argument('--output',type=Path,required=True); g=a.add_mutually_exclusive_group(); g.add_argument('--allow-old-fixture',action='store_true'); g.add_argument('--dt-repair',action='store_true'); args=a.parse_args(); build(args.candidate.resolve(),args.output.resolve(),args.allow_old_fixture,args.dt_repair)
