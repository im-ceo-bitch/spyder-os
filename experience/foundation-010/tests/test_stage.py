import hashlib, importlib.util, os, shutil, tempfile, unittest
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('stage_foundation',HERE/'tools/stage_foundation.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
BASE=Path(os.environ.get('SPYDER_TEST_REPO',str(HERE.parents[1])))
def tree(p):return {str(x.relative_to(p)):hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob('*') if x.is_file() and '__pycache__' not in x.parts}
class Stage(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)
    def test_real_stage(self):
        before=tree(BASE);out=s.stage(BASE,self.path/'out');self.assertEqual(before,tree(BASE));self.assertEqual(len(list((out/'experience').rglob('*.qml'))),13);self.assertIn('FoundationMain.qml',(out/'ui/main.cpp').read_text());self.assertIn('loadFromModule("Spyder.Shell", "Main")',(out/'ui/main.cpp').read_text());self.assertIn('motion.settle(', (out/'experience/components/GlassOverlay.qml').read_text());self.assertIn('--spyder-opaque-effects',(out/'launch-shell.sh').read_text());self.assertFalse((out/'experience/design-system/AppCatalog.qml').exists())
    def test_repeat_deterministic(self):self.assertEqual(tree(s.stage(BASE,self.path/'a')),tree(s.stage(BASE,self.path/'b')))
    def test_existing_output_refused(self):
        p=self.path/'out';p.mkdir();(p/'marker').write_text('keep');
        with self.assertRaises(ValueError):s.stage(BASE,p)
        self.assertEqual((p/'marker').read_text(),'keep')
    def test_inside_repo_refused(self):
        with self.assertRaises(ValueError):s.stage(BASE,BASE/'forbidden-out')
    def test_changed_main_refused(self):
        repo=self.path/'repo';shutil.copytree(BASE,repo);p=repo/'system/ui/main.cpp';p.write_text(p.read_text()+'\n// other team\n');out=self.path/'out'
        with self.assertRaisesRegex(ValueError,'Integration conflict'):s.stage(repo,out)
        self.assertFalse(out.exists());self.assertTrue(p.read_text().endswith('// other team\n'))
    def test_changed_motion_refused(self):
        repo=self.path/'repo';shutil.copytree(BASE,repo);p=repo/'core/graphics-009/motion/physics.js';p.write_text(p.read_text()+'\n// drift');out=self.path/'out'
        with self.assertRaisesRegex(ValueError,'Core motion conflict'):s.stage(repo,out)
        self.assertFalse(out.exists())
    def test_changed_overlay_refused(self):
        repo=self.path/'repo';shutil.copytree(BASE,repo);p=repo/'experience/components/GlassOverlay.qml';p.write_text(p.read_text()+'\n// drift');out=self.path/'out'
        with self.assertRaisesRegex(ValueError,'GlassOverlay changed'):s.stage(repo,out)
        self.assertFalse(out.exists())
    def test_docker_boots_staged_shell(self):
        d=(HERE/'Dockerfile').read_text();self.assertIn('stage_foundation.py /src /tmp/foundation',d);self.assertIn('cmake -S /tmp/foundation/ui',d);self.assertIn('cp -a /tmp/foundation/experience /out/experience',d);self.assertIn('qt6-virtualkeyboard-plugin',d);self.assertIn('qml6-module-qtquick-effects',d);self.assertNotIn('COPY platform/boot/native-008/rootfs/launch-shell.sh',d)
    def test_no_fake_controls(self):
        src=(HERE/'qml/FoundationPanel.qml').read_text();self.assertIn('Hardware control unavailable',src);self.assertIn('enabled:false',src);self.assertIn('preview:true',(HERE/'qml/FoundationMain.qml').read_text());self.assertIn('monitor.snapshot',(HERE/'qml/FoundationMain.qml').read_text())
if __name__=='__main__':unittest.main()
