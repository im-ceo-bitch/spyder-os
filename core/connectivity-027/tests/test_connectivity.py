import sys,unittest,tempfile,socket,threading,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE/'runtime'));sys.path.insert(0,str(HERE))
from connectivity import *
from broker import serve
import stage_connectivity
W='/wifi/1'; A='/ap/1'; B='/org/bluez/hci0'; C=B+'/dev_1'; E=B+'/dev_2'
class Fake:
    def __init__(self):self.enabled=True;self.power=True;self.flags=0x100;self.ops=[];self.secret=None;self.missing=False
    def call(self,s,p,i,m,*a):
        self.ops.append(m)
        if self.missing:raise OSError()
        if m=='GetDevices':return [W]
        if m=='GetAllAccessPoints':return [A]
        if m=='GetManagedObjects':return {B:{AD:{'Powered':self.power}},C:{BD:{'Adapter':B,'Alias':'Headset','Paired':True,'Connected':False}},E:{BD:{'Adapter':B,'Alias':'Unknown','Paired':False}}}
    def get(self,s,p,i,k):
        if self.missing:raise OSError()
        return {'DeviceType':2,'State':30,'WirelessEnabled':self.enabled,'WirelessHardwareEnabled':True,'LastScan':10,'Ssid':b'network','Powered':self.power,'Connected':True}[k]
    def all(self,*a):return {'Ssid':b'network','Flags':1 if self.flags else 0,'RsnFlags':self.flags,'Strength':75}
    def set(self,s,p,i,k,v):
        if k=='Powered':self.power=v
        else:self.enabled=v
    def scan_options(self):return {}
    def activation(self,p,a,ssid,psk):self.secret=(p,a,ssid,psk);return '/connection/1','/active/1',{}
class Tests(unittest.TestCase):
    def setUp(self):self.b=Fake();self.c=Connectivity(self.b,sleep=lambda _:None)
    def req(self,op,**kw):return self.c.request(dict(op=op,**kw))
    def test_status(self):self.assertTrue(self.req('status')['wifi']['available'])
    def test_missing(self):self.b.missing=True;self.assertFalse(self.req('status')['wifi']['available']);self.assertFalse(self.req('status')['bluetooth']['available'])
    def test_power(self):self.assertFalse(self.req('wifi.power',enabled=False)['enabled']);self.assertFalse(self.req('bt.power',enabled=False)['powered'])
    def test_scan(self):self.assertEqual(self.req('wifi.scan')['state'],'scan-requested');self.assertEqual(self.req('wifi.list')['last_scan_ms'],10)
    def test_connect(self):self.assertEqual(self.req('wifi.connect',ap=A,psk='test1234')['state'],'activation-requested');self.assertEqual(self.b.secret[2],b'network')
    def test_invalid_password(self):
        for p in ['short',None,[], 'x'*65,'\n'*8]:
            with self.assertRaises(ValueError):self.req('wifi.connect',ap=A,psk=p)
        self.assertIsNone(self.b.secret)
    def test_open(self):
        self.b.flags=0
        with self.assertRaises(ValueError):self.req('wifi.connect',ap=A)
        self.assertFalse(self.req('wifi.connect',ap=A,allow_open=True)['saved'])
    def test_unsupported_auth(self):
        self.b.flags=0x400
        with self.assertRaises(ValueError):self.req('wifi.connect',ap=A,psk='test1234')
    def test_invalid_path(self):
        for p in ['/ap/2','/bad;command',{}]:
            with self.assertRaises(ValueError):self.req('wifi.connect',ap=p,psk='test1234')
    def test_wifi_disconnect(self):self.assertEqual(self.req('wifi.disconnect')['state'],'disconnect-requested')
    def test_bt_scan_cleanup(self):self.assertEqual(len(self.req('bt.scan')['devices']),2);self.assertEqual(self.b.ops[-1],'StopDiscovery')
    def test_bt_paired_only(self):
        with self.assertRaises(ValueError):self.req('bt.connect',device=E)
        self.assertTrue(self.req('bt.connect',device=C)['connected'])
    def test_invalid_requests(self):
        for r in [[],{}, {'op':[]},{'op':'status','cmd':'sh'},{'op':'wifi.power','enabled':1}]:
            with self.assertRaises(ValueError):self.c.request(r)
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'sys/class/ieee80211/phy0').mkdir(parents=True);self.assertEqual(inventory(p)['wifi'],['phy0']);self.assertEqual(inventory(p)['gnss'],[])
    def exchange(self,raw,uid):
        # Queue the bounded test request before the broker can reject and close.
        # The socket is real; the backend must never be called for a foreign UID.
        a,b=socket.socketpair()
        calls=[]
        def backend():
            calls.append(True)
            return self.c
        def worker():
            with b:serve(b,uid,backend)
        with a,b:
            a.settimeout(5)
            a.sendall(raw);a.shutdown(socket.SHUT_WR)
            th=threading.Thread(target=worker);th.start()
            try:
                with a.makefile('rb') as f:reply=json.loads(f.readline())
            finally:
                th.join(6)
            self.assertFalse(th.is_alive())
            if uid!=os.getuid():self.assertEqual(calls,[])
            return reply
    def test_unauthorized_without_request(self):
        a,b=socket.socketpair()
        calls=[]
        def backend():
            calls.append(True)
            raise AssertionError('Unauthorized backend access')
        with a,b:
            a.settimeout(1)
            serve(b,os.getuid()+1,backend)
            with a.makefile('rb') as f:reply=json.loads(f.readline())
            self.assertFalse(reply['ok'])
            self.assertEqual(calls,[])
    def test_socket(self):self.assertTrue(self.exchange(b'{"op":"status"}\n',os.getuid())['ok'])
    def test_unauthorized(self):self.assertFalse(self.exchange(b'{"op":"status"}\n',os.getuid()+1)['ok'])
    def test_oversized(self):self.assertFalse(self.exchange(b'x'*4097+b'\n',os.getuid())['ok'])
    def test_no_secret_echo(self):
        out=self.exchange(b'{"op":"wifi.connect","ap":"/ap/1","psk":"test1234"}\n',os.getuid());self.assertTrue(out['ok']);self.assertNotIn('test1234',json.dumps(out))
    @unittest.skipUnless(os.getenv('SPYDER_REPO'),'repo fixture not set')
    def test_stage(self):
        with tempfile.TemporaryDirectory() as t:
            out=stage_connectivity.stage(os.environ['SPYDER_REPO'],Path(t)/'out');self.assertTrue((out/'connectivity-027/broker.py').exists());self.assertTrue((out/'graphics-026/profile.py').exists());self.assertTrue((out/'experience/shell/FoundationMain.qml').exists())
            with self.assertRaises(ValueError):stage_connectivity.stage(os.environ['SPYDER_REPO'],out)
if __name__=='__main__':unittest.main()
