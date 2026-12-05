import unittest
from relocation_audit import inspect

# Synthetic layout: file 0x1000, mapped 0x2000, start +0x80.
FIXTURE = '''Machine: AArch64
 LOAD 0x1000 0x87000000 0x87000000 0x1000 0x2000 RWE 0x1000
'''+ '\n'.join(f'{i}: {val:016x} 0 NOTYPE GLOBAL DEFAULT ABS {name}' for i,(name,val) in enumerate({
'_head':0x87000000,'_start':0x87000080,'_reloc_start':0x87000000,'_reloc_end':0x87002000,
'_reloc_size':0x2000,'__bss_start':0x87001000,'__bss_end':0x87001800,'_stack_end':0x87002000}.items()))

class TestRelocation(unittest.TestCase):
    def test_exact_overrun(self):
        r = inspect(FIXTURE)
        self.assertEqual(r['bytes_past_file_end'],0x1080)
        self.assertEqual(r['bytes_past_memory_end'],0x80)
        self.assertEqual(r['candidate_initialized_copy_from_head_bytes'],0x1000)
        self.assertFalse(r['flash_allowed'])
    def test_wrong_arch(self):
        with self.assertRaises(ValueError): inspect(FIXTURE.replace('AArch64','X86-64'))
    def test_missing_symbol(self):
        with self.assertRaises(ValueError): inspect(FIXTURE.replace('_stack_end','wrong'))
    def test_wrong_size(self):
        with self.assertRaises(ValueError): inspect(FIXTURE.replace('0000000000002000','0000000000002010'))
    def test_duplicate_conflict(self):
        with self.assertRaises(ValueError): inspect(FIXTURE+'\n99: 0000000087000010 0 NOTYPE GLOBAL DEFAULT ABS _head')
    def test_multiple_loads(self):
        with self.assertRaises(ValueError): inspect(FIXTURE+'\n LOAD 0x1000 0x87000000 0x87000000 0x1000 0x2000 RWE 0x1000')
