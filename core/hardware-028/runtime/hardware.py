#!/usr/bin/env python3
"""On-demand hardware service. Never probes undocumented registers or opens cameras."""
import re, subprocess, itertools
from pathlib import Path
class Unavailable(ValueError): pass

def read(p, limit=128):
    try:
        with p.open('rb') as f: return f.read(limit).decode('utf-8','replace').strip().strip('\x00')
    except OSError: return None

def entries(p, pattern='*'):
    try: return sorted(itertools.islice(p.glob(pattern),32),key=lambda x:x.name)
    except OSError: return []

def inventory(root=Path('/')):
    root=Path(root)
    def cls(n, pattern='*', attrs=()):
        return [dict(id=p.name,**{a:read(p/a) for a in attrs}) for p in entries(root/'sys/class'/n,pattern)]
    cameras=cls('video4linux','video*',('name',)); sound=cls('sound','card*')
    for row in sound:row['card_id']=read(root/'sys/class/sound'/row['id']/'id')
    pcm=cls('sound','pcmC*'); leds=cls('leds','*',('max_brightness',)); sensors=[{'id':p.name,'name':read(p/'name')} for p in entries(root/'sys/bus/iio/devices','iio:device*')]
    # Node presence is not evidence of a functioning camera pipeline or biometric trust.
    return {'schema':1,'camera':{'nodes':cameras,'capture':'not-validated'},
      'audio':{'cards':sound,'playback_nodes':[p for p in pcm if p['id'].endswith('p')], 'capture_nodes':[p for p in pcm if p['id'].endswith('c')]},
      'vibration':{'candidates':[p for p in leds if re.search('vib|haptic',p['id'],re.I)],'control':'not-implemented'},
      'backlight':{'devices':cls('backlight','*',('brightness','max_brightness','actual_brightness')),'control':'existing-brightness-broker'},
      'sensors':sensors,'thermal':cls('thermal','thermal_zone*',('type','temp')),
      'power':cls('power_supply','*',('type','status','capacity','health','voltage_now','temp')),
      'biometrics':{'authentication':'not-implemented','enrolled':None},
      'security':{'authenticated_lock':False,'verified_boot':'not-established','data_encryption':'not-established','application_isolation':'not-established'}}

class Hardware:
    def __init__(self,root=Path('/'),run=subprocess.run):self.root=Path(root);self.run=run
    def cards(self):
        return [int(p['id'][4:]) for p in inventory(self.root)['audio']['cards'] if re.fullmatch(r'card\d{1,2}',p['id'])]
    def command(self,card,*args):
        try:
            result=self.run(['/usr/bin/amixer','-c',str(card),*args],capture_output=True,text=True,timeout=4,check=True,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
        except (OSError,subprocess.SubprocessError):raise Unavailable('ALSA mixer unavailable') from None
        if len(result.stdout)>16384:raise Unavailable('Mixer response too large')
        return result.stdout
    def mixer(self,card=None):
        cards=self.cards()
        if card is None and len(cards)==1:card=cards[0]
        if type(card) is not int or card not in cards:raise Unavailable('No unique sound card; select an enumerated card')
        # Do not touch arbitrary hardware controls or microphone gain.
        names=re.findall(r"^Simple mixer control '([^']+)',0$",self.command(card,'scontrols'),re.M)
        for n in ('Master','Speaker','Headphone','PCM'):
            if n in names:
                text=self.command(card,'sget',n)
                if re.search(r'Capabilities:.*\bpvolume\b',text) and re.search(r'Playback.*\[\d+%\]',text):return card,n,text
        raise Unavailable('No supported playback mixer')
    def state(self,card,name,text):
        lines=[l for l in text.splitlines() if re.search(r'Playback.*\[\d+%\]',l)]
        v=[int(re.search(r'\[(\d+)%\]',l)[1]) for l in lines]
        if not v or any(x>100 for x in v):raise Unavailable('Playback readback unavailable')
        return {'card':card,'control':name,'percentages':v,'percent':round(sum(v)/len(v)), 'muted':all('[off]' in l for l in lines) if all(re.search(r'\[(?:on|off)\]',l) for l in lines) else None}
    def request(self,r):
        if not isinstance(r,dict) or type(r.get('op')) is not str:raise ValueError('Invalid request')
        op=r['op']; allowed={'status':set(),'audio.get':{'card'},'audio.volume':{'card','percent'}}
        if op not in allowed or set(r)-{'op'}-allowed[op]:raise ValueError('Invalid request')
        if op=='status':return inventory(self.root)
        if 'card' in r and type(r['card']) is not int:raise ValueError('Invalid card')
        if op=='audio.volume' and (type(r.get('percent')) is not int or not 0<=r['percent']<=100):raise ValueError('Volume 0–100 required')
        c,n,t=self.mixer(r.get('card'))
        if op=='audio.volume':
            self.command(c,'sset',n,str(r['percent'])+'%');t=self.command(c,'sget',n)
        # Hardware quantization is reported, not replaced by requested value.
        return self.state(c,n,t)
