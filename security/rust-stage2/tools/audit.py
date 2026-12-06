#!/usr/bin/env python3
"""Static integrity gate, not a security certification."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
provenance=json.loads((root/'evidence/provenance.json').read_text())
for f in provenance['files']:
 p=root/f['destination'];assert p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'],f
rust=list((root/'src').glob('*.rs'))
print(json.dumps({'schema':1,'imported_chain_files_verified':len(provenance['files']),'rust_source_files':len(rust),'rust_source_nonblank_lines':sum(sum(bool(l.strip()) for l in p.read_text().splitlines()) for p in rust),'chain_finality_enabled':False,'active_runtime_integration':False,'physical_verified':False,'flash_allowed':False},indent=2))
