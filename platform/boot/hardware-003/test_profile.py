"""Host regression tests of source derivation; not hardware testing."""
import unittest
from pathlib import Path
import importlib.util
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('hardware003_profile',HERE/'profile.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
base=(p.REPO/'third_party/exynos9810/src/mainline-dts/exynos9810-star2lte.dts').read_text()
class ProfileTests(unittest.TestCase):
    def test_non_efi_framebuffer_contract(self):
        self.assertIn('EFI',p.DISABLED)
        self.assertIn('SYSFB_SIMPLEFB',p.DISABLED)
        self.assertNotIn('SYSFB_SIMPLEFB',p.REQUIRED)
        for name in ('OF','DRM_EXYNOS_BOOTFB','DRM_SYSFB_HELPER','DRM_FBDEV_EMULATION'):
            self.assertIn(name,p.REQUIRED)
        self.assertFalse(set(p.REQUIRED)&set(p.DISABLED))
    def test_board_and_touch(self):
        d=p.derive(base)
        self.assertIn('compatible = "samsung,starlte", "samsung,exynos9810";',d)
        self.assertIn('label = "Bixby";',d)
        self.assertIn('linux,code = <703>;',d)
        self.assertIn('touchscreen-size-x = <4096>;',d)
        self.assertIn('touchscreen-size-y = <4096>;',d)
    def test_usb_and_isolation(self):
        d=p.derive(base)
        self.assertIn('<0x14060704 0x1>',d)
        self.assertIn('<0x11002008>',d)
        self.assertNotIn('s9p,dump-registers =',d)
        for marker in ('GPU','DECON','WLAN'):
            self.assertIn(f'status = "disabled"; /* {marker}-STATUS */',d)
        for k in ('USB_DWC3','USB_GADGET','USB_CONFIGFS_ACM','TOUCHSCREEN_S6SY761'):
            self.assertIn(k,p.REQUIRED)
        for k in ('CPU_IDLE','CPU_FREQ','DRM_PANFROST','USB_CONFIGFS_MASS_STORAGE','DEVMEM'):
            self.assertIn(k,p.DISABLED)
        self.assertFalse(set(p.REQUIRED)&set(p.DISABLED))
    def test_anchor_drift(self):
        with self.assertRaises(ValueError):p.derive(base.replace('label = "Camera";','label = "Other";'))
if __name__=='__main__':unittest.main()
