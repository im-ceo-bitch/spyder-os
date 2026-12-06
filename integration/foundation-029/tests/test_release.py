import unittest,sys,tempfile,json,hashlib,os,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE));import release
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.r=Path(self.tmp.name);self.p=self.r/'a';self.p.write_bytes(b'abc');self.m=self.r/'manifest.json';self.entry={'bytes':3,'sha256':hashlib.sha256(b'abc').hexdigest()};self.m.write_text(json.dumps({'a':self.entry}))
    def test_good(self):self.assertEqual(release.verify_inventory(self.r,self.m),1)
    def test_tamper(self):
        self.p.write_bytes(b'abd')
        with self.assertRaises(ValueError):release.verify_inventory(self.r,self.m)
    def test_missing(self):
        self.p.unlink()
        with self.assertRaises(ValueError):release.verify_inventory(self.r,self.m)
    def test_symlink(self):
        self.p.unlink();self.p.symlink_to(self.m)
        with self.assertRaises(ValueError):release.verify_inventory(self.r,self.m)
    def test_escape(self):
        self.m.write_text(json.dumps({'../a':self.entry}))
        with self.assertRaises(ValueError):release.verify_inventory(self.r,self.m)
    def test_wrong_boot(self):
        z=self.r/'bad.zip'
        with zipfile.ZipFile(z,'w') as f:f.writestr(release.BOOT_MEMBER,b'ANDROID!');f.writestr(release.BOOT_VALIDATION,'{}')
        with self.assertRaises(ValueError):release.verify_boot(z)
    def test_real_boot(self):
        z=os.environ.get('SPYDER_BOOT022')
        if not z:self.skipTest('Physical boot archive not provided to CI')
        self.assertTrue(release.verify_boot(Path(z))['boot_unchanged'])
if __name__=='__main__':unittest.main()
