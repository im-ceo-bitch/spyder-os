"""Host-only regression checks. Never write real sysfs or suspend the runner."""
import importlib.util, os, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
R=Path(__file__).resolve().parents[3]
B=R/'platform/boot/hardware-005/profile.py'
O=R/'integration/activation-002/overlay'
S=O/'sleep-015.sh'
class Sleep015(unittest.TestCase):
    def load(self, variant):
        with patch.dict(os.environ,{'SPYDER_HW_VARIANT':variant}):
            spec=importlib.util.spec_from_file_location('sleep_profile',B);p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p);return p
    def test_profile(self):
        p=self.load('015')
        self.assertTrue(set(['SUSPEND','PM','PM_SLEEP','PM_DEBUG','PM_SLEEP_DEBUG']).issubset(p.REQUIRED))
        self.assertTrue(set(['HIBERNATION','CPU_IDLE','CPU_FREQ','ARM_PSCI_CPUIDLE','PM_AUTOSLEEP','PM_TEST_SUSPEND','DRM_S9P_DECON','DRM_PANFROST']).issubset(p.DISABLED))
        self.assertFalse(set(p.REQUIRED)&set(p.DISABLED))
        self.assertIn('mem_sleep_default=s2idle',p.BOOTARGS)
    def test_other_profiles_no_suspend(self):
        for v in ('005','006','007','013','014'):
            self.assertIn('SUSPEND',self.load(v).DISABLED)
    def test_dts(self):
        p=self.load('015'); d=p.derive((R/'third_party/exynos9810/src/mainline-dts/exynos9810-star2lte.dts').read_text())
        for i in range(1,8):self.assertIn(f'&cpu{i} {{ status = "disabled"; }};',d)
        self.assertNotIn('&cpu0 { status = "disabled"; };',d)
        for i in range(8):self.assertIn(f'&cpu{i} {{ /delete-property/ cpu-idle-states; }};',d)
        self.assertIn('mem_sleep_default=s2idle',d)
        self.assertIn('wakeup-source;',d.split('power-key {',1)[1].split('};',1)[0])
    def test_policy(self):
        c=(O/'sleep-015.conf').read_text()
        for k in ('AllowSuspend','AllowHibernation','AllowHybridSleep','AllowSuspendThenHibernate'): self.assertIn(k+'=no',c)
        self.assertIn('SuspendState=freeze',c)
        rust=(R/'core/activation-002/src/main.rs').read_text();self.assertIn('fn deep_allowed()->bool{false}',rust);self.assertNotIn('systemctl("suspend"',rust)
    def test_readonly_probe_and_unknown(self):
        result=subprocess.run(['sh',str(S),'probe'],capture_output=True,text=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr); self.assertIn('automatic_suspend=disabled',result.stdout)
        result=subprocess.run(['sh',str(S),'deep'],capture_output=True,text=True,timeout=5)
        self.assertNotEqual(result.returncode,0)
    def test_battery_policy(self):
        funcs=S.read_text().split('mode=${1:-probe}',1)[0]
        for cap,temp,health,valid in [('50','277','Good',True),('100','350','Good',True),('49','277','Good',False),('80','351','Good',False),('80','99','Good',False),('80','277','Unknown',False),('','277','Good',False),('99999999999','277','Good',False)]:
            p=subprocess.run(['sh','-c',funcs+'\nbattery_ok "$1" "$2" "$3"','test',cap,temp,health]);self.assertEqual(p.returncode==0,valid)
    def test_one_shot_contract(self):
        s=S.read_text();self.assertEqual(s.count('> /sys/power/state'),1);self.assertIn("printf 'freeze\\n' > /sys/power/state",s)
        self.assertLess(s.index('rm -- "$approval"'),s.index('> /sys/power/state'))
        self.assertIn('flock -n 9',s);self.assertIn('devices-boot',s);self.assertIn('wakeup race',s)
        self.assertIn('watchdog active or unknown',s);self.assertIn('cleanup-failed',s)
        self.assertIn('returned-s2idle-unverified',s)
    def test_integration(self):
        for p in ('tools/ci/build-hardware-005.sh','tools/ci/build-arm64.sh','tools/ci/verify-artifact.py','updates/release-009/release.py','integration/hardware-011/preflight.py','integration/activation-002/overlay/usb-diagnostics.sh','integration/activation-002/overlay/usb-diagnostics-report.sh'):
            self.assertIn('015',(R/p).read_text(),p)
        for p in ('integration/activation-001/Dockerfile','integration/activation-002/verify-image.py','tools/ci/verify-artifact.py'):
            self.assertIn('sleep-015.sh',(R/p).read_text(),p)
if __name__=='__main__':unittest.main()
