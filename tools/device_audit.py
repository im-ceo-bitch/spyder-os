#!/usr/bin/env python3
"""Read-only ADB collection. Never flashes, roots, installs, or changes settings."""
import argparse
import json
import subprocess
from datetime import datetime, timezone

COMMANDS = {
    'model': ['getprop', 'ro.product.model'],
    'device': ['getprop', 'ro.product.device'],
    'platform': ['getprop', 'ro.board.platform'],
    'abi': ['getprop', 'ro.product.cpu.abi'],
    'bootloader': ['getprop', 'ro.bootloader'],
    'verified_boot': ['getprop', 'ro.boot.verifiedbootstate'],
    'flash_locked': ['getprop', 'ro.boot.flash.locked'],
    'kernel': ['uname', '-r'],
    'memory': ['cat', '/proc/meminfo'],
    'sleep_states': ['cat', '/sys/power/state'],
    'sleep_modes': ['cat', '/sys/power/mem_sleep'],
    'cpu_policies': ['ls', '/sys/devices/system/cpu/cpufreq'],
    'cpu_idle': ['cat', '/sys/devices/system/cpu/cpuidle/current_driver'],
    'thermal_nodes': ['ls', '/sys/class/thermal'],
    'power_supplies': ['ls', '/sys/class/power_supply'],
    'gpu_nodes': ['ls', '/sys/class/devfreq'],
    'partition_names': ['ls', '/dev/block/by-name'],
    'device_tree_compatible': ['cat', '/proc/device-tree/compatible'],
    'boot_slot': ['getprop', 'ro.boot.slot_suffix'],
    'vbmeta_state': ['getprop', 'ro.boot.vbmeta.device_state'],
    'drm_nodes': ['ls', '/sys/class/drm'],
    'input_nodes': ['ls', '/sys/class/input'],
    'display_size': ['wm', 'size'],
}

def run(adb, args):
    try:
        p = subprocess.run([adb, *args], capture_output=True, text=True, timeout=12, check=False)
        value = p.stdout.strip()
        return {'status': 'ok', 'value': value} if p.returncode == 0 and value else {'status': 'unavailable', 'value': None}
    except (OSError, subprocess.TimeoutExpired):
        return {'status': 'unavailable', 'value': None}

def collect(adb):
    state = run(adb, ['get-state'])
    if state['value'] != 'device':
        raise RuntimeError('One authorized ADB device is required (no unlock or root needed).')
    values = {key: run(adb, ['shell', *args]) for key, args in COMMANDS.items()}
    return {'schema': 1, 'source': 'existing Android, not Spyder OS', 'collected_at': datetime.now(timezone.utc).isoformat(),
            'target_match': values['model']['value'] == 'SM-G960F' and values['device']['value'] == 'starlte', 'observations': values}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--adb', default='adb')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    try:
        report = collect(a.adb)
        with open(a.output, 'x', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
            f.write('\n')
    except (OSError, RuntimeError) as e:
        p.exit(1, f'{e}\n')

if __name__ == '__main__':
    main()
