#!/usr/bin/env python3
"""Evaluate explicitly supplied physical measurements; never manufacture evidence."""
import argparse
import json
import math


def evaluate(report):
    def number(key, lower, upper=None):
        v = report.get(key)
        if type(v) not in (float, int) or not math.isfinite(v) or v < lower or (upper is not None and v > upper):
            return None
        return v
    def check(key, lower, upper, predicate):
        n = number(key, lower, upper)
        return 'unverified' if n is None else ('pass' if predicate(n) else 'fail')
    checks = {}
    checks['target'] = 'pass' if report.get('target') == 'SM-G960F/starlte' and report.get('source') == 'physical-spyder-os' and isinstance(report.get('build_id'), str) and report['build_id'].strip() else 'unverified'
    checks['memory'] = check('idle_memory_mib', 0, None, lambda v: v <= 500)
    checks['fps'] = check('mean_fps', 0, None, lambda v: v >= 59.5)
    checks['frame_p99'] = check('frame_p99_ms', 0, None, lambda v: v <= 20)
    hours = number('sleep_hours', 0)
    drop = number('sleep_battery_drop_pct_points', 0, 100)
    checks['sleep_drain'] = 'unverified' if hours is None or hours < 8 or drop is None or report.get('sleep_unplugged') is not True else ('pass' if drop / hours <= 0.5 else 'fail')
    for key in ('cpu_scaling', 'cpu_idle', 'gpu_pm', 'suspend_to_ram', 'wake', 'display_off', 'charging', 'thermal_management', 'wifi_after_wake'):
        v = report.get(key)
        checks[key] = 'pass' if v is True else ('fail' if v is False else 'unverified')
    return {'checks': checks, 'gate': 'pass' if all(v == 'pass' for v in checks.values()) else 'blocked'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report')
    a = p.parse_args()
    with open(a.report, encoding='utf-8') as f:
        report = json.load(f)
    if not isinstance(report, dict):
        p.exit(2, 'Expected JSON object\n')
    result = evaluate(report)
    print(json.dumps(result, indent=2))
    return 0 if result['gate'] == 'pass' else 1

if __name__ == '__main__':
    raise SystemExit(main())
