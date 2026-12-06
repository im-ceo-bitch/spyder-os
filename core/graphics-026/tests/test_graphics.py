import importlib.util,os,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'runtime'))
import profile as p
import report as r
sys.path.insert(0,str(HERE))
import stage_graphics as st
class Profile(unittest.TestCase):
    def test_s9_modes(self):
        for mode,n in [((1440,2960),4),((1080,2220),3),((720,1480),2)]:
            self.assertEqual(p.scale(mode,'linuxfb'),n)
            self.assertEqual(tuple(x/n for x in mode),(360,740))
            self.assertAlmostEqual(mode[0]/p.scale(mode,'eglfs'),411,delta=1)
    def test_unknown_mode_fallback(self):self.assertEqual(p.scale(None,'linuxfb'),4)
    def test_override(self):self.assertEqual(p.scale(None,'linuxfb','3.5'),3.5)
    def test_bad_override(self):
        for x in ['','0','5','NaN','inf','-1','3; touch x','1e2']:
            with self.assertRaises(ValueError):p.scale(None,'linuxfb',x)
    def test_bad_renderer(self):
        with self.assertRaises(ValueError):p.scale(None,'wrong')
    def test_detect_actual_mode_not_virtual(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); f=root/'sys/class/graphics/fb0';f.mkdir(parents=True);(f/'virtual_size').write_text('1440,5920');self.assertIsNone(p.mode(root));(f/'mode').write_text('U:1080x2220p-60');self.assertEqual(p.mode(root),(1080,2220))
    def test_gpu_preflight(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);d=root/'dev/dri';d.mkdir(parents=True);c=root/'sys/class/drm/card0-DSI-1';c.mkdir(parents=True);(d/'card0').touch();(c/'status').write_text('connected');(c/'modes').write_text('1440x2960');probe=lambda f:f.is_file()
            self.assertFalse(p.gpu_ready(root,probe));(d/'renderD128').touch();self.assertTrue(p.gpu_ready(root,probe));(c/'status').write_text('disconnected');self.assertFalse(p.gpu_ready(root,probe));(c/'status').write_text('connected');(c/'modes').write_text('');self.assertFalse(p.gpu_ready(root,probe))
    def test_gpu_no_nodes(self):
        with tempfile.TemporaryDirectory() as t:self.assertFalse(p.gpu_ready(Path(t)))
class Report(unittest.TestCase):
    def test_real_host(self):
        d=r.report(os.getpid());self.assertGreater(d['memory_kib']['MemTotal'],0);self.assertFalse(d['physical_fps_verified'])
    def test_missing(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):r.report(1,Path(t))
    def test_pss_and_system_separate(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);proc=root/'proc';d=proc/'1';d.mkdir(parents=True);(proc/'meminfo').write_text('MemTotal: 1000 kB\nMemAvailable: 600 kB\n');(d/'smaps_rollup').write_text('Pss: 50 kB\nRss: 100 kB\n');out=r.report(1,root);self.assertEqual(out['estimated_system_used_kib'],400);self.assertEqual(out['shell_memory_kib']['Pss'],50)
    def test_rss_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);d=root/'proc/1';d.mkdir(parents=True);(d/'status').write_text('VmRSS: 50 kB\n');self.assertEqual(r.report(1,root)['shell_memory_kib'],{'VmRSS':50})
class Integration(unittest.TestCase):
    def test_exact_replace(self):
        with self.assertRaises(ValueError):st.once('aa','a','b')
    @unittest.skipUnless(os.environ.get('SPYDER_REPO'),'repo fixture not set')
    def test_staging(self):
        repo=Path(os.environ['SPYDER_REPO']);
        with tempfile.TemporaryDirectory() as t:
            out=st.stage(repo,Path(t)/'out');launch=out/'launch-shell.sh';subprocess.run(['sh','-n',str(launch)],check=True);s=launch.read_text();self.assertIn('check-gpu',s);self.assertIn('input-025/input_boot.py',s);self.assertIn('QT_QPA_FB_FORCE_FULLSCREEN=1',s)
            main=(out/'experience/shell/FoundationMain.qml').read_text();self.assertIn('spyderDeviceFullscreen ? Window.FullScreen : Window.Windowed',main);self.assertIn('visible: win.appRoute === "" || appMotion.active',main)
            self.assertIn('SPYDER026:RENDERER',(out/'ui/main.cpp').read_text());self.assertTrue((out/'graphics-026/report.py').is_file());self.assertTrue((out/'input-025/splash.bgra.gz').is_file());self.assertEqual(len(list((out/'experience/icons').glob('*.png'))),28)
            self.assertIn('stage_graphics.py',st.dockerfile(repo/'platform/devices/samsung/starlte/input-025/Dockerfile'))
            with self.assertRaises(ValueError):st.stage(repo,out)
if __name__=='__main__':unittest.main()
