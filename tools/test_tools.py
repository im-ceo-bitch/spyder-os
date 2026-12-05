import unittest
from unittest.mock import patch
import device_audit
import acceptance

class GateTests(unittest.TestCase):
    def fixture(self):
        report = {'target':'SM-G960F/starlte','source':'physical-spyder-os','build_id':'fixture-not-real','idle_memory_mib':450,'mean_fps':60,'frame_p99_ms':17,'sleep_hours':8,'sleep_battery_drop_pct_points':4,'sleep_unplugged':True}
        report.update({k: True for k in ('cpu_scaling','cpu_idle','gpu_pm','suspend_to_ram','wake','display_off','charging','thermal_management','wifi_after_wake')})
        return report
    def test_missing_blocks(self):
        self.assertEqual(acceptance.evaluate({})['gate'], 'blocked')
    def test_fixture_pass(self):
        self.assertEqual(acceptance.evaluate(self.fixture())['gate'], 'pass')
    def test_drain_fails(self):
        r = self.fixture(); r['sleep_battery_drop_pct_points'] = 5
        self.assertEqual(acceptance.evaluate(r)['checks']['sleep_drain'], 'fail')
    def test_short_sleep_unverified(self):
        r = self.fixture(); r['sleep_hours'] = 1
        self.assertEqual(acceptance.evaluate(r)['checks']['sleep_drain'], 'unverified')
    def test_boolean_not_number(self):
        r = self.fixture(); r['idle_memory_mib'] = True
        self.assertEqual(acceptance.evaluate(r)['checks']['memory'], 'unverified')
    def test_wrong_target_blocks(self):
        r = self.fixture(); r['source'] = 'Android'
        self.assertEqual(acceptance.evaluate(r)['gate'], 'blocked')
    def test_nan_blocks(self):
        r = self.fixture(); r['mean_fps'] = float('nan')
        self.assertEqual(acceptance.evaluate(r)['gate'], 'blocked')

class AuditTests(unittest.TestCase):
    def test_no_device(self):
        with patch.object(device_audit, 'run', return_value={'value':None}):
            with self.assertRaises(RuntimeError): device_audit.collect('adb')
    def test_target_and_read_only(self):
        def fake(adb, args):
            values = {('get-state',):'device', ('shell','getprop','ro.product.model'):'SM-G960F', ('shell','getprop','ro.product.device'):'starlte'}
            self.assertIn(args[0], ('get-state','shell'))
            if args[0]=='shell': self.assertIn(args[1], ('getprop','uname','cat','ls','wm'))
            return {'status':'ok','value':values.get(tuple(args),'example')}
        with patch.object(device_audit, 'run', side_effect=fake):
            self.assertTrue(device_audit.collect('adb')['target_match'])

if __name__ == '__main__': unittest.main()
