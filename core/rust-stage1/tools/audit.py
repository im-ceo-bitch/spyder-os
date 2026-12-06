#!/usr/bin/env python3
"""Report code proportions, not runtime readiness. Preserve the historical inventory."""
import argparse, json, hashlib, tempfile, subprocess, sys, os
from pathlib import Path
from collections import Counter
ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'core/rust-stage1'
EXT = {'.rs':'Rust','.py':'Python','.c':'C','.h':'C/C++ header','.cpp':'C++','.hpp':'C++','.qml':'QML','.js':'JavaScript','.sh':'Shell','.S':'Assembly'}

def metric(files):
    size,lines,count=Counter(),Counter(),Counter()
    for p in sorted(set(files)):
        lang=EXT.get(p.suffix)
        if not lang: continue
        raw=p.read_bytes(); size[lang]+=len(raw);count[lang]+=1
        lines[lang]+=sum(bool(line.strip()) for line in raw.splitlines())
    total=sum(lines.values());return {'files':dict(count),'bytes':dict(size),'nonblank_lines_including_comments':dict(lines),'rust_percent_by_lines':round(lines['Rust']*100/total,2) if total else None}

def audit():
    inv=json.loads((ROOT/'integration/foundation-029/inputs.json').read_text())
    bad=[]
    for name,info in inv.items():
        p=ROOT/name
        if p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=info['sha256'] or p.stat().st_size!=info['bytes']:bad.append(name)
    if bad:raise SystemExit('Legacy inventory changed: '+', '.join(bad))
    candidate=[p for folder in ('hal/src','runtime/src') for p in (STAGE/folder).rglob('*') if p.is_file()]
    # Measure the actual staged source used by Foundation 029 plus separately copied runtime helper.
    # Staging may generate files from earlier layers; count the staged result, not historical copies.
    new=metric(candidate+list((ROOT/'src').glob('*.rs')))
    with tempfile.TemporaryDirectory() as tmp:
        staged=Path(tmp)/'staged'
        subprocess.run([sys.executable,str(ROOT/'core/hardware-028/stage_hardware.py'),str(ROOT),str(staged)],check=True,stdout=subprocess.DEVNULL,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
        legacy=[p for p in staged.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        legacy+=list((ROOT/'src').glob('*.rs'))+[ROOT/'platform/boot/native-008/rootfs/spyder-hardware-report.py']
        combined=metric(legacy+candidate)
    return {'schema':1,'foundation_029_verified_files':len(inv),'candidate_source':new,'legacy_and_candidate_source':combined,'candidate_meets_90_percent':new['rust_percent_by_lines']>=90,'major_release_ready':False,'physical_verified':False,'flash_allowed':False,'note':'Candidate proportion does not establish migration of the existing OS. Legacy roots remain active in Foundation 029.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check-candidate',action='store_true');a=p.parse_args();r=audit();print(json.dumps(r,indent=2));
    if a.check_candidate and not r['candidate_meets_90_percent']:raise SystemExit(1)
