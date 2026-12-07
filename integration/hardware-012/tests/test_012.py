import hashlib, importlib.util, json, os, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parents[1]
sp=importlib.util.spec_from_file_location('prepare',HERE/'prepare.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
SCRIPT=ROOT/'integration/activation-002/overlay/usb-diagnostics-report.sh'
class Tests(unittest.TestCase):
    def test_snapshot_framed_and_allowlisted(self):
        p=subprocess.run(['sh',str(SCRIPT),'snapshot'],capture_output=True,text=True,timeout=15,check=True)
        lines=p.stdout.splitlines();self.assertEqual(lines[0],'SPYDER_DIAG_V1 BEGIN');self.assertEqual(lines[-1],'SPYDER_DIAG_V1 END')
        allowed={'kernel','uptime','spyder-shell.service','spyder-device-lifecycle.service','lifecycle','panel_fifo','touch_name_observed','keys_name_observed','battery_capacity','battery_temp','battery_voltage_now','cpu_transitions_enabled','cpu_transition_fault','cpu_pll_lock_timeouts','cpu_temp_little','sleep015_phase'}
        self.assertTrue(all(l.split('=',1)[0] in allowed for l in lines[1:-1]));self.assertLess(len(p.stdout),4096)
    def test_invalid_action(self):
        self.assertEqual(subprocess.run(['sh',str(SCRIPT),'shell'],capture_output=True).returncode,2)
    def test_extract_and_reject_changed_image(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);data=b'ANDROID!'+bytes(300);rec={'path':'boot','bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
            with zipfile.ZipFile(d/'x.zip','w') as z:z.writestr('boot',data)
            with zipfile.ZipFile(d/'x.zip') as z:
                m.extract(z,rec,d/'ok');self.assertEqual((d/'ok').read_bytes(),data)
                with self.assertRaises(ValueError):m.extract(z,dict(rec,sha256='0'*64),d/'bad')
    def test_prepare_with_mocked_device(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);data=b'test';rec={'path':'image','bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
            with zipfile.ZipFile(d/'x.zip','w') as z:z.writestr('image',data)
            device={'partitions':{'BOOT':{'bytes':20},'SYSTEM':{'bytes':20}},'battery':{'preflight_range':True}}
            image={'BOOT':rec,'SYSTEM':rec,'shell_watchdog_fix_reported':True}
            pf=SimpleNamespace(artifact=lambda *a:image,adb_query=lambda *a:device,assess=lambda *a:{'battery_preflight_range':device['battery']['preflight_range']},backup_verify=lambda *a:{'read_verified':True,'restore_verified':False})
            bk=SimpleNamespace(backup=lambda a,o:o.mkdir())
            with patch.object(m.shutil,'disk_usage',return_value=SimpleNamespace(free=2**40)):
                r=m.prepare(d/'x.zip',d/'adb',d/'out',pf,bk)
                self.assertFalse(r['flash_allowed']);self.assertFalse(r['install_allowed']);self.assertFalse(r['restore_verified']);self.assertTrue((d/'out/handoff.json').is_file())
                device['battery']['preflight_range']=False
                with self.assertRaises(ValueError):m.prepare(d/'x.zip',d/'adb',d/'bad',pf,bk)
                self.assertFalse((d/'bad').exists())
    def test_gadget_and_report_installed(self):
        docker=(ROOT/'integration/activation-001/Dockerfile').read_text()
        for name in ('usb-diagnostics-report.sh','usb-diagnostics-report.service','engineering-read-only'):
            self.assertIn(name,docker)
        script=(ROOT/'integration/activation-002/overlay/usb-diagnostics.sh').read_text()
        for v in ('005-touch-power','006-cpufreq','007-gpu'):
            self.assertIn(v,script)
        self.assertNotIn('getty',SCRIPT.read_text())
if __name__=='__main__': unittest.main()
