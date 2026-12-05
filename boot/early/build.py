#!/usr/bin/env python3
"""Build a deterministic, RAM-only diagnostic initramfs; never a phone boot image."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MAX_INIT = 256 * 1024


def validate_elf(data):
    if len(data) < 64 or len(data) > MAX_INIT or data[:7] != b'\x7fELF\x02\x01\x01':
        raise ValueError('Expected bounded ELF64 little-endian executable')
    fields = struct.unpack_from('<HHIQQQIHHHHHH', data, 16)
    kind, machine, version, entry, phoff, _, _, ehsize, phsize, phnum, *_ = fields
    if (kind, machine, version, ehsize, phsize) != (2, 183, 1, 64, 56) or not 0 < phnum <= 32 or phoff < 64 or phoff + phsize * phnum > len(data):
        raise ValueError('Expected static AArch64 ET_EXEC program headers')
    executable_entry = False
    for i in range(phnum):
        ptype, flags, offset, vaddr, _, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', data, phoff + i * phsize)
        if ptype in (2, 3):
            raise ValueError('Dynamic loader or dynamic segment forbidden')
        if ptype == 1:
            if filesz > memsz or offset + filesz > len(data) or (flags & 3) == 3:
                raise ValueError('Invalid or writable-executable load segment')
            if flags & 1 and vaddr <= entry < vaddr + filesz:
                executable_entry = True
    if not executable_entry:
        raise ValueError('Entry point is not in executable file-backed segment')


def archive(init):
    validate_elf(init)
    out = bytearray()
    def add(name, mode, data=b'', major=0, minor=0, links=1):
        encoded = name.encode('ascii') + b'\0'
        fields = (len(out) + 1, mode, 0, 0, links, 0, len(data), 0, 0, major, minor, len(encoded), 0)
        out.extend(b'070701' + b''.join(f'{x:08x}'.encode('ascii') for x in fields))
        out.extend(encoded); out.extend(b'\0' * (-len(out) % 4))
        out.extend(data); out.extend(b'\0' * (-len(out) % 4))
    for name in ('dev', 'proc', 'sys'):
        add(name, stat.S_IFDIR | 0o755, links=2)
    add('dev/console', stat.S_IFCHR | 0o600, major=5, minor=1)
    add('init', stat.S_IFREG | 0o755, init)
    add('TRAILER!!!', 0)
    out.extend(b'\0' * (-len(out) % 512))
    stream = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0, compresslevel=9) as f:
        f.write(out)
    return stream.getvalue()


def build(output, clang='clang'):
    if output.exists() or output.is_symlink():
        raise ValueError('Output must be a new directory')
    if not output.parent.is_dir():
        raise ValueError('Output parent must exist')
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.early-') as tmp:
        temp = Path(tmp)
        exe = temp / 'init'
        command = [clang, '--target=aarch64-linux-gnu', '-fuse-ld=lld', '-Os', '-Wall', '-Wextra', '-Werror', '-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-fno-pic', '-fno-pie', '-nostdlib', '-static', '-Wl,-no-pie,-e,_start,--build-id=none,-z,noexecstack', str(HERE / 'start.S'), str(HERE / 'init.c'), '-o', str(exe)]
        subprocess.run(command, check=True, timeout=120)
        init = exe.read_bytes()
        payload = archive(init)
        (temp / 'initramfs.cpio.gz').write_bytes(payload)
        files = {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in [('init', init), ('initramfs.cpio.gz', payload)]}
        manifest = {'schema': 1, 'kind': 'arm64-ram-only-early-diagnostic', 'flash_allowed': False, 'physical_boot_verified': False, 'compiler': subprocess.run([clang, '--version'], check=True, capture_output=True, text=True, timeout=10).stdout.splitlines()[0], 'files': files}
        (temp / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        # Exclusive destination creation avoids overwriting an existing output.
        output.mkdir()
        for name in ('init', 'initramfs.cpio.gz', 'manifest.json'):
            (temp / name).replace(output / name)
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--clang', default='clang')
    a = p.parse_args()
    try:
        print(json.dumps(build(a.output, a.clang), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        p.exit(1, f'{e}\n')


if __name__ == '__main__':
    main()
