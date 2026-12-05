#!/usr/bin/env python3
"""Check resolved Kconfig states; never silently accept modules for required built-ins."""
import argparse
from pathlib import Path
import re


def read_config(path):
    states = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r'CONFIG_([A-Z0-9_]+)=(.*)', line)
        if match:
            states[match[1]] = match[2]
        elif (match := re.fullmatch(r'# CONFIG_([A-Z0-9_]+) is not set', line)):
            states[match[1]] = 'n'
    return states


def check(requested, resolved, required, disabled, watch):
    failures = []
    for name in dict.fromkeys([*required, *disabled, *watch]):
        before, after = requested.get(name, 'absent'), resolved.get(name, 'absent')
        expected = 'y' if name in required else 'n' if name in disabled else None
        # Invisible symbols may be omitted by Kconfig when disabled.
        valid = expected is None or after == expected or (expected == 'n' and after == 'absent')
        if name in watch or not valid:
            print(f'Kconfig CONFIG_{name}: requested={before} resolved={after}' + (f' expected={expected}' if expected else ''))
        if not valid:
            failures.append(name)
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('requested', type=Path)
    p.add_argument('resolved', type=Path)
    p.add_argument('--required', nargs='+', required=True)
    p.add_argument('--disabled', nargs='*', default=[])
    p.add_argument('--watch', nargs='*', default=[])
    a = p.parse_args()
    failures = check(read_config(a.requested), read_config(a.resolved), a.required, a.disabled, a.watch)
    if failures:
        p.exit(1, 'BSP Kconfig unresolved: ' + ', '.join('CONFIG_' + n for n in failures) + '\n')
    print('BSP Kconfig gate passed; compilation may proceed.')


if __name__ == '__main__':
    main()
