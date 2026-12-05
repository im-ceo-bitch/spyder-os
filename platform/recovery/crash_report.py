#!/usr/bin/env python3
"""Offline bounded crash summary. No raw logs, device access, or deletion."""
import argparse, hashlib, json, re, stat
from pathlib import Path

MAX_LOG = 2 * 1024 * 1024
MAX_FILES = 32
PATTERNS = {
    'kernel_panic': r'Kernel panic - not syncing',
    'kernel_oops': r'\bOops:|Internal error: Oops',
    'watchdog_lockup': r'watchdog:.*(?:soft lockup|hard LOCKUP)|BUG: soft lockup',
    'out_of_memory': r'Out of memory:|oom-kill:|invoked oom-killer',
    'storage_io_error': r'\b(?:I/O error|blk_update_request: I/O error)\b',
    'thermal_shutdown': r'critical temperature reached|thermal.*(?:shutdown|poweroff)',
    'early_failure': r'SPYDER_EARLY:(?:FAIL|PROC_FAIL|SYS_FAIL|DEV_FAIL)',
}
MARKERS = ('BEGIN','PROC_OK','SYS_OK','DEV_OK','PASS','HOLD')

def load(path):
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('Input must be a regular non-symlink log')
    with path.open('rb') as f:
        data=f.read(MAX_LOG+1)
    if len(data)>MAX_LOG: raise ValueError('Log exceeds 2 MiB; select bounded excerpt locally')
    return data

def summarize(data):
    text=data.decode('utf-8',errors='replace')
    events={k:len(re.findall(p,text,re.I)) for k,p in PATTERNS.items()}
    # Evaluate only the most recent marked boot; older PASS does not prove latest PASS.
    starts=list(re.finditer(r'SPYDER_EARLY:BEGIN\b',text))
    recent=text[starts[-1].start():] if starts else ''
    stages={k: bool(re.search(r'SPYDER_EARLY:'+k+r'\b',recent)) for k in MARKERS}
    failed=bool(re.search(PATTERNS['early_failure'],recent,re.I))
    ordered=bool(re.search(r'SPYDER_EARLY:BEGIN\b.*?SPYDER_EARLY:PROC_OK\b.*?SPYDER_EARLY:SYS_OK\b.*?SPYDER_EARLY:DEV_OK\b.*?SPYDER_EARLY:PASS\b.*?SPYDER_EARLY:HOLD\b',recent,re.S))
    state='early_runtime_pass_marker' if ordered and not failed else ('early_runtime_failure_marker' if failed else 'incomplete_or_unobserved')
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'events':events,'boot_markers':stages,'boot_marker_state':state,'boot_attempt_markers':len(starts)}

def report(paths):
    if not 1<=len(paths)<=MAX_FILES: raise ValueError('Provide 1–32 logs')
    return {'schema':1,'scope':'offline diagnostic summary; marker evidence only; no raw text or filenames','logs':[summarize(load(p)) for p in paths], 'physical_boot_verified':False,'flash_allowed':False,'notes':['No matching event does not establish stability. A missing marker is not proof of a crash.','Ramoops can be lost during power loss or bootloader reset.','Keep original logs private for deeper analysis.']}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('logs',type=Path,nargs='+'); p.add_argument('--output',required=True,type=Path); a=p.parse_args()
    result=report(a.logs)
    with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(a.output)
if __name__=='__main__': main()
