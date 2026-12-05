import importlib.util
import pathlib
import shutil
import tempfile
import unittest
import sys
from copy import deepcopy
HERE=pathlib.Path(__file__).resolve().parents[1]
REPO=HERE.parents[1]
sys.path.insert(0,str(HERE/'tools'))
import graphics_profile as g
import frame_metrics as f
import stage_experience as s

class Profiles(unittest.TestCase):
    def setUp(self):
        self.report={'fb0_accessible':True,'cards':[{'name':'card0','connectors':[{'status':'connected','modes':['1440x2960']}]}],'render_nodes':['renderD128']}
    def test_linuxfb(self):
        env,args=g.select('linuxfb',self.report,{'QT_QPA_FB_DRM':'1','QSG_RHI_BACKEND':'vulkan','HOME':'/run/spyder-shell'});self.assertEqual(env['QT_QUICK_BACKEND'],'software');self.assertNotIn('QT_QPA_FB_DRM',env);self.assertEqual(args,['--spyder-opaque-effects']);self.assertEqual(env['HOME'],'/run/spyder-shell')
    def test_drm_software(self):
        env,args=g.select('drm-software',self.report);self.assertEqual(env['QT_QPA_FB_DRM'],'1');self.assertEqual(env['QT_QUICK_BACKEND'],'software');self.assertTrue(args)
    def test_eglfs(self):
        env,args=g.select('eglfs',self.report,{'QT_QUICK_BACKEND':'software','LIBGL_ALWAYS_SOFTWARE':'1'});self.assertNotIn('QT_QUICK_BACKEND',env);self.assertNotIn('LIBGL_ALWAYS_SOFTWARE',env);self.assertEqual(env['QSG_RHI_BACKEND'],'opengl');self.assertFalse(args)
    def test_missing_render(self):
        self.report['render_nodes']=[]
        with self.assertRaises(ValueError):g.select('eglfs',self.report)
    def test_disconnected(self):
        self.report['cards'][0]['connectors'][0]['status']='disconnected'
        for p in ('eglfs','drm-software'):
            with self.assertRaises(ValueError):g.select(p,self.report)
    def test_missing_fb(self):
        self.report['fb0_accessible']=False
        with self.assertRaises(ValueError):g.select('linuxfb',self.report)
    def test_invalid_profile(self):
        with self.assertRaises(ValueError):g.select('auto',self.report)
    def test_discovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            for p,v in [('dev/dri/card0',''),('dev/dri/renderD128',''),('dev/dri/cardbad',''),('sys/class/drm/card0-DSI-1/status','connected'),('sys/class/drm/card0-DSI-1/modes','1440x2960\n'),('dev/input/event0','')]:
                path=root/p;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(v)
            r=g.discover(root,lambda p:p.is_file());self.assertEqual(len(r['cards']),1);self.assertEqual(r['render_nodes'],['renderD128']);self.assertEqual(r['input_nodes'],['event0']);self.assertFalse(r['functional_verified']);self.assertFalse(r['fb0_accessible']);g.select('eglfs',r)

class Frames(unittest.TestCase):
    def setUp(self):self.r={'schema':1,'source':'qt-frame-swapped','workload':'system-card-motion-v1','overflow':False,'duration_ns':60_000_000_000,'timestamps_ns':[round(i*1e9/60) for i in range(1,3601)]}
    def test_nominal(self):
        a=f.analyze(self.r);self.assertTrue(a['proxy_target_met']);self.assertEqual(a['estimated_missed_refreshes'],0);self.assertFalse(a['release_evidence']);self.assertAlmostEqual(a['p95_ms'],16.666667,places=5)
    def test_missed(self):
        self.r['timestamps_ns']=self.r['timestamps_ns'][::2];a=f.analyze(self.r);self.assertFalse(a['proxy_target_met']);self.assertGreater(a['estimated_missed_fraction'],.4)
    def test_stall(self):
        del self.r['timestamps_ns'][200:210];self.assertFalse(f.analyze(self.r)['proxy_target_met'])
    def test_invalid(self):
        for key,value in [('overflow',True),('duration_ns',1),('timestamps_ns',[1,1]),('timestamps_ns',[False,2]),('source','other')]:
            r=deepcopy(self.r);r[key]=value
            with self.assertRaises(ValueError):f.analyze(r)
    def test_impossible_rate(self):
        self.r['timestamps_ns']=[round(i*1e9/120) for i in range(1,7201)];self.assertFalse(f.analyze(self.r)['proxy_target_met'])

class Integration(unittest.TestCase):
    def test_stage(self):
        with tempfile.TemporaryDirectory() as d:
            dest=pathlib.Path(d)/'staged';original=(REPO/'experience/components/GlassOverlay.qml').read_bytes();s.stage(REPO,dest);self.assertEqual((REPO/'experience/components/GlassOverlay.qml').read_bytes(),original);self.assertIn('CoreMotion.MotionDriver',(dest/'components/GlassOverlay.qml').read_text());self.assertIn('--spyder-opaque-effects',(dest/'shell/SystemExperience003.qml').read_text());self.assertTrue((dest/'core-motion/qmldir').is_file())
            with self.assertRaises(ValueError):s.stage(REPO,dest)
    def test_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)/'repo';shutil.copytree(REPO/'experience',root/'experience');p=root/'experience/components/GlassOverlay.qml';p.write_text(p.read_text()+'\n// changed upstream');dest=pathlib.Path(d)/'staged'
            with self.assertRaises(ValueError):s.stage(root,dest)
            self.assertFalse(dest.exists())
    def test_inside_repo(self):
        with self.assertRaises(ValueError):s.stage(REPO,REPO/'unsafe-stage')
if __name__=='__main__':unittest.main()
