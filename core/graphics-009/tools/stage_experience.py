#!/usr/bin/env python3
"""Stage the approved experience overlay with Core motion. Never modify the source tree.
Refuse unknown upstream GlassOverlay content rather than overwrite parallel edits.
"""
import argparse
import hashlib
import shutil
from pathlib import Path

BASE = '83c2c82178a8a000051391e63dc0ef34a6944dadcb99f027813e70ffb9df68e0'

ENTRY_BASE = '82b0a7eac4cbdeb0b104382e9484b092ac0c1f0eb2a6279f1a8a76388a5c435c'

def replace_once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Integration anchor missing/ambiguous: '+old[:80])
    return s.replace(old,new,1)

def adapt(s):
    s=replace_once(s,'import QtQuick.Effects\n','import QtQuick.Effects\nimport "../core-motion" as CoreMotion\n')
    s=replace_once(s,'function drag(delta) { if(dragging) progress=profile.clamp(dragOrigin+delta/Math.max(1,Math.min(profile.dragDistance,(side==="top"?height:width)*0.75))) }','function dragDistance() { return Math.max(1,Math.min(profile.dragDistance,(side==="top"?height:width)*0.75)) }\n    function drag(delta) { if(dragging) progress=motion.drag(dragOrigin,delta,dragDistance()) }')
    s=replace_once(s,'finish(profile.destination(progress,progress+velocity*0.12/d,dragWasOpen))','finish(motion.destination(progress,velocity,d,dragWasOpen),velocity)')
    s=replace_once(s,'function finish(openedState) {','function finish(openedState,velocity) {')
    s=replace_once(s,'motion.from=progress; motion.to=target\n        motion.duration=tokens.reduceMotion?profile.reducedMs:Math.max(100,Math.round((openedState?profile.openMs:profile.closeMs)*(0.45+0.55*Math.abs(target-progress))))\n        motion.start()','motion.settle(progress,target,velocity || 0,dragDistance(),openedState?profile.openMs:profile.closeMs,tokens.reduceMotion)')
    start=s.index('    NumberAnimation {\n        id: motion;')
    end=s.index('    Loader {\n        id: baseLoader;',start)
    s=s[:start]+'''    CoreMotion.MotionDriver {
        id: motion
        onProgressChanged: if (active || !root.dragging) root.progress=progress
        onSettled: root.settled()
    }
'''+s[end:]
    return s

def stage(repo, dest):
    repo=repo.resolve(); dest=dest.resolve()
    if dest.exists() or dest.is_relative_to(repo): raise ValueError('Use a new directory outside repository')
    src=repo/'experience'; overlay=src/'components/GlassOverlay.qml'
    if hashlib.sha256(overlay.read_bytes()).hexdigest()!=BASE: raise ValueError('GlassOverlay changed; reconcile with Experience before integration')
    text=adapt(overlay.read_text())
    entry=src/'shell/SystemExperience003.qml'
    if hashlib.sha256(entry.read_bytes()).hexdigest()!=ENTRY_BASE: raise ValueError('Experience entrypoint changed; reconcile before integration')
    entry_text=replace_once(entry.read_text(),'property bool enableEffects:true','readonly property bool softwareProfile: Qt.application.arguments.indexOf("--spyder-opaque-effects") >= 0\n    property bool enableEffects:!softwareProfile')
    entry_text=replace_once(entry_text,'onActivated:win.enableEffects=!win.enableEffects','onActivated:if(!win.softwareProfile)win.enableEffects=!win.enableEffects')
    if any(p.is_symlink() for p in src.rglob('*')): raise ValueError('Unexpected symlink in experience tree')
    shutil.copytree(src,dest)
    try:
        (dest/'components/GlassOverlay.qml').write_text(text)
        (dest/'shell/SystemExperience003.qml').write_text(entry_text)
        shutil.copytree(Path(__file__).resolve().parents[1]/'motion',dest/'core-motion')
    except Exception:
        shutil.rmtree(dest); raise
    return dest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('repo',type=Path);p.add_argument('output',type=Path);a=p.parse_args(); print(stage(a.repo,a.output))
