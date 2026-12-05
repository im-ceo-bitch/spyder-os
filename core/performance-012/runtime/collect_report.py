#!/usr/bin/env python3
"""Explicit finite, read-only system measurement; never changes clocks or power states."""
import argparse,json,statistics,time,sys
from pathlib import Path
from device import Device

def shell_rss(d):
    rows=[]
    try:
        from itertools import islice
        for p in islice(d.p('/proc').iterdir(),4096):
            if not p.name.isdecimal() or d.read(d.rel(p)+'/comm',128)!='spyder-shell':continue
            import re
            text=d.read(d.rel(p)+'/status',8192) or ''
            m=re.search(r'^VmRSS:\s+(\d+)\s+kB$',text,re.M)
            if m:rows.append({'pid':int(p.name),'rss_kib':int(m[1])})
    except OSError:pass
    return rows[:16]

def sample(d,elapsed):
    s=d.snapshot(include_processes=False);mem=s['memory'];t=mem.get('MemTotal');a=mem.get('MemAvailable')
    return {'elapsed_s':round(elapsed,3),'memory_used_kib':t-a if t is not None and a is not None and 0<=a<=t else None,'shell':shell_rss(d),'cpu_percent':s['cpu_load'].get('cpu'),'battery':s['battery'],'thermal':s['thermal'],'performance':s['performance']}

def summarize(rows):
    vals=[r['memory_used_kib'] for r in rows if r['memory_used_kib'] is not None]
    shells=[s['rss_kib'] for r in rows for s in r['shell']]
    return {'memory_used_median_kib':statistics.median(vals) if vals else None,'memory_used_peak_kib':max(vals) if vals else None,'shell_rss_peak_kib':max(shells) if shells else None,'observed_shell_pids':sorted({s['pid'] for r in rows for s in r['shell']})}

def collect(duration,interval,d=None):
    if not 5<=duration<=300 or not 2<=interval<=30 or interval>duration:raise ValueError('Duration 5–300 s, interval 2–30 s, interval <= duration')
    d=d or Device();start=time.monotonic();rows=[]
    while True:
        elapsed=time.monotonic()-start
        rows.append(sample(d,elapsed))
        remaining=duration-(time.monotonic()-start)
        if remaining<=0:break
        time.sleep(min(interval,remaining))
    return {'schema':1,'kernel':d.read('/proc/sys/kernel/osrelease'),'model':d.read('/proc/device-tree/model'),'samples':rows,'summary':summarize(rows),'frame_rate_measured':False,'touch_latency_measured':False,'energy_test_certified':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--duration',type=int,default=60);p.add_argument('--interval',type=int,default=5);a=p.parse_args()
    try:print(json.dumps(collect(a.duration,a.interval),allow_nan=False))
    except (ValueError,OSError) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
