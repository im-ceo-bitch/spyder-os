import unittest
from install_preflight import assess
class GateTests(unittest.TestCase):
    def test_current(self):
        a=assess({'model':'SM-G960F','device':'starlte','flash_locked':'1','partition_sizes_bytes':{}})
        self.assertIn('partition_sizes_missing',a['blockers']); self.assertIn('bootloader_not_confirmed_unlocked',a['blockers']); self.assertFalse(a['flash_allowed'])
    def test_other_model(self): self.assertIn('target_mismatch',assess({'model':'SM-G965F'})['blockers'])
    def test_size(self):
        a=assess({'model':'SM-G960F','device':'starlte','flash_locked':'0','partition_sizes_bytes':dict.fromkeys(('BOOT','RECOVERY','DTB','DTBO'),10)}, {'bytes':11})
        self.assertIn('candidate_exceeds_reported_boot_size',a['blockers']); self.assertFalse(a['flash_allowed'])
    def test_never_pass(self):
        a=assess({'model':'SM-G960F','device':'starlte','flash_locked':'0','partition_sizes_bytes':dict.fromkeys(('BOOT','RECOVERY','DTB','DTBO'),100),'flash_allowed':True},{'bytes':50})
        self.assertEqual(a['status'],'NO_GO'); self.assertFalse(a['flash_allowed'])
if __name__=='__main__': unittest.main()
