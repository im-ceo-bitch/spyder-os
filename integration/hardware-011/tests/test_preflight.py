import hashlib, importlib.util, json, os, shutil, struct, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('preflight',HERE.parent/'preflight.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
REPO=HERE.parents[2]

def make_pit(parts,unit):
    raw=bytearray(28+132*len(parts));struct.pack_into('<II',raw,0,0x12349876,len(parts))
    for i,(name,meta) in enumerate(parts.items()):
        offset=28+132*i;struct.pack_into('<I',raw,offset+24,meta['bytes']//unit);raw[offset+36:offset+36+len(name)]=name.encode()
    return bytes(raw)

class Preflight(unittest.TestCase):
    def setUp(self): self.parts={k:{'bytes':4096*(i+10)} for i,k in enumerate(p.PARTS)}
    def test_pit_units(self):
        for unit in (512,4096): self.assertEqual(p.pit_units(make_pit(self.parts,unit),self.parts)['block_bytes'],unit)
    def test_pit_wrong_size(self):
        raw=make_pit(self.parts,512);self.parts['BOOT']['bytes']+=1
        with self.assertRaises(ValueError):p.pit_units(raw,self.parts)
    def test_pit_missing(self):
        raw=make_pit({'BOOT':self.parts['BOOT']},512)
        with self.assertRaises(ValueError):p.pit_units(raw,self.parts)
    def test_size_fail_closed(self):
        b={'model':'SM-G960F','BOOT':{'bytes':self.parts['BOOT']['bytes']+1},'SYSTEM':{'bytes':1},'shell_watchdog_fix_reported':True};d={'model':'SM-G960F','partitions':self.parts,'battery':{'preflight_range':True}}
        with self.assertRaises(ValueError):p.assess(b,d)
        b['BOOT']['bytes']=1;self.assertFalse(p.assess(b,d)['flash_allowed'])
    def test_digest(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'a.zip';data=b'ANDROID!'+bytes(5000)
            with zipfile.ZipFile(f,'w') as z:z.writestr('boot',data)
            with zipfile.ZipFile(f) as z:
                self.assertEqual(p.digest(z,'boot',len(data),hashlib.sha256(data).hexdigest(),b'ANDROID!',0)['bytes'],len(data))
                with self.assertRaises(ValueError):p.digest(z,'boot',len(data),'0'*64,b'ANDROID!',0)
    def test_backup_full_and_corrupted(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);records={};parts={}
            for name in p.PARTS:
                data=name.encode();filename=name+'.img';(d/filename).write_bytes(data);records[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'path':filename};parts[name]={'bytes':len(data)}
            device={'model':'SM-G960F','codename':'starlte','partitions':parts}
            (d/'backup.json').write_text(json.dumps({'schema':1,'model':'SM-G960F','codename':'starlte','partitions':records}))
            with self.assertRaises(ValueError):p.backup_verify(d,device)
            (d/'BACKUP_READ_COMPLETE').write_text('complete');self.assertTrue(p.backup_verify(d,device)['read_verified']);self.assertFalse(p.backup_verify(d,device)['restore_verified'])
            (d/'BOOT.img').write_bytes(b'FAIL')
            with self.assertRaises(ValueError):p.backup_verify(d,device)
    def test_adb_read_only_and_identity(self):
        with tempfile.TemporaryDirectory() as t:
            adb=Path(t)/'adb';adb.touch()
            def run(args,**kwargs):
                c=args[-1];self.assertNotIn(' of=',c)
                if c=='devices':return 'List of devices attached\nSERIAL recovery\n'
                if c=='id -u':return '0'
                if c=='getprop ro.product.model':return 'SM-G960F'
                if c=='getprop ro.product.device':return 'starlte'
                if c.startswith('readlink -f '):return '/dev/block/'+p.PARTS[c.rsplit('/',1)[1]]
                if c.startswith('blockdev --getsize64 '):return '40960'
                if c.startswith('cat /sys/class/power_supply/battery/'):return {'capacity':'80','temp':'277','health':'Good','status':'Charging'}[c.rsplit('/',1)[1]]
                raise AssertionError(c)
            with patch.object(p.subprocess,'check_output',side_effect=run):
                result=p.adb_query(adb);self.assertTrue(result['battery']['preflight_range']);self.assertFalse(result['flash_allowed'])
                self.assertNotIn('SERIAL',json.dumps(result))

@unittest.skipUnless(shutil.which('systemd-analyze'),'systemd-analyze required')
class Watchdog(unittest.TestCase):
    def test_real_systemd_config_merge(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);d=root/'etc/systemd/system/spyder-shell.service.d';d.mkdir(parents=True)
            shutil.copy(REPO/'platform/boot/native-008/rootfs/spyder-shell.service',d.parent/'spyder-shell.service')
            for name,src in [('activation.conf','integration/activation-001/overlay/activation.conf'),('lifecycle.conf','integration/activation-002/overlay/lifecycle-shell.conf'),('performance.conf','core/performance-012/runtime/spyder-shell-performance.conf')]:shutil.copy(REPO/src,d/name)
            script=REPO/'integration/activation-002/overlay/verify-shell-config.sh'
            def check(): return subprocess.run(['sh',str(script),t],capture_output=True)
            self.assertNotEqual(check().returncode,0)  # actual old conflict
            file=d/'performance.conf';file.write_text(''.join(l for l in file.read_text().splitlines(keepends=True) if not l.lstrip().startswith(('WatchdogSec=','NotifyAccess='))))
            shutil.copy(REPO/'integration/activation-002/overlay/zz-spyder-supervisor.conf',d/'zz-spyder-supervisor.conf')
            result=check();self.assertEqual(result.returncode,0,result.stderr);self.assertIn(b'SPYDER_011_SHELL_POLICY_OK',result.stdout)
            (d/'zzz-bad.conf').write_text('[Service]\nWatchdogSec=20s\n');self.assertNotEqual(check().returncode,0)
if __name__=='__main__':unittest.main()
