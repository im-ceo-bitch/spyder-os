#!/usr/bin/env python3
"""Socket-activated, single-purpose privileged backlight broker."""
import json, os, pwd, re, socket, struct
from device import Device

def handle(conn, uid, device):
    conn.settimeout(2)
    try:
        _, peer, _=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if peer!=uid: raise ValueError('Unauthorized peer')
        with conn.makefile('rb') as reader: raw=reader.readline(16)
        if not re.fullmatch(rb'[0-9]{1,3}\n',raw): raise ValueError('Invalid request')
        result={'brightness':device.set_brightness(int(raw))}
    except (OSError,ValueError) as e: result={'error':str(e)[:200]}
    try: conn.sendall(json.dumps(result).encode()+b'\n')
    except OSError: pass

def main():
    if int(os.environ.get('LISTEN_PID','0'))!=os.getpid() or os.environ.get('LISTEN_FDS')!='1': raise SystemExit('Requires systemd socket activation')
    uid=pwd.getpwnam('spyder').pw_uid
    with socket.socket(fileno=3) as listener:
        while True:
            conn,_=listener.accept()
            with conn: handle(conn,uid,Device())
if __name__=='__main__': main()
