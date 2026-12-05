import struct
import unittest
from verify_loader_candidate import verify_bounds,verify_literals

class Bounds(unittest.TestCase):
    def setUp(self):
        self.s={'_head':0x1000,'_reloc_start':0x1000,'_reloc_end':0x3000,'_reloc_file_end':0x1800,'_reloc_file_size':0x800,'_start':0x1100,'__bss_start':0x1800}
    def test_valid(self): self.assertEqual(verify_bounds(self.s,0x800)['copy_bytes'],0x800)
    def test_old_overcopy(self):
        self.s['_reloc_file_size']=0x2000
        with self.assertRaises(ValueError): verify_bounds(self.s,0x800)
    def test_truncated(self):
        with self.assertRaises(ValueError): verify_bounds(self.s,0x7ff)
    def test_padding(self):
        with self.assertRaises(ValueError): verify_bounds(self.s,0x801)
    def test_wrong_head(self):
        self.s['_head']+=128
        with self.assertRaises(ValueError): verify_bounds(self.s,0x800)
    def test_literals(self):
        self.s.update(_rel_stack_base=0x1000,_rel_stack_size=0x1008,_linked_start=0x1010)
        section={'.text':{'address':0x1000,'data':struct.pack('<QQQ',0x1000,0x800,0x1100)}}
        verify_literals(section,self.s)
        section['.text']['data']=struct.pack('<QQQ',0x1000,0x2000,0x1100)
        with self.assertRaises(ValueError): verify_literals(section,self.s)
