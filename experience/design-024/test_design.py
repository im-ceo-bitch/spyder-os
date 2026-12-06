import hashlib, importlib.util, json, os, subprocess, tempfile, unittest
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('design',HERE/'stage_design.py'); design=importlib.util.module_from_spec(spec);spec.loader.exec_module(design)
TOKENS=json.loads((HERE/'tokens.json').read_text())
def luminance(hexcolor):
    rgb=[int(hexcolor[i:i+2],16)/255 for i in (1,3,5)]
    return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for w,x in zip((.2126,.7152,.0722),rgb))
def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)));return (y+.05)/(x+.05)
def digest_tree(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts}
class DesignTests(unittest.TestCase):
    def test_text_contrast(self):
        for name,c in TOKENS['colors'].items():
            for fg in ('ink','muted','accent'):
                for bg in ('surface','background','glass'):
                    with self.subTest(name=name,fg=fg,bg=bg):self.assertGreaterEqual(contrast(c[fg],c[bg]),4.5)
    def test_scale(self):
        s=TOKENS['logical']['scale'];self.assertTrue(400<1440/s<430);self.assertTrue(830<2960/s<870);self.assertGreaterEqual(TOKENS['logical']['touch_min'],44)
    def test_assets(self):
        files=list((HERE/'icons').glob('*.png'));self.assertEqual(len(files),28)
        for f in files:
            with Image.open(f) as im: self.assertEqual(im.size,(96,96) if "-glyph-" in f.name else (240,240));im.verify()
            self.assertTrue(f.with_suffix('.svg').is_file())
        self.assertLess(sum(f.stat().st_size for f in files),150_000)
    def test_tokens_match(self):
        s=(HERE/'qml/Tokens.qml').read_text()
        for k,v in TOKENS['colors']['dark'].items():self.assertIn(f'{k}: dark ? "{v}" : "{TOKENS["colors"]["light"][k]}"',s)
    def test_shared_pages(self):
        for name in ("FoundationSettings","FoundationSystem","FoundationPanel"):
            s=(HERE/'qml'/f'{name}.qml').read_text()
            self.assertIn('root.tokens.pageMargin',s)
            self.assertNotIn('MultiEffect',s)
        s=(HERE/'qml/FoundationSystem.qml').read_text()
        self.assertIn('model:root.detailRows',s)
        self.assertIn('root.visible&&root.live',s)
        js=HERE/'qml/SettingsModel.js'
        subprocess.run(['node','-e', 'const m=require(process.argv[1]); const assert=require("assert"); assert.equal(m.sections.length,12); assert.equal(new Set(m.sections.map(s=>m.iconKey(s[0]))).size,12); assert.equal(m.search("wifi").length,1); assert.equal(m.search("Wi-Fi").length,1);',str(js)],check=True)
    def test_conflict_guard(self):
        for x in ('','abcabc'):
            with self.assertRaises(ValueError): design.once(x,'abc','new')
    def test_staging(self):
        repo=Path(os.environ['SPYDER_REPO']);before=digest_tree(repo)
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/'out';design.stage(repo,d);e=d/'experience'
            self.assertEqual(len(list((e/'icons').glob('*.png'))),28)
            self.assertIn('Powered by Spyder OS',(e/'shell/FoundationMain.qml').read_text())
            self.assertIn('QT_SCALE_FACTOR="${QT_SCALE_FACTOR:-3.5}"',(d/'launch-shell.sh').read_text())
            subprocess.run(['bash','-n',str(d/'launch-shell.sh')],check=True)
            self.assertTrue((e/'shell/FoundationSettings.qml').is_file());self.assertTrue((e/'shell/FoundationSystem.qml').is_file())
            self.assertTrue((e/'core-motion/physics.js').is_file())
            with self.assertRaises(ValueError):design.stage(repo,d)
        self.assertEqual(before,digest_tree(repo))
if __name__=='__main__':unittest.main(verbosity=2)
