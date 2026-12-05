#!/usr/bin/env python3
"""Package a generic ARM64 rootfs. Outputs are not Samsung boot images."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

MAGIC = b'ARM\x64'
FILES = ('Image', 'initrd.img', 'rootfs.ext4', 'packages.tsv')

def arm_image(path):
    with path.open('rb') as f:
        f.seek(56)
        return f.read(4) == MAGIC

def normalize_kernel(src, dst):
    if arm_image(src):
        shutil.copyfile(src, dst)
        return
    with src.open('rb') as f:
        head = f.read(6)
    cmd = next((cmd for magic, cmd in ((b'\x1f\x8b', 'gzip'), (b'\xfd7zXZ\x00', 'xz'), (b'\x28\xb5\x2f\xfd', 'zstd')) if head.startswith(magic)), None)
    if not cmd:
        raise ValueError('Unknown kernel format')
    with dst.open('wb') as f:
        subprocess.run([cmd, '-dc', str(src)], stdout=f, check=True)
    if not arm_image(dst):
        raise ValueError('Kernel is not an ARM64 Linux Image')

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def package(root, out):
    out.mkdir(parents=True, exist_ok=False)
    kernels = sorted((root / 'boot').glob('vmlinuz-*'))
    if len(kernels) != 1:
        raise ValueError('Expected exactly one installed versioned kernel')
    version = kernels[0].name.removeprefix('vmlinuz-')
    initrd = root / 'boot' / ('initrd.img-' + version)
    if not initrd.is_file() or not initrd.stat().st_size or not (root / 'lib/modules' / version).is_dir():
        raise ValueError('Kernel, initrd and module versions must match')
    normalize_kernel(kernels[0], out / 'Image')
    shutil.copyfile(initrd, out / 'initrd.img')
    shutil.copyfile(root / 'usr/local/lib/spyder/packages.tsv', out / 'packages.tsv')
    # 2 GiB sparse filesystem; no host disk/device paths are accepted.
    image = out / 'rootfs.ext4'
    with image.open('xb') as f:
        f.truncate(2 * 1024**3)
    subprocess.run(['mke2fs', '-q', '-F', '-t', 'ext4', '-L', 'spyder-root', '-d', str(root), str(image)], check=True)
    subprocess.run(['e2fsck', '-fn', str(image)], check=True)
    metadata = {'schema': 1, 'target': 'qemu-virt-aarch64', 'kernel_release': version, 'flash_allowed': False,
                'files': {name: {'bytes': (out / name).stat().st_size, 'sha256': digest(out / name)} for name in FILES}}
    (out / 'manifest.json').write_text(json.dumps(metadata, indent=2) + '\n')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: package-virt.py ROOT OUTPUT')
    package(Path(sys.argv[1]), Path(sys.argv[2]))
