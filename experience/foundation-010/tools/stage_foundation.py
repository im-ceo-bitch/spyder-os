#!/usr/bin/env python3
"""Generate integration tree outside the repo. No shared source edits or flashing."""
import argparse, hashlib, importlib.util, shutil, tempfile, sys, json
from pathlib import Path
EXPECTED = {
    'system/ui/main.cpp': '5c3d1ccc7c3a69f75881edbb1eacf9cc5dc4d4c2e34437d20f2b14d859863d97',
    'system/ui/CMakeLists.txt': '5e9cc84926d10065fafdb448bfc4263b1f885d023fc466ebc74875e7b794d155',
    'platform/boot/native-008/rootfs/Dockerfile': '9ff3fbc641d7785d917cf5f719a7cac514415dd023a9f070ad7caf41be7aeb17',
    'platform/boot/native-008/rootfs/launch-shell.sh': '5835b91804384463cb2537c0b1f0e3c59888c29310aeb309a424e56b708cdff5',
    'core/graphics-009/tools/stage_experience.py': 'ce77c8d97fc81454b0423088c05f71deb58eb424e9b9300c819a0316632e02a2',
}
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s, a, b):
    if s.count(a)!=1: raise ValueError('Missing or ambiguous integration anchor: '+a[:60])
    return s.replace(a,b,1)
def stage(repo, dest):
    repo=repo.resolve();dest=dest.resolve()
    if dest.exists() or dest.is_relative_to(repo): raise ValueError('Require new destination outside repository')
    for name,sha in EXPECTED.items():
        p=repo/name
        if not p.is_file() or p.is_symlink() or digest(p)!=sha: raise ValueError('Integration conflict: '+name)
    core_manifest=json.loads((repo/'core/graphics-009/manifest.json').read_text())
    for item in core_manifest['files']:
        name=item['path']
        if name.startswith('core/graphics-009/motion/') and digest(repo/name)!=item['after_sha256']:
            raise ValueError('Core motion conflict: '+name)
    owner=repo/'experience/foundation-010'
    if any(p.is_symlink() for p in owner.rglob('*')): raise ValueError('Unexpected symlink')
    spec=importlib.util.spec_from_file_location('core_stage',repo/'core/graphics-009/tools/stage_experience.py'); core=importlib.util.module_from_spec(spec)
    previous=sys.dont_write_bytecode;sys.dont_write_bytecode=True
    try: spec.loader.exec_module(core)
    finally: sys.dont_write_bytecode=previous
    # Build transaction in a temp sibling, then publish once.
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        temp=Path(tmp)/'result';temp.mkdir()
        exp=temp/'experience';core.stage(repo,exp)
        for p in (owner/'qml').glob('*'):
            if p.is_file(): shutil.copy2(p,exp/'shell'/p.name)
        # Only runtime dependencies; no development notes/tests in RootFS.
        for p in list(exp.iterdir()):
            if p.name not in ('shell','design-system','components','core-motion'): 
                if p.is_dir(): shutil.rmtree(p)
                else: p.unlink()
        keep={'shell':{'FoundationMain.qml','FoundationSettings.qml','FoundationSystem.qml','FoundationPanel.qml','HomeScreen.qml','Navigation.js','LockSurface.qml'},'design-system':{'Tokens.qml','OverlayProfile.qml'},'components':{'GlassOverlay.qml','ActionPill.qml','AppTile.qml','OverlayRow.qml'},'core-motion':{'MotionDriver.qml','physics.js','qmldir'}}
        for dirname,names in keep.items():
            for p in (exp/dirname).iterdir():
                if p.name not in names:
                    if p.is_dir(): shutil.rmtree(p)
                    else: p.unlink()
            if {p.name for p in (exp/dirname).iterdir()}!=names: raise ValueError('Incomplete QML closure: '+dirname)
        shutil.copytree(repo/'system/ui',temp/'ui')
        cpp=temp/'ui/main.cpp';s=cpp.read_text();s=once(s,'#include <QDebug>','#include <QDebug>\n#include <QUrl>')
        s=once(s,'    QGuiApplication app(argc, argv);','    qputenv("QT_IM_MODULE", "qtvirtualkeyboard");\n    QGuiApplication app(argc, argv);')
        s=once(s,'    engine.loadFromModule("Spyder.Shell", "Main");','''    // Original workload remains comparable; default boot uses real Foundation shell.
    if (benchmark >= 0) engine.loadFromModule("Spyder.Shell", "Main");
    else engine.load(QUrl::fromLocalFile(QCoreApplication::applicationDirPath() + "/experience/shell/FoundationMain.qml"));''')
        s=once(s,'if (frame && monitor.status() == "Live snapshot"', 'if (frame && !window->property("splashVisible").toBool() && monitor.status() == "Live snapshot"')
        cpp.write_text(s)
        launch=(repo/'platform/boot/native-008/rootfs/launch-shell.sh').read_text()
        launch=once(launch,'exec /usr/local/lib/spyder/spyder-shell','''case "$profile" in
    eglfs) exec /usr/local/lib/spyder/spyder-shell --spyder-gpu-effects ;;
    *) exec /usr/local/lib/spyder/spyder-shell --spyder-opaque-effects ;;
esac''')
        (temp/'launch-shell.sh').write_text(launch)
        temp.rename(dest)
    return dest
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('repo',type=Path);p.add_argument('output',type=Path);a=p.parse_args();print(stage(a.repo,a.output))
