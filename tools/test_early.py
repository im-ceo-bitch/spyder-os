import gzip
import importlib.util
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('early_build', BASE / 'boot/early/build.py')
early = importlib.util.module_from_spec(spec)
spec.loader.exec_module(early)


def fixture():
    ident = b'\x7fELF\x02\x01\x01' + bytes(9)
    header = struct.pack('<HHIQQQIHHHHHH', 2, 183, 1, 0x10078, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    segment = struct.pack('<IIQQQQQQ', 1, 5, 0, 0x10000, 0, 124, 124, 4096)
    return ident + header + segment + b'test'


def parse(blob):
    data = gzip.decompress(blob)
    i = 0
    items = {}
    while True:
        assert data[i:i+6] == b'070701'
        fields = [int(data[j:j+8], 16) for j in range(i+6, i+110, 8)]
        start = i + 110
        end = start + fields[11]
        assert data[end-1] == 0
        name = data[start:end-1].decode('ascii')
        start = (end+3) & ~3
        end = start + fields[6]
        items[name] = (fields, data[start:end])
        i = (end+3) & ~3
        if name == 'TRAILER!!!':
            assert not any(data[i:])
            return items


class ArchiveTests(unittest.TestCase):
    def test_layout_and_determinism(self):
        init = fixture()
        self.assertEqual(early.archive(init), early.archive(init))
        items = parse(early.archive(init))
        self.assertEqual(list(items), ['dev', 'proc', 'sys', 'dev/console', 'init', 'TRAILER!!!'])
        self.assertEqual(items['init'][1], init)
        self.assertEqual(items['init'][0][1], stat.S_IFREG | 0o755)
        self.assertEqual(items['dev/console'][0][1], stat.S_IFCHR | 0o600)
        self.assertEqual(items['dev/console'][0][9:11], [5, 1])
        self.assertTrue(all(v[0][2:4] == [0, 0] for v in items.values()))
    def test_wrong_arch(self):
        data = bytearray(fixture()); struct.pack_into('<H', data, 18, 62)
        with self.assertRaises(ValueError): early.archive(data)
    def test_dynamic(self):
        data = bytearray(fixture()); struct.pack_into('<I', data, 64, 3)
        with self.assertRaises(ValueError): early.archive(data)
    def test_wx(self):
        data = bytearray(fixture()); struct.pack_into('<I', data, 68, 7)
        with self.assertRaises(ValueError): early.archive(data)
    def test_invalid_entry(self):
        data = bytearray(fixture()); struct.pack_into('<Q', data, 24, 0)
        with self.assertRaises(ValueError): early.archive(data)
    def test_truncation(self):
        with self.assertRaises(ValueError): early.archive(fixture()[:-1])
    def test_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError): early.build(Path(directory))
    @unittest.skipUnless(shutil.which('clang') and shutil.which('ld.lld'), 'LLVM cross tools unavailable')
    def test_real_cross_build(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = (Path(directory) / name for name in ('a', 'b'))
            m = early.build(a)
            early.build(b)
            self.assertEqual((a/'init').read_bytes(), (b/'init').read_bytes())
            self.assertEqual((a/'initramfs.cpio.gz').read_bytes(), (b/'initramfs.cpio.gz').read_bytes())
            self.assertFalse(m['flash_allowed'])
            self.assertFalse(m['physical_boot_verified'])
            self.assertEqual(parse((a/'initramfs.cpio.gz').read_bytes())['init'][1], (a/'init').read_bytes())


if __name__ == '__main__': unittest.main()
