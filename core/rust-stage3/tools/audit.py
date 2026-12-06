#!/usr/bin/env python3
"""Source integrity and candidate language report, not a release or security certificate."""
import json, hashlib
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
root=stage.parents[1]
entries=json.loads((stage/'evidence/STAGE2-BASELINE.json').read_text())
for name,meta in entries.items():
    path=root/name
    assert path.is_file() and not path.is_symlink(),name
    data=path.read_bytes()
    assert len(data)==meta['bytes'] and hashlib.sha256(data).hexdigest()==meta['sha256'],name
rust=list((stage/'src').rglob('*.rs'));shader=list((stage/'shaders').glob('*'))
assert len(rust)==9 and len(shader)==4
r=sum(p.stat().st_size for p in rust);g=sum(p.stat().st_size for p in shader)
print(json.dumps({'stage2_unchanged_files':len(entries),'stage3_rust_files':len(rust),'stage3_glsl_files':len(shader),'rust_source_bytes':r,'glsl_source_bytes':g,'rust_share_of_stage3_runtime_source_bytes':round(r/(r+g)*100,2),'rust_tests_declared':(stage/'tests/stage3.rs').read_text().count('#[test]'),'legacy_runtime_replaced':False,'s9_gpu_verified':False,'flash_allowed':False},indent=2))
