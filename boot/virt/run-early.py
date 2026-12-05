#!/usr/bin/env python3
"""Run a generic ARM64 Linux kernel + Spyder early init in an isolated diskless VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import time

MARKERS = [b'SPYDER_EARLY:BEGIN v1', b'SPYDER_EARLY:PROC_OK', b'SPYDER_EARLY:SYS_OK', b'SPYDER_EARLY:DEV_OK', b'SPYDER_EARLY:PASS', b'SPYDER_EARLY:HOLD']
MAX_LOG = 8 * 1024 * 1024

def completed(data):
    lines = [line.strip() for line in data.split(b'\n')[:-1]]
    if any(line.startswith(b'SPYDER_EARLY:') and (b'FAIL' in line or b'REFUSED' in line) for line in lines):
        return False
    index = 0
    for line in lines:
        if index < len(MARKERS) and line == MARKERS[index]:
            index += 1
    return index == len(MARKERS)

def args(exe, image, initrd):
    return [exe, '-machine','virt','-cpu','cortex-a57','-accel','tcg','-m','512','-smp','2',
            '-kernel',str(image),*(['-initrd',str(initrd)] if initrd is not None else []),'-append','console=ttyAMA0 rdinit=/init panic=1',
            '-nic','none','-display','none','-monitor','none','-serial','stdio','-no-reboot']

def run(image, early, log, timeout):
    if timeout < 1 or timeout > 1800:
        raise ValueError('Timeout must be 1..1800 seconds')
    for p in (image, early/'manifest.json', early/'initramfs.cpio.gz'):
        if p.is_symlink() or not p.is_file(): raise ValueError(f'Not a regular file: {p}')
    with image.open('rb') as f:
        f.seek(56)
        if f.read(4) != b'ARM\x64': raise ValueError('Not raw ARM64 Image')
    manifest=json.loads((early/'manifest.json').read_text())
    initrd=early/'initramfs.cpio.gz'
    if initrd.stat().st_size > 1024*1024: raise ValueError('Oversize early archive')
    blob=initrd.read_bytes()
    if manifest.get('kind')!='arm64-ram-only-early-diagnostic' or manifest.get('flash_allowed') is not False or manifest.get('files',{}).get(initrd.name)!={'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()}:
        raise ValueError('Early archive manifest mismatch')
    return run_vm(image, initrd, log, timeout)

def run_vm(image, initrd, log, timeout):
    if not 1 <= timeout <= 1800: raise ValueError('Timeout must be 1..1800 seconds')
    exe=shutil.which('qemu-system-aarch64')
    if not exe: raise ValueError('qemu-system-aarch64 unavailable')
    data=bytearray(); deadline=time.monotonic()+timeout
    with log.open('xb') as stream, selectors.DefaultSelector() as sel:
        with subprocess.Popen(args(exe,image.resolve(),initrd.resolve() if initrd is not None else None),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
            try:
                sel.register(proc.stdout,selectors.EVENT_READ)
                while time.monotonic()<deadline:
                    events=sel.select(min(1,max(0,deadline-time.monotonic())))
                    if not events: continue
                    chunk=os.read(proc.stdout.fileno(),65536)
                    if not chunk: break
                    stream.write(chunk); data.extend(chunk)
                    if len(data)>MAX_LOG: raise ValueError('Log limit exceeded')
                    if completed(data): return True
                return False
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try: proc.wait(timeout=5)
                    except subprocess.TimeoutExpired: proc.kill(); proc.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('image',type=Path); p.add_argument('early',type=Path); p.add_argument('--log',type=Path,required=True); p.add_argument('--timeout',type=int,default=180); a=p.parse_args()
    try:
        if run(a.image,a.early,a.log,a.timeout): print('PASS: generic ARM64 early runtime, not Samsung hardware'); return 0
        print('FAIL: early boot markers absent; see log'); return 1
    except (OSError,ValueError,TypeError,KeyError) as e: p.exit(1,f'BLOCKED: {e}\n')
if __name__=='__main__': raise SystemExit(main())
