#!/usr/bin/env python3
"""Restricted request over local socket. Payload only on stdin; no secrets in argv."""
import json,socket,sys
SOCKETS={'hardware':'/run/spyder-hardware-028.sock','connectivity':'/run/spyder-connectivity.sock'}
def main():
    try:
        if len(sys.argv)!=2 or sys.argv[1] not in SOCKETS:raise ValueError()
        raw=sys.stdin.buffer.readline(4097)
        if len(raw)>4096 or not raw.endswith(b'\n'):raise ValueError()
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
            s.settimeout(25);s.connect(SOCKETS[sys.argv[1]]);s.sendall(raw);s.shutdown(socket.SHUT_WR)
            with s.makefile('rb') as f: data=f.readline(131073)
        if len(data)>131072 or not data.endswith(b'\n'):raise ValueError()
        obj=json.loads(data)
        if not isinstance(obj,dict) or type(obj.get('ok')) is not bool:raise ValueError()
        print(json.dumps(obj));return 0 if obj['ok'] else 1
    except (OSError,ValueError):print('{"ok":false,"error":"Service unavailable"}');return 1
if __name__=='__main__':sys.exit(main())
