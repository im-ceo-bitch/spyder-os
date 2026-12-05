"""Host-side regressions for Native Boot 008; no device access."""
import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path
import build_candidate as c

ROOT = c.REPO
DTB = ROOT/'platform/devices/samsung/starlte/review/rkp-006.dtb.review-only'

class CandidateTests(unittest.TestCase):
    def test_memory_delta_exact(self):
        old=c.parse_dtb(DTB.read_bytes())
        new=c.parse_dtb(c.correct_dtb(DTB.read_bytes()))
        old['/memory@80000000']['reg']=old['/memory@80000000']['reg'].replace(bytes.fromhex('00000000e19000001e700000'),bytes.fromhex('00000000e19000001df00000'))
        self.assertEqual(old,new)
        self.assertEqual(new['/reserved-memory/rkp@af800000']['reg'],bytes.fromhex('00000000af80000002000000'))
    def test_root_opt_in(self):
        default=c.parse_dtb(c.correct_dtb(DTB.read_bytes()))
        self.assertNotIn(b'spyder.root=',default['/chosen']['bootargs'])
        changed=c.parse_dtb(c.correct_dtb(DTB.read_bytes(),'/dev/mmcblk0p1'))
        default['/chosen']['bootargs']=default['/chosen']['bootargs'].rstrip(b'\0')+b' spyder.root=/dev/mmcblk0p1\0'
        self.assertEqual(default,changed)
    def test_bad_device_paths(self):
        for path in ('','/dev/sda','/dev/sda0','/dev/mmcblk0','/dev/mmcblk0p0','/dev/block/bootdevice/by-name/BOOT','/dev/sda1;foo','/dev/../dev/sda1','/dev/sda1 spyder.root=/dev/sdb1','/dev/sda'+'1'*100):
            with self.subTest(path=path), self.assertRaises(ValueError): c.correct_dtb(DTB.read_bytes(),path)
    def test_wrong_dtb(self):
        with self.assertRaises(ValueError): c.correct_dtb(b'wrong')
    def test_missing_property(self):
        with self.assertRaises(ValueError): c.fdt_replace(DTB.read_bytes(),'/chosen','unknown',b'test')
    def test_old_sboot_overlap_rejected(self):
        d=c.correct_dtb(DTB.read_bytes())
        with self.assertRaisesRegex(ValueError,'S-Boot overlap'):
            c.audit_spans({'loader':(0x87000000,0x8a438000)},d,d)
    def test_reserved_rejected(self):
        d=c.correct_dtb(DTB.read_bytes())
        with self.assertRaisesRegex(ValueError,'Stock fixed'):
            c.audit_spans({'loader':(0xaf800000,0xaf801000)},d,d)
    def test_not_in_stock_ram(self):
        d=c.correct_dtb(DTB.read_bytes())
        with self.assertRaisesRegex(ValueError,'Not in stock RAM'):
            c.audit_spans({'loader':(0xbc700000,0xbc900000)},d,d)
    def test_live_overlap(self):
        d=c.correct_dtb(DTB.read_bytes())
        with self.assertRaisesRegex(ValueError,'Live range overlap'):
            c.audit_spans({'loader':(0x85000000,0x85100000),'ramdisk':(0x850ffff0,0x85100010)},d,d)
    def test_new_layout(self):
        d=c.correct_dtb(DTB.read_bytes())
        spans=c.audit_spans({'loader':(0x85000000,0x88439000),'kernel':(0x92000000,0x95470000),'ramdisk':(0x84000000,0x84000c40)},d,d)
        self.assertEqual(set(spans),{'loader','kernel','ramdisk'})
    def test_rootfs_arch_guard(self):
        spec=importlib.util.spec_from_file_location('pack',Path(__file__).parent/'rootfs/package.py')
        pack=importlib.util.module_from_spec(spec); spec.loader.exec_module(pack)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'binary'; h=bytearray(64);h[:7]=b'\x7fELF\x02\x01\x01';struct.pack_into('<H',h,18,62);p.write_bytes(h)
            with self.assertRaises(ValueError): pack.validate_binary(p)
            struct.pack_into('<H',h,18,183);p.write_bytes(h);pack.validate_binary(p)
    def test_hw_probe_empty_tree(self):
        spec=importlib.util.spec_from_file_location('probe',Path(__file__).parent/'rootfs/spyder-hardware-report.py')
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as tmp:
            report=mod.discover(Path(tmp))
        self.assertTrue(all(x['observed_count']==0 and not x['functional_verified'] for x in report['capabilities'].values()))

if __name__=='__main__': unittest.main()
