#!/usr/bin/env python3
"""Inventory an integrated BSP build. Verification is integrity only, not authenticity or boot proof."""
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
from bsp_candidate import digest

FILES = ('Image', 'starlte.dtb', 'kernel.config', 'initramfs.cpio.gz', 'bsp-manifest.json')

def regular(root, name):
    p = root / name
    if p.is_symlink() or not p.is_file() or p.stat().st_size == 0:
        raise ValueError(f'Missing nonempty regular file: {name}')
    return p

def inventory(root):
    return {n: digest(regular(root, n)) for n in FILES}

def verify_bsp(root):
    m = json.loads(regular(root, 'bsp-manifest.json').read_text())
    if m.get('schema') != 1 or m.get('target') != 'SM-G960F/starlte' or m.get('flash_allowed') is not False or not re.fullmatch('[a-f0-9]{40}', m.get('kernel_commit', '')):
        raise ValueError('Invalid BSP manifest')
    if m.get('files') != {n: digest(regular(root, n)) for n in FILES[:3]}:
        raise ValueError('BSP file digest mismatch')
    cfg = regular(root, 'kernel.config').read_text().splitlines()
    if not any(x.startswith('CONFIG_INITRAMFS_SOURCE="') and x.endswith('/early/initramfs.cpio"') for x in cfg):
        raise ValueError('No expected initramfs source in resolved config')
    with gzip.open(regular(root, 'initramfs.cpio.gz'), 'rb') as f:
        if f.read(6) != b'070701':
            raise ValueError('Not a newc archive')
    return m

def create(root, config, compiler):
    m = verify_bsp(root)
    if config.is_symlink() or not config.is_file():
        raise ValueError('Need regular reviewed config')
    result = {'schema':1, 'kind':'starlte-integrated-review-only', 'target':m['target'],
              'kernel_commit':m['kernel_commit'], 'compiler':compiler, 'reviewed_config':digest(config),
              'files':inventory(root), 'flash_allowed':False, 'physical_boot_verified':False,
              'limitations':['no Samsung boot container','no hardware validation','embedded archive not independently extracted from Image']}
    with (root/'integrated-manifest.json').open('x') as f:
        json.dump(result,f,indent=2); f.write('\n')
    return result

def verify(root):
    b = verify_bsp(root)
    m = json.loads(regular(root,'integrated-manifest.json').read_text())
    if m.get('schema') != 1 or m.get('kind') != 'starlte-integrated-review-only' or m.get('target') != b['target'] or m.get('kernel_commit') != b['kernel_commit'] or m.get('flash_allowed') is not False or m.get('physical_boot_verified') is not False or m.get('files') != inventory(root):
        raise ValueError('Integrated manifest mismatch')
    return m

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('directory',type=Path); p.add_argument('--reviewed-config',type=Path); p.add_argument('--compiler'); p.add_argument('--verify',action='store_true'); a=p.parse_args()
    try:
        if a.verify: verify(a.directory)
        else:
            if not a.reviewed_config or not a.compiler: raise ValueError('Supply reviewed config and compiler')
            version=subprocess.run([a.compiler,'--version'],check=True,capture_output=True,text=True,timeout=10).stdout.splitlines()[0]
            create(a.directory,a.reviewed_config,version)
        print('Integrity inventory OK; not a flashable image or physical proof.')
    except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError) as e: p.exit(1,f'{e}\n')
if __name__=='__main__': main()
