import unittest
from unittest.mock import patch
from bsp_boot_evidence import evidence, MARKERS
from collect_boot_layout import collect

class TestBootEvidence(unittest.TestCase):
    def log(self):
        return '[ 0.0] Machine model: linux,dummy-virt\n[ 1.0] Run /init as init process\n'+'\n'.join('SPYDER_EARLY:'+m for m in MARKERS)+'\n'
    def test_success(self): self.assertEqual(evidence(self.log().replace('\n','\r\n'))['runtime_markers'],MARKERS)
    def test_missing(self):
        with self.assertRaises(ValueError): evidence(self.log().replace('SPYDER_EARLY:SYS_OK\n',''))
    def test_panic(self):
        with self.assertRaises(ValueError): evidence(self.log()+'Kernel panic - not syncing\n')
    def test_wrong_machine(self):
        with self.assertRaises(ValueError): evidence(self.log().replace('linux,dummy-virt','Samsung'))
    def test_collect_denied(self):
        def fake(adb,*args):
            return {('get-state',):b'device',('shell','getprop','ro.product.model'):b'SM-G960F',('shell','getprop','ro.product.device'):b'starlte'}.get(args)
        with patch('collect_boot_layout.query',side_effect=fake): result=collect('adb')
        self.assertIsNone(result['device_tree_layout']);self.assertIsNone(result['partition_sizes_bytes']['BOOT']);self.assertFalse(result['flash_allowed'])
    def test_wrong_device(self):
        with patch('collect_boot_layout.query',return_value=b'device'):
            with self.assertRaises(ValueError): collect('adb')
