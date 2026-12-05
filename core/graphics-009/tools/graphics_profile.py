#!/usr/bin/env python3
"""Explicit graphics launch profiles; never modeset or change device permissions.
Node/connector checks are eligibility only, not GPU/panel validation.
"""
import argparse
import json
import os
import re
import stat
from pathlib import Path

PROFILES=('linuxfb','drm-software','eglfs')
CLEAR=('QT_QPA_PLATFORM','QT_QPA_FB_DRM','QT_QUICK_BACKEND','QSG_RHI_BACKEND','QT_QPA_EGLFS_INTEGRATION','QT_QPA_EGLFS_KMS_ATOMIC','QT_QPA_EGLFS_KMS_CONFIG','QT_QPA_EGLFS_ALWAYS_SET_MODE','LIBGL_ALWAYS_SOFTWARE','GALLIUM_DRIVER','MESA_LOADER_DRIVER_OVERRIDE')

def accessible(p):
    try: return stat.S_ISCHR(p.stat().st_mode) and os.access(p,os.R_OK|os.W_OK)
    except OSError: return False

def read(p):
    try: return p.read_text().strip()
    except (OSError, UnicodeError): return None

def discover(root=Path('/'), usable=accessible):
    cards=[]
    for card in sorted((root/'dev/dri').glob('card*')):
        if not re.fullmatch(r'card\d+',card.name) or not usable(card): continue
        connectors=[]
        for c in sorted((root/'sys/class/drm').glob(card.name+'-*')):
            status=read(c/'status'); modes=(read(c/'modes') or '').splitlines()
            connectors.append({'name':c.name,'status':status,'modes':modes[:32]})
        cards.append({'name':card.name,'connectors':connectors})
    renders=[p.name for p in sorted((root/'dev/dri').glob('renderD*')) if re.fullmatch(r'renderD\d+',p.name) and usable(p)]
    return {'schema':1,'fb0_accessible':usable(root/'dev/fb0'),'cards':cards,'render_nodes':renders,
            'input_nodes':[p.name for p in sorted((root/'dev/input').glob('event*')) if re.fullmatch(r'event\d+',p.name) and usable(p)],
            'functional_verified':False,'hardware_acceleration_verified':False}

def select(profile, report, inherited=None):
    if profile not in PROFILES: raise ValueError('Unknown graphics profile')
    env=dict(inherited or {})
    for key in CLEAR: env.pop(key,None)
    kms=any(c['status']=='connected' and c['modes'] for card in report['cards'] for c in card['connectors'])
    if profile=='linuxfb':
        if not report['fb0_accessible']: raise ValueError('Framebuffer unavailable to service user')
        env.update(QT_QPA_PLATFORM='linuxfb:fb=/dev/fb0',QT_QUICK_BACKEND='software')
    elif profile=='drm-software':
        if not kms: raise ValueError('No accessible DRM card with connected output/modes')
        env.update(QT_QPA_PLATFORM='linuxfb',QT_QPA_FB_DRM='1',QT_QUICK_BACKEND='software')
    else:
        if not kms or not report['render_nodes']: raise ValueError('DRM output/render node unavailable to service user')
        env.update(QT_QPA_PLATFORM='eglfs',QT_QPA_EGLFS_INTEGRATION='eglfs_kms',QSG_RHI_BACKEND='opengl')
    return env, ([] if profile=='eglfs' else ['--spyder-opaque-effects'])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',choices=PROFILES,default='linuxfb');p.add_argument('--launch',action='store_true');a=p.parse_args()
    report=discover(); report['requested_profile']=a.profile
    try: env,args=select(a.profile,report,os.environ)
    except ValueError as e:
        report['eligible']=False;report['reason']=str(e);print(json.dumps(report),flush=True);return 3
    report['eligible']=True;report['opaque_effects_requested']=bool(args);print(json.dumps(report),flush=True)
    if a.launch:
        if os.geteuid()==0:
            print('Refusing privileged shell launch',flush=True);return 3
        binary='/usr/local/lib/spyder/spyder-shell'
        os.execve(binary,[binary,*args],env)
    return 0
if __name__=='__main__': raise SystemExit(main())
