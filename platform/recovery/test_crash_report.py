import tempfile, unittest
from pathlib import Path
from crash_report import summarize,report,MAX_LOG
class CrashTests(unittest.TestCase):
    def test_pass(self):
        b=b'\n'.join(b'SPYDER_EARLY:'+s for s in (b'BEGIN v1',b'PROC_OK',b'SYS_OK',b'DEV_OK',b'PASS',b'HOLD'))
        self.assertEqual(summarize(b)['boot_marker_state'],'early_runtime_pass_marker')
        self.assertEqual(summarize(b+b'\nSPYDER_EARLY:BEGIN v1')['boot_marker_state'],'incomplete_or_unobserved')
    def test_events(self):
        r=summarize(b'Kernel panic - not syncing\nOut of memory:\nwatchdog: BUG: soft lockup\nprivate@example.com')
        self.assertEqual(r['events']['kernel_panic'],1); self.assertEqual(r['events']['out_of_memory'],1); self.assertEqual(r['events']['watchdog_lockup'],1); self.assertNotIn('private',str(r))
    def test_fail(self):
        self.assertEqual(summarize(b'SPYDER_EARLY:BEGIN\nSPYDER_EARLY:PROC_FAIL\nSPYDER_EARLY:FAIL')['boot_marker_state'],'early_runtime_failure_marker')
    def test_order(self):
        self.assertEqual(summarize(b'SPYDER_EARLY:BEGIN\nSPYDER_EARLY:PASS\nSPYDER_EARLY:HOLD')['boot_marker_state'],'incomplete_or_unobserved')
    def test_bound(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'secret.log'; p.write_bytes(b'x'*(MAX_LOG+1))
            with self.assertRaises(ValueError): report([p])
            p.write_bytes(b'foo'); self.assertNotIn('secret.log',str(report([p])))
            q=Path(d)/'link'; q.symlink_to(p)
            with self.assertRaises(ValueError): report([q])
    def test_empty(self):
        with self.assertRaises(ValueError): report([])
if __name__=='__main__': unittest.main()
