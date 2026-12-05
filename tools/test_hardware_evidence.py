import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'devices/starlte'

class HardwareEvidenceTests(unittest.TestCase):
    def test_target_identity(self):
        p = json.loads((D/'hardware-baseline.json').read_text())
        t = p['target']
        self.assertEqual((t['model'], t['device'], t['platform'], t['abi'], t['hardware_revision']), ('SM-G960F', 'starlte', 'universal9810', 'arm64-v8a', 26))
        self.assertEqual(p['android_memtotal_kib'], 3697596)
        self.assertFalse(p['physical_spyder_verified'])
        self.assertFalse(p['flash_allowed'])

    def test_partition_aliases_not_authorization(self):
        p = json.loads((D/'hardware-baseline.json').read_text())
        aliases = p['partition_aliases_at_capture']
        self.assertEqual(len(aliases), len(set(aliases.values())))
        self.assertEqual([aliases[k] for k in ('BOOT', 'RECOVERY', 'DTB', 'DTBO', 'EFS', 'CPEFS')], ['sda10','sda11','sda8','sda9','sda3','sdd1'])
        self.assertFalse(p['partition_sizes_verified'])
        self.assertIsNone(p['security_at_capture']['kg_rmm'])
        self.assertTrue(p['security_at_capture']['flash_locked'])
        self.assertTrue(p['battery_at_capture']['replacement_required_before_flash'])

    def test_evidence_digests(self):
        p = json.loads((D/'hardware-baseline.json').read_text())
        for value in [p['archive_sha256'], *p['evidence_sha256'].values()]:
            self.assertRegex(value, r'^[0-9a-f]{64}$')
        self.assertIn('raw/kernel_config.txt', p['evidence_sha256'])

    def test_candidates_unapproved(self):
        p = json.loads((D/'source-candidates.json').read_text())
        self.assertIsNone(p['approved_release_kernel'])
        self.assertFalse(p['flash_allowed'])
        workflow = (ROOT/'docs/ci/spyder-kernel-smoke.yml').read_text()
        self.assertIn(p['sources'][0]['commit'], workflow)
        self.assertIn('workflow_dispatch:', workflow)
        self.assertIn('contents: read', workflow)
        for s in p['sources']:
            if s['commit'] is not None:
                self.assertRegex(s['commit'], r'^[0-9a-f]{40}$')

    def test_smoke_script_refuses_missing_arguments(self):
        script = ROOT/'boot/starlte/build-smoke.sh'
        subprocess.run(['bash','-n',str(script)], check=True)
        p = subprocess.run(['bash',str(script)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('Usage:', p.stderr)

if __name__ == '__main__': unittest.main()
