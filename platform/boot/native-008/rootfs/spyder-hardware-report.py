#!/usr/bin/env python3
"""Bounded read-only capability discovery. Presence is not a functional test."""
import glob
import json
import os
import stat
from pathlib import Path


def is_char(path):
    try:
        return stat.S_ISCHR(os.stat(path).st_mode)
    except OSError:
        return False


def discover(root=Path('/')):
    patterns = {'drm': 'dev/dri/card*', 'gpu': 'dev/dri/renderD*', 'fb': 'dev/fb*',
                'input': 'dev/input/event*', 'storage': 'sys/class/block/*',
                'thermal': 'sys/class/thermal/thermal_zone*', 'power': 'sys/class/power_supply/*',
                'usb_udc': 'sys/class/udc/*', 'wifi': 'sys/class/net/*/wireless'}
    report = {}
    for name, pattern in patterns.items():
        paths = sorted(glob.glob(str(root / pattern)))[:128]
        if name in ('drm', 'gpu', 'fb', 'input'):
            paths = [p for p in paths if is_char(p)]
        report[name] = {'observed_count': len(paths), 'functional_verified': False}
    return {'schema': 1, 'scope': 'device/class presence only', 'capabilities': report}

if __name__ == '__main__':
    print('SPYDER_HW_REPORT:' + json.dumps(discover(), sort_keys=True, separators=(',', ':')))
