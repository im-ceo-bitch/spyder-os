#!/usr/bin/env python3
"""Cumulative additive Experience patch: absent paths only; exact prior files are skipped.
Run from an independently extracted trusted copy, with exclusive checkout access.
"""
import argparse, hashlib, json, os, re, subprocess, sys, zipfile
from pathlib import Path
MANIFEST='experience/updates/003.json'

def digest(data): return hashlib.sha256(data).hexdigest()
def git(repo,*args): return subprocess.check_output(['git','-C',str(repo),*args],text=True,stderr=subprocess.PIPE).strip()
def safe_name(n):
    return n.startswith('experience/') and '\\' not in n and all(re.fullmatch(r'[A-Za-z0-9_.-]+',v) and v not in ('.','..','.git','.github') for v in n.split('/'))
def safe_parents(root,p):
    for par in p.parents:
        if par==root: break
        if par.is_symlink() or (par.exists() and not par.is_dir()): raise ValueError(f'Unsafe parent: {par.relative_to(root)}')
def check(archive,repo):
    root=Path(git(repo,'rev-parse','--show-toplevel')).resolve()
    if git(root,'branch','--show-current')!='dev/experience': raise ValueError('Wrong branch; expected dev/experience')
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        if len(names)>150 or len({n.casefold() for n in names})!=len(names): raise ValueError('Duplicate or too many paths')
        if any(not safe_name(i.filename) or i.is_dir() or i.file_size>2_000_000 or ((i.external_attr>>16)&0o170000) not in (0,0o100000) for i in infos): raise ValueError('Unsafe ZIP entry')
        raw=z.read(MANIFEST); m=json.loads(raw)
        if m['update']!='spyder-experience-003' or m['branch']!='dev/experience' or m['deleted_files']: raise ValueError('Unexpected manifest')
        base=m['base_git_commit']
        if not re.fullmatch('[0-9a-f]{40}',base): raise ValueError('Invalid base')
        git(root,'merge-base','--is-ancestor',base,'HEAD')
        records=m['files']; paths=[r['path'] for r in records]
        if len(set(paths))!=len(paths) or set(names)!=set(paths)|{MANIFEST} or MANIFEST in paths: raise ValueError('Manifest paths differ')
        payload={}
        for r in records:
            n=r['path']; data=z.read(n)
            if r['operation']!='add' or r['before_sha256'] is not None or digest(data)!=r['after_sha256']: raise ValueError(f'Invalid payload: {n}')
            payload[n]=data
        payload[MANIFEST]=raw
    conflicts=[]; writes={}; unchanged=[]
    for n,data in payload.items():
        p=root/n
        try:
            safe_parents(root,p)
            if p.is_symlink(): raise ValueError(f'Symlink: {n}')
            if os.path.lexists(p):
                if not p.is_file() or digest(p.read_bytes())!=digest(data): raise ValueError(f'Content conflict: {n}')
                unchanged.append(n)
            elif git(root,'ls-files','--',n): raise ValueError(f'Tracked path missing: {n}')
            else: writes[n]=data
        except (ValueError,OSError) as e: conflicts.append(str(e))
    if conflicts: raise ValueError('\n'.join(conflicts))
    return root,writes,unchanged

def apply(root,writes):
    created=[]; dirs=[]
    try:
        for n,data in writes.items():
            p=root/n; safe_parents(root,p)
            missing=[d for d in p.parents if d!=root and not d.exists()]
            for d in reversed(missing): d.mkdir(); dirs.append(d)
            safe_parents(root,p)
            with p.open('xb') as f: created.append(p); f.write(data)
    except BaseException:
        for p in reversed(created): p.unlink()
        for d in reversed(dirs):
            try:d.rmdir()
            except OSError:pass
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('--repo',type=Path,default=Path.cwd());p.add_argument('--apply',action='store_true');a=p.parse_args()
    try:
        root,writes,unchanged=check(a.archive,a.repo)
        if a.apply: apply(root,writes)
        print(f'PASS: {len(writes)} new paths, {len(unchanged)} identical paths; '+('applied, review and commit manually.' if a.apply else 'preflight only, no writes.'))
    except (ValueError,OSError,KeyError,TypeError,subprocess.CalledProcessError,zipfile.BadZipFile) as e:
        print(f'STOP: {e}',file=sys.stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
