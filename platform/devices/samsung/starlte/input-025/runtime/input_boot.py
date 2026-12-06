#!/usr/bin/env python3
"""Bounded startup selection, no evdev daemon or raw PMIC access."""
import errno, fcntl, gzip, json, mmap, os, re, stat, struct, sys, time
from pathlib import Path
BASE=Path('/usr/local/lib/spyder/input-025')
EVENT=re.compile(r'event[0-9]+\Z')

def read(p, limit=8192):
    try:
        with p.open('rb') as f: return f.read(limit).decode('utf-8','replace').strip()
    except OSError: return ''

def bitmap(s):
    # Linux sysfs emits native unsigned-long words, most significant first.
    result=0
    for word in s.split():
        if not re.fullmatch('[0-9a-fA-F]{1,16}',word): return 0
        result=(result<<64)|int(word,16)
    return result

def bit(s,n): return bool(bitmap(s)&(1<<n))

def compatible(p):
    return 'samsung,s6sy761' in read(p/'of_node/compatible').split('\0')

def trusted_touch(p):
    try: real=p.resolve(strict=True)
    except OSError: return False
    return any(compatible(a) for a in (real,*real.parents))

def inspect(root=Path('/'), probe=None):
    if probe is None: probe=can_open
    results=[]
    for event in sorted((root/'sys/class/input').glob('event*'))[:128]:
        if not EVENT.fullmatch(event.name): continue
        p=event/'device'; name=read(p/'name')
        is_touch=trusted_touch(p)
        absbits=read(p/'capabilities/abs'); keys=read(p/'capabilities/key')
        mt=bit(absbits,53) and bit(absbits,54); xy=bit(absbits,0) and bit(absbits,1)
        direct=bit(read(p/'properties'),1)
        is_buttons=name=='gpio-keys' and any(bit(keys,k) for k in (114,115,116,212))
        if not (is_touch or is_buttons): continue
        path=root/'dev/input'/event.name
        item={'node':str(path),'kind':'touch' if is_touch else 'buttons','name':name[:128], 'multitouch_axes':mt,'direct':direct,'valid_touch':is_touch and direct and (mt or xy), 'keys':[k for k in (114,115,116,212) if bit(keys,k)] if is_buttons else []}
        item['access']=probe(path)
        results.append(item)
    return results

def can_open(path):
    try:
        if not stat.S_ISCHR(path.lstat().st_mode): return 'not-character-device'
        fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC|os.O_NOFOLLOW)
        os.close(fd); return 'readable'
    except OSError as e: return errno.errorcode.get(e.errno,'error')

def select_profile(env, devices, renderer):
    env=dict(env)
    # Do not override an explicit administrator profile or inject untrusted paths.
    candidates=[x for x in devices if x['kind']=='touch' and x['valid_touch']]
    if renderer not in ('linuxfb','eglfs'): return env,'auto'
    if env.get('SPYDER_INPUT_MODE','auto')=='libinput': return env,'auto'
    if any(env.get(k) for k in ('QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS','QT_QPA_FB_NO_LIBINPUT','QT_QPA_EGLFS_NO_LIBINPUT','QT_QPA_FB_DISABLE_INPUT','QT_QPA_EGLFS_DISABLE_INPUT')): return env,'administrator'
    if len(candidates)!=1 or candidates[0]['access']!='readable': return env,'auto'
    node=candidates[0]['node']
    if not re.fullmatch(r'/dev/input/event[0-9]+',node): return env,'auto'
    env['QT_QPA_FB_NO_LIBINPUT' if renderer=='linuxfb' else 'QT_QPA_EGLFS_NO_LIBINPUT']='1'
    env['QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS']=node
    return env,'evdev'

def touch_status(devices):
    touch=[x for x in devices if x['kind']=='touch']
    if not touch: return 'no-touch-event-node'
    valid=[x for x in touch if x['valid_touch']]
    if not valid:return 'unexpected-capabilities'
    if len(valid)>1:return 'ambiguous-touch-nodes'
    if valid[0]['access']!='readable':return 'touch-node-not-readable'
    return 'touch-node-openable-events-unverified'

def geometry(var,fix):
    x,y,xv,yv,xo,yo,bpp,gray=struct.unpack_from('=8I',var)
    rgb=[struct.unpack_from('=3I',var,i) for i in (32,44,56)]
    mem,typ=struct.unpack_from('=2I',fix,24)
    visual=struct.unpack_from('=I',fix,36)[0]; stride=struct.unpack_from('=I',fix,48)[0]
    if (x,y,xo,yo,bpp,gray)!=(1440,2960,0,0,32,0) or xv<x or yv<y or rgb!=[(16,8,0),(8,8,0),(0,8,0)] or typ!=0 or visual!=2 or stride!=x*4 or mem<stride*y: raise ValueError('Unsupported framebuffer layout')
    return stride*y

def validate_asset(asset,size):
    count=0
    with gzip.open(asset,'rb') as f:
        while b:=f.read(65536):
            count+=len(b)
            if count>size: raise ValueError('Splash exceeds framebuffer')
    if count!=size: raise ValueError('Splash length mismatch')

def splash():
    # Draw once per boot, before Qt. Never hold an entire frame in Python memory.
    runtime=Path('/run/spyder-shell'); stamp=runtime/'splash-025-shown'
    if stamp.exists() or os.environ.get('SPYDER_DISABLE_SPLASH')=='1':return
    try:
        with open('/dev/fb0','r+b',buffering=0) as fb:
            v=bytearray(160); f=bytearray(80)
            fcntl.ioctl(fb,0x4600,v,True); fcntl.ioctl(fb,0x4602,f,True)
            size=geometry(v,f); asset=BASE/'splash.bgra.gz';validate_asset(asset,size)
            with mmap.mmap(fb.fileno(),size,access=mmap.ACCESS_WRITE) as screen,gzip.open(asset,'rb') as src:
                pos=0
                while b:=src.read(65536): screen[pos:pos+len(b)]=b;pos+=len(b)
        stamp.touch(exist_ok=True)
        print('SPYDER025:SPLASH_DRAWN',flush=True)
    except (OSError,ValueError,EOFError) as e: print('SPYDER025:SPLASH_SKIPPED',str(e),flush=True)

def launch(renderer,args):
    if renderer=='linuxfb': splash()
    # Allow a short bounded settle, never hold GUI hostage to the touchscreen.
    deadline=time.monotonic()+2
    while True:
        devices=inspect()
        if touch_status(devices)=='touch-node-openable-events-unverified' or time.monotonic()>=deadline: break
        time.sleep(.25)
    env,mode=select_profile(os.environ,devices,renderer)
    print('SPYDER025:INPUT '+json.dumps({'status':touch_status(devices),'backend':mode,'devices':devices},ensure_ascii=True),flush=True)
    os.execve(args[0],args,env)

if __name__=='__main__':
    if len(sys.argv)>=4 and sys.argv[1]=='launch': launch(sys.argv[2],sys.argv[3:])
    elif sys.argv[1:]==['probe']:
        devices=inspect();print(json.dumps({'status':touch_status(devices),'devices':devices},indent=2))
    else: raise SystemExit('input_boot.py launch PROFILE PROGRAM [ARGS] | probe')
