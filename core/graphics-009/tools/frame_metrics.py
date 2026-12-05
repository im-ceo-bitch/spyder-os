#!/usr/bin/env python3
"""Analyze existing Qt frameSwapped schema. Not physical present/touch latency evidence."""
import argparse
import json
import math
from pathlib import Path

def analyze(r, hz=60):
    if not isinstance(r,dict) or r.get('schema')!=1 or r.get('source')!='qt-frame-swapped' or r.get('workload')!='system-card-motion-v1' or r.get('overflow') is not False: raise ValueError('Invalid trace metadata')
    if type(hz) not in (int,float) or not math.isfinite(hz) or not 30<=hz<=144: raise ValueError('Invalid refresh rate')
    duration=r.get('duration_ns'); t=r.get('timestamps_ns')
    if type(duration)!=int or not 59_000_000_000<=duration<=65_000_000_000 or not isinstance(t,list) or not 2<=len(t)<=24000 or any(type(v)!=int or not 0<=v<=duration for v in t): raise ValueError('Invalid or incomplete samples')
    gaps=[b-a for a,b in zip(t,t[1:])]
    if min(gaps)<=0: raise ValueError('Nonmonotonic trace')
    budget=1e9/hz; ordered=sorted(gaps)
    percentile=lambda p: ordered[math.ceil(p*len(ordered))-1]/1e6
    missed=sum(max(0,math.floor(g/budget+.5)-1) for g in gaps)
    max_gap=max(t[0],duration-t[-1],max(gaps))/1e6; fps=len(t)*1e9/duration
    return {'schema':1,'source':'qt-swap-proxy','refresh_target_hz':hz,'frame_budget_ms':budget/1e6,'mean_fps':fps,'p50_ms':percentile(.5),'p95_ms':percentile(.95),'p99_ms':percentile(.99),'max_gap_ms':max_gap,'intervals_over_1_2_budget':sum(g>budget*1.2 for g in gaps),'estimated_missed_refreshes':missed,'estimated_missed_fraction':missed/(len(gaps)+missed),'graphics_api':r.get('graphics_api'),'platform':r.get('platform'),'proxy_target_met':fps>=hz-.5 and fps<=hz+1 and percentile(.99)<=budget*1.2/1e6 and max_gap<=100 and missed/(len(gaps)+missed)<=.01,'physical_display_verified':False,'touch_latency_verified':False,'release_evidence':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('trace',type=Path);p.add_argument('--hz',type=float,default=60);a=p.parse_args()
    try: result=analyze(json.loads(a.trace.read_text()),a.hz)
    except (OSError,ValueError) as e:p.exit(2,str(e)+'\n')
    print(json.dumps(result,indent=2));return 0 if result['proxy_target_met'] else 1
if __name__=='__main__':raise SystemExit(main())
