"""Cross-language real package smoke; CI runs against compiled Rust executable."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from test_release import fixture
import release as r
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);artifact=d/'artifact';fixture(artifact);r.keygen(d/'keys');r.pack(artifact,d/'feed',d/'keys/review-private.key','0.1.0-review',9,'005',1);(d/'stage').mkdir(mode=0o700)
 cfg=dict(base_url='https://example.test/updates',release_public_key=(d/'keys/review-public.key').read_bytes().hex(),installed_build=8,staging_dir=str(d/'stage'));p=d/'config.json';p.write_text(json.dumps(cfg));binary=str(Path(sys.argv[1]).resolve())
 def run(op,ok=True):
  result=subprocess.run([binary,op,str(p),str(d/'feed')],capture_output=True,text=True,timeout=30);assert (result.returncode==0)==ok,(result.stdout,result.stderr)
  if ok:assert json.loads(result.stdout)['install_allowed'] is False
 run('ota-check');run('ota-stage');assert (d/'stage/build-9/READY_REVIEW_ONLY').exists();assert (d/'stage/build-9/candidate.spu').read_bytes()==(d/'feed/candidate.spu').read_bytes();run('ota-stage',False)
 import shutil;shutil.rmtree(d/'stage/build-9');candidate=d/'feed/candidate.spu';candidate.write_bytes(candidate.read_bytes()+b'x');run('ota-stage',False);assert not (d/'stage/build-9/READY_REVIEW_ONLY').exists()
 cfg['installed_build']=9;p.write_text(json.dumps(cfg));run('ota-check',False)
 print('PASS: signed catalog, streaming stage, no overwrite, tampered package, stale build')
