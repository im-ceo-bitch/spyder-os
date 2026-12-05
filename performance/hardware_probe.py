#!/usr/bin/env python3
"""Read-only inventory from a running Linux target; missing nodes stay unknown."""
import argparse
import json
from pathlib import Path
from datetime import datetime, timezone

def read(p):
    try: return p.read_text().strip() or None
    except (OSError, UnicodeError): return None

def nodes(root, pattern, fields):
    return [{'name':p.name, **{k:read(p/k) for k in fields}} for p in sorted(root.glob(pattern))]

def collect(root=Path('/')):
    mem={}
    for line in (read(root/'proc/meminfo') or '').splitlines():
        parts=line.split()
        if len(parts)==3 and parts[0] in ('MemTotal:', 'MemAvailable:') and parts[2]=='kB' and parts[1].isdigit(): mem[parts[0]]=int(parts[1])
    total,available=mem.get('MemTotal:'),mem.get('MemAvailable:')
    used=(total-available)/1024 if total is not None and available is not None and 0<=available<=total else None
    compatible=(read(root/'proc/device-tree/compatible') or '').strip('\0').split('\0')
    return {'schema':1,'source':'linux-read-only-hardware-inventory','collected_at':datetime.now(timezone.utc).isoformat(),
            'board_compatible':[x for x in compatible if x], 'kernel':read(root/'proc/sys/kernel/osrelease'),
            'memory_used_mib':used,'memory_available_kib':available,'memory_total_kib':total,
            'drm_connectors':nodes(root,'sys/class/drm/card*-*',('status','enabled','modes')),
            'gpu_render_nodes': [p.name for p in sorted(root.glob('dev/dri/renderD*'))],
            'gpu_runtime':nodes(root,'sys/class/drm/card[0-9]*',('device/power/runtime_status',)),
            'cpu_policies':nodes(root,'sys/devices/system/cpu/cpufreq/policy*',('scaling_driver','scaling_governor','scaling_cur_freq','scaling_min_freq','scaling_max_freq')),
            'cpu_idle_driver':read(root/'sys/devices/system/cpu/cpuidle/current_driver'),
            'devfreq':nodes(root,'sys/class/devfreq/*',('governor','cur_freq','device/power/runtime_status')),
            'thermal':nodes(root,'sys/class/thermal/thermal_zone*',('type','temp')),
            'sleep_modes':read(root/'sys/power/mem_sleep'), 'release_evidence':False}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('output',type=Path); a=p.parse_args()
    try:
        with a.output.open('x') as f: json.dump(collect(),f,indent=2); f.write('\n')
    except OSError as e: p.exit(2,f'{e}\n')
if __name__=='__main__': main()
