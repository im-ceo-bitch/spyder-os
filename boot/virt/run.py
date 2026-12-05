#!/usr/bin/env python3
"""Verify and boot only the generic ARM64 laboratory image. Never uses host disks."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

FILES = ('Image', 'initrd.img', 'rootfs.ext4', 'packages.tsv')
MARKER = re.compile(rb'(?m)^(?:[^\r\n]*?: )?SPYDER_BOOT_SMOKE_OK\r?$')

def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def verify(root):
    manifest = root / 'manifest.json'
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError('Missing regular manifest')
    m = json.loads(manifest.read_text())
    if m.get('schema') != 1 or m.get('target') != 'qemu-virt-aarch64' or m.get('flash_allowed') is not False:
        raise ValueError('Not a generic non-flashable VM artifact')
    if set(m.get('files', {})) != set(FILES):
        raise ValueError('Unexpected artifact manifest')
    for name in FILES:
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError(f'Not a regular artifact: {name}')
        item = m['files'][name]
        if p.stat().st_size <= 0 or p.stat().st_size != item['bytes'] or sha256(p) != item['sha256']:
            raise ValueError(f'Integrity mismatch: {name}')
    with (root / 'Image').open('rb') as f:
        f.seek(56)
        if f.read(4) != b'ARM\x64':
            raise ValueError('Invalid ARM64 kernel magic')
    with (root / 'rootfs.ext4').open('rb') as f:
        f.seek(1080)
        if f.read(2) != b'\x53\xef':
            raise ValueError('Invalid ext filesystem magic')
    return m

def qemu_args(executable, root):
    # Use relative paths and cwd, avoiding QEMU comma option injection in host paths.
    return [executable, '-machine', 'virt', '-cpu', 'cortex-a57', '-accel', 'tcg', '-m', '1024', '-smp', '2',
            '-kernel', 'Image', '-initrd', 'initrd.img', '-append', 'console=ttyAMA0 root=/dev/vda rw rootwait panic=10',
            '-drive', 'file=rootfs.ext4,format=raw,if=none,id=rootfs', '-device', 'virtio-blk-device,drive=rootfs',
            '-snapshot', '-nic', 'none', '-display', 'none', '-monitor', 'none', '-serial', 'stdio', '-no-reboot']

def passed(output, returncode):
    return returncode == 0 and MARKER.search(output) is not None

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('artifacts', type=Path)
    p.add_argument('--verify-only', action='store_true')
    p.add_argument('--timeout', type=int, default=300)
    p.add_argument('--log', type=Path, default=Path('reports/virt-boot.log'))
    a = p.parse_args()
    try:
        root = a.artifacts.resolve(strict=True)
        verify(root)
        if a.verify_only:
            print('VM artifact integrity verified; no boot attempted.'); return 0
        executable = shutil.which('qemu-system-aarch64')
        if not executable or a.timeout < 1:
            raise ValueError('QEMU ARM64 and a positive timeout are required')
        a.log.parent.mkdir(parents=True, exist_ok=True)
        with a.log.open('xb') as log:
            try:
                result = subprocess.run(qemu_args(executable, root), cwd=root, stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=subprocess.STDOUT, timeout=a.timeout)
            except subprocess.TimeoutExpired:
                print(f'BLOCKED: VM boot timed out; see {a.log}'); return 1
        if passed(a.log.read_bytes(), result.returncode):
            print('PASS: generic ARM64 boot, live RAM, unprivileged Qt frame; not physical acceptance.'); return 0
        print(f'BLOCKED: missing boot success or abnormal QEMU exit; see {a.log}'); return 1
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f'BLOCKED: {e}'); return 1

if __name__ == '__main__':
    raise SystemExit(main())
