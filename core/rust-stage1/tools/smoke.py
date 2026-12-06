#!/usr/bin/env python3
"""Host/ARM64 CI smoke of the compiled native executable; not a device test."""
import json, subprocess, sys, tempfile
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
def cmd(*args,input=None):
    p=subprocess.run([str(exe),*args],input=input,text=True,capture_output=True,check=True,timeout=10)
    return json.loads(p.stdout)
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    def put(p,s):
        f=root/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s)
    put('proc/meminfo','MemTotal: 1000 kB\nMemAvailable: 250 kB\n')
    put('proc/stat','cpu 1 2 3 4 5 6 7 8 9 10\n')
    put('sys/class/drm/card0-DSI-1/status','connected\n')
    put('sys/class/drm/card0-DSI-1/modes','1440x2960\n')
    s=cmd('fixture','snapshot',d)['result'];assert s['memory_used_kib']==750
    h=cmd('fixture','hardware',d)['result'];assert h['drm'][0]['modes']=='1440x2960';assert h['gpu_acceleration_verified'] is False
    perf=cmd('fixture','performance',d)['result'];assert perf['cpu_total_ticks']==36
    c=cmd('fixture','connectivity',d)['result'];assert c['wifi'] is None and c['control']=='not-migrated'
assert cmd('serve',input='SPYDER/1 capabilities\n')['result']['flash_allowed'] is False
for request in ('SPYDER/2 snapshot\n','SPYDER/1 ../etc/passwd\n','x'*129+'\n','SPYDER/1 wifi.power\n'):
    assert cmd('serve',input=request)['ok'] is False
print('RUST_STAGE1_BINARY_SMOKE_OK (not physical validation)')
