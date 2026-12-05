import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from bsp_vendor import verify,VENDOR
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('derive_bsp',ROOT/'boot/starlte/derive-bsp-dts.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
SRC=(VENDOR/'src/mainline-dts/exynos9810-star2lte.dts').read_text()
class BSPVendorTests(unittest.TestCase):
    def test_inventory(self):
        self.assertGreater(len(verify()['files']),20)
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'vendor';shutil.copytree(VENDOR,p);(p/'LICENSE').write_text('changed')
            with self.assertRaises(ValueError):verify(p)
    def test_board(self):
        s=mod.derive(SRC);self.assertIn('model = "Samsung Galaxy S9 (SM-G960F)";',s);self.assertIn('"samsung,starlte", "samsung,exynos9810"',s);self.assertNotIn('<0x9 0x00000000 0x80000000>',s)
        self.assertIn('charge-full-design-microamp-hours = <3000000>;',s)
    def test_features(self):
        s=mod.derive(SRC)
        for k,n in [('UFS',2),('GPU',1),('DECON',1)]:self.assertEqual(s.count(f'status = "okay"; /* {k}-STATUS */'),n)
        self.assertIn('status = "disabled"; /* WLAN-STATUS */',s)
    def test_anchor_drift(self):
        with self.assertRaises(ValueError):mod.derive(SRC.replace('SM-G965F','other'))
    def test_framebuffer(self):
        s=mod.derive(SRC,'framebuffer');self.assertIn('status = "disabled"; /* GPU-STATUS */',s);self.assertIn('status = "disabled"; /* UFS-STATUS */',s)
    def test_builder_syntax_and_refusal(self):
        f=ROOT/'boot/starlte/build-bsp.sh';subprocess.run(['bash','-n',str(f)],check=True);self.assertEqual(subprocess.run(['bash',str(f)],capture_output=True).returncode,2)
    def test_ci_pin(self):
        w=(ROOT/'docs/ci/spyder-starlte-bsp.yml').read_text();self.assertIn(verify()['kernel_commit'],w);self.assertIn('contents: read',w)
if __name__=='__main__':unittest.main()
