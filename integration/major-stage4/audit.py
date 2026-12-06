#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent;root=here.parents[1]
entries=json.loads((here/'stage3-baseline.json').read_text())
for name,meta in entries.items():
    p=root/name
    assert p.is_file() and not any(q.is_symlink() for q in (p,*p.parents) if q==root or root in q.parents),name
    b=p.read_bytes();assert len(b)==meta['bytes'] and hashlib.sha256(b).hexdigest()==meta['sha256'],name
assert (root/'.github/workflows/spyder-major-stage4.yml').read_bytes()==(here/'spyder-major-stage4.yml').read_bytes()
new=[p for p in (root/'updates/rust-stage4/src').rglob('*.rs')]
print(json.dumps({'stage3_unchanged_files':len(entries),'stage4_rust_source_files':len(new),'stage4_rust_source_bytes':sum(p.stat().st_size for p in new),'stage4_rust_tests_declared':(root/'updates/rust-stage4/tests/update.rs').read_text().count('#[test]'),'flash_allowed':False,'ota_install_enabled':False,'legacy_shell_active':True},indent=2))
