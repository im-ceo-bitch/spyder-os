"""Host regression tests of source derivation; not hardware testing."""
import unittest, os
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
        for marker in ({'007':('DECON','WLAN'),'013':('GPU','WLAN')}.get(p.VARIANT,('GPU','DECON','WLAN'))):
            self.assertIn(f'status = "disabled"; /* {marker}-STATUS */',d)
        for k in ('USB_DWC3','USB_GADGET','USB_CONFIGFS_ACM','TOUCHSCREEN_S6SY761'):
            self.assertIn(k,p.REQUIRED)
        for k in ('USB_CONFIGFS_MASS_STORAGE','DEVMEM'):
            self.assertIn(k,p.DISABLED)
        self.assertFalse(set(p.REQUIRED)&set(p.DISABLED))
    def test_power_and_variant(self):
        self.assertIn('&poweroff {\n\tmask = <0x100>;\n\tvalue = <0>;',p.derive(base))
        self.assertIn('S9P_ACPM',p.REQUIRED)
        self.assertEqual('cpuidle.off=1' in p.BOOTARGS,p.VARIANT!='014')
        self.assertEqual('CPU_IDLE' in p.REQUIRED,p.VARIANT=='014')
        self.assertNotIn('initcall_blacklist',p.BOOTARGS)
        if p.VARIANT=='006':
            self.assertIn('CPU_FREQ',p.REQUIRED)
            self.assertIn('maxcpus=8',p.BOOTARGS)
        elif p.VARIANT=='014':
            self.assertIn('CPU_FREQ',p.REQUIRED)
            self.assertIn('maxcpus=4 nr_cpus=4',p.BOOTARGS)
        else:
            self.assertIn('CPU_FREQ',p.DISABLED)
            self.assertIn('maxcpus=1',p.BOOTARGS)
    def test_hardened_donor(self):
        spec=importlib.util.spec_from_file_location('hardener',HERE/'harden-acpm.py')
        h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
        src=p.REPO/'third_party/exynos9810/src'
        a=h.acpm((src/'soc/s9p-acpm.c').read_text())
        b=h.cpufreq((src/'cpufreq/s9p-cpufreq.c').read_text())
        self.assertIn('s9p_valid_channel',a)
        self.assertIn('restore_io || restore_avdd',a)
        self.assertIn('WRITE_ONCE(acpm_ready, true)',a)
        self.assertIn('tmu_g3d = NULL;',b)
        with self.assertRaises(ValueError):h.acpm(a)
    def test_gpu_isolation(self):
        d=p.derive(base)
        if p.VARIANT=='007':
            self.assertIn('DRM_PANFROST',p.REQUIRED)
            self.assertIn('status = "okay"; /* GPU-STATUS */',d)
            self.assertNotIn('opp-572000000',d)
            self.assertNotIn('opp-455000000',d)
            self.assertIn('opp-260000000',d)
        else:
            self.assertIn('DRM_PANFROST',p.DISABLED)
        spec=importlib.util.spec_from_file_location('limit_gpu',HERE/'limit-gpu.py')
        m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        source=(p.REPO/'third_party/exynos9810/src/soc/s9p-g3d.c').read_text()
        capped=m.restrict(source)
        self.assertIn('g3d_max_khz = 260000;',capped)
        self.assertIn('min(khz, 260000U)',capped)
        with self.assertRaises(ValueError):m.restrict(capped)
    def test_anchor_drift(self):
        with self.assertRaises(ValueError):p.derive(base.replace('label = "Camera";','label = "Other";'))
if __name__=='__main__':unittest.main()
