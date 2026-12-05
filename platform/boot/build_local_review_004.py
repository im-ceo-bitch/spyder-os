#!/usr/bin/env python3
"""Offline reproducible LLVM review build from the three previously reviewed ZIPs.
No device access, no flashing, no changes to repository/CI. Linux only.
"""
import argparse, hashlib, json, os, shutil, subprocess, zipfile
from pathlib import Path

INPUTS = {
    'source': 'aaaa9be4d4b0c6d2ec767556b02c08c57b2fd608198e8eca6d321c10183a98b8',
    'reference': '8cc54210ef40983a6828c31e3f1390c1b407979ce5dd656974dca938b5a45932',
    'bsp': '492fda0e405f4d478cfc25d9f7bac6c50b40d714ca3381334e1c77eeffe87819',
}

def sha(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        return h.hexdigest()

def extract_pinned(path, dst, expected):
    if sha(path)!=expected: raise ValueError('Unreviewed input: '+path.name)
    with zipfile.ZipFile(path) as z:
        # Input is byte-pinned, but still enforce path confinement.
        for info in z.infolist():
            n=Path(info.filename)
            if n.is_absolute() or '..' in n.parts or (info.external_attr>>16)&0o170000==0o120000:
                raise ValueError('Unsafe ZIP member')
        z.extractall(dst)

def run(args, cwd=None, log=None, env=None, stdin=None):
    with (log.open('ab') if log else open(os.devnull,'wb')) as f:
        subprocess.run([str(x) for x in args],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True,env=env,input=stdin)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('source','reference','bsp','output'): ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2])
    a=ap.parse_args(); repo=a.repo.resolve(); out=a.output.resolve()
    if os.uname().sysname!='Linux': ap.error('Linux build host required')
    if out.exists() or out.is_relative_to(repo): ap.error('Use a new output directory outside repository')
    for tool in ('clang','ld.lld','llvm-objcopy','llvm-ar','make','patch','readelf','gzip'):
        if not shutil.which(tool): ap.error('Missing '+tool)
    for name, digest in INPUTS.items():
        if sha(getattr(a,name))!=digest: ap.error('Unreviewed '+name+' archive')
    out.mkdir(parents=True); log=out/'build.log'
    for name, digest in INPUTS.items(): extract_pinned(getattr(a,name),out/name,digest)
    s=out/'source/galaxy-s9plus-mainline-linux-main/bootloader/uniLoader'
    b=out/'bsp/starlte-bsp/candidate'
    r=out/'reference/ztos-device-samsung-starlte-main/prebuilts/boot/ztos-starlte-boot.img'
    expected=json.loads((repo/'devices/starlte/uniloader-source.json').read_text())['files']
    actual={f.relative_to(s).as_posix():sha(f) for f in s.rglob('*') if f.is_file()}
    if actual!=expected: raise ValueError('Source inventory differs from reviewed files')
    patches=[repo/'platform/boot/patches/uniloader-bounded-relocation.review.patch',repo/'platform/boot/patches/uniloader-noload-004.patch']
    if sha(patches[0])!='be4f9f06ffb6a8ec2e20d86ca3cd79ee4e94c55048f54746a46f4bb7f8a25395': raise ValueError('Relocation patch changed')
    for patch in patches: run(['patch','-p1','--fuzz=0','--batch','--forward'],cwd=s,log=log,stdin=patch.read_bytes())
    shutil.copyfile(b/'Image',s/'blob/Image'); shutil.copyfile(b/'starlte.dtb',s/'blob/dtb')
    (s/'blob/ramdisk').write_bytes(bytes.fromhex('1f8b080000000000000303000000000000000000'))
    text=(s/'configs/starlte_defconfig').read_text(); old='CONFIG_PAYLOAD_ENTRY=0x90000000'
    if text.count(old)!=1: raise ValueError('Unexpected defconfig')
    (s/'configs/spyder_starlte_review_defconfig').write_text(text.replace(old,'CONFIG_PAYLOAD_ENTRY=0x92000000'))
    env=dict(os.environ,LC_ALL='C',TZ='UTC',SOURCE_DATE_EPOCH='1796428800')
    make=['make','ARCH=aarch64','LLVM=1','CROSS_COMPILE=aarch64-linux-gnu-','GIT_VERSION_TAG=bcee6014fc2e','BUILD_DATE=2026-12-05']
    run(make+['spyder_starlte_review_defconfig'],cwd=s,log=log,env=env)
    config=set((s/'.config').read_text().splitlines())
    required={'CONFIG_POSITION_INDEPENDENT=y','CONFIG_EXYNOS_9810=y','CONFIG_SAMSUNG_STARLTE=y','CONFIG_TEXT_BASE=0x87000000','CONFIG_PAYLOAD_ENTRY=0x92000000','CONFIG_RAMDISK_ENTRY=0x84000000','CONFIG_LIBFDT=y','# CONFIG_RAMDISK_NO_COPY is not set'}
    if not required<=config: raise ValueError('Required configuration missing: '+str(required-config))
    run(make+['-j4'],cwd=s,log=log,env=env)
    elf=s/'uniLoader.o'; raw=s/'uniLoader'; review=out/'review'
    run(['python3',repo/'tools/starlte_boot_container.py',b,'--reviewed-config',b.parent/'reviewed.config','--reference',r,'--loader-elf',elf,'--loader-binary',raw,'--output',review],log=log)
    run(['python3',repo/'platform/boot/verify_loader_candidate.py','--repo',repo,'--elf',elf,'--raw',raw,'--container',review/'starlte-container-REVIEW-ONLY.bin','--report',review/'boot-container-review.json','--output',review/'platform-candidate.json'],log=log)
    run(['python3',repo/'platform/boot/verify_elf_004.py','--elf',elf,'--raw',raw,'--kernel',b/'Image','--dtb',b/'starlte.dtb','--output',review/'elf-validation.json'],log=log)
    with (review/'loader-elf.txt').open('wb') as f: subprocess.run(['readelf','-hSWlWs',elf],stdout=f,check=True)
    for name in ('clang','ld.lld','llvm-objcopy'):
        with (review/'toolchain.txt').open('ab') as f: subprocess.run([name,'--version'],stdout=f,stderr=subprocess.STDOUT,check=True)
    print('Review build complete; NOT approved for flash:',review)
if __name__=='__main__': main()
