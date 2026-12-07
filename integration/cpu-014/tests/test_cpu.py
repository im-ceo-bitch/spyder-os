import importlib.util, os, re, subprocess, sys, unittest
from pathlib import Path
R=Path(__file__).resolve().parents[3]
B=R/'platform/boot/hardware-005'
C=R/'platform/boot/cpu-014'
def load(path):
    spec=importlib.util.spec_from_file_location(path.stem,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
h=load(B/'harden-acpm.py'); c=load(C/'harden-cpufreq.py')
DONOR=(R/'third_party/exynos9810/src/cpufreq/s9p-cpufreq.c').read_text()
S=c.harden(h.cpufreq(DONOR))
class CPU014(unittest.TestCase):
    def test_rates(self):
        steps=S.split('static const struct s9p_pll_step s9p_steps_little[] = {')[1].split('};')[0]
        table=S.split('static struct cpufreq_frequency_table s9p_ftab_little[] = {')[1].split('};')[0]
        self.assertEqual(re.findall(r'\{\s*(\d+),',steps),['1150500','650000'])
        self.assertEqual(re.findall(r'frequency = (\d+)',table),['1150500','650000'])
    def test_transition_contract(self):
        op=S.split('static int s9p_set_step(')[1].split('static unsigned int s9p_big_busy_cores')[0]
        self.assertNotIn('s9p_acpm_pmic_write',op)
        self.assertNotIn('while (',op)
        self.assertIn('rail < step->vsel',op)
        self.assertIn('!READ_ONCE(spyder_transitions_enabled)',op)
        self.assertIn('WRITE_ONCE(spyder_transition_fault, true)',op)
        self.assertIn('s9p_current_khz(c) != step->freq_khz',op)
        self.assertIn('!(v & PLL_CON0_STABLE)',op)
    def test_cluster_guard(self):
        self.assertNotIn('s9p_clusters[1].pll_con0 = devm',S)
        self.assertNotIn('s9p_clusters[1].locktime = devm',S)
        self.assertIn('if (s9p_cluster_of(cpu) != 0)',S)
        self.assertIn('tmu_g3d = NULL;',S)
        self.assertNotIn('t_big = s9p_tmu_filtered',S)
    def test_thermal(self):
        self.assertIn('650000, 65',S)
        self.assertIn('!code || !e1 || e2 <= e1',S)
        self.assertIn('raw == INT_MIN ? INT_MIN',S)
        self.assertIn('return n - 1;',S)
    def test_anchor_drift(self):
        with self.assertRaises(ValueError):c.harden(S)
        with self.assertRaises(ValueError):c.harden(h.cpufreq(DONOR).replace('.safe_max = 1499333','.safe_max = 1499334'))
    def test_wfi_driver(self):
        s=(C/'spyder-wfi.c').read_text()
        self.assertIn('cpu_do_idle();',s);self.assertIn('.state_count = 1',s)
        self.assertIn('arm,cortex-a55',s);self.assertNotIn('psci_cpu_suspend',s)
        self.assertIn('cpuidle_register(&spyder_wfi_driver, NULL)',s)
    def test_profile(self):
        env=dict(os.environ,SPYDER_HW_VARIANT='014')
        def profile(action):return subprocess.check_output([sys.executable,str(B/'profile.py'),action],env=env,text=True).split()
        req,dis=profile('required'),profile('disabled')
        for x in ('CPU_IDLE','CPU_FREQ','ARM_S9P_CPUFREQ','CPU_FREQ_DEFAULT_GOV_USERSPACE','CPU_FREQ_GOV_SCHEDUTIL'):self.assertIn(x,req)
        for x in ('SUSPEND','HIBERNATION','ARM_PSCI_CPUIDLE','DRM_PANFROST','DRM_S9P_DECON'):self.assertIn(x,dis)
        self.assertFalse(set(req)&set(dis))
        with unittest.mock.patch.dict(os.environ,{'SPYDER_HW_VARIANT':'014'}):
            p=load(B/'profile.py');d=p.derive((R/'third_party/exynos9810/src/mainline-dts/exynos9810-star2lte.dts').read_text())
        for i in range(4,8):self.assertIn(f'&cpu{i} {{ status = "disabled"; }};',d)
        self.assertIn('maxcpus=4 nr_cpus=4',p.BOOTARGS)
        self.assertNotIn('cpuidle.off=1',p.BOOTARGS)
    def test_integration(self):
        for f in ('tools/ci/build-hardware-005.sh','tools/ci/build-arm64.sh','tools/ci/verify-artifact.py','updates/release-009/release.py','integration/activation-002/overlay/usb-diagnostics.sh','integration/activation-002/overlay/usb-diagnostics-report.sh'):
            self.assertIn('014',(R/f).read_text())
        self.assertIn('CPU014 transition telemetry',(R/'integration/activation-002/overlay/hardware-evidence.sh').read_text())
from unittest import mock
if __name__=='__main__':unittest.main()
