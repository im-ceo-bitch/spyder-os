#!/usr/bin/env python3
"""Executed inside the generic ARM64 VM, not on physical hardware."""
import json
import os
import platform
import subprocess
from pathlib import Path

BASE = Path('/usr/local/lib/spyder')

def main():
    if platform.machine() != 'aarch64' or os.geteuid() == 0:
        raise RuntimeError('Expected an unprivileged ARM64 guest process')
    if Path('/proc/1/comm').read_text().strip() != 'systemd':
        raise RuntimeError('Expected systemd as PID 1')
    data = json.loads(subprocess.check_output([BASE / 'spyder-system', 'snapshot'], timeout=5))
    if data.get('schema') != 1:
        raise RuntimeError('Unexpected telemetry schema')
    total, used = data.get('memory_total_kib'), data.get('memory_used_kib')
    if type(total) is not int or type(used) is not int or not 0 <= used <= total or total <= 0:
        raise RuntimeError('Invalid live RAM telemetry')
    subprocess.run([BASE / 'spyder-shell', '--self-test'], check=True, timeout=25)
    print('SPYDER_BOOT_SMOKE_OK', flush=True)

if __name__ == '__main__':
    main()
