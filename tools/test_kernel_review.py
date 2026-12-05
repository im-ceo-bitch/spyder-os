import gzip
import importlib.util
from pathlib import Path
import struct
import unittest
from review_kernel import find_embedded, read_cpio, parse_dtb
from test_early import fixture, early

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('run_early',ROOT/'boot/virt/run-early.py')
runner=importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)

class ReviewTests(unittest.TestCase):
    def test_exact_embedded(self):
        raw=gzip.decompress(early.archive(fixture()))
        blob=gzip.compress(raw,mtime=3)
        self.assertEqual(find_embedded(b'kernel'+blob+b'tail',raw),6)
    def test_embedded_absent(self):
        with self.assertRaises(ValueError): find_embedded(gzip.compress(b'wrong'),b'right')
    def test_duplicate(self):
        blob=gzip.compress(b'test')
        with self.assertRaises(ValueError): find_embedded(blob+blob,b'test')
    def test_cpio(self):
        blob=early.archive(fixture()); raw,init=read_cpio(blob)
        self.assertEqual(init,fixture()); self.assertEqual(raw,gzip.decompress(blob))
    def test_cpio_extra_stream(self):
        with self.assertRaises(ValueError): read_cpio(early.archive(fixture())+gzip.compress(b'x'))
    def test_dtb_invalid(self):
        with self.assertRaises(ValueError): parse_dtb(b'\0'*40)
    def test_dtb_minimal(self):
        st=struct.pack('>I',1)+b'\0'*4+struct.pack('>II',2,9)
        header=struct.pack('>10I',0xd00dfeed,56+len(st),56,56+len(st),40,17,16,0,0,len(st))
        self.assertEqual(parse_dtb(header+b'\0'*16+st),{'/':{}})
    def test_dtb_missing_end(self):
        st=struct.pack('>I',1)+b'\0'*4+struct.pack('>I',2)
        header=struct.pack('>10I',0xd00dfeed,56+len(st),56,56+len(st),40,17,16,0,0,len(st))
        with self.assertRaises(ValueError): parse_dtb(header+b'\0'*16+st)
    def test_embedded_boot_has_no_external_initrd(self):
        cmd=runner.args('qemu',Path('Image'),None)
        self.assertNotIn('-initrd',cmd); self.assertNotIn('-dtb',cmd); self.assertNotIn('-drive',cmd)
        self.assertEqual(cmd[cmd.index('-nic')+1],'none')
        self.assertIn('-initrd',runner.args('qemu',Path('Image'),Path('ramdisk')))
