#!/usr/bin/env python3
"""Verify exact activation overlay and binaries in a regular-file review image."""
import json,hashlib,subprocess,sys,struct
from pathlib import Path
r=Path(__file__).resolve().parents[2]; out=Path(sys.argv[1]); binaries=Path(sys.argv[2]); img=out/'spyder-rootfs.ext4'
assert img.is_file() and not img.is_symlink()
def cat(p):
    return subprocess.run(['debugfs','-R','cat '+p,str(img)],check=True,capture_output=True).stdout
def verify(p,expected):
    data=cat(p);assert data==expected,p;return hashlib.sha256(data).hexdigest()
result={}
for name in ['spyder-native-shell','spyder-shell-supervisor','spyder-native-runtime']:
    data=(binaries/name).read_bytes(); assert data[:7]==b'\x7fELF\x02\x01\x01' and struct.unpack_from('<H',data,18)[0]==183,name
    result[name]=verify('/opt/spyder-major-review/bin/'+name,data)
verify('/usr/local/lib/spyder/native/spyder-native-runtime',(binaries/'spyder-native-runtime').read_bytes())
for name in ['spyder-native-runtime.socket','spyder-native-runtime@.service']:
    verify('/etc/systemd/system/'+name,(r/'core/rust-stage1/systemd'/name).read_bytes())
for name,path in [('activation.conf','/etc/systemd/system/spyder-shell.service.d/activation.conf'),('spyder-shell-mode','/etc/spyder-shell-mode')]:
    verify(path,(r/'integration/activation-001/overlay'/name).read_bytes())
stat=subprocess.run(['debugfs','-R','stat /etc/systemd/system/sockets.target.wants/spyder-native-runtime.socket',str(img)],check=True,capture_output=True,text=True).stdout
assert 'Fast link dest: "../spyder-native-runtime.socket"' in stat,stat
verify('/opt/spyder-major-review/activation-smoke.txt',b'ACTIVATION_001_REVIEW_SMOKE_OK\n')
report={'schema':1,'status':'ACTIVATION_001_REVIEW_ONLY','binaries_sha256':result,'runtime_socket_enabled':True,'native_shell_mode':'native-review','legacy_fallback_present':True,'hardware_verified':False,'secure_lock':False,'flash_allowed':False,'ota_install_enabled':False}
(out/'activation-001.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
