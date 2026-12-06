import sys,unittest,tempfile,socket,threading,json,os,subprocess
from pathlib import Path
from types import SimpleNamespace
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE/'runtime'));sys.path.insert(0,str(HERE))
from hardware import Hardware, inventory, Unavailable
from hardware_broker import serve
import stage_hardware
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.calls=[];self.volume=25;self.control='Master';self.fail=False
        self.write('sys/class/sound/card0/id','card zero');self.h=Hardware(self.root,self.fake)
    def write(self,p,s):
        f=self.root/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s)
    def fake(self,args,**kw):
        self.calls.append(args);self.assertEqual(args[:3],['/usr/bin/amixer','-c','0']);self.assertEqual(kw['timeout'],4);self.assertNotIn('shell',kw)
        if self.fail:raise subprocess.TimeoutExpired(args,4)
        if args[3]=='scontrols':return SimpleNamespace(stdout=f"Simple mixer control '{self.control}',0\n")
        if args[3]=='sset':self.volume=int(args[-1][:-1]);return SimpleNamespace(stdout='')
        return SimpleNamespace(stdout=f'Capabilities: pvolume pswitch\nFront Left: Playback 4 [{self.volume}%] [on]\nFront Right: Playback 4 [{self.volume}%] [on]\n')
    def test_inventory(self):
        self.write('sys/class/video4linux/video0/name','camera');self.write('sys/class/sound/pcmC0D0c/id','mic');self.write('sys/bus/iio/devices/iio:device0/name','accel');r=self.h.request({'op':'status'});self.assertEqual(r['camera']['nodes'][0]['name'],'camera');self.assertEqual(r['audio']['cards'][0]['card_id'],'card zero');self.assertEqual(len(r['audio']['capture_nodes']),1);self.assertFalse(r['security']['authenticated_lock']);self.assertEqual(r['sensors'][0]['name'],'accel');self.assertFalse(self.calls)
    def test_missing(self):self.assertEqual(inventory(self.root/'missing')['camera']['nodes'],[])
    def test_get(self):self.assertEqual(self.h.request({'op':'audio.get'})['percent'],25)
    def test_set_readback(self):self.assertEqual(self.h.request({'op':'audio.volume','percent':40})['percent'],40);self.assertEqual(self.calls[-1][3:],'sget Master'.split())
    def test_invalid(self):
        for r in [[],{}, {'op':'exec'},{'op':'audio.volume','percent':True},{'op':'audio.volume','percent':101},{'op':'audio.volume','percent':'1;sh'},{'op':'audio.get','card':False},{'op':'status','cmd':'sh'}]:
            with self.assertRaises(ValueError):self.h.request(r)
        self.assertFalse(self.calls)
    def test_unknown_card(self):
        with self.assertRaises(Unavailable):self.h.request({'op':'audio.get','card':4})
    def test_ambiguous_card(self):
        self.write('sys/class/sound/card1/id','card1')
        with self.assertRaises(Unavailable):self.h.request({'op':'audio.get'})
    def test_unsupported_control(self):
        self.control='Mic'
        with self.assertRaises(Unavailable):self.h.request({'op':'audio.volume','percent':60})
        self.assertEqual(len(self.calls),1)
    def test_timeout(self):
        self.fail=True
        with self.assertRaises(Unavailable):self.h.request({'op':'audio.get'})
    def exchange(self,raw,uid):
        # Queue the bounded test request before the broker can reject and close.
        # The socket is real; the backend must never be called for a foreign UID.
        a,b=socket.socketpair()
        calls=[]
        def backend():
            calls.append(True)
            return self.h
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
    def test_peer(self):self.assertFalse(self.exchange(b'{"op":"status"}\n',os.getuid()+1)['ok'])
    def test_frame(self):self.assertFalse(self.exchange(b'x'*4097+b'\n',os.getuid())['ok'])
    def test_socket(self):self.assertTrue(self.exchange(b'{"op":"audio.get"}\n',os.getuid())['ok'])
    @unittest.skipUnless(os.environ.get('SPYDER_REPO'),'repo fixture missing')
    def test_stage(self):
        d=stage_hardware.stage(os.environ['SPYDER_REPO'],self.root/'stage');self.assertTrue((d/'hardware-028/hardware.py').is_file());self.assertIn('LocalServices.h',(d/'ui/CMakeLists.txt').read_text());self.assertIn('localServices',(d/'ui/main.cpp').read_text());self.assertTrue((d/'connectivity-027/broker.py').is_file())
if __name__=='__main__':unittest.main()
