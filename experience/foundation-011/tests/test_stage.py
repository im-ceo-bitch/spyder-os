import unittest, tempfile, shutil, importlib.util, hashlib, sys
from pathlib import Path
base=Path(__file__).resolve().parents[1];repo=base.parents[1]
spec=importlib.util.spec_from_file_location('stage_apps',base/'tools/stage_apps.py');m=importlib.util.module_from_spec(spec);sys.dont_write_bytecode=True;spec.loader.exec_module(m)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class StageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.tmp=tempfile.TemporaryDirectory();cls.out=Path(cls.tmp.name)/'stage';m.stage(repo,cls.out)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_routes(self):
        shell=self.out/'experience/shell';self.assertEqual(digest(shell/'FoundationSettings.qml'),digest(base/'qml/FoundationSettings.qml'));self.assertEqual(digest(shell/'FoundationSystem.qml'),digest(base/'qml/FoundationSystem.qml'));self.assertTrue((shell/'SettingsModel.js').exists());self.assertIn('appsSmokePassed',(shell/'FoundationMain.qml').read_text())
    def test_bridge(self):
        cpp=(self.out/'ui/main.cpp').read_text();self.assertIn('setContextProperty("deviceApi", &deviceApi)',cpp);self.assertIn('window->property("appsSmokePassed")',cpp);self.assertIn('DeviceBridge.h',(self.out/'ui/CMakeLists.txt').read_text());self.assertTrue((self.out/'ui/DeviceBridge.h').exists())
    def test_legacy_preserved(self):self.assertNotIn('DeviceBridge', (repo/'system/ui/main.cpp').read_text());self.assertNotIn('appsSmokePassed',(repo/'experience/foundation-010/qml/FoundationMain.qml').read_text())
    def test_existing_dest_rejected(self):self.assertRaises(ValueError,m.stage,repo,self.out)
    def test_rootfs_recipe(self):
        d=(base/'Dockerfile').read_text();self.assertIn('stage_apps.py',d);self.assertIn('spyder-hardware.socket',d);self.assertIn('--self-test',d);self.assertIn('COPY --from=runtime / /rootfs/',d)
    def test_conflict_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Path(tmp)/'repo';shutil.copytree(repo,c);p=c/'experience/foundation-010/qml/FoundationMain.qml';p.write_text(p.read_text()+'\n// conflict');self.assertRaisesRegex(ValueError,'Previous release changed',m.stage,c,Path(tmp)/'new')
if __name__=='__main__':unittest.main(verbosity=2)
