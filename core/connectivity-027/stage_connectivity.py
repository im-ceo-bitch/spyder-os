#!/usr/bin/env python3
"""Layer connectivity after graphics without modifying the input repository."""
import importlib.util, shutil, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent

def stage(repo,dest):
    repo=Path(repo).resolve();dest=Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(repo):raise ValueError('New external output required')
    spec=importlib.util.spec_from_file_location('graphics026',repo/'core/graphics-026/stage_graphics.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        d=Path(t)/'result';m.stage(repo,d)
        shutil.copytree(HERE/'runtime',d/'connectivity-027',ignore=shutil.ignore_patterns('__pycache__'))
        d.rename(dest)
    return dest
if __name__=='__main__':stage(*sys.argv[1:])
