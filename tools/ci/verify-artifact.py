#!/usr/bin/env python3
"""Final review artifact gate; not an authorization to flash."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

def require(ok, message):
    if not ok:
        raise SystemExit(message)

def file(root, name):
    require(re.fullmatch(r'[A-Za-z0-9._/+-]+', name) and not name.startswith('/') and all(x not in ('', '.', '..') for x in name.split('/')), f'Invalid path: {name}')
    p = root / name
    require(p.is_file() and not any(x.is_symlink() for x in (p, *p.parents) if x == root or root in x.parents), f'Expected regular file: {name}')
    return p

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main(root):
    require(root.is_dir() and not root.is_symlink(), 'Artifact directory missing')
    root = root.resolve()
    manifest = json.loads(file(root, 'manifest.json').read_text())
    require(manifest.get('target') == 'starlte-arm64' and manifest.get('flash_allowed') is False, 'Unexpected target or flash policy')
    entries = manifest['files']
    require('spyder-rootfs.ext4' in entries and 'packages.tsv' in entries, 'Incomplete RootFS manifest')
    for name, meta in entries.items():
        p = file(root, name)
        require(p.stat().st_size == meta['bytes'] and digest(p) == meta['sha256'], f'RootFS manifest mismatch: {name}')
    with file(root, 'spyder-rootfs.ext4').open('rb') as f:
        f.seek(1024 + 56)
        require(f.read(2) == b'\x53\xef', 'Expected ext filesystem magic')
    review = root / 'review'
    lines = file(root, 'review/SHA256SUMS').read_text().splitlines()
    checked = set()
    for line in lines:
        m = re.fullmatch(r'([a-f0-9]{64})  (bin/[A-Za-z0-9._+-]+)', line)
        require(m is not None, 'Invalid review checksum record')
        sha, name = m.groups()
        require(name not in checked, 'Duplicate checksum record')
        p = file(review, name)
        require(digest(p) == sha, f'Binary checksum mismatch: {name}')
        with p.open('rb') as f:
            head = f.read(20)
        require(len(head) == 20 and head[:7] == b'\x7fELF\x02\x01\x01' and struct.unpack_from('<H', head, 18)[0] == 183, f'Not ARM64 ELF: {name}')
        checked.add(name)
    expected = {'bin/' + p.name for p in (review / 'bin').iterdir()}
    require(checked and checked == expected, 'Binary inventory mismatch')
    for report in ('activation-001.json', 'activation-002.json'):
        meta = json.loads(file(root, report).read_text())
        require(meta.get('flash_allowed') is False and meta.get('hardware_verified') is False, f'Unexpected review policy: {report}')
    file(root, 'build-info.txt')
    boot = root / 'hardware-003'
    report = json.loads(file(root, 'hardware-003/validation.json').read_text())
    require(report.get('flash_allowed') is False and report.get('physical_boot_verified') is False and report.get('kernel_rebuilt') is True, 'Invalid Hardware 003 boot policy')
    require(report.get('profile') == 'hardware-003-usb-review', 'Wrong hardware profile')
    expected = file(root, 'hardware-003/starlte-container-003-usb-REVIEW-ONLY.bin')
    require(digest(expected) == report['container_sha256'] and expected.stat().st_size == report['container_bytes'], 'Boot container mismatch')
    for line in file(root, 'hardware-003/SHA256SUMS.txt').read_text().splitlines():
        m = re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9._+-]+)', line)
        require(m is not None, 'Invalid boot checksum record')
        require(digest(file(root, 'hardware-003/' + m[2])) == m[1], 'Boot checksum mismatch')
    # Validate the new report directly against the packaged image, not source-only claims.
    import subprocess
    evidence = subprocess.run(['debugfs','-R','cat /usr/local/lib/spyder/hardware-evidence.sh',str(root/'spyder-rootfs.ext4')],check=True,capture_output=True).stdout
    require(evidence == (Path(__file__).resolve().parents[2]/'integration/activation-002/overlay/hardware-evidence.sh').read_bytes(), 'Hardware 004 evidence script mismatch')
    for name in ('CPU frequency policies','CPU idle states','Sleep and wake','Display and GPU','Thermal zones'):
        require(name.encode() in evidence, 'Missing capability section: '+name)
    stability = {'schema':1,'status':'HARDWARE_004_REVIEW_ONLY','kernel_profile':'hardware-003-usb-review','hardware_verified':False,'flash_allowed':False,'deep_suspend_approved':False,'gpu_verified':False,'cpufreq_verified':False,'cpuidle_verified':False,'poweroff_verified':False,'touch_verified':False,'usb_independence_verified':False,'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256'],'evidence_script_sha256':hashlib.sha256(evidence).hexdigest()}
    (root/'stability-004.json').write_text(json.dumps(stability,indent=2)+'\n')
    print(json.dumps({'verified_manifest_files': len(entries), 'verified_arm64_binaries': len(checked), 'flash_allowed': False, 'hardware_verified': False}, indent=2))

if __name__ == '__main__':
    main(Path(sys.argv[1]))
