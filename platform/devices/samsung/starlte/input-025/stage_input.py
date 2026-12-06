#!/usr/bin/env python3
import importlib.util, shutil, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('Unexpected base: '+a[:100])
    return s.replace(a,b,1)

def stage(repo,dest):
    repo=Path(repo).resolve(); dest=Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(repo): raise ValueError('New external output required')
    spec=importlib.util.spec_from_file_location('design',repo/'experience/design-024/stage_design.py'); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        d=Path(t)/'result';mod.stage(repo,d)
        shutil.copytree(HERE/'runtime',d/'input-025')
        launch=d/'launch-shell.sh';s=launch.read_text()
        for arg in ('--spyder-gpu-effects','--spyder-opaque-effects'):
            a='exec /usr/local/lib/spyder/spyder-shell '+arg
            s=once(s,a,'exec /usr/bin/python3 /usr/local/lib/spyder/input-025/input_boot.py launch "$profile" /usr/local/lib/spyder/spyder-shell '+arg)
        launch.write_text(s)
        q=d/'experience/shell/FoundationMain.qml';s=q.read_text()
        s=once(s,'z:20; color:theme.background; visible:win.splashVisible','z:20; color:"#000000"; visible:win.splashVisible')
        s=once(s,'text: "Spyder."; color: theme.ink; font.pixelSize: 60','text: "Spyder."; color: "#ffffff"; font.pixelSize: 60')
        s=once(s,'text: "Powered by Spyder OS"; color: theme.muted;','text: "Powered by Spyder OS"; color: "#c8c8c8";')
        q.write_text(s);d.rename(dest)
    return dest

def dockerfile(base):
    s=Path(base).read_text()
    s=once(s,'RUN python3 core/performance-012/tools/stage_performance.py /src /tmp/foundation','COPY platform/devices/samsung/starlte/input-025/ platform/devices/samsung/starlte/input-025/\nRUN python3 platform/devices/samsung/starlte/input-025/stage_input.py /src /tmp/foundation')
    s=once(s,'cp -a /tmp/foundation/experience /out/experience','cp -a /tmp/foundation/input-025 /out/input-025 && cp -a /tmp/foundation/experience /out/experience')
    anchor='    passwd -l root; mkdir'
    s=once(s,anchor,'''    install -Dm644 /usr/local/lib/spyder/input-025/99-spyder-touch-025.rules /etc/udev/rules.d/99-spyder-touch-025.rules; \\
    install -Dm644 /usr/local/lib/spyder/input-025/spyder-input-report.service /etc/systemd/system/spyder-input-report.service; \\
    install -Dm644 /usr/local/lib/spyder/input-025/spyder-input-report.timer /etc/systemd/system/spyder-input-report.timer; \\
    mkdir -p /etc/systemd/system/timers.target.wants; ln -s ../spyder-input-report.timer /etc/systemd/system/timers.target.wants/spyder-input-report.timer; \\
'''+anchor)
    return s
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='dockerfile': Path(sys.argv[3]).write_text(dockerfile(sys.argv[2]))
    elif len(sys.argv)==3: print(stage(*sys.argv[1:]))
    else: raise SystemExit('stage_input.py REPO OUT | dockerfile BASE OUT')
