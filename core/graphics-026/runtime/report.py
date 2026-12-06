#!/usr/bin/env python3
"""One-shot low-cost resource report; no persistent process, no device mutation."""
import json,re,sys
from pathlib import Path

def numbers(p,fields):
    try:
        with p.open() as f: lines=f.readlines()
    except OSError:return {}
    d={}
    for line in lines:
        m=re.fullmatch(r'([A-Za-z_()]+):\s+(\d+)\s+kB\s*',line)
        if m and m[1] in fields:d[m[1]]=int(m[2])
    return d

def report(pid,root=Path('/')):
    if not isinstance(pid,int) or not 1<=pid<=2**31-1:raise ValueError('invalid PID')
    p=root/'proc'/str(pid)
    if not p.is_dir():raise ValueError('process missing')
    memory=numbers(root/'proc/meminfo',{'MemTotal','MemAvailable','SwapTotal','SwapFree'})
    shell=numbers(p/'smaps_rollup',{'Rss','Pss','Private_Clean','Private_Dirty','SwapPss'})
    if not shell:shell=numbers(p/'status',{'VmRSS','VmSwap'})
    used=None
    if 'MemTotal' in memory and 'MemAvailable' in memory and memory['MemAvailable']<=memory['MemTotal']:used=memory['MemTotal']-memory['MemAvailable']
    return {'schema':1,'source':'linux-procfs','pid':pid,'memory_kib':memory,'estimated_system_used_kib':used,'shell_memory_kib':shell,'physical_fps_verified':False,'touch_latency_verified':False,'note':'System used is total minus available; PSS is proportional process memory; not interchangeable.'}
if __name__=='__main__':
    try:
        if len(sys.argv)!=2 or not sys.argv[1].isascii() or not sys.argv[1].isdigit():raise ValueError('Usage: report.py SHELL_PID')
        print(json.dumps(report(int(sys.argv[1])),indent=2))
    except ValueError as e:sys.exit(str(e))
