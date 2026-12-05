import gzip
import struct
import unittest
from starlte_boot_container import (EMPTY_GZIP, HEADER_SIZE, PAGE, TEXT, TRAILER, elf_layout,
    legacy_id, pack, parse_container, verify_loader)


def ref_fixture():
    h=bytearray(HEADER_SIZE); h[:8]=b'ANDROID!'
    struct.pack_into('<I',h,36,PAGE)
    h[64:74]=b'oldcmdline'; h[608:614]=b'extra!'
    return {'header':bytes(h),'dt':b'TEST TABLE'}


def elf_fixture():
    # Synthetic tiny AArch64 ELF metadata; not executable and not a boot image.
    image=b'kernel bytes'; dt=b'device tree bytes'
    values=[('.text',1,6,TEXT,b'TEXT'),('.kernel',1,2,TEXT+0x1000,image),
            ('.dtb',1,2,TEXT+0x2000,dt),('.ramdisk',1,2,TEXT+0x3000,EMPTY_GZIP),
            ('.stack',8,3,TEXT+0x4000,0x1000)]
    end=TEXT+0x5000
    syms={'_head':TEXT,'_reloc_start':TEXT,'_reloc_end':end,'_reloc_size':end-TEXT,
          '_stack_end':end,'kernel':TEXT+0x1000,'kernel_size':len(image),
          'dtb':TEXT+0x2000,'ramdisk':TEXT+0x3000,'ramdisk_size':len(EMPTY_GZIP)}
    names=b'\0'; strtab=b'\0'; symtab=bytes(24)
    for s,v in syms.items():
        off=len(strtab); strtab+=s.encode()+b'\0'; symtab+=struct.pack('<IBBHQQ',off,0x10,0,0xfff1,v,0)
    values += [('.strtab',3,0,0,strtab),('.symtab',2,0,0,symtab),('.shstrtab',3,0,0,None)]
    for n,*_ in values: names+=n.encode()+b'\0'
    values[-1]=('.shstrtab',3,0,0,names)
    data=bytearray(64); rows=[bytes(64)]
    flat=bytearray(0x3000+len(EMPTY_GZIP))
    for n,kind,flags,addr,payload in values:
        off=len(data); size=payload if kind==8 else len(payload)
        if kind!=8: data+=payload
        rows.append(struct.pack('<IIQQQQIIQQ',names.index(n.encode()+b'\0'),kind,flags,addr,off,size,6 if kind==2 else 0,1 if kind==2 else 0,1,24 if kind==2 else 0))
        if flags&2 and kind!=8: flat[addr-TEXT:addr-TEXT+size]=payload
    shoff=len(data); data+=b''.join(rows)
    data[:16]=b'\x7fELF\x02\x01\x01'+bytes(9)
    struct.pack_into('<HHIQQQIHHHHHH',data,16,2,183,1,TEXT,0,shoff,0,64,0,0,64,len(rows),len(rows)-1)
    return bytes(data),bytes(flat),image,dt


class BootContainerTests(unittest.TestCase):
    def test_empty_ramdisk(self):
        self.assertEqual(len(EMPTY_GZIP),20);self.assertEqual(gzip.decompress(EMPTY_GZIP),b'')
    def test_roundtrip(self):
        p=pack(ref_fixture(),b'loader'); r=parse_container(p)
        self.assertEqual(r['kernel'],b'loader');self.assertEqual(r['dt'],b'TEST TABLE');self.assertEqual(r['ramdisk'],EMPTY_GZIP)
        self.assertEqual(r['header'][64:576].rstrip(b'\0'),b'console=tty0');self.assertEqual(r['header'][608:1632],bytes(1024))
        self.assertTrue(p.endswith(TRAILER));self.assertEqual(len(p)%PAGE,len(TRAILER))
    def test_modified_payload(self):
        p=bytearray(pack(ref_fixture(),b'loader'));p[PAGE]^=1
        with self.assertRaisesRegex(ValueError,'ID mismatch'): parse_container(p)
    def test_truncated(self):
        with self.assertRaises(ValueError):parse_container(pack(ref_fixture(),b'loader')[:-1])
    def test_padding(self):
        p=bytearray(pack(ref_fixture(),b'loader'));p[PAGE+6]=1
        with self.assertRaisesRegex(ValueError,'padding'):parse_container(p)
    def test_bad_pagesize(self):
        p=bytearray(pack(ref_fixture(),b'loader'));struct.pack_into('<I',p,36,4096)
        with self.assertRaises(ValueError):parse_container(p)
    def test_empty_loader(self):
        with self.assertRaises(ValueError):pack(ref_fixture(),b'')
    def test_elf_positive(self):
        elf,raw,image,dt=elf_fixture();size,sections=verify_loader(elf,raw,image,dt)
        self.assertEqual(size,0x5000);self.assertEqual(sections['.kernel']['bytes'],len(image))
    def test_elf_wrong_payload(self):
        elf,raw,image,dt=elf_fixture()
        with self.assertRaisesRegex(ValueError,'Embedded payload mismatch'):verify_loader(elf,raw,image+b'x',dt)
    def test_elf_wrong_binary(self):
        elf,raw,image,dt=elf_fixture()
        with self.assertRaisesRegex(ValueError,'Flat loader / ELF mismatch'):verify_loader(elf,b'X'+raw[1:],image,dt)
    def test_elf_bad_machine(self):
        elf,*_=elf_fixture();elf=bytearray(elf);struct.pack_into('<H',elf,18,62)
        with self.assertRaises(ValueError):elf_layout(elf)
    def test_elf_extra_bytes(self):
        elf,raw,image,dt=elf_fixture()
        with self.assertRaisesRegex(ValueError,'flat binary size'):verify_loader(elf,raw+b'\0',image,dt)
