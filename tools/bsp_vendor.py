#!/usr/bin/env python3
"""Verify imported source bytes and inspect compiled BSP device tree; no hardware IO."""
import argparse
import hashlib
import json
from pathlib import Path
from review_kernel import parse_dtb, strings

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'third_party/exynos9810'

def inventory(root):
    result = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError(f'Symlink in vendor tree: {p}')
        if p.is_file() and p.name != 'provenance.json':
            result[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def verify(root=VENDOR):
    m = json.loads((root/'provenance.json').read_text())
    if m['files'] != inventory(root):
        raise ValueError('Vendor source inventory mismatch')
    if m['kernel_commit'] != '8cd9520d35a6c38db6567e97dd93b1f11f185dc6' or m['flash_allowed'] is not False:
        raise ValueError('Unexpected BSP target or authorization')
    return m

def report(path):
    nodes = parse_dtb((path/'starlte.dtb').read_bytes())
    if strings(nodes['/']['compatible'])[:2] != ['samsung,starlte','samsung,exynos9810'] or strings(nodes['/']['model']) != ['Samsung Galaxy S9 (SM-G960F)']:
        raise ValueError('Wrong compiled board identity')
    expected = {'ufs':'samsung,exynos9810-ufs','gpu':'arm,mali-bifrost','display':'samsung,exynos9810-decon','touch':'samsung,s6sy761','usb':'snps,dwc3','charger':'maxim,max77705-charger','wifi_pcie':'samsung,exynos9810-pcie'}
    evidence = {}
    for key, compat in expected.items():
        matches = {name: strings(props.get('status',b'okay\0'))[0] for name,props in nodes.items() if compat in strings(props.get('compatible',b''))}
        wanted = 'disabled' if key=='wifi_pcie' else 'okay'
        if len(matches) != 1 or list(matches.values()) != [wanted]:
            raise ValueError(f'{key} compiled DT unexpected: {matches}')
        evidence[key] = matches
    data = {'target':'SM-G960F','dt_nodes':evidence,'physical_verified':False,'flash_allowed':False,'wifi_firmware_included':False,'note':'DT status is not driver functional evidence; memory/reserved regions inherited from donor and not verified.'}
    (path/'bsp-dt-review.json').write_text(json.dumps(data,indent=2)+'\n')
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--verify',action='store_true'); p.add_argument('--report',type=Path); a=p.parse_args()
    if not a.verify and not a.report: p.error('select --verify or --report')
    if a.verify: print('Vendor inventory OK:',len(verify()['files']),'files')
    if a.report: print(json.dumps(report(a.report),indent=2))
