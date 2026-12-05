import struct
import unittest
from pit_review import parse

def sample(names):
    out = struct.pack('<II',0x12349876,len(names))+bytes(20)
    for i,n in enumerate(names):
        out += struct.pack('<9I',0,2,i,0,0,128,1024,0,0)+n.encode().ljust(32,b'\0')+bytes(64)
    return out

class TestPit(unittest.TestCase):
    def test_valid(self):
        r=parse(sample(['BOOT','RECOVERY','DTB','DTBO']))
        self.assertFalse(r['missing']); self.assertFalse(r['ambiguous']); self.assertFalse(r['flash_allowed'])
        self.assertEqual(r['partitions']['BOOT'][0]['block_count_raw'],1024)
        self.assertIsNone(r['partition_sizes_bytes']['BOOT'])
    def test_duplicate(self):
        self.assertEqual(parse(sample(['BOOT','BOOT']))['ambiguous'],['BOOT'])
    def test_missing(self):
        self.assertIn('RECOVERY',parse(sample(['BOOT']))['missing'])
    def test_bad_magic(self):
        with self.assertRaises(ValueError): parse(b'BAD!'+sample(['BOOT'])[4:])
    def test_truncated(self):
        with self.assertRaises(ValueError): parse(sample(['BOOT'])[:-1])
    def test_padding(self):
        self.assertEqual(parse(sample(['BOOT'])+bytes(100))['entry_count'],1)
    def test_bad_trailer(self):
        with self.assertRaises(ValueError): parse(sample(['BOOT'])+b'!')
    def test_bad_name(self):
        with self.assertRaises(ValueError): parse(sample(['BO/OT']))
