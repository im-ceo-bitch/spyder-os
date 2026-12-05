import os, sys, json, socket, threading, tempfile, unittest, subprocess, importlib.util
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parents[1];sys.path.insert(0,str(base/'system'))
from device import Device
from broker import handle
class DeviceTests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.d=Device(self.root)
    def tearDown(self):self.tmp.cleanup()
    def put(self,name,val):p=self.root/name.lstrip('/');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(str(val))
    def backlight(self,n='panel'):
        self.put('sys/class/backlight/'+n+'/max_brightness',255);self.put('sys/class/backlight/'+n+'/brightness',127);self.put('sys/class/backlight/'+n+'/actual_brightness',127)
    def test_empty(self):
        s=self.d.snapshot(False);self.assertEqual(s['cpu_load'],{});self.assertEqual(s['battery'],[]);self.assertFalse(s['brightness']['available']);self.assertIsNone(s['model']);self.assertEqual(s['memory'],{})
    def test_backlight(self):
        self.backlight();self.assertEqual(self.d.brightness()['percent'],50);self.assertEqual(self.d.set_brightness(20)['percent'],20);self.assertEqual(self.d.number('sys/class/backlight/panel/brightness'),51)
    def test_range(self):
        self.backlight()
        for val in (0,4,101,-1,'20',True,5.5):
            with self.assertRaises(ValueError):self.d.set_brightness(val)
        self.assertEqual(self.d.number('sys/class/backlight/panel/brightness'),127)
    def test_ambiguous(self):
        self.backlight();self.backlight('other');self.assertFalse(self.d.brightness()['available']);self.assertRaises(ValueError,self.d.set_brightness,80)
    def test_readonly(self):
        self.backlight()
        with patch('device.os.statvfs',return_value=type('stat',(),{'f_flag':os.ST_RDONLY})()):self.assertFalse(self.d.brightness()['writable_mount']);self.assertRaises(ValueError,self.d.set_brightness,80)
    def test_malformed(self):
        self.backlight();self.put('sys/class/backlight/panel/max_brightness','bad');self.assertFalse(self.d.brightness()['available'])
    def test_cpu_delta(self):
        with patch.object(self.d,'cpu',side_effect=[{'cpu':(100,60),'cpu0':(10,2)},{'cpu':(200,100),'cpu0':(20,7)}]):self.assertEqual(self.d.snapshot(False)['cpu_load'],{'cpu':60.0,'cpu0':50.0})
    def test_cpu_reset(self):
        with patch.object(self.d,'cpu',side_effect=[{'cpu':(100,60)},{'cpu':(50,10)}]):self.assertEqual(self.d.snapshot(False)['cpu_load'],{})
    def test_cpu_parse(self):
        self.put('proc/stat','cpu 10 0 20 40 5 1 2 3 100 100\ncpu0 bad\n');self.assertEqual(self.d.cpu(),{'cpu':(81,45)})
    def test_metrics(self):
        self.put('proc/meminfo','MemTotal: 4096 kB\nMemAvailable: 2048 kB\n');self.put('sys/class/thermal/thermal_zone0/temp',32100);self.put('sys/class/thermal/thermal_zone0/type','soc');self.put('sys/class/power_supply/BAT/type','Battery');self.put('sys/class/power_supply/BAT/capacity',90);self.put('sys/class/net/wlan0/operstate','up');self.put('proc/device-tree/model','Samsung\x00');s=self.d.snapshot(False);self.assertEqual(s['memory']['MemTotal'],4096);self.assertEqual(s['thermal'][0]['celsius'],32.1);self.assertEqual(s['battery'][0]['percent'],90);self.assertEqual(s['network'][0]['state'],'up');self.assertEqual(s['model'],'Samsung')
    def test_process_sort_and_scope(self):
        self.put('proc/1/status','Name: one\nVmRSS: 10 kB\n');self.put('proc/2/status','Name: two\nVmRSS: 20 kB\n');self.put('proc/2/cmdline','private');s=self.d.snapshot(False);self.assertEqual([p['pid'] for p in s['processes']],[2,1]);self.assertNotIn('private',json.dumps(s))
    def test_gpu(self):
        self.put('sys/class/devfreq/a/name','mali-gpu');self.put('sys/class/devfreq/a/cur_freq',12345);self.put('sys/class/devfreq/b/name','memory');self.assertEqual(self.d.snapshot(False)['gpu'],[{'name':'mali-gpu','frequency_hz':12345}])
    def call(self,raw,uid):
        a,b=socket.socketpair();t=threading.Thread(target=lambda:handle(a,uid,self.d));t.start();b.sendall(raw);b.shutdown(socket.SHUT_WR);data=b.recv(4096);t.join(3);a.close();b.close();return json.loads(data)
    def test_broker(self):self.backlight();self.assertEqual(self.call(b'40\n',os.getuid())['brightness']['percent'],40)
    def test_peer_rejected(self):self.backlight();self.assertIn('Unauthorized',self.call(b'40\n',os.getuid()+1)['error']);self.assertEqual(self.d.number('sys/class/backlight/panel/brightness'),127)
    def test_command_rejected(self):self.backlight();self.assertIn('Invalid',self.call(b'../../etc/passwd\n',os.getuid())['error']);self.assertEqual(self.d.number('sys/class/backlight/panel/brightness'),127)
    def test_cli_host(self):
        out=subprocess.check_output([sys.executable,str(base/'system/device.py'),'snapshot']);self.assertEqual(json.loads(out)['schema'],1)
    def test_cli_reject(self):self.assertNotEqual(subprocess.run([sys.executable,str(base/'system/device.py'),'shell'],capture_output=True).returncode,0)
if __name__=='__main__':unittest.main(verbosity=2)
