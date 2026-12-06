#!/usr/bin/env python3
import json,subprocess,sys,tempfile
from pathlib import Path
from fixture import main
binary=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as d:
    root=Path(d);f=root/'fixtures';main(f)
    def call(op, name='fixture.spu', time='150', floor='29', output=None, good=True):
        args=[str(binary),op,str(f/name),str(f/'policy.json'),time,floor]+([str(output)] if output else [])
        p=subprocess.run(args,text=True,capture_output=True,timeout=10)
        assert (p.returncode==0)==good,(args,p.stdout,p.stderr)
        return json.loads(p.stdout) if good else None
    v=call('verify');assert not v['install_allowed'] and not v['chain_verified']
    result=call('simulate');assert result['simulated_rollback']['active']=='A' and result['simulated_commit']['active']=='B' and result['simulated_commit']['floor']==30
    call('verify','tampered.spu',good=False);call('verify',floor='30',good=False);call('verify',time='200',good=False)
    output=root/'stage';call('stage',output=output);assert (output/'candidate.spu').read_bytes()==(f/'fixture.spu').read_bytes();assert (output/'READY_REVIEW_ONLY').is_file()
    call('stage',output=output,good=False);bad=root/'bad';call('stage','tampered.spu',output=bad,good=False);assert not bad.exists()
    print('PASS: CLI verify, simulation, staging, tampering, replay, expiry, no overwrite')
