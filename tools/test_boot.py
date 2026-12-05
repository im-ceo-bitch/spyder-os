import gzip
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, BASE / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

runner = load('virt_runner', 'boot/virt/run.py')
packer = load('virt_packer', 'rootfs/package-virt.py')
gate = load('starlte_gate', 'tools/starlte_gate.py')

class BootTools(unittest.TestCase):
    def fixture(self, path):
        data = {'Image': b'\0' * 56 + b'ARM\x64', 'initrd.img': b'initrd',
                'rootfs.ext4': b'\0' * 1080 + b'\x53\xef', 'packages.tsv': b'debian'}
        for key, value in data.items():
            (path / key).write_bytes(value)
        m = {'schema': 1, 'target': 'qemu-virt-aarch64', 'flash_allowed': False,
             'files': {key: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for key, value in data.items()}}
        (path / 'manifest.json').write_text(json.dumps(m))
        return m

    def test_valid_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); m = self.fixture(p)
            self.assertEqual(runner.verify(p), m)

    def test_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); self.fixture(p)
            (p / 'Image').write_bytes(b'bad')
            with self.assertRaises(ValueError): runner.verify(p)

    def test_wrong_target_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); m = self.fixture(p); m['target'] = 'starlte'
            (p / 'manifest.json').write_text(json.dumps(m))
            with self.assertRaises(ValueError): runner.verify(p)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); self.fixture(p); (p / 'initrd.img').rename(p / 'other')
            (p / 'initrd.img').symlink_to(p / 'other')
            with self.assertRaises(ValueError): runner.verify(p)

    def test_qemu_isolated(self):
        args = runner.qemu_args('qemu-system-aarch64', Path('/tmp'))
        self.assertIn('-snapshot', args); self.assertIn('none', args)
        self.assertEqual(args[args.index('-nic') + 1], 'none')
        self.assertNotIn('/dev/sda', ' '.join(args))

    def test_boot_marker_requires_success(self):
        self.assertTrue(runner.passed(b'hello\r\nSPYDER_BOOT_SMOKE_OK\r\n', 0))
        self.assertFalse(runner.passed(b'hello', 0))
        self.assertFalse(runner.passed(b'SPYDER_BOOT_SMOKE_OK\n', 1))
        self.assertFalse(runner.passed(b'SPYDER_BOOT_SMOKE_OK_FAKE\n', 0))

    def test_kernel_normalization(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); image = b'\0' * 56 + b'ARM\x64' + b'x'
            (p / 'src').write_bytes(gzip.compress(image))
            packer.normalize_kernel(p / 'src', p / 'dst')
            self.assertEqual((p / 'dst').read_bytes(), image)

    def test_invalid_kernel(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); (p / 'src').write_bytes(b'bad')
            with self.assertRaises(ValueError): packer.normalize_kernel(p / 'src', p / 'dst')

    def test_missing_audit_blocks(self):
        self.assertFalse(gate.assess({})['flash_allowed'])
        self.assertFalse(gate.assess({})['audit_complete'])

    def test_complete_audit_still_blocks_flash(self):
        vals = dict(model='SM-G960F', device='starlte', platform='exynos9810', abi='arm64-v8a',
                    bootloader='test', verified_boot='green', flash_locked='1', kernel='test')
        audit = dict(schema=1, source='existing Android, not Spyder OS', target_match=True,
                     observations={k: dict(status='ok', value=v) for k,v in vals.items()})
        result = gate.assess(audit)
        self.assertTrue(result['audit_complete']); self.assertFalse(result['flash_allowed'])
        audit['observations']['platform']['value'] = 'sdm845'
        self.assertFalse(gate.assess(audit)['target_match'])

if __name__ == '__main__': unittest.main()
