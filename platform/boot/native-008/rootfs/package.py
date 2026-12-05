#!/usr/bin/env python3
"""Create a regular-file ext4 artifact only; never a block device or flash command."""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
from pathlib import Path


def sha(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
        return h.hexdigest()


def validate_binary(path):
    with path.open('rb') as f:
        data = f.read(64)
    if len(data) != 64 or data[:7] != b'\x7fELF\x02\x01\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
        raise ValueError('Not ARM64 ELF: ' + str(path))


def package(root, out):
    root, out = root.resolve(), out.absolute()
    if out.exists() or out.is_symlink() or out.is_relative_to(root):
        raise ValueError('Output must be new and outside staged root')
    if (root/'etc/spyder-rootfs-id').read_bytes() != b'SPYDER_FOUNDATION_ROOTFS_V1\n':
        raise ValueError('RootFS identity missing')
    for name in ('proc', 'sys', 'dev', 'run'):
        if not (root/name).is_dir() or (root/name).is_symlink(): raise ValueError('Invalid mountpoint: '+name)
    for name in ('spyder-shell','spyder-system'):
        validate_binary(root/'usr/local/lib/spyder'/name)
    if not (root/'usr/lib/systemd/systemd').is_file(): raise ValueError('Missing systemd')
    validate_binary(root/'usr/lib/systemd/systemd')
    out.mkdir()
    image = out/'spyder-rootfs.ext4'
    with image.open('xb') as f: f.truncate(2 * 1024**3)
    subprocess.run(['mke2fs','-q','-F','-t','ext4','-L','spyder-root','-d',str(root),str(image)],check=True)
    subprocess.run(['e2fsck','-fn',str(image)],check=True)
    shutil.copyfile(root/'usr/local/lib/spyder/packages.tsv',out/'packages.tsv')
    meta = {'schema':1,'target':'starlte-arm64','kind':'external-rootfs-review-only','flash_allowed':False,
            'storage':'dedicated reviewed ext4 volume; not BOOT','physical_boot_verified':False,
            'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in (image,out/'packages.tsv')}}
    (out/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();package(a.root,a.out)
