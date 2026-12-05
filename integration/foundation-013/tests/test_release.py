import hashlib, importlib.util, json, pathlib, tempfile, unittest, unittest.mock as mock
P=pathlib.Path(__file__).resolve().parents[1]/'release.py'
spec=importlib.util.spec_from_file_location('release013',P); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=pathlib.Path(self.tmp.name)
    def fixture(self):
        p=self.d/'spyder-rootfs.ext4';b=bytearray(4096);b[1080:1082]=b'\x53\xef';p.write_bytes(b); (self.d/'packages.tsv').write_text('qt\t6\tarm64\n');meta={'schema':1,'target':'starlte-arm64','kind':'external-rootfs-review-only','flash_allowed':False,'files':{n:{'bytes':(self.d/n).stat().st_size,'sha256':m.sha(self.d/n)} for n in ('spyder-rootfs.ext4','packages.tsv')}};(self.d/'manifest.json').write_text(json.dumps(meta));return meta
    def test_sources(self): self.assertEqual(m.verify_sources(m.REPO),89)
    def test_missing_sources(self):
        with self.assertRaises(ValueError):m.verify_sources(self.d)
    def test_symlink(self):
        a=self.d/'a';a.write_bytes(b'a');p=self.d/'link';p.symlink_to(a)
        with self.assertRaises(ValueError):m.regular(p)
    def test_output_guard(self):
        with self.assertRaises(ValueError):m.new_output(self.d)
        with self.assertRaises(ValueError):m.new_output(m.REPO/'unexpected')
    def test_mock_rootfs_valid_structure(self):
        self.fixture()
        with mock.patch.object(m,'ROOT_BYTES',4096): self.assertEqual(m.verify_rootfs(self.d,False)['target'],'starlte-arm64')
    def test_wrong_size(self):
        self.fixture()
        with self.assertRaises(ValueError):m.verify_rootfs(self.d,False)
    def test_tampered_image(self):
        self.fixture();p=self.d/'spyder-rootfs.ext4'; b=bytearray(p.read_bytes());b[0]=1;p.write_bytes(b)
        with mock.patch.object(m,'ROOT_BYTES',4096),self.assertRaises(ValueError):m.verify_rootfs(self.d,False)
    def test_wrong_identity(self):
        a=self.fixture();a['target']='other';(self.d/'manifest.json').write_text(json.dumps(a))
        with self.assertRaises(ValueError):m.verify_rootfs(self.d,False)
    def test_manifest_no_flash_permission(self):
        a=self.fixture();a['flash_allowed']=True;(self.d/'manifest.json').write_text(json.dumps(a))
        with self.assertRaises(ValueError):m.verify_rootfs(self.d,False)
    def test_missing_boot_binding(self):
        for dev in ('','/dev/block/by-name/BOOT','/dev/sda','/dev/sda0','../../tmp','/dev/mmcblk0'):
            with self.assertRaises(ValueError):m.verify_boot(self.d,dev)
    def test_boot_report_rootless(self):
        (self.d/'validation.json').write_text(json.dumps({'target':'SM-G960F/starlte','root_device':None,'flash_allowed':False,'source_inputs':m.INPUTS}))
        with self.assertRaises(ValueError):m.verify_boot(self.d,'/dev/sda1')
    def test_missing_docker(self):
        with mock.patch.object(m.shutil,'which',return_value=None), self.assertRaisesRegex(ValueError,'Docker'):m.build_rootfs(self.d/'new')
if __name__=='__main__':unittest.main(verbosity=2)
