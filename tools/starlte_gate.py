#!/usr/bin/env python3
"""Classify an Android hardware audit without granting permission to flash."""
import argparse
import json
from pathlib import Path

REQUIRED = ('model', 'device', 'platform', 'abi', 'bootloader', 'verified_boot', 'flash_locked', 'kernel')

def assess(audit):
    blockers = []
    if not isinstance(audit, dict) or audit.get('schema') != 1 or audit.get('source') != 'existing Android, not Spyder OS':
        return {'audit_complete': False, 'target_match': False, 'flash_allowed': False, 'blockers': ['Unsupported audit schema or source']}
    obs = audit.get('observations')
    if not isinstance(obs, dict):
        obs = {}
    def value(key):
        item = obs.get(key)
        if isinstance(item, dict) and item.get('status') == 'ok' and isinstance(item.get('value'), str):
            return item['value'].strip()
        return ''
    for key in REQUIRED:
        if not value(key):
            blockers.append(f'Missing observation: {key}')
    matches = (value('model') == 'SM-G960F' and value('device') == 'starlte' and
               value('abi') == 'arm64-v8a' and value('platform').lower() in ('exynos9810', 'universal9810', 's5e9810'))
    if not matches:
        blockers.append('Expected exact SM-G960F / starlte / Exynos 9810 / ARM64 identity; manually investigate mismatch')
    complete = not blockers
    blockers.extend(['Device kernel commit/config, DTB and boot container unapproved',
                     'Firmware, partition layout and stock recovery not verified',
                     'Physical boot and flashing prohibited pending separate device-specific review'])
    return {'audit_complete': complete, 'target_match': matches, 'flash_allowed': False, 'blockers': blockers}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('audit', type=Path)
    a = p.parse_args()
    try:
        result = assess(json.loads(a.audit.read_text()))
    except (OSError, ValueError) as e:
        result = {'audit_complete': False, 'target_match': False, 'flash_allowed': False, 'blockers': [str(e)]}
    print(json.dumps(result, indent=2))
    return 1  # never a physical authorization gate

if __name__ == '__main__':
    raise SystemExit(main())
