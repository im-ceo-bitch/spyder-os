#!/usr/bin/env python3
"""Bounded Linux telemetry; no shell, no device writes in snapshot path."""
import json, os, re, shutil, socket, sys, time, itertools
from pathlib import Path

class Device:
    def __init__(self, root=Path('/')): self.root=Path(root)
    def p(self, name): return self.root/name.lstrip('/')
    def read(self, name, limit=8192):
        try:
            with self.p(name).open('rb') as f: return f.read(limit).decode('utf-8','replace').strip()
        except OSError: return None
    def number(self, name):
        try: return int(self.read(name))
        except (ValueError,TypeError): return None
    def entries(self, name, glob='*'):
        try: return sorted(self.p(name).glob(glob))[:64]
        except OSError: return []
    def rel(self,p): return str(p.relative_to(self.root))
    def brightness(self):
        candidates=[]
        for p in self.entries('/sys/class/backlight'):
            base=self.rel(p); mx=self.number(base+'/max_brightness'); cur=self.number(base+'/brightness')
            if mx is not None and mx>0 and cur is not None and 0<=cur<=mx:
                candidates.append((p,mx,cur,self.number(base+'/actual_brightness')))
        if len(candidates)!=1: return {'available':False,'reason':'No unique backlight device'}
        p,mx,cur,actual=candidates[0]
        try: writable=not bool(os.statvfs(p).f_flag & os.ST_RDONLY)
        except OSError: writable=False
        return {'available':True,'device':p.name,'percent':round(cur*100/mx),'actual_percent':round(actual*100/mx) if actual is not None and 0<=actual<=mx else None,'max':mx,'writable_mount':writable}
    def set_brightness(self, percent):
        if type(percent) is not int or not 5<=percent<=100: raise ValueError('Brightness must be 5–100')
        b=self.brightness()
        if not b.get('available') or not b.get('writable_mount'): raise ValueError('Backlight unavailable or read-only')
        base='/sys/class/backlight/'+b['device']; n=max(1,round(b['max']*percent/100))
        with self.p(base+'/brightness').open('w') as f: f.write(str(n)+'\n')
        if self.number(base+'/brightness')!=n: raise OSError('Brightness readback mismatch')
        return self.brightness()
    def cpu(self):
        s=self.read('/proc/stat') or ''; rows={}
        for line in s.splitlines():
            a=line.split()
            if a and re.fullmatch(r'cpu\d*',a[0]):
                try:
                    v=list(map(int,a[1:9])); rows[a[0]]=(sum(v),v[3]+v[4])
                except (ValueError,IndexError): pass
        return rows
    def snapshot(self, sample=True):
        a=self.cpu()
        if sample: time.sleep(.12)
        b=self.cpu(); loads={}
        for key,(total,idle) in b.items():
            if key in a:
                dt=total-a[key][0]; di=idle-a[key][1]
                if dt>0 and 0<=di<=dt: loads[key]=round(100*(dt-di)/dt,1)
        mem={}
        for line in (self.read('/proc/meminfo') or '').splitlines():
            m=re.match(r'^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)\s+kB$',line)
            if m: mem[m[1]]=int(m[2])
        thermal=[]
        for p in self.entries('/sys/class/thermal','thermal_zone*'):
            base=self.rel(p); n=self.number(base+'/temp'); thermal.append({'name':self.read(base+'/type') or p.name,'celsius':round(n/1000,1) if n is not None and -40000<=n<=200000 else None})
        batteries=[]
        for p in self.entries('/sys/class/power_supply'):
            base=self.rel(p)
            if self.read(base+'/type')=='Battery':
                batteries.append({'name':p.name,'percent':self.number(base+'/capacity'),'status':self.read(base+'/status'),'voltage_uv':self.number(base+'/voltage_now'),'current_ua':self.number(base+'/current_now'),'temp_tenths_c':self.number(base+'/temp'),'health':self.read(base+'/health'),'cycles':self.number(base+'/cycle_count')})
        net=[]
        for p in self.entries('/sys/class/net'):
            base=self.rel(p)
            if p.name!='lo': net.append({'name':p.name,'state':self.read(base+'/operstate'),'wireless':(p/'wireless').exists() or (p/'phy80211').exists()})
        gpu=[]
        for p in self.entries('/sys/class/devfreq'):
            base=self.rel(p); label=(self.read(base+'/name') or p.name)
            if re.search('gpu|mali|panfrost',label,re.I): gpu.append({'name':label,'frequency_hz':self.number(base+'/cur_freq')})
        cpus=[]
        for p in self.entries('/sys/devices/system/cpu/cpufreq','policy*'):
            base=self.rel(p); cpus.append({'name':p.name,'cores':self.read(base+'/related_cpus'),'frequency_khz':self.number(base+'/scaling_cur_freq'),'governor':self.read(base+'/scaling_governor')})
        try:
            d=shutil.disk_usage(self.root); storage={'total':d.total,'used':d.used,'free':d.free}
        except OSError: storage={}
        proc=[]
        for p in itertools.islice(self.p('/proc').iterdir(),4096) if self.p('/proc').is_dir() else []:
            if not p.name.isdecimal(): continue
            if len(proc)>=4096: break
            s=self.read(self.rel(p)+'/status',4096) or ''; name=re.search(r'^Name:\s*(.+)$',s,re.M); rss=re.search(r'^VmRSS:\s*(\d+)\s*kB',s,re.M)
            if name and rss: proc.append({'pid':int(p.name),'name':name[1][:80],'rss_kib':int(rss[1])})
        proc.sort(key=lambda x:x['rss_kib'],reverse=True)
        classes={k:len(self.entries(v,g)) for k,v,g in [('input','/sys/class/input','event*'),('drm','/sys/class/drm','card*'),('framebuffer','/sys/class/graphics','fb*'),('bluetooth','/sys/class/bluetooth','hci*'),('sound','/sys/class/sound','card*'),('usb','/sys/bus/usb/devices','*'),('pstore','/sys/fs/pstore','*')]}
        return {'schema':1,'kernel':self.read('/proc/sys/kernel/osrelease'),'model':(self.read('/proc/device-tree/model') or '').rstrip('\x00') or None,'cpu_load':loads,'memory':mem,'thermal':thermal,'battery':batteries,'network':net,'gpu':gpu,'cpu_policies':cpus,'storage':storage,'processes':proc[:12],'devices':classes,'brightness':self.brightness(),'utc':time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime()),'uptime':(self.read('/proc/uptime') or '').split(' ')[0] or None}

def request_brightness(value):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(2); s.connect('/run/spyder-hardware.sock'); s.sendall((str(value)+'\n').encode()); s.shutdown(socket.SHUT_WR)
        with s.makefile('rb') as f: return json.loads(f.readline(4096))
if __name__=='__main__':
    try:
        if sys.argv[1:]==['snapshot']: result=Device().snapshot()
        elif len(sys.argv)==3 and sys.argv[1]=='brightness': result=request_brightness(int(sys.argv[2]))
        else: raise ValueError('Unsupported operation')
        print(json.dumps(result,allow_nan=False))
    except (OSError,ValueError,IndexError) as e:
        print(json.dumps({'error':str(e)[:200]})); sys.exit(1)
