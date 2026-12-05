#!/usr/bin/env python3
"""Analyze Qt swap intervals, not panel-present timestamps or touch latency."""
import argparse
import json
import math
from pathlib import Path

def analyze(report):
    if not isinstance(report, dict) or report.get('schema') != 1 or report.get('source') != 'qt-frame-swapped' or report.get('workload') != 'system-card-motion-v1' or report.get('overflow') is not False:
        raise ValueError('Invalid or incomplete trace')
    duration = report.get('duration_ns'); t = report.get('timestamps_ns')
    if type(duration) is not int or not 59_000_000_000 <= duration <= 65_000_000_000:
        raise ValueError('Expected a complete 60 second run')
    if not isinstance(t, list) or not 2 <= len(t) <= 24000 or any(type(v) is not int or not 0 <= v <= duration for v in t):
        raise ValueError('Invalid timestamps')
    intervals = [b-a for a,b in zip(t,t[1:])]
    if min(intervals) <= 0:
        raise ValueError('Non-monotonic frame timestamps')
    # Include boundary silence in the rate, and check for a stalled start/end.
    ordered = sorted(intervals)
    p99 = ordered[math.ceil(.99*len(ordered))-1] / 1e6
    fps = len(t) / (duration/1e9)
    gap = max(t[0], duration-t[-1], max(intervals))/1e6
    api, platform = report.get('graphics_api'), report.get('platform')
    return {'source':'qt-swap-proxy', 'samples':len(t), 'mean_fps':fps, 'frame_p99_ms':p99,
            'max_gap_ms':gap, 'intervals_over_20ms':sum(v>20_000_000 for v in intervals),
            'graphics_api':api, 'platform':platform,
            'proxy_target_met':fps>=59.5 and p99<=20 and gap<=100,
            'physical_display_verified':False, 'release_evidence':False}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('trace',type=Path); a=p.parse_args()
    try:
        result=analyze(json.loads(a.trace.read_text()))
        print(json.dumps(result,indent=2)); return 0 if result['proxy_target_met'] else 1
    except (OSError, ValueError) as e: p.exit(2,f'{e}\n')
if __name__=='__main__': raise SystemExit(main())
