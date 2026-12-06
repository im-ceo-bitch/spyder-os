#!/usr/bin/env python3
"""Display profile for starlte. No device-register writes and no automatic GPU activation."""
import math, os, re, stat, sys
from pathlib import Path
MODES={(1440,2960),(1080,2220),(720,1480)}
def scale(mode,renderer,override=None):
    if renderer not in ('linuxfb','eglfs'): raise ValueError('unknown renderer')
    if override is not None:
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',override): raise ValueError('invalid scale')
        n=float(override)
        if not math.isfinite(n) or not 1<=n<=4: raise ValueError('scale outside 1..4')
        return n
    if mode not in MODES: return 4.0 if renderer=='linuxfb' else 3.5
    w,h=mode
    return float(w//360) if renderer=='linuxfb' else round(w/411,2)
def mode(root=Path('/')):
    # fb mode, not virtual_size (which may contain multiple framebuffers).
    for name in ('mode','modes'):
        try: s=(root/'sys/class/graphics/fb0'/name).read_text()[:4096]
        except OSError: continue
        for match in re.finditer(r'(\d{3,4})x(\d{3,4})(?!\d)',s):
            v=tuple(map(int,match.groups()))
            if v in MODES:return v
    return None
def accessible(p):
    try: return stat.S_ISCHR(p.stat().st_mode) and os.access(p,os.R_OK|os.W_OK)
    except OSError:return False
def gpu_ready(root=Path('/'), probe=accessible):
    # Conservative preflight only: actual Mesa driver and display still require a physical test.
    drm=root/'sys/class/drm'; nodes=root/'dev/dri'
    if not any(probe(p) for p in nodes.glob('renderD*')):return False
    for c in drm.glob('card*-*'):
        card=c.name.split('-',1)[0]
        if not re.fullmatch(r'card\d+',card) or not probe(nodes/card):continue
        try:
            if (c/'status').read_text().strip()=='connected' and (c/'modes').read_text().strip():return True
        except OSError:pass
    return False
if __name__=='__main__':
    if sys.argv[1:]==['check-gpu']:raise SystemExit(0 if gpu_ready() else 1)
    if len(sys.argv)==3 and sys.argv[1]=='scale':
        try: print(f'{scale(mode(),sys.argv[2],os.environ.get("QT_SCALE_FACTOR")):g}')
        except ValueError as e: print(e,file=sys.stderr);raise SystemExit(2)
    else:raise SystemExit('profile.py scale RENDERER | check-gpu')
