#!/usr/bin/env python3
"""Bounded local connectivity API; no UI, no arbitrary command execution."""
import json, re, time, uuid
from pathlib import Path
NM='org.freedesktop.NetworkManager'; NMROOT='/org/freedesktop/NetworkManager'
DEV=NM+'.Device'; WIFI=DEV+'.Wireless'; AP=NM+'.AccessPoint'; ACTIVE=NM+'.Connection.Active'
BZ='org.bluez'; AD=BZ+'.Adapter1'; BD=BZ+'.Device1'
PROPS='org.freedesktop.DBus.Properties'; OM='org.freedesktop.DBus.ObjectManager'
class Unavailable(ValueError): pass
class DBus:
    def __init__(self):
        import dbus
        self.d=dbus; self.bus=dbus.SystemBus()
    def call(self,service,path,iface,method,*args):
        return getattr(self.d.Interface(self.bus.get_object(service,path,introspect=False),iface),method)(*args,timeout=5)
    def get(self,s,p,i,k):return self.call(s,p,PROPS,'Get',i,k)
    def all(self,s,p,i):return self.call(s,p,PROPS,'GetAll',i)
    def set(self,s,p,i,k,v):self.call(s,p,PROPS,'Set',i,k,self.d.Boolean(v))
    def scan_options(self):return self.d.Dictionary({},signature='sv')
    def activation(self,s,p,ssid,psk):
        d=self.d
        cfg={'connection':{'id':'Spyder Wi-Fi '+uuid.uuid4().hex[:12],'uuid':str(uuid.uuid4()),'type':'802-11-wireless','autoconnect':d.Boolean(False)},'802-11-wireless':{'ssid':d.ByteArray(ssid),'mode':'infrastructure'},'ipv4':{'method':'auto'},'ipv6':{'method':'auto'}}
        if psk is not None:cfg['802-11-wireless-security']={'key-mgmt':'wpa-psk','psk':psk}
        typed=d.Dictionary({k:d.Dictionary(v,signature='sv') for k,v in cfg.items()},signature='sa{sv}')
        return self.call(NM,NMROOT,NM,'AddAndActivateConnection2',typed,d.ObjectPath(s),d.ObjectPath(p),d.Dictionary({'persist':'volatile'},signature='sv'))

def inventory(root=Path('/')):
    def names(path,pattern='*'):return sorted(p.name for p in (root/path).glob(pattern))[:64]
    def read(path):
        try:return (root/path).read_text()[:128].strip()
        except OSError:return None
    return {'wifi':names('sys/class/ieee80211'),'bluetooth':names('sys/class/bluetooth','hci*'),'usb_controllers':names('sys/class/udc'),'usb_roles':[{'name':n,'role':read('sys/class/usb_role/'+n+'/role')} for n in names('sys/class/usb_role')],'modem':names('sys/class/wwan'),'gnss':names('sys/class/gnss'),'rfkill':[{'name':n,'type':read('sys/class/rfkill/'+n+'/type'),'soft':read('sys/class/rfkill/'+n+'/soft'),'hard':read('sys/class/rfkill/'+n+'/hard')} for n in names('sys/class/rfkill','rfkill*')]}

class Connectivity:
    def __init__(self,bus,root=Path('/'),sleep=time.sleep):self.b=bus;self.root=root;self.sleep=sleep
    def wifi_devices(self):
        paths=self.b.call(NM,NMROOT,NM,'GetDevices');return [str(p) for p in paths[:64] if int(self.b.get(NM,p,DEV,'DeviceType'))==2]
    def wifi(self,device=None):
        devices=self.wifi_devices()
        if device is None and len(devices)==1:return devices[0]
        if device in devices:return device
        raise Unavailable('No unique Wi-Fi device; select a reported device')
    def aps(self,p):
        rows=[]
        for x in self.b.call(NM,p,WIFI,'GetAllAccessPoints')[:128]:
            v=self.b.all(NM,x,AP); ssid=bytes(v.get('Ssid',[]))
            if not ssid or len(ssid)>32:continue
            wpa=int(v.get('WpaFlags',0));rsn=int(v.get('RsnFlags',0));privacy=bool(int(v.get('Flags',0))&1)
            security='wpa2-personal' if rsn&0x100 else 'open' if not (privacy or wpa or rsn) else 'unsupported'
            rows.append({'id':str(x),'ssid':ssid.decode('utf-8','replace'),'signal':int(v.get('Strength',0)),'security':security})
        return rows
    def blue(self):return self.b.call(BZ,'/',OM,'GetManagedObjects')
    def adapter(self,objects,p=None):
        a=[str(k) for k,v in objects.items() if AD in v]
        if p is None and len(a)==1:return a[0]
        if p in a:return p
        raise Unavailable('No unique Bluetooth adapter; select a reported adapter')
    def blue_rows(self,objects,p):
        return [{'id':str(k),'name':str(v[BD].get('Alias',''))[:128],'paired':bool(v[BD].get('Paired')),'connected':bool(v[BD].get('Connected'))} for k,v in objects.items() if BD in v and str(v[BD].get('Adapter'))==p][:128]
    def request(self,r):
        if not isinstance(r,dict):raise ValueError('Object required')
        op=r.get('op'); allowed={'status':set(),'wifi.power':{'enabled','device'},'wifi.scan':{'device'},'wifi.list':{'device'},'wifi.connect':{'device','ap','psk','allow_open'},'wifi.disconnect':{'device'},'bt.power':{'enabled','adapter'},'bt.scan':{'adapter'},'bt.list':{'adapter'},'bt.connect':{'adapter','device'},'bt.disconnect':{'adapter','device'}}
        if not isinstance(op,str) or op not in allowed or set(r)-allowed[op]-{'op'}:raise ValueError('Unsupported request')
        for k in ('device','adapter','ap'):
            if k in r and (not isinstance(r[k],str) or len(r[k])>256 or not re.fullmatch(r'/[a-zA-Z0-9_/]+',r[k])):raise ValueError('Invalid object path')
        if op.endswith('.power') and type(r.get('enabled')) is not bool:raise ValueError('Boolean enabled required')
        if op=='status':
            result={'schema':1,'hardware':inventory(self.root),'wifi':{'available':False},'bluetooth':{'available':False},'cellular':{'control':'not-implemented'},'gnss':{'control':'not-implemented'},'usb':{'control':'read-only'}}
            try:
                devs=self.wifi_devices(); result['wifi']={'available':bool(devs),'devices':devs,'enabled':bool(self.b.get(NM,NMROOT,NM,'WirelessEnabled')),'hardware_enabled':bool(self.b.get(NM,NMROOT,NM,'WirelessHardwareEnabled')),'states':{p:int(self.b.get(NM,p,DEV,'State')) for p in devs}}
            except Exception:result['wifi']['reason']='NetworkManager unavailable'
            try:
                obj=self.blue(); a=[{'id':str(k),'powered':bool(v[AD].get('Powered'))} for k,v in obj.items() if AD in v];result['bluetooth']={'available':bool(a),'adapters':a}
            except Exception:result['bluetooth']['reason']='BlueZ unavailable'
            return result
        if op.startswith('wifi.'):
            p=self.wifi(r.get('device'))
            if op=='wifi.power':
                self.b.set(NM,NMROOT,NM,'WirelessEnabled',r['enabled']);return {'enabled':bool(self.b.get(NM,NMROOT,NM,'WirelessEnabled')),'hardware_enabled':bool(self.b.get(NM,NMROOT,NM,'WirelessHardwareEnabled'))}
            if op=='wifi.scan':
                self.b.call(NM,p,WIFI,'RequestScan',self.b.scan_options());return {'state':'scan-requested'}
            if op=='wifi.list':return {'access_points':self.aps(p),'last_scan_ms':int(self.b.get(NM,p,WIFI,'LastScan'))}
            if op=='wifi.disconnect':
                self.b.call(NM,p,DEV,'Disconnect');return {'state':'disconnect-requested'}
            selected=next((a for a in self.aps(p) if a['id']==r.get('ap')),None)
            if not selected:raise ValueError('Access point not reported on selected device')
            psk=r.get('psk'); kind=selected['security']
            if kind=='open':
                if r.get('allow_open') is not True or psk is not None:raise ValueError('Open network requires explicit consent')
            elif kind=='wpa2-personal':
                if not isinstance(psk,str) or not (8<=len(psk)<=63 and all(32<=ord(c)<=126 for c in psk) or re.fullmatch('[0-9a-fA-F]{64}',psk)):raise ValueError('Invalid WPA2 credential')
            else:raise ValueError('Unsupported Wi-Fi authentication')
            # Read exact SSID bytes; never connect by a lossy display string.
            ssid=bytes(self.b.get(NM,selected['id'],AP,'Ssid'))
            if not 1<=len(ssid)<=32:raise ValueError('Invalid SSID')
            _,active,_=self.b.activation(p,selected['id'],ssid,psk)
            return {'state':'activation-requested','id':str(active),'saved':False}
        objects=self.blue(); p=self.adapter(objects,r.get('adapter'))
        if op=='bt.power':
            self.b.set(BZ,p,AD,'Powered',r['enabled']);return {'powered':bool(self.b.get(BZ,p,AD,'Powered'))}
        if op=='bt.list':return {'devices':self.blue_rows(objects,p)}
        if op=='bt.scan':
            self.b.call(BZ,p,AD,'StartDiscovery')
            try:self.sleep(4);return {'devices':self.blue_rows(self.blue(),p)}
            finally:self.b.call(BZ,p,AD,'StopDiscovery')
        chosen=next((d for d in self.blue_rows(objects,p) if d['id']==r.get('device')),None)
        if not chosen or not chosen['paired']:raise ValueError('Only already paired devices are supported')
        self.b.call(BZ,chosen['id'],BD,'Connect' if op=='bt.connect' else 'Disconnect');return {'connected':bool(self.b.get(BZ,chosen['id'],BD,'Connected'))}
