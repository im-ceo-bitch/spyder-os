#!/usr/bin/env python3
"""Verify and run this exact raw kernel's built-in initramfs on generic QEMU virt."""
import argparse
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from review_kernel import review
spec=importlib.util.spec_from_file_location('run_early',Path(__file__).with_name('run-early.py'))
early=importlib.util.module_from_spec(spec); spec.loader.exec_module(early)

def run(candidate, reviewed, log, timeout, profile="smoke"):
    result=review(candidate,reviewed,profile)
    if not result['embedded_initramfs']['exact_match']: raise ValueError('Embedded archive mismatch')
    # No external initrd or Samsung DTB, disks, USB passthrough or network.
    return early.run_vm(candidate/'Image',None,log,timeout)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('candidate',type=Path); p.add_argument('--reviewed-config',required=True,type=Path); p.add_argument('--log',required=True,type=Path); p.add_argument('--timeout',type=int,default=300); p.add_argument('--profile',choices=['smoke','bsp'],default='smoke'); a=p.parse_args()
    try:
        if run(a.candidate,a.reviewed_config,a.log,a.timeout,a.profile):
            print('PASS: embedded initramfs boot on generic virt, not Samsung hardware'); return 0
        print('FAIL: expected serial markers absent'); return 1
    except (OSError,ValueError,TypeError,KeyError) as e: p.exit(1,f'BLOCKED: {e}\n')
if __name__=='__main__': raise SystemExit(main())
