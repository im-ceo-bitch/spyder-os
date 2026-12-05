import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

SPEC = importlib.util.spec_from_file_location('apply_update', Path(__file__).resolve().parents[1] / 'tools/apply_update.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        self.root.mkdir()
        self.git('init', '-q', '-b', 'dev/experience')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-qm', 'base')
        self.base = self.git('rev-parse', 'HEAD')
        self.archive = self.root.parent / 'update.zip'
        self.name = 'experience/shell/Example.qml'
        self.data = b'import QtQuick\nItem {}\n'

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args], text=True).strip()

    def make(self, actual=None, base=None):
        data = self.data if actual is None else actual
        manifest = {'branch':'dev/experience','update':'spyder-experience-001','base_git_commit':base or self.base,'deleted_files':[], 'files':[{'path':self.name,'operation':'add','before_sha256':None,'after_sha256':hashlib.sha256(self.data).hexdigest()}]}
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr(self.name, data)
            z.writestr(M.MANIFEST, json.dumps(manifest))

    def test_check_is_read_only_and_apply_preserves_other_file(self):
        self.make()
        other = self.root / 'core.txt'; other.write_bytes(b'untouched')
        root, writes = M.check(self.archive, self.root)
        self.assertFalse((root / self.name).exists())
        M.apply(root, writes)
        self.assertEqual((root / self.name).read_bytes(), self.data)
        self.assertEqual(other.read_bytes(), b'untouched')

    def test_existing_target_stops(self):
        self.make(); p = self.root / self.name; p.parent.mkdir(parents=True); p.write_bytes(b'other engineer')
        with self.assertRaisesRegex(ValueError, 'Existing target'):
            M.check(self.archive, self.root)
        self.assertEqual(p.read_bytes(), b'other engineer')
        self.assertFalse((self.root / M.MANIFEST).exists())

    def test_tampered_payload_stops(self):
        self.make(actual=b'changed')
        with self.assertRaisesRegex(ValueError, 'Hash mismatch'):
            M.check(self.archive, self.root)

    def test_wrong_branch_stops(self):
        self.make(); self.git('switch', '-qc', 'main')
        with self.assertRaisesRegex(ValueError, 'Wrong branch'):
            M.check(self.archive, self.root)

    def test_unknown_base_stops(self):
        self.make(base='f'*40)
        with self.assertRaises(subprocess.CalledProcessError):
            M.check(self.archive, self.root)

    def test_symlink_parent_stops(self):
        self.make(); outside = self.root.parent / 'outside'; outside.mkdir()
        (self.root / 'experience').symlink_to(outside, target_is_directory=True)
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            M.check(self.archive, self.root)
        self.assertEqual(list(outside.iterdir()), [])

    def test_exclusive_write_rolls_back_on_collision(self):
        self.make(); root,writes = M.check(self.archive,self.root)
        p = root / M.MANIFEST; p.parent.mkdir(); p.write_bytes(b'concurrent')
        with self.assertRaises(FileExistsError):
            M.apply(root,writes)
        self.assertEqual(p.read_bytes(),b'concurrent')
        self.assertFalse((root/self.name).exists())

class SourceBoundaryTests(unittest.TestCase):
    def test_lock_surface_never_grants_access(self):
        source = (Path(__file__).resolve().parents[1] / 'shell/LockSurface.qml').read_text()
        self.assertIn('if (!authAvailable || authPending || preview) return false', source)
        self.assertIn('signal authenticationRequested()', source)
        self.assertIn('Engineering preview · no device lock', source)
        self.assertNotIn('signal unlocked', source)
        self.assertNotIn('TextInput', source)
        self.assertNotIn('XMLHttpRequest', source)
        self.assertIn('running: root.clockRunning && root.visible', source)

if __name__ == '__main__':
    unittest.main()
