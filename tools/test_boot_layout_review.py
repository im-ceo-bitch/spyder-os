import unittest
import struct
from boot_layout_review import regions, overlaps, assess

def cells(*v): return struct.pack('>'+'I'*len(v),*v)
class LayoutTests(unittest.TestCase):
    def test_reg(self): self.assertEqual(regions(cells(0,0x1000,0x100),2,1),[(0x1000,0x1100)])
    def test_malformed(self):
        with self.assertRaises(ValueError): regions(b'bad',2,1)
    def test_zero(self):
        with self.assertRaises(ValueError): regions(cells(0,0,0),2,1)
    def test_boundary(self): self.assertFalse(overlaps((1,3),(3,4)))
    def test_overlap(self): self.assertTrue(overlaps((1,4),(3,5)))
    def test_map(self):
        c={'#address-cells':cells(2),'#size-cells':cells(1)}
        n={'/':c,'/reserved-memory':c,'/memory@0':{'device_type':b'memory\0','reg':cells(0,0,1000)},'/reserved-memory/test':{'reg':cells(0,100,20)}}
        r=assess(n,90,30);self.assertTrue(r['inside_single_ram_bank']);self.assertEqual(len(r['reserved_intersections']),1);self.assertFalse(r['flash_allowed'])
        self.assertFalse(assess(n,990,30)['inside_single_ram_bank'])
