#!/usr/bin/env python3
"""Stage 010 unchanged, then overlay 011 in an isolated build tree."""
import hashlib, importlib.util, json, shutil, sys, tempfile
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('Integration anchor missing/ambiguous: '+a[:70])
    return s.replace(a,b,1)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def stage(repo,dest):
    repo=Path(repo).resolve();dest=Path(dest).resolve(); owner=repo/'experience/foundation-011'; previous=repo/'experience/foundation-010'
    if dest.exists() or dest.is_relative_to(repo): raise ValueError('Need new destination outside repository')
    for entry in json.loads((previous/'manifest.json').read_text())['files']:
        p=repo/entry['path']
        if p.is_symlink() or sha(p)!=entry['after_sha256']: raise ValueError('Previous release changed: '+entry['path'])
    spec=importlib.util.spec_from_file_location('previous_stage',previous/'tools/stage_foundation.py'); mod=importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode=True;spec.loader.exec_module(mod)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        d=Path(tmp)/'result';mod.stage(repo,d); shell=d/'experience/shell'
        for p in (owner/'qml').glob('*'): shutil.copy2(p,shell/p.name)
        main=shell/'FoundationMain.qml';s=main.read_text()
        s=once(s,'    Design.Tokens { id: theme }','''    property bool preferencesReady:false
    Component.onCompleted: {
        theme.dark=deviceApi.preferences.dark
        theme.reduceMotion=deviceApi.preferences.reduceMotion
        win.reducedTransparency=deviceApi.preferences.reducedTransparency
        win.preferencesReady=true
    }
    onReducedTransparencyChanged:if(preferencesReady)deviceApi.savePreference("reducedTransparency",reducedTransparency)
    Design.Tokens { id: theme
        onDarkChanged:if(win.preferencesReady)deviceApi.savePreference("dark",dark)
        onReduceMotionChanged:if(win.preferencesReady)deviceApi.savePreference("reduceMotion",reduceMotion)
    }''')
        s=once(s,'    property var appLoaderItem: null','''    property var appLoaderItem: null
    property bool appsSmokePassed:false
    property int smokeStep:0
    Timer { interval:350; repeat:true; running:Qt.application.arguments.indexOf("--self-test")>=0 && !win.splashVisible && win.smokeStep<6
        onTriggered: function() {
            if(win.smokeStep===0) win.openApp("settings")
            else if(win.smokeStep===1) { if(!win.appLoaderItem||!win.appLoaderItem.navigate)return; win.appLoaderItem.navigate("Display") }
            else if(win.smokeStep===2) { if(!win.appLoaderItem||win.appLoaderItem.section!=="Display"||!win.appLoaderItem.back())return; win.openApp("system") }
            else if(win.smokeStep===3) { if(!win.appLoaderItem||!win.appLoaderItem.navigate)return; win.appLoaderItem.navigate("Processor") }
            else if(win.smokeStep===4) { if(!win.appLoaderItem||win.appLoaderItem.section!=="Processor"||!win.appLoaderItem.back())return; win.home() }
            else if(win.smokeStep===5) { if(win.appRoute!=="")return; win.appsSmokePassed=true }
            win.smokeStep++
        }
    }''')
        main.write_text(s)
        panel=shell/'FoundationPanel.qml';s=panel.read_text();s=once(s,'["Wi-Fi","Bluetooth","Brightness","Sound"]','["Wi-Fi","Bluetooth","Sound"]')
        s=once(s,'            UI.ActionPill { visible:root.mode!=="recent";', '''            UI.ActionPill { visible:root.mode==="control"; Layout.fillWidth:true; tokens:root.tokens; text:"Brightness · Settings"; onClicked:root.appRequested("settings") }
            UI.ActionPill { visible:root.mode!=="recent";''');panel.write_text(s)
        ui=d/'ui';shutil.copy2(owner/'system/DeviceBridge.h',ui/'DeviceBridge.h')
        cpp=ui/'main.cpp';s=cpp.read_text();s=once(s,'#include "frame_trace.h"','#include "frame_trace.h"\n#include "DeviceBridge.h"');s=once(s,'    Monitor monitor;','    Monitor monitor;\n    DeviceBridge deviceApi;');s=once(s,'    engine.rootContext()->setContextProperty("monitor", &monitor);','    engine.rootContext()->setContextProperty("monitor", &monitor);\n    engine.rootContext()->setContextProperty("deviceApi", &deviceApi);');s=once(s,'if (frame && !window->property("splashVisible").toBool()','if (frame && window->property("appsSmokePassed").toBool() && !window->property("splashVisible").toBool()');cpp.write_text(s)
        cmake=ui/'CMakeLists.txt';s=cmake.read_text();s=once(s,'qt_add_executable(spyder-shell main.cpp)','qt_add_executable(spyder-shell main.cpp DeviceBridge.h)');cmake.write_text(s)
        d.rename(dest)
    return dest
if __name__=='__main__':
    if len(sys.argv)!=3: raise SystemExit('Usage: stage_apps.py REPO DEST')
    print(stage(*sys.argv[1:]))
