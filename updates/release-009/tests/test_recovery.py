import json,sys,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from recovery_backup import backup,PARTS
class PipeProcess:
    def __init__(self,data):
        rd,wr=os.pipe();os.write(wr,data);os.close(wr);self.stdout=os.fdopen(rd,'rb')
    def __enter__(self):return self
    def __exit__(self,*a):self.stdout.close()
    def wait(self,timeout=None):return 0
    def kill(self):pass
class TestBackup(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name);self.adb=self.d/'fake-adb';self.adb.touch();self.adb.chmod(0o700);self.out=self.d/'backup';self.mode='ok'
        self.commands=patch('recovery_backup.command',side_effect=self.command);self.commands.start();self.addCleanup(self.commands.stop)
        self.proc=patch('recovery_backup.subprocess.Popen',side_effect=self.process);self.proc.start();self.addCleanup(self.proc.stop)
    def tearDown(self):self.t.cleanup()
    def command(self,adb,*args):
        if args==('devices',):return 'List of devices attached\nserial\trecovery'
        self.assertEqual(args[:3],('-s','serial','shell'));s=' '.join(args[3:]);
        if s=='getprop ro.product.model':return 'wrong' if self.mode=='wrong' else 'SM-G960F'
        if s=='getprop ro.product.device':return 'starlte'
        if s=='id -u':return '0'
        if s.startswith('readlink -f '):return '/dev/block/sda'+str(list(PARTS).index(s.split('/')[-1])+10)
        if s.startswith('blockdev --getsize64 '):return '4'
        if s=='cat /proc/mounts':return '/dev/block/sda11 /system ext4 '+('rw' if self.mode=='mounted' else 'ro')+' 0 0'
        self.fail('Unexpected command: '+s)
    def process(self,args,**kwargs):
        self.assertEqual(args[1:4],['-s','serial','exec-out']);self.assertTrue(args[4].startswith('dd if=/dev/block/sda'));self.assertNotIn(' of=',args[4]);return PipeProcess(b'ab' if self.mode=='partial' else b'abcd')
    def test_read(self):
        backup(self.adb,self.out);self.assertTrue((self.out/'BACKUP_READ_COMPLETE').exists());m=json.loads((self.out/'backup.json').read_text());self.assertFalse(m['restore_verified']);self.assertEqual(set(m['partitions']),set(PARTS))
    def test_wrong(self):
        self.mode='wrong';self.assertRaises(RuntimeError,backup,self.adb,self.out);self.assertFalse(self.out.exists())
    def test_mounted(self):
        self.mode='mounted';self.assertRaises(RuntimeError,backup,self.adb,self.out);self.assertFalse(self.out.exists())
    def test_partial(self):
        self.mode='partial';self.assertRaises(RuntimeError,backup,self.adb,self.out);self.assertFalse((self.out/'BACKUP_READ_COMPLETE').exists())
if __name__=='__main__':unittest.main()
