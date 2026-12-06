#!/usr/bin/env python3
"""Build isolated ARM64 PID1 and RootFS bridge, not a flash image."""
import argparse, hashlib, importlib.util, json, subprocess, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent

def build(repo,out,clang):
    original=repo/'boot/early/build.py'; start=repo/'boot/early/start.S'
    spec=importlib.util.spec_from_file_location('spyder_early_archive',original)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    if out.exists() or out.is_symlink(): raise ValueError('Output must be new')
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'init'
        subprocess.run([clang,'--target=aarch64-linux-gnu','-fuse-ld=lld','-Os','-Wall','-Wextra','-Werror','-ffreestanding','-fno-builtin','-fno-stack-protector','-fno-pic','-fno-pie','-nostdlib','-static','-Wl,-no-pie,-e,_start,--build-id=none,-z,noexecstack',str(start),str(HERE/'init.c'),'-o',str(exe)],check=True,timeout=120)
        init=exe.read_bytes(); payload=module.archive(init)
    out.mkdir(); files={}
    for name,data in [('init',init),('initramfs.cpio.gz',payload)]:
        (out/name).write_bytes(data); files[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    (out/'manifest.json').write_text(json.dumps({'schema':1,'kind':'native-008-rootfs-bridge-review-only','flash_allowed':False,'physical_boot_verified':False,'files':files},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--repo',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--clang',default='clang'); a=p.parse_args(); build(a.repo.resolve(),a.output,a.clang)
