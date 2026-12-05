#!/usr/bin/env python3
"""Read-only Linux power snapshots; never requests suspend or changes hardware settings."""
import argparse
import json
import math
import time
from pathlib import Path

def read(p):
    try: return p.read_text().strip()
    except (OSError, UnicodeError): return None

def integer(p):
    try: return int(read(p))
    except (TypeError, ValueError): return None

def collect(root=Path('/')):
    if not hasattr(time,'CLOCK_BOOTTIME'):
        raise RuntimeError('Linux CLOCK_BOOTTIME required')
    boot=time.clock_gettime(time.CLOCK_BOOTTIME); mono=time.monotonic()
    supplies=[]
    for p in sorted((root/'sys/class/power_supply').glob('*')):
        supplies.append({'name':p.name,'type':read(p/'type'),'status':read(p/'status'),
                         'online':integer(p/'online'),'capacity':integer(p/'capacity'),
                         'energy_now_uwh':integer(p/'energy_now'),'charge_now_uah':integer(p/'charge_now')})
    mode=read(root/'sys/power/mem_sleep')
    return {'schema':1,'source':'linux-power-snapshot','boot_id':read(root/'proc/sys/kernel/random/boot_id'),
            'board_compatible':(read(root/'proc/device-tree/compatible') or '').strip('\0').split('\0'),
            'boottime_s':boot,'monotonic_s':mono,'mem_sleep':mode,
            'suspend_success':integer(root/'sys/power/suspend_stats/success'), 'supplies':supplies}

def compare(a,b):
    def fail(msg): raise ValueError(msg)
    if any(not isinstance(x,dict) or x.get('schema')!=1 or x.get('source')!='linux-power-snapshot' for x in (a,b)): fail('Wrong snapshot schema')
    if not a.get('boot_id') or a.get('boot_id')!=b.get('boot_id'): fail('Different or missing boot identity')
    for x in (a,b):
        if not all(type(x.get(k)) in (int,float) and math.isfinite(x[k]) and x[k]>=0 for k in ('boottime_s','monotonic_s')): fail('Missing/invalid clock')
    elapsed=b['boottime_s']-a['boottime_s']; awake=b['monotonic_s']-a['monotonic_s']
    if elapsed<=0 or awake<0 or awake>elapsed+1: fail('Invalid clock deltas')
    suspended=max(0,elapsed-awake)
    def battery(x):
        rows=x.get('supplies')
        if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows): fail('Invalid supply data')
        bats=[r for r in rows if r.get('type')=='Battery']
        external=[r for r in rows if r.get('type') not in (None,'Battery','BMS')]
        if len(bats)!=1 or bats[0].get('status')!='Discharging' or not external or any(type(r.get('online')) is not int or r['online']!=0 for r in external): fail('Need one discharging battery and known offline external supplies at both endpoints')
        cap=bats[0].get('capacity')
        if type(cap) is not int or not 0<=cap<=100: fail('Unknown battery capacity')
        return bats[0]
    ba,bb=battery(a),battery(b)
    if ba.get('name')!=bb.get('name') or ba['capacity']<bb['capacity']: fail('Battery changed or capacity increased')
    drain=ba['capacity']-bb['capacity']; rate=drain/(elapsed/3600)
    ca,cb=a.get('suspend_success'),b.get('suspend_success')
    cycles=cb-ca if type(ca) is int and type(cb) is int and 0<=ca<=cb else None
    return {'source':'linux-power-endpoint-proxy','elapsed_hours':elapsed/3600,'suspended_seconds':suspended,
            'suspended_fraction':suspended/elapsed,'suspend_success_delta':cycles,
            'battery_drop_pct_points':drain,'drain_pct_points_per_hour':rate,
            'deep_mode_selected_at_endpoints':all('[deep]' in (x.get('mem_sleep') or '') for x in (a,b)),
            'endpoint_proxy_target_met':elapsed>=28800 and suspended/elapsed>=.95 and rate<=.5 and cycles is not None and cycles>0 and all('[deep]' in (x.get('mem_sleep') or '') for x in (a,b)),
            'continuous_unplugged_verified':False,'release_evidence':False}

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    snap=sub.add_parser('snapshot'); snap.add_argument('output',type=Path)
    comp=sub.add_parser('compare'); comp.add_argument('before',type=Path); comp.add_argument('after',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='snapshot':
            result=collect()
            with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        else: print(json.dumps(compare(json.loads(a.before.read_text()),json.loads(a.after.read_text())),indent=2))
    except (OSError,ValueError,RuntimeError,TypeError) as e: p.exit(2,f'{e}\n')
if __name__=='__main__': main()
