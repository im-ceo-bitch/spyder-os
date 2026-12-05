#!/usr/bin/env python3
"""Validate and inventory raw kernel components; never create a Samsung boot image."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

REQUIRED_CONFIG = ('CONFIG_ARM64', 'CONFIG_ARCH_EXYNOS', 'CONFIG_OF', 'CONFIG_BLK_DEV_INITRD', 'CONFIG_DEVTMPFS', 'CONFIG_PROC_FS', 'CONFIG_SYSFS', 'CONFIG_TMPFS')
FILES = ('Image', 'starlte.dtb', 'kernel.config')

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return {'bytes': path.stat().st_size, 'sha256': h.hexdigest()}

def inspect(directory, commit, get_compatible=None):
    if not re.fullmatch(r'[a-f0-9]{40}', commit):
        raise ValueError('Full kernel commit required')
    for name in FILES:
        p = directory / name
        if p.is_symlink() or not p.is_file():
            raise ValueError('Missing regular artifact: ' + name)
    with (directory / 'Image').open('rb') as f:
        header = f.read(64)
    if len(header) != 64 or header[56:60] != b'ARM\x64':
        raise ValueError('Not a raw ARM64 Linux Image')
    dtb = directory / 'starlte.dtb'
    with dtb.open('rb') as f:
        header = f.read(40)
    if len(header) != 40 or struct.unpack_from('>I', header)[0] != 0xd00dfeed or struct.unpack_from('>I', header, 4)[0] != dtb.stat().st_size:
        raise ValueError('Invalid flattened device tree header/size')
    if get_compatible is None:
        get_compatible = lambda p: subprocess.run(['fdtget', '-t', 's', str(p), '/', 'compatible'], check=True, capture_output=True, text=True, timeout=10).stdout.split()
    if get_compatible(dtb)[:2] != ['samsung,starlte', 'samsung,exynos9810']:
        raise ValueError('Wrong device tree compatible')
    config = set((directory / 'kernel.config').read_text().splitlines())
    missing = [k for k in REQUIRED_CONFIG if k + '=y' not in config]
    if missing:
        raise ValueError('Required built-in options missing: ' + ', '.join(missing))
    return {'schema': 1, 'target': 'SM-G960F/starlte', 'kernel_commit': commit,
            'kind': 'review-only-raw-kernel-components', 'flash_allowed': False,
            'files': {name: digest(directory / name) for name in FILES},
            'unverified': ['boot container', 'firmware', 'storage', 'GPU', 'display', 'power', 'recovery']}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path); p.add_argument('--commit', required=True)
    a = p.parse_args()
    try:
        result = inspect(a.directory, a.commit)
        with (a.directory / 'bsp-manifest.json').open('x') as f:
            json.dump(result, f, indent=2); f.write('\n')
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        p.exit(1, f'{e}\n')

if __name__ == '__main__': main()
