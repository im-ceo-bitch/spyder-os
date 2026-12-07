import importlib.util, json, tempfile, unittest, zipfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('contract',Path(__file__).resolve().parents[1]/'contract.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class Contract(unittest.TestCase):
    def setUp(self):
        self.files={'manifest.json':json.dumps(dict(target='starlte-arm64',flash_allowed=False)).encode(),'release-009.json':json.dumps(dict(model='SM-G960F',codename='starlte',flash_allowed=False,install_allowed=False,hardware_verified=False,rootfs=dict(path='spyder-rootfs.ext4',size=2048,sha256='a'*64),boot={v:dict(path=v,size=2048,sha256='b'*64) for v in ('005','006','007','013','014','015')})).encode(),'activation-002.json':json.dumps(dict(shell_sd_notify_watchdog_disabled=True,usb_review_report_configured=True)).encode(),'build-info.txt':b'commit='+b'a'*40+b'\nrun=7\nattempt=1\n'}
    def test_build_contract(self):
        m=c.make(self.files.__getitem__);self.assertFalse(m['install_allowed']);self.assertEqual(m['first_profile'],'005');self.assertEqual(m['build_identity']['build'],7)
    def test_requires_watchdog(self):
        self.files['activation-002.json']=b'{}';self.assertRaises(ValueError,c.make,self.files.__getitem__)
    def test_no_missing_profile(self):
        m=json.loads(self.files['release-009.json']);del m['boot']['015'];self.files['release-009.json']=json.dumps(m).encode();self.assertRaises(ValueError,c.make,self.files.__getitem__)
    def test_exact_zip_contract(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'build.zip';r=c.make(self.files.__getitem__)
            with zipfile.ZipFile(p,'w') as z:
                for n,b in self.files.items():z.writestr(n,b)
                z.writestr('installation-016.json',json.dumps(r))
            self.assertEqual(c.from_zip(p),r)
            with zipfile.ZipFile(p,'a') as z:z.writestr('installation-016.json','{}')
            self.assertRaises(ValueError,c.from_zip,p)
    def test_old_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'old.zip'
            with zipfile.ZipFile(p,'w') as z:
                for n,b in self.files.items():z.writestr(n,b)
            self.assertRaises(KeyError,c.from_zip,p)
    def test_build_identity(self):self.assertRaises(ValueError,c.read_info,b'commit=x\nrun=7\nattempt=1\n')
if __name__=='__main__':unittest.main()
