#!/usr/bin/env python3
"""Persist a bounded driver/capability report, not touch positions or key presses."""
import json, os, re, subprocess
from pathlib import Path
from input_boot import inspect, read, compatible, touch_status

def command(args):
    try: return subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,errors='replace',timeout=5,check=False).stdout[-262144:]
    except (OSError,subprocess.TimeoutExpired):return ''

def report():
    devices=inspect(); i2c=[]
    for p in Path('/sys/bus/i2c/devices').glob('*'):
        if not compatible(p):continue
        driver=p/'driver'
        i2c.append({'device':p.name,'driver':driver.resolve().name if driver.is_symlink() else None,'modalias':read(p/'modalias')[:256]})
    logs=command(['journalctl','-b','-k','--no-pager','-o','cat'])
    if not logs: logs=command(['dmesg'])
    pattern=re.compile(r's9p-acpm:.*(?:touch|MFD channel)|s6sy761|104b0000|i2c.*(?:timeout|error|fail)',re.I)
    k=[s[:512] for s in logs.splitlines() if pattern.search(s)][-80:]
    shell=command(['journalctl','-b','-u','spyder-shell.service','--no-pager','-o','cat','-n','100'])
    return {'schema':1,'boot_id':read(Path('/proc/sys/kernel/random/boot_id')),'root_probe_status':touch_status(devices),'root_devices':devices,'touch_i2c':i2c,'kernel_messages':k,'shell_startup':[s[:4096] for s in shell.splitlines() if s.startswith('SPYDER025:')][-12:],'event_delivery_verified':False}

if __name__=='__main__':
    # systemd StateDirectory is root-owned, no shared user-writable paths.
    p=Path('/var/lib/spyder-input-025');temp=p/'report.tmp';fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f: json.dump(report(),f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    temp.replace(p/'report.json')
