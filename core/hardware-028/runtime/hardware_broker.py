#!/usr/bin/env python3
import json, os, pwd, socket, struct
from hardware import Hardware, Unavailable
MAX=4096

def serve(conn,uid,backend=Hardware):
    conn.settimeout(5)
    try:
        _,peer,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if peer!=uid:raise ValueError('Unauthorized')
        with conn.makefile('rb') as f: raw=f.readline(MAX+1)
        if len(raw)>MAX or not raw.endswith(b'\n'):raise ValueError('Invalid framing')
        out={'ok':True,'result':backend().request(json.loads(raw))}
    except Unavailable as e:out={'ok':False,'error':str(e)}
    except (ValueError,TypeError):out={'ok':False,'error':'Invalid or unauthorized request'}
    except Exception:out={'ok':False,'error':'Hardware unavailable'}
    try:conn.sendall(json.dumps(out,ensure_ascii=True,allow_nan=False).encode()+b'\n')
    except OSError:pass
if __name__=='__main__':
    with socket.socket(fileno=os.dup(0)) as c:serve(c,pwd.getpwnam('spyder').pw_uid)
