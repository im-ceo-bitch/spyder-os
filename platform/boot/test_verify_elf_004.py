import struct, unittest
from verify_elf_004 import validate

def fixture():
    base=0x87000000; names=b'\0.text\0.kernel\0.dtb\0.bss\0.stack\0.shstrtab\0'
    payload=b'CODEKERNDTB!'; elf=bytearray(1024)
    struct.pack_into('<16sHHIQQQIHHHHHH',elf,0,b'\x7fELF\x02\x01\x01'+bytes(9),2,183,1,base,64,512,0,64,56,1,64,7,6)
    struct.pack_into('<IIQQQQQQ',elf,64,1,5,128,base,base,len(payload),len(payload)+64,4)
    elf[128:140]=payload; elf[256:256+len(names)]=names
    rows=[(0,0,0,0,0,0,0,0,0,0)]
    for name,t,flags,addr,offset,size in [('.text',1,6,base,128,4),('.kernel',1,2,base+4,132,4),('.dtb',1,2,base+8,136,4),('.bss',8,3,base+12,140,32),('.stack',8,3,base+44,140,32),('.shstrtab',3,0,0,256,len(names))]:
        rows.append((names.index(name.encode()),t,flags,addr,offset,size,0,0,1,0))
    for i,row in enumerate(rows): struct.pack_into('<IIQQQQIIQQ',elf,512+i*64,*row)
    return bytes(elf),payload,b'KERN',b'DTB!'

class Tests(unittest.TestCase):
    def test_valid(self): self.assertTrue(validate(*fixture())['all_allocated_file_sections_match'])
    def test_rwx(self):
        e,r,k,d=fixture(); e=bytearray(e); struct.pack_into('<I',e,68,7)
        with self.assertRaises(ValueError): validate(e,r,k,d)
    def test_bad_raw(self):
        e,r,k,d=fixture()
        with self.assertRaises(ValueError): validate(e,b'X'+r[1:],k,d)
    def test_wrong_kernel(self):
        e,r,k,d=fixture()
        with self.assertRaises(ValueError): validate(e,r,b'XXXX',d)
    def test_stack_loaded(self):
        e,r,k,d=fixture(); e=bytearray(e); struct.pack_into('<I',e,512+5*64+4,1)
        with self.assertRaises(ValueError): validate(e,r,k,d)
    def test_truncated(self):
        e,r,k,d=fixture()
        with self.assertRaises(ValueError): validate(e[:80],r,k,d)
    def test_tail(self):
        e,r,k,d=fixture()
        with self.assertRaises(ValueError): validate(e,r+b'\0',k,d)
if __name__=='__main__': unittest.main()
