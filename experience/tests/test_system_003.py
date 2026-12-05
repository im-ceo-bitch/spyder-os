import importlib.util, json, re, shutil, subprocess, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('guard003',ROOT/'tools/apply_experience_003.py'); guard=importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)

class System003(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Node required')
    def test_catalog_functions(self):
        src=(ROOT/'design-system/AppCatalog.qml').read_text(); apps=re.search(r'readonly property var apps: (\[.*?\])',src,re.S).group(1); dock=re.search(r'readonly property var dockKeys: (\[.*?\])',src,re.S).group(1)
        funcs='\n'.join(l.strip() for l in src.splitlines() if l.strip().startswith('function '))
        subprocess.run(['node','-e','const assert=require("node:assert/strict");const apps='+apps+';const dockKeys='+dock+';'+funcs+'''
assert.equal(apps.length,12);assert.equal(new Set(apps.map(a=>a.key)).size,12);assert.equal(lookup('unknown'),null);assert.equal(lookup('wallet').title,'Wallet');assert.equal(filtered('  WAL ').length,1);assert.equal(filtered(' ' ).length,12);assert.equal(filtered('telegram').length,0);assert.equal(dock().length,4);assert(dock().every(a=>apps.includes(a)));assert.equal(lookup('inbox').route,'inbox');assert.equal(lookup('settings').route,'control');
'''],check=True)
    @unittest.skipUnless(shutil.which('node'),'Node required')
    def test_actual_history_functions(self):
        src=(ROOT/'shell/NavigationHistory.qml').read_text(); titles=re.search(r'readonly property var titles: (.*)',src).group(1); funcs='\n'.join(l.strip() for l in src.splitlines() if l.strip().startswith('function '))
        subprocess.run(['node','-e','const assert=require("node:assert/strict");let entries=[];const titles='+titles+';'+funcs+'''
remember('control');remember('widgets');remember('control');assert.deepEqual(entries.map(e=>e.route),['control','widgets']);remember('unknown');remember('app');remember('recent');remember('__proto__');assert.equal(entries.length,2);for(const k of Object.keys(titles))remember(k);assert.equal(entries.length,6);assert.equal(entries[0].route,'apps');clear();assert.equal(entries.length,0);
'''],check=True)
    def test_reuses_overlay_and_lock(self):
        src=(ROOT/'shell/SystemExperience003.qml').read_text(); self.assertIn('UI.GlassOverlay',src);self.assertIn('Design.OverlayProfile',src);self.assertIn('sourceComponent:LockSurface',src);self.assertIn('history.clear()',src);self.assertIn('overlay.reset()',src);self.assertIn('visible:!win.lockPreview',src);self.assertIn('catalog:appCatalog',src)
    def test_privacy_boundary(self):
        for rel,needle in [('shell/ActivityPanel.qml','No connected service'),('applications/AppUnavailable.qml','cannot launch an application'),('shell/RecentPanel.qml','No content snapshots'),('shell/HomeSurface.qml','no verified security state')]:self.assertIn(needle,(ROOT/rel).read_text())
    def test_no_background_runtime(self):
        for rel in ['shell/HomeSurface.qml','shell/ActivityPanel.qml','shell/RecentPanel.qml','applications/AppUnavailable.qml','applications/ApplicationLibrary.qml','design-system/AppCatalog.qml','shell/NavigationHistory.qml']:
            s=(ROOT/rel).read_text();self.assertNotIn('Timer {',s);self.assertNotIn('XMLHttpRequest',s);self.assertNotIn('Qt.openUrlExternally',s)

class Guard003(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.repo=Path(self.tmp.name)/'repo';self.repo.mkdir();self.archive=self.repo.parent/'p.zip'
        self.git('init','-qb','dev/experience');self.git('-c','user.name=Test','-c','user.email=t@example.invalid','commit','--allow-empty','-qm','base');self.base=self.git('rev-parse','HEAD');self.payload={'experience/old.qml':b'old','experience/new.qml':b'new'}
    def git(self,*a):return subprocess.check_output(['git','-C',str(self.repo),*a],text=True).strip()
    def make(self):
        m={'update':'spyder-experience-003','branch':'dev/experience','base_git_commit':self.base,'deleted_files':[],'files':[{'path':n,'operation':'add','before_sha256':None,'after_sha256':guard.digest(b)} for n,b in self.payload.items()]}
        with zipfile.ZipFile(self.archive,'w') as z:
            for n,b in self.payload.items():z.writestr(n,b)
            z.writestr(guard.MANIFEST,json.dumps(m))
    def test_002_identical_and_new(self):
        self.make();old=self.repo/'experience/old.qml';old.parent.mkdir();old.write_bytes(b'old');root,writes,same=guard.check(self.archive,self.repo);self.assertEqual(same,['experience/old.qml']);guard.apply(root,writes);self.assertEqual((root/'experience/new.qml').read_bytes(),b'new');self.assertEqual(old.read_bytes(),b'old');self.assertFalse(guard.check(self.archive,self.repo)[1])
    def test_old_conflict_stops_whole_patch(self):
        self.make();old=self.repo/'experience/old.qml';old.parent.mkdir();old.write_bytes(b'foreign');
        with self.assertRaisesRegex(ValueError,'Content conflict'):guard.check(self.archive,self.repo)
        self.assertFalse((self.repo/'experience/new.qml').exists());self.assertEqual(old.read_bytes(),b'foreign')
    def test_wrong_branch(self):
        self.make();self.git('switch','-qc','main');
        with self.assertRaisesRegex(ValueError,'Wrong branch'):guard.check(self.archive,self.repo)

if __name__=='__main__':unittest.main()
