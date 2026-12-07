#!/usr/bin/env python3
# Run only in disposable Docker build; never on the phone.
import json, socket, subprocess, threading, os
from pathlib import Path
p=Path('/run/spyder-native-runtime.sock'); assert not p.exists() and not p.is_symlink()
bin='/opt/spyder-major-review/bin/spyder-native-runtime'
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
    s.bind(str(p)); os.chmod(p,0o600); s.listen(1); s.settimeout(5)
    def serve():
        c,_=s.accept()
        with c: subprocess.run([bin,'serve'],stdin=c,stdout=c,check=True,timeout=5)
    t=threading.Thread(target=serve); t.start()
    try:
        result=json.loads(subprocess.check_output([bin,'request','snapshot'],timeout=5));assert result['ok'] and result['schema']==1
        assert 'memory_total_kib' in result['result']
    finally:
        t.join(6); p.unlink(missing_ok=True)
    assert not t.is_alive()
print('NATIVE_RUNTIME_IPC_SMOKE_OK')
