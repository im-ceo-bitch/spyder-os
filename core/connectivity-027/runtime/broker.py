#!/usr/bin/env python3
import json, os, pwd, socket, struct
from connectivity import Connectivity, DBus, Unavailable
MAX=4096
def serve(conn,uid,backend):
    conn.settimeout(5)
    try:
        _,peer,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if peer!=uid:raise ValueError('Unauthorized peer')
        with conn.makefile('rb') as f: raw=f.readline(MAX+1)
        if len(raw)>MAX or not raw.endswith(b'\n'):raise ValueError('Invalid request framing')
        result=backend().request(json.loads(raw)); response={'ok':True,'result':result}
    except (ValueError,TypeError) as e:response={'ok':False,'error':str(e)[:160] if isinstance(e,Unavailable) else 'Invalid or unsupported request'}
    except Exception:response={'ok':False,'error':'Connectivity service or hardware unavailable'}
    try:conn.sendall(json.dumps(response,ensure_ascii=True,allow_nan=False).encode()+b'\n')
    except OSError:pass
if __name__=='__main__':
    with socket.socket(fileno=os.dup(0)) as c:serve(c,pwd.getpwnam('spyder').pw_uid,lambda:Connectivity(DBus()))
