import importlib.util, hashlib, json, re, shutil, subprocess, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('guard002',ROOT/'tools/apply_experience_002.py'); guard=importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)

class Guard002(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup); self.repo=Path(self.temp.name)/'repo';self.repo.mkdir();self.archive=self.repo.parent/'p.zip'
        self.git('init','-qb','dev/experience');self.git('-c','user.name=Test','-c','user.email=t@example.invalid','commit','--allow-empty','-qm','base');self.base=self.git('rev-parse','HEAD');self.name='experience/new.qml';self.data=b'import QtQuick\nItem {}\n'
    def git(self,*a):return subprocess.check_output(['git','-C',str(self.repo),*a],text=True).strip()
    def make(self, data=None, name=None, base=None):
        name=name or self.name
        m={'update':'spyder-experience-002','branch':'dev/experience','base_git_commit':base or self.base,'deleted_files':[],'files':[{'path':name,'operation':'add','before_sha256':None,'after_sha256':guard.digest(self.data)}]}
        with zipfile.ZipFile(self.archive,'w') as z:z.writestr(name,self.data if data is None else data);z.writestr(guard.MANIFEST,json.dumps(m))
    def test_cumulative_skip(self):
        self.make();root,writes,same=guard.check(self.archive,self.repo);self.assertEqual(same,[]);self.assertFalse((root/self.name).exists());guard.apply(root,writes);root,writes,same=guard.check(self.archive,self.repo);self.assertFalse(writes);self.assertEqual(len(same),2)
    def test_conflict_no_write(self):
        self.make();p=self.repo/self.name;p.parent.mkdir();p.write_bytes(b'foreign');
        with self.assertRaisesRegex(ValueError,'Content conflict'):guard.check(self.archive,self.repo)
        self.assertEqual(p.read_bytes(),b'foreign');self.assertFalse((self.repo/guard.MANIFEST).exists())
    def test_wrong_branch(self):
        self.make();self.git('switch','-qc','main')
        with self.assertRaisesRegex(ValueError,'Wrong branch'):guard.check(self.archive,self.repo)
    def test_wrong_base(self):
        self.make(base='f'*40)
        with self.assertRaises(subprocess.CalledProcessError):guard.check(self.archive,self.repo)
    def test_corrupt(self):
        self.make(data=b'bad')
        with self.assertRaisesRegex(ValueError,'Invalid payload'):guard.check(self.archive,self.repo)
    def test_path_traversal(self):
        self.make(name='experience/../main.cpp')
        with self.assertRaisesRegex(ValueError,'Unsafe ZIP'):guard.check(self.archive,self.repo)
    def test_symlink(self):
        self.make();out=self.repo.parent/'out';out.mkdir();(self.repo/'experience').symlink_to(out,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'Unsafe parent'):guard.check(self.archive,self.repo)
        self.assertFalse(list(out.iterdir()))
    def test_rollback(self):
        self.make();root,writes,_=guard.check(self.archive,self.repo);p=root/guard.MANIFEST;p.parent.mkdir(parents=True);p.write_bytes(b'collision')
        with self.assertRaises(FileExistsError):guard.apply(root,writes)
        self.assertEqual(p.read_bytes(),b'collision');self.assertFalse((root/self.name).exists())
    def test_preserve_foreign(self):
        self.make();p=self.repo/'core.cpp';p.write_bytes(b'core');root,writes,_=guard.check(self.archive,self.repo);guard.apply(root,writes);self.assertEqual(p.read_bytes(),b'core')

class ReferenceProfile(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Node required to execute actual QML profile functions')
    def test_actual_profile_mapping(self):
        src=(ROOT/'design-system/OverlayProfile.qml').read_text()
        props=re.findall(r'readonly property (?:int|real) (\w+): ([\d.]+)',src)
        funcs=[l.strip() for l in src.splitlines() if l.strip().startswith('function ')]
        js='const assert=require("node:assert/strict");\n'+'\n'.join('const '+k+'='+v+';' for k,v in props)+'\n'+'\n'.join(funcs)+'''
assert.equal(openMs,340); assert.equal(closeMs,300); assert.equal(backdropRadius,25);assert.equal(menuRadius,9);
assert.equal(panelWidth(360),266.4); assert.equal(panelWidth(1000),420);
assert.equal(background(0),0);assert.equal(background(1),1);assert.equal(menuOpacity(0.1),0);assert(background(0.2)>menuOpacity(0.2));
assert.equal(menuPosition(0),0);assert(Math.abs(menuPosition(1)-1)<1e-10);assert.equal(originalControls(0),1);assert.equal(originalControls(1),0);
for(const f of [background,menuOpacity,menuPosition,menuFocus,controls]){let last=0;for(let i=0;i<=1000;i++){let v=f(i/1000);assert(v>=last-1e-12 && v>=0 && v<=1);last=v;}}
assert(destination(.44,.44,false));assert(!destination(.4,.4,false));assert(!destination(.55,.55,true));assert(destination(.6,.6,true));assert(destination(.12,.55,false));assert(!destination(.85,.4,true));
'''
        subprocess.run(['node','-e',js],check=True)
    def test_preview_boundaries(self):
        src=(ROOT/'components/GlassOverlay.qml').read_text();self.assertIn('layer.enabled: root.blurActive',src);self.assertIn('NumberAnimation',src);self.assertNotIn('Timer {',src);self.assertIn('enabled: !root.active',src)
        panel=(ROOT/'control-center/ControlPanel.qml').read_text();self.assertIn('controls do not change device settings',panel)
        self.assertIn('Identity service unavailable',(ROOT/'shell/SidePanel.qml').read_text())
if __name__=='__main__':unittest.main()
