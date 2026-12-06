import gzip, hashlib, importlib.util, os, shutil, struct, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE/'runtime'));sys.path.insert(0,str(HERE))
import input_boot as i, stage_input as s

def digest_tree(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts}

def fixture(root, trusted=True, direct=True, mt=True, buttons=False):
    d=root/'sys/devices/platform/104b0000.i2c/i2c-10/10-0048';p=d/'input/input0';p.mkdir(parents=True)
    (p/'capabilities').mkdir();(p/'name').write_text('gpio-keys' if buttons else 'S6SY761');(p/'properties').write_text('2' if direct else '0');(p/'capabilities/abs').write_text(hex((1<<53)|(1<<54))[2:] if mt else '0');(p/'capabilities/key').write_text('10000000000000 0' if buttons else '0')
    if trusted:(d/'of_node').mkdir();(d/'of_node/compatible').write_bytes(b'samsung,s6sy761\0')
    e=root/'sys/class/input/event2';e.mkdir(parents=True);(e/'device').symlink_to(p)
    return e

def candidate(access='readable',node='/dev/input/event2',valid=True):return {'kind':'touch','valid_touch':valid,'access':access,'node':node}

class InputTests(unittest.TestCase):
    def test_bitmap(self):self.assertTrue(i.bit('10000000000000 0',116));self.assertFalse(i.bit('bogus',1));self.assertTrue(i.bit('2',1))
    def test_real_of_match(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root);r=i.inspect(root,lambda _: 'readable');self.assertEqual(len(r),1);self.assertTrue(r[0]['valid_touch']);self.assertEqual(i.touch_status(r),'touch-node-openable-events-unverified')
    def test_spoof_name(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root,trusted=False);self.assertEqual(i.inspect(root,lambda _: 'readable'),[])
    def test_wrong_capabilities(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root,direct=False);self.assertEqual(i.touch_status(i.inspect(root,lambda _: 'readable')),'unexpected-capabilities')
    def test_gpio(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root,trusted=False,buttons=True);r=i.inspect(root,lambda _: 'readable');self.assertEqual(r[0]['keys'],[116]);self.assertEqual(r[0]['kind'],'buttons')
    def test_linuxfb(self):
        env,mode=i.select_profile({},[candidate()],'linuxfb');self.assertEqual(mode,'evdev');self.assertEqual(env['QT_QPA_FB_NO_LIBINPUT'],'1');self.assertEqual(env['QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS'],'/dev/input/event2')
    def test_eglfs(self):self.assertIn('QT_QPA_EGLFS_NO_LIBINPUT',i.select_profile({},[candidate()],'eglfs')[0])
    def test_ambiguous(self):self.assertEqual(i.select_profile({},[candidate(),candidate(node='/dev/input/event3')],'linuxfb'),({},'auto'))
    def test_permission(self):self.assertEqual(i.select_profile({},[candidate('EACCES')],'linuxfb'),({},'auto'));self.assertEqual(i.touch_status([candidate('EACCES')]),'touch-node-not-readable')
    def test_invalid_path(self):self.assertEqual(i.select_profile({},[candidate(node='/dev/input/event2:rotate=90')],'linuxfb'),({},'auto'))
    def test_override(self):
        env={'QT_QPA_EVDEV_TOUCHSCREEN_PARAMETERS':'/dev/input/event9'};self.assertEqual(i.select_profile(env,[candidate()],'linuxfb'),(env,'administrator'))
    def test_libinput(self):
        env={'SPYDER_INPUT_MODE':'libinput'};self.assertEqual(i.select_profile(env,[candidate()],'linuxfb'),(env,'auto'))
    def test_no_node(self):self.assertEqual(i.touch_status([]),'no-touch-event-node');self.assertEqual(i.select_profile({},[],'linuxfb'),({},'auto'))
    def test_nonchar(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'event0';p.touch();self.assertEqual(i.can_open(p),'not-character-device')
    def test_framebuffer(self):
        v=bytearray(160);f=bytearray(80);struct.pack_into('=8I',v,0,1440,2960,1440,2960,0,0,32,0)
        for off,pos in [(32,16),(44,8),(56,0)]:struct.pack_into('=3I',v,off,pos,8,0)
        struct.pack_into('=2I',f,24,1440*2960*4,0);struct.pack_into('=I',f,36,2);struct.pack_into('=I',f,48,5760)
        self.assertEqual(i.geometry(v,f),17049600);struct.pack_into('=I',f,48,5800)
        with self.assertRaises(ValueError):i.geometry(v,f)
    def test_asset(self):
        a=HERE/'runtime/splash.bgra.gz';i.validate_asset(a,17049600)
        with self.assertRaises(ValueError):i.validate_asset(a,1)
        with self.assertRaises(ValueError):i.validate_asset(a,17049601)
    def test_truncated_asset(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'bad.gz';p.write_bytes((HERE/'runtime/splash.bgra.gz').read_bytes()[:-8]);
            with self.assertRaises(EOFError):i.validate_asset(p,17049600)
    def test_stage(self):
        repo=Path(os.environ['SPYDER_REPO']);before=digest_tree(repo)
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'out';s.stage(repo,d);launch=d/'launch-shell.sh';subprocess.run(['sh','-n',str(launch)],check=True)
            self.assertEqual(launch.read_text().count('input_boot.py launch'),2)
            self.assertIn('QT_SCALE_FACTOR="${QT_SCALE_FACTOR:-3.5}"',launch.read_text());self.assertIn('Powered by Spyder OS',(d/'experience/shell/FoundationMain.qml').read_text());self.assertEqual(len(list((d/'experience/icons').glob('*.png'))),28)
            docker=s.dockerfile(repo/'core/performance-012/Dockerfile');self.assertIn('stage_input.py /src',docker);self.assertIn('FROM runtime AS smoke',docker);self.assertIn('spyder-input-report.timer',docker);self.assertIn(' --self-test ',docker)
        self.assertEqual(before,digest_tree(repo))
if __name__=='__main__':unittest.main(verbosity=2)
