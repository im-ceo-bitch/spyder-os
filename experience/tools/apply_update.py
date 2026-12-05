#!/usr/bin/env python3
"""Guarded preflight for Experience 001. Execute from a trusted extracted copy.
No changes on a validation conflict. Creates only absent paths; never overwrites.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import zipfile

MANIFEST = 'experience/update-manifest.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True, stderr=subprocess.PIPE).strip()


def check(archive, repo):
    root = Path(git(repo, 'rev-parse', '--show-toplevel')).resolve()
    branch = git(root, 'branch', '--show-current')
    if branch != 'dev/experience':
        raise ValueError(f'Wrong branch: {branch!r}; expected dev/experience')
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(n.casefold() for n in names)):
            raise ValueError('Duplicate archive path')
        if len(names) > 100 or any(i.file_size > 2_000_000 or i.is_dir() or ((i.external_attr >> 16) & 0o170000) not in (0, 0o100000) for i in infos):
            raise ValueError('Unsupported archive entry')
        manifest = json.loads(z.read(MANIFEST))
        if manifest['branch'] != branch or manifest['update'] != 'spyder-experience-001' or manifest['deleted_files']:
            raise ValueError('Wrong manifest or unsupported deletion')
        base = manifest['base_git_commit']
        if len(base) != 40 or any(c not in '0123456789abcdef' for c in base):
            raise ValueError('Invalid base commit')
        git(root, 'merge-base', '--is-ancestor', base, 'HEAD')
        records = manifest['files']
        paths = [f['path'] for f in records]
        if len(set(paths)) != len(paths) or set(names) != set(paths) | {MANIFEST}:
            raise ValueError('Archive does not match manifest')
        writes = {}
        for record in records:
            name = record['path']
            path = PurePosixPath(name)
            if not name.startswith('experience/') or any(p in ('', '.', '..', '.git', '.github') for p in name.split('/')) or '\\' in name or str(path) != name:
                raise ValueError(f'Unsafe path: {name}')
            if record['operation'] != 'add' or record['before_sha256'] is not None:
                raise ValueError(f'Only additions supported: {name}')
            data = z.read(name)
            if digest(data) != record['after_sha256']:
                raise ValueError(f'Hash mismatch: {name}')
            writes[name] = data
        writes[MANIFEST] = z.read(MANIFEST)
    conflicts = []
    for name in writes:
        p = root / name
        if os.path.lexists(p):
            conflicts.append(f'Existing target: {name}')
        for parent in p.parents:
            if parent == root:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                conflicts.append(f'Unsafe parent: {parent.relative_to(root)}')
        if git(root, 'ls-files', '--', name):
            conflicts.append(f'Already tracked: {name}')
    if conflicts:
        raise ValueError('\n'.join(sorted(set(conflicts))))
    return root, writes


def apply(root, writes):
    created, dirs = [], []
    try:
        for name, data in writes.items():
            path = root / name
            missing = [p for p in path.parents if p != root and not p.exists()]
            for p in reversed(missing):
                p.mkdir(); dirs.append(p)
            # exclusive create is a second guard against concurrent file creation
            with path.open('xb') as stream:
                created.append(path)
                stream.write(data)
    except BaseException:
        for p in reversed(created):
            p.unlink()
        for p in reversed(dirs):
            try: p.rmdir()
            except OSError: pass
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--apply', action='store_true', help='write only after full preflight')
    args = parser.parse_args()
    try:
        root, writes = check(args.archive, args.repo)
        if args.apply:
            apply(root, writes)
            print(f'Applied {len(writes)} new files; review and commit manually.')
        else:
            print(f'PASS: {len(writes)} absent paths, valid base and hashes. No files written.')
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        print(f'STOP: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
