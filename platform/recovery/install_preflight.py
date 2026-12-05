#!/usr/bin/env python3
"""Offline fail-closed assessment. Never flashes, unlocks, or authorizes writes."""
import argparse, hashlib, json
from pathlib import Path
TARGET='SM-G960F'
PARTS=('BOOT','RECOVERY','DTB','DTBO')

def assess(layout, candidate=None):
    blockers=[]
    if layout.get('model')!=TARGET or layout.get('device')!='starlte': blockers.append('target_mismatch')
    if layout.get('flash_locked')!='0': blockers.append('bootloader_not_confirmed_unlocked')
    parts=layout.get('partition_sizes_bytes') or {}
    if not isinstance(parts,dict) or any(type(parts.get(k)) is not int or parts[k]<=0 for k in PARTS): blockers.append('partition_sizes_missing')
    # An ADB report alone is not a proof of PIT units or a verified physical memory map.
    blockers.extend(['verified_pit_and_units_required','verified_stock_memory_map_required','verified_recovery_and_backup_required','power_reliability_required','corrected_loader_handoff_validation_required'])
    if candidate is None: blockers.append('candidate_binary_missing')
    else:
        if type(parts.get('BOOT')) is int and candidate['bytes']>parts['BOOT']: blockers.append('candidate_exceeds_reported_boot_size')
        blockers.append('candidate_full_provenance_and_static_verification_required')
    return {'schema':1,'status':'NO_GO','flash_allowed':False,'target':TARGET,'candidate':candidate,'blockers':blockers,'scope':'offline review, not a flash authorization'}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--layout',type=Path,required=True); p.add_argument('--candidate',type=Path); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    candidate=None
    if a.candidate:
        if a.candidate.is_symlink() or not a.candidate.is_file(): p.error('Expected regular binary')
        n=a.candidate.stat().st_size
        if not 0<n<=128*1024*1024: p.error('Unexpected candidate size')
        with a.candidate.open('rb') as f:
            h=hashlib.sha256(); head=f.read(8); h.update(head)
            if head!=b'ANDROID!': p.error('Not an Android-format boot container')
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        candidate={'bytes':n,'sha256':h.hexdigest()}
    result=assess(json.loads(a.layout.read_text()),candidate)
    with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print('NO_GO: '+', '.join(result['blockers']))
    raise SystemExit(2)
if __name__=='__main__': main()
