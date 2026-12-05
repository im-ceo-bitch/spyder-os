import copy
import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path
import bsp_candidate as bsp
BASE=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,BASE/path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
frames=load('frames','performance/analyze_frames.py'); power=load('power','performance/power_probe.py'); hardware=load('hardware','performance/hardware_probe.py')
class BSP(unittest.TestCase):
    def fixture(self,p):
        (p/'Image').write_bytes(b'\0'*56+b'ARM\x64'+b'\0'*4)
        (p/'starlte.dtb').write_bytes(struct.pack('>II',0xd00dfeed,40)+b'\0'*32)
        (p/'kernel.config').write_text('\n'.join(k+'=y' for k in bsp.REQUIRED_CONFIG))
    def check(self,p,compat=None,commit='a'*40):
        return bsp.inspect(p,commit,lambda _:compat or ['samsung,starlte','samsung,exynos9810'])
    def test_candidate_not_flashable(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.fixture(p); self.assertFalse(self.check(p)['flash_allowed'])
    def test_wrong_dtb(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.fixture(p)
            with self.assertRaises(ValueError): self.check(p,['samsung,star2lte','samsung,exynos9810'])
    def test_missing_config(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.fixture(p); (p/'kernel.config').write_text('CONFIG_ARM64=y')
            with self.assertRaises(ValueError): self.check(p)
    def test_unpinned(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.fixture(p)
            with self.assertRaises(ValueError): self.check(p,commit='main')
    def test_bad_magic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.fixture(p); (p/'Image').write_bytes(b'bad')
            with self.assertRaises(ValueError): self.check(p)
class Frames(unittest.TestCase):
    def fixture(self): return {'schema':1,'source':'qt-frame-swapped','workload':'system-card-motion-v1','overflow':False,'duration_ns':60_000_000_000,'timestamps_ns':[i*16_666_667 for i in range(3600)]}
    def test_smooth_fixture(self):
        r=frames.analyze(self.fixture()); self.assertTrue(r['proxy_target_met']); self.assertFalse(r['release_evidence'])
    def test_stall(self):
        r=self.fixture(); r['timestamps_ns']=r['timestamps_ns'][:1800]+r['timestamps_ns'][1810:]; self.assertFalse(frames.analyze(r)['proxy_target_met'])
    def test_nonmonotonic(self):
        r=self.fixture(); r['timestamps_ns'][2]=0
        with self.assertRaises(ValueError): frames.analyze(r)
    def test_overflow(self):
        r=self.fixture(); r['overflow']=True
        with self.assertRaises(ValueError): frames.analyze(r)
    def test_short(self):
        r=self.fixture(); r['duration_ns']=100
        with self.assertRaises(ValueError): frames.analyze(r)
class Power(unittest.TestCase):
    def fixture(self):
        a={'schema':1,'source':'linux-power-snapshot','boot_id':'fixture','boottime_s':1000,'monotonic_s':900,'mem_sleep':'s2idle [deep]','suspend_success':1,'supplies':[{'name':'battery','type':'Battery','status':'Discharging','capacity':90},{'name':'usb','type':'USB','online':0}]}
        b=copy.deepcopy(a); b.update(boottime_s=29800,monotonic_s=1000,suspend_success=2); b['supplies'][0]['capacity']=86; return a,b
    def test_sleep_proxy(self):
        r=power.compare(*self.fixture()); self.assertTrue(r['endpoint_proxy_target_met']); self.assertFalse(r['release_evidence'])
    def test_awake(self):
        a,b=self.fixture(); b['monotonic_s']=29700; self.assertFalse(power.compare(a,b)['endpoint_proxy_target_met'])
    def test_reboot(self):
        a,b=self.fixture(); b['boot_id']='other'
        with self.assertRaises(ValueError): power.compare(a,b)
    def test_charging(self):
        a,b=self.fixture(); b['supplies'][1]['online']=1
        with self.assertRaises(ValueError): power.compare(a,b)
    def test_no_deep(self):
        a,b=self.fixture(); b['mem_sleep']='[s2idle] deep'; self.assertFalse(power.compare(a,b)['endpoint_proxy_target_met'])
    def test_no_counter(self):
        a,b=self.fixture(); b['suspend_success']=None; self.assertFalse(power.compare(a,b)['endpoint_proxy_target_met'])
class Hardware(unittest.TestCase):
    def test_empty_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            r=hardware.collect(Path(d)); self.assertIsNone(r['memory_used_mib']); self.assertFalse(r['release_evidence']); self.assertEqual(r['gpu_render_nodes'],[])
    def test_memory_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'proc').mkdir(); (p/'proc/meminfo').write_text('MemTotal: 4096000 kB\nMemAvailable: 3686400 kB\n'); self.assertEqual(hardware.collect(p)['memory_used_mib'],400)
if __name__=='__main__': unittest.main()
