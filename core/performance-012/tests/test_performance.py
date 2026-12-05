import importlib.util,json,os,socket,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
OWNER=Path(__file__).resolve().parents[1];REPO=OWNER.parents[1]
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('stage_performance',OWNER/'tools/stage_performance.py');stage_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage_module)
class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=tempfile.TemporaryDirectory();cls.dest=Path(cls.work.name)/'stage';stage_module.stage(REPO,cls.dest)
        sys.path.insert(0,str(cls.dest/'device-api'))
        import device,metrics,collect_report
        cls.Device=device.Device;cls.metrics=metrics;cls.report=collect_report
        cls.bin=Path(cls.work.name)/'health-test';subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror',str(OWNER/'tests/health_test.cpp'),'-o',str(cls.bin)],check=True)
    @classmethod
    def tearDownClass(cls):sys.path.pop(0);cls.work.cleanup()
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.d=self.Device(self.root)
    def tearDown(self):self.tmp.cleanup()
    def put(self,name,val):p=self.root/name.lstrip('/');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(str(val))
    def test_cpp_policy(self):subprocess.run([str(self.bin)],check=True)
    def test_watchdog_path_socket(self):
        path=str(Path(self.tmp.name)/'notify.sock');s=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        with s:
            s.bind(path);s.settimeout(1);subprocess.run([str(self.bin),path],check=True);self.assertEqual(s.recv(128),b'WATCHDOG=1')
    def test_watchdog_abstract_socket(self):
        name='spyder-test-'+str(os.getpid());s=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        with s:
            s.bind('\0'+name);s.settimeout(1);subprocess.run([str(self.bin),'@'+name],check=True);self.assertEqual(s.recv(128),b'WATCHDOG=1')
    def test_light_skips_proc(self):
        for i in range(1,129):self.put(f'proc/{i}/status',f'Name: test\nVmRSS: {i} kB\n')
        with patch.object(self.d,'read',wraps=self.d.read) as r:
            light=self.d.snapshot(False,False);self.assertFalse(light['processes_sampled']);self.assertEqual(light['processes'],[]);self.assertFalse(any('/status' in str(c) and 'proc/' in str(c) for c in r.call_args_list))
        with patch.object(self.d,'read',wraps=self.d.read) as r:
            full=self.d.snapshot(False,True);self.assertTrue(full['processes_sampled']);self.assertEqual(len(full['processes']),12);self.assertEqual(full['processes'][0]['pid'],128);self.assertEqual(sum('/status' in str(c) and 'proc/' in str(c) for c in r.call_args_list),128)
    def test_missing(self):
        p=self.d.snapshot(False,False)['performance'];self.assertEqual(p['pressure'],{'cpu':{},'memory':{},'io':{}});self.assertEqual(p['suspend'],{'success':None,'fail':None});self.assertIsNone(p['sleep_modes'])
    def test_pressure(self):
        self.put('proc/pressure/memory','some avg10=1.25 avg60=0.02 avg300=0.01 total=1234\nfull avg10=0.10 avg60=0.00 avg300=0.00 total=34\n');p=self.d.snapshot(False,False)['performance']['pressure']['memory'];self.assertEqual(p['some']['avg10'],1.25);self.assertEqual(p['full']['total'],34)
    def test_bad_pressure(self):self.assertEqual(self.metrics.pressure('some avg10=nan avg60=-1 avg300=101 total=-4\nxyz avg10=2'),{})
    def test_suspend(self):
        self.put('sys/power/suspend_stats/success',3);self.put('sys/power/suspend_stats/fail',0);self.put('sys/power/mem_sleep','s2idle [deep]');p=self.metrics.snapshot(self.d);self.assertEqual(p['suspend'],{'success':3,'fail':0});self.assertEqual(p['sleep_modes'],'s2idle [deep]')
    def test_negative_suspend(self):self.put('sys/power/suspend_stats/success',-1);self.assertIsNone(self.metrics.snapshot(self.d)['suspend']['success'])
    def test_report_summary(self):
        self.assertEqual(self.report.summarize([{'memory_used_kib':None,'shell':[]}])['shell_rss_peak_kib'],None)
        self.put('proc/100/comm','spyder-shell');self.put('proc/100/status','Name: spyder-shell\nVmRSS: 123 kB\n');self.put('proc/200/comm','other');self.put('proc/200/status','VmRSS: 1000 kB\n');self.put('proc/meminfo','MemTotal: 4096 kB\nMemAvailable: 2048 kB\n');row=self.report.sample(self.d,0);self.assertEqual(row['shell'],[{'pid':100,'rss_kib':123}]);self.assertEqual(self.report.summarize([row])['memory_used_peak_kib'],2048)
    def test_report_invalid_duration(self):
        for d,i in [(0,2),(301,5),(5,1),(5,10)]:
            with self.assertRaises(ValueError):self.report.collect(d,i,self.d)
    def test_cli_light(self):
        p=json.loads(subprocess.check_output([sys.executable,str(self.dest/'device-api/device.py'),'snapshot-light']));self.assertFalse(p['processes_sampled']);self.assertEqual(p['schema'],1)
    def test_staging_guard(self):
        with self.assertRaises(ValueError):stage_module.stage(REPO,self.dest)
        with self.assertRaises(ValueError):stage_module.stage(REPO,REPO/'should-not-exist')
    def test_docker_contract(self):
        s=(OWNER/'Dockerfile').read_text();self.assertIn('stage_performance.py',s);self.assertIn('COPY --from=smoke / /rootfs/',s);self.assertIn('spyder-shell.service.d/performance.conf',s);self.assertIn('cp -a /tmp/foundation/device-api',s)
    def test_gui_integration(self):
        ui=self.dest/'ui';shell=self.dest/'experience/shell';main=(ui/'main.cpp').read_text();self.assertIn('heartbeat.start(heartbeatMs)',main);self.assertIn('smokeCheck.start()',main);self.assertIn('monitor.setMode(samplingMode)',(shell/'FoundationMain.qml').read_text());self.assertIn('section==="Processes"',(shell/'FoundationSystem.qml').read_text());self.assertIn('Performance & reliability',(shell/'FoundationSystem.qml').read_text())
    def test_unit_contract(self):
        s=(self.dest/'spyder-shell-performance.conf').read_text();self.assertIn('WatchdogSec=20s',s);self.assertIn('StartLimitBurst=3',s);self.assertIn('RuntimeDirectoryPreserve=restart',s);self.assertNotIn('MemoryMax=',s)
if __name__=='__main__':unittest.main(verbosity=2)
