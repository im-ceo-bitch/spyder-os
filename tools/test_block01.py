import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import block01_bundle as bundle
import bsp_candidate as bsp
from test_early import fixture, early
BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('run_early',BASE/'boot/virt/run-early.py')
vm=importlib.util.module_from_spec(spec); spec.loader.exec_module(vm)

class Integrated(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.c=self.root/'candidate'; self.c.mkdir()
        for name in ('Image','starlte.dtb'): (self.c/name).write_bytes(b'fixture')
        (self.c/'kernel.config').write_text('CONFIG_INITRAMFS_SOURCE="/tmp/out/early/initramfs.cpio"\n')
        (self.c/'initramfs.cpio.gz').write_bytes(early.archive(fixture()))
        self.config=self.root/'reviewed.config'; self.config.write_text('reviewed test fixture')
        self.update_bsp()
    def update_bsp(self):
        (self.c/'bsp-manifest.json').write_text(json.dumps({'schema':1,'target':'SM-G960F/starlte','kernel_commit':'a'*40,'flash_allowed':False,'files':{n:bsp.digest(self.c/n) for n in bundle.FILES[:3]}}))
    def create(self): return bundle.create(self.c,self.config,'fixture compiler')
    def test_create_verify(self):
        self.assertEqual(self.create(),bundle.verify(self.c)); self.assertFalse(bundle.verify(self.c)['physical_boot_verified'])
    def test_tamper_image(self):
        self.create(); (self.c/'Image').write_bytes(b'changed')
        with self.assertRaises(ValueError): bundle.verify(self.c)
    def test_tamper_archive(self):
        self.create(); (self.c/'initramfs.cpio.gz').write_bytes(early.archive(fixture())+b'junk')
        with self.assertRaises(ValueError): bundle.verify(self.c)
    def test_wrong_target(self):
        m=json.loads((self.c/'bsp-manifest.json').read_text()); m['target']='SM-G965F/star2lte'; (self.c/'bsp-manifest.json').write_text(json.dumps(m))
        with self.assertRaises(ValueError): self.create()
    def test_missing_source(self):
        (self.c/'kernel.config').write_text('CONFIG_INITRAMFS_SOURCE=""\n'); self.update_bsp()
        with self.assertRaises(ValueError): self.create()
    def test_bad_archive(self):
        (self.c/'initramfs.cpio.gz').write_bytes(gzip.compress(b'invalid'))
        with self.assertRaises(ValueError): self.create()
    def test_symlink(self):
        (self.c/'Image').unlink(); (self.c/'Image').symlink_to(self.config)
        with self.assertRaises(ValueError): self.create()
    def test_existing_manifest(self):
        self.create()
        with self.assertRaises(FileExistsError): self.create()
    def test_no_flash_flag(self):
        self.create(); p=self.c/'integrated-manifest.json'; m=json.loads(p.read_text()); m['flash_allowed']=True; p.write_text(json.dumps(m))
        with self.assertRaises(ValueError): bundle.verify(self.c)

class VM(unittest.TestCase):
    def log(self,markers=None): return b'\n'.join(vm.MARKERS if markers is None else markers)+b'\n'
    def test_markers(self): self.assertTrue(vm.completed(self.log()))
    def test_incomplete(self): self.assertFalse(vm.completed(self.log(vm.MARKERS[:-1])))
    def test_bad_order(self): self.assertFalse(vm.completed(self.log(list(reversed(vm.MARKERS)))))
    def test_failure(self): self.assertFalse(vm.completed(self.log()+b'SPYDER_EARLY:SYS_FAIL\n'))
    def test_partial_line(self): self.assertFalse(vm.completed(self.log()[:-1]))
    def test_no_disks_or_network(self):
        a=vm.args('qemu',Path('Image'),Path('initrd')); self.assertNotIn('-drive',a); self.assertNotIn('-device',a); self.assertEqual(a[a.index('-nic')+1],'none')
    @unittest.skipUnless(shutil.which('bash'),'bash missing')
    def test_build_shell_syntax(self): subprocess.run(['bash','-n',str(BASE/'boot/starlte/build-integrated.sh')],check=True)
    @unittest.skipUnless(shutil.which('bash'),'bash missing')
    def test_build_requires_args(self): self.assertEqual(subprocess.run(['bash',str(BASE/'boot/starlte/build-integrated.sh')],capture_output=True).returncode,2)
if __name__=='__main__': unittest.main()
