#!/usr/bin/env python3
"""Compose graphics block after design-024 and input-025 into a new staging tree."""
import importlib.util, shutil, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('Unexpected base: '+a[:120])
    return s.replace(a,b,1)
def edit(path, pairs):
    s=path.read_text()
    for a,b in pairs:s=once(s,a,b)
    path.write_text(s)
def stage(repo,dest):
    repo=Path(repo).resolve();dest=Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(repo):raise ValueError('New external output required')
    source=repo/'platform/devices/samsung/starlte/input-025/stage_input.py'
    spec=importlib.util.spec_from_file_location('input025',source);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        d=Path(t)/'result';mod.stage(repo,d);shutil.copytree(HERE/'runtime',d/'graphics-026',ignore=shutil.ignore_patterns('__pycache__'))
        edit(d/'launch-shell.sh',[
          ('case "$profile" in\n    linuxfb)', '''# EGLFS is opt-in and requires a usable DRM connector and render node.
if [ "$profile" = eglfs ] && ! /usr/bin/python3 /usr/local/lib/spyder/graphics-026/profile.py check-gpu; then
    echo 'SPYDER026:GPU_PREFLIGHT_FAILED; using linuxfb' >&2
    profile=linuxfb
fi
case "$profile" in
    linuxfb)'''),
          ('export QT_SCALE_FACTOR="${QT_SCALE_FACTOR:-3.5}"', '''# Integral software scaling preserves Qt Quick's partial update path.
QT_SCALE_FACTOR=$(/usr/bin/python3 /usr/local/lib/spyder/graphics-026/profile.py scale "$profile") || exit 2
export QT_SCALE_FACTOR QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough
export QT_QPA_FB_FORCE_FULLSCREEN=1''')])
        edit(d/'experience/shell/FoundationMain.qml',[
          ('width: 412; height: 846; visible: true','width: 412; height: 846\n    visibility: spyderDeviceFullscreen ? Window.FullScreen : Window.Windowed'),
          ('import QtQuick.Controls\n','import QtQuick.Controls\nimport QtQuick.Window\n'),
          ('snapshot: win.snapshot; enabled: win.appRoute === "";', 'snapshot: win.snapshot; visible: win.appRoute === "" || appMotion.active || appMotion.progress < 1; enabled: win.appRoute === "";'),
          ('property bool lockPreview: false','property bool lockPreview: false\n    // Width is the actual logical window width, not panel pixel count.\n    readonly property bool compact: width < 390'),
          ('anchors.leftMargin:20; anchors.rightMargin:20','anchors.leftMargin:win.compact?16:20; anchors.rightMargin:win.compact?16:20')])
        edit(d/'experience/components/GlassOverlay.qml',[
          ('readonly property bool blurActive: active && effectsAvailable && !reduceTransparency && !tokens.reduceMotion','readonly property bool blurActive: active && effectsAvailable && !reduceTransparency && !tokens.reduceMotion && width*height <= 500000'),
          ('visible: root.active && !root.reduceTransparency','visible: root.active && root.effectsAvailable && !root.reduceTransparency')])
        # Avoid background home repaint and unnecessary repeated graph objects on detail pages.
        edit(d/'experience/shell/FoundationSystem.qml',[
          ('if(root.visible&&root.live&&deviceApi.message==="Live snapshot"&&v!==undefined)', 'if(root.visible&&root.live&&root.section===""&&deviceApi.message==="Live snapshot"&&v!==undefined)'),
          ('Repeater { model:root.history;','Repeater { model:root.section===""?root.history:[];'),
          ('Repeater { model:[{n:"Memory"','Repeater { model:root.section!==""?[]:[{n:"Memory"')])
        edit(d/'experience/shell/SettingsModel.js', [('Foundation 0.2 · design checkpoint','Foundation 0.2 · graphics checkpoint'), ('kv("Design layer","024")','kv("Design layer","024"),kv("Graphics layer","026")')])
        edit(d/'ui/main.cpp',[
          ('#include <QQuickWindow>','#include <QQuickWindow>\n#include <QScreen>'),
          ('    engine.rootContext()->setContextProperty("frameBenchmark", benchmark >= 0);','''    engine.rootContext()->setContextProperty("frameBenchmark", benchmark >= 0);
    const auto platform = QGuiApplication::platformName();
    const bool fullscreen = platform == "linuxfb" || platform == "eglfs";
    engine.rootContext()->setContextProperty("spyderDeviceFullscreen", fullscreen);
    if (const auto *screen = app.primaryScreen()) {
        qInfo() << "SPYDER026:DISPLAY" << platform << screen->size() << "DPR" << screen->devicePixelRatio();
    }'''),
          ('    QTimer heartbeat;','''    // One report only; no polling or per-frame logging in production.
    if (auto *w = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst())) {
        QObject::connect(w, &QQuickWindow::frameSwapped, &app, [w] {
            qInfo() << "SPYDER026:RENDERER" << static_cast<int>(w->rendererInterface()->graphicsApi())
                    << "WINDOW" << w->size() << "DPR" << w->devicePixelRatio();
        }, static_cast<Qt::ConnectionType>(Qt::QueuedConnection | Qt::SingleShotConnection));
    }
    QTimer heartbeat;''')])
        d.rename(dest)
    return dest

def dockerfile(base):
    s=Path(base).read_text()
    s=once(s,'RUN python3 platform/devices/samsung/starlte/input-025/stage_input.py /src /tmp/foundation','COPY core/graphics-026/ core/graphics-026/\nRUN python3 core/graphics-026/stage_graphics.py /src /tmp/foundation')
    s=once(s,'cp -a /tmp/foundation/input-025 /out/input-025','cp -a /tmp/foundation/graphics-026 /out/graphics-026 && cp -a /tmp/foundation/input-025 /out/input-025')
    return s
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='dockerfile':Path(sys.argv[3]).write_text(dockerfile(sys.argv[2]))
    elif len(sys.argv)==3: print(stage(*sys.argv[1:]))
    else:raise SystemExit('stage_graphics.py REPO OUT | dockerfile BASE OUT')
