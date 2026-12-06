#!/usr/bin/env python3
"""JSON request from stdin, never put credentials in command-line args."""
import json,socket,sys
if __name__=='__main__':
    try:
        raw=sys.stdin.buffer.readline(4097)
        if len(raw)>4096 or not raw.endswith(b'\n'):raise ValueError('Invalid request')
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
            s.settimeout(25);s.connect('/run/spyder-connectivity.sock');s.sendall(raw);s.shutdown(socket.SHUT_WR)
            with s.makefile('rb') as f:out=json.loads(f.readline(131073))
        print(json.dumps(out));sys.exit(0 if out.get('ok') else 1)
    except (OSError,ValueError):print('{"ok":false,"error":"Connectivity API unavailable"}');sys.exit(1)
