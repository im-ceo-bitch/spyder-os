#!/usr/bin/env python3
"""Add design layer to an external staging tree, never touch existing phone or BOOT."""
import importlib.util, shutil, sys
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1: raise ValueError("Unexpected base: "+a[:100])
    return s.replace(a,b,1)

def stage(repo,dest):
    repo=Path(repo).resolve(); dest=Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(repo): raise ValueError("New external output required")
    here=Path(__file__).resolve().parent
    src=repo/'core/performance-012/tools/stage_performance.py'
    spec=importlib.util.spec_from_file_location('stage_performance',src); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    import tempfile
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        d=Path(tmp)/'result';mod.stage(repo,d)
        e=d/'experience'
        for name,rel in [('Tokens.qml','design-system'),('AppTile.qml','components'),('HomeScreen.qml','shell'),('OverlayRow.qml','components'),('FoundationSettings.qml','shell'),('FoundationSystem.qml','shell'),('FoundationPanel.qml','shell'),('SettingsModel.js','shell')]:
            shutil.copyfile(here/'qml'/name,e/rel/name)
        (e/'icons').mkdir()
        for f in sorted((here/'icons').glob('*.png')):shutil.copyfile(f,e/'icons'/f.name)
        main=e/'shell/FoundationMain.qml';s=main.read_text()
        s=once(s,'width: 360; height: 740; visible: true','width: 412; height: 846; visible: true')
        s=once(s,'Text { anchors.centerIn:parent; text:"Spyder."; color:theme.ink; font.pixelSize:48; font.weight:Font.DemiBold }','''Column { anchors.centerIn: parent; spacing: 12
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Spyder."; color: theme.ink; font.pixelSize: 60; font.weight: Font.DemiBold }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Powered by Spyder OS"; color: theme.muted; font.pixelSize: 15 }
        }''')
        s=once(s,'    color: theme.background','''    color: theme.background
    palette.window: theme.background
    palette.windowText: theme.ink
    palette.base: theme.surface
    palette.alternateBase: theme.glass
    palette.text: theme.ink
    palette.button: theme.glass
    palette.buttonText: theme.ink
    palette.highlight: theme.accent
    palette.highlightedText: theme.dark ? theme.background : theme.surface''')
        main.write_text(s)
        launch=d/'launch-shell.sh';s=launch.read_text()
        anchor="printf 'SPYDER_SHELL:EXEC %s\\n' \"$profile\""
        s=once(s,anchor,'# starlte display: 1440x2960 physical pixels, ~411x846 logical units.\nexport QT_SCALE_FACTOR="${QT_SCALE_FACTOR:-3.5}"\nexport QT_QPA_FB_HIDECURSOR=1\n'+anchor)
        launch.write_text(s)
        d.rename(dest)
    return dest
if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('Usage: stage_design.py REPO OUTPUT')
    print(stage(*sys.argv[1:]))
