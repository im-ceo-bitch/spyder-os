#!/usr/bin/env python3
import importlib.util,shutil,tempfile,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def replace(p,a,b):
    s=p.read_text()
    if s.count(a)!=1:raise ValueError('Unexpected integration anchor: '+a)
    p.write_text(s.replace(a,b,1))
def stage(repo,dest):
    repo=Path(repo).resolve();dest=Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(repo):raise ValueError('Need new external output')
    spec=importlib.util.spec_from_file_location('connectivity027',repo/'core/connectivity-027/stage_connectivity.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        d=Path(t)/'result';m.stage(repo,d)
        shutil.copytree(HERE/'runtime',d/'hardware-028',ignore=shutil.ignore_patterns('__pycache__','*.h'))
        shutil.copyfile(HERE/'runtime/LocalServices.h',d/'ui/LocalServices.h')
        replace(d/'ui/main.cpp','#include "DeviceBridge.h"','#include "DeviceBridge.h"\n#include "LocalServices.h"')
        replace(d/'ui/main.cpp','    DeviceBridge deviceApi;','    DeviceBridge deviceApi;\n    LocalServices localServices;')
        replace(d/'ui/main.cpp','    engine.rootContext()->setContextProperty("deviceApi", &deviceApi);','    engine.rootContext()->setContextProperty("deviceApi", &deviceApi);\n    engine.rootContext()->setContextProperty("localServices", &localServices);')
        replace(d/'ui/CMakeLists.txt','qt_add_executable(spyder-shell main.cpp DeviceBridge.h health.h)','qt_add_executable(spyder-shell main.cpp DeviceBridge.h health.h LocalServices.h)')
        # Check actual compact/light layout in a second offscreen smoke run without changing production defaults.
        replace(d/'experience/shell/FoundationMain.qml','width: 412; height: 846','width: Qt.application.arguments.indexOf("--self-test-compact") >= 0 ? 360 : 412; height: Qt.application.arguments.indexOf("--self-test-compact") >= 0 ? 740 : 846')
        replace(d/'experience/shell/FoundationMain.qml','    readonly property bool compact: width < 390','    readonly property bool compact: width < 390\n    readonly property bool lightAppearance: !theme.dark')
        replace(d/'experience/shell/FoundationMain.qml','        theme.dark=deviceApi.preferences.dark','        theme.dark=Qt.application.arguments.indexOf("--self-test-light") < 0 && deviceApi.preferences.dark')
        replace(d/'ui/main.cpp','if (frame && window->property("appsSmokePassed").toBool()', 'if (frame && (!args.contains("--self-test-compact") || (window->width() == 360 && window->height() == 740)) && (!args.contains("--self-test-light") || window->property("lightAppearance").toBool()) && window->property("appsSmokePassed").toBool()')
        d.rename(dest)
    return dest
if __name__=='__main__':print(stage(*sys.argv[1:]))
