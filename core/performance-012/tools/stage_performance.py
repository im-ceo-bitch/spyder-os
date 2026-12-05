#!/usr/bin/env python3
"""Stage all Foundation layers in a new external directory; no repository writes."""
import hashlib, importlib.util, json, shutil, sys, tempfile
from pathlib import Path

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('Integration conflict: '+a[:100])
    return s.replace(a,b,1)
def edit(p, pairs):
    s=p.read_text()
    for a,b in pairs:s=once(s,a,b)
    p.write_text(s)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage(repo,dest):
    repo=Path(repo).resolve(); dest=Path(dest).resolve(); owner=repo/'core/performance-012'; prior=repo/'experience/foundation-011'
    if dest.exists() or dest.is_relative_to(repo):raise ValueError('Require new external output')
    for f in json.loads((prior/'manifest.json').read_text())['files']:
        p=repo/f['path']
        if p.is_symlink() or sha(p)!=f['after_sha256']:raise ValueError('Previous release changed: '+f['path'])
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location('stage_apps',prior/'tools/stage_apps.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        d=Path(tmp)/'result';mod.stage(repo,d);ui=d/'ui';shell=d/'experience/shell';api=d/'device-api';api.mkdir()
        for name in ('device.py','broker.py','broker_entry.py'):shutil.copy2(prior/'system'/name,api/name)
        shutil.copy2(owner/'runtime/metrics.py',api/'metrics.py');shutil.copy2(owner/'runtime/collect_report.py',api/'collect_report.py');shutil.copy2(owner/'runtime/health.h',ui/'health.h')
        edit(api/'device.py', [('from pathlib import Path','from pathlib import Path\nimport metrics'),('def snapshot(self, sample=True):','def snapshot(self, sample=True, include_processes=True):'),("for p in itertools.islice(self.p('/proc').iterdir(),4096) if self.p('/proc').is_dir() else []:","for p in itertools.islice(self.p('/proc').iterdir(),4096) if include_processes and self.p('/proc').is_dir() else []:"),("'processes':proc[:12]","'processes':proc[:12],'processes_sampled':include_processes,'performance':metrics.snapshot(self)"),("if sys.argv[1:]==['snapshot']: result=Device().snapshot()","if sys.argv[1:]==['snapshot']: result=Device().snapshot()\n        elif sys.argv[1:]==['snapshot-light']: result=Device().snapshot(include_processes=False)")])
        edit(ui/'DeviceBridge.h',[('#include <QDir>','#include <QDir>\n#include <QElapsedTimer>')])
        p=ui/'DeviceBridge.h';s=p.read_text();assert s.count('operation=="snapshot"')==3;s=s.replace('operation=="snapshot"','operation.startsWith("snapshot")');p.write_text(s)
        edit(p,[('Q_INVOKABLE void refresh(){run({"snapshot"});}','''Q_INVOKABLE void refresh(){ sample(false); }
    Q_INVOKABLE void refreshProcesses(){ sample(true); }
    Q_INVOKABLE void refreshNow(bool processes){ if(!working) { lastSample.invalidate(); sample(processes); } }'''),('    void run(QStringList args)', '''    void sample(bool processes){
        if(working)return;
        const QString scope=processes?"snapshot":"snapshot-light";
        if(lastSample.isValid()&&lastScope==scope&&lastSample.elapsed()<1500)return;
        lastScope=scope;lastSample.start();run({scope});
    }
    QElapsedTimer lastSample;QString lastScope;
    void run(QStringList args)''')])
        edit(ui/'main.cpp', [('#include "DeviceBridge.h"','#include "DeviceBridge.h"\n#include "health.h"'),('    Q_INVOKABLE void refresh() {','''    Q_INVOKABLE void setMode(int mode) { timer.setInterval(spyder_health::poll_ms(mode)); }
    Q_INVOKABLE void refresh() {'''),('    timer.setInterval(5000);','    timer.setInterval(spyder_health::poll_ms(0));'),('    if (engine.rootObjects().isEmpty()) return 1;','''    if (engine.rootObjects().isEmpty()) return 1;
    QTimer heartbeat;
#ifdef __linux__
    const int heartbeatMs=spyder_health::heartbeat_ms(std::getenv("WATCHDOG_USEC"),std::getenv("WATCHDOG_PID"),getpid());
    if(heartbeatMs>0 && std::getenv("NOTIFY_SOCKET")) {
        QObject::connect(&heartbeat,&QTimer::timeout,&app,[]{spyder_health::notify(std::getenv("NOTIFY_SOCKET"),"WATCHDOG=1");});
        heartbeat.start(heartbeatMs);
        spyder_health::notify(std::getenv("NOTIFY_SOCKET"),"WATCHDOG=1");
    }
#endif'''),('        QObject::connect(&monitor, &Monitor::changed, &app, check);','''        QObject::connect(&monitor, &Monitor::changed, &app, check);
        QTimer smokeCheck; smokeCheck.setInterval(200); QObject::connect(&smokeCheck,&QTimer::timeout,&app,check); smokeCheck.start();''')])
        edit(ui/'CMakeLists.txt',[('main.cpp DeviceBridge.h)','main.cpp DeviceBridge.h health.h)')])
        edit(shell/'FoundationMain.qml',[('    property bool preferencesReady:false','''    readonly property int samplingMode: lockPreview?1:(appRoute==="system"?2:0)
    onSamplingModeChanged:monitor.setMode(samplingMode)
    property bool preferencesReady:false'''),('        win.preferencesReady=true','        monitor.setMode(win.samplingMode)\n        win.preferencesReady=true')])
        edit(shell/'FoundationSystem.qml',[('    function navigate(s)', '''    function refreshData(force) { if(force) deviceApi.refreshNow(section==="Processes"); else if(section==="Processes") deviceApi.refreshProcesses(); else deviceApi.refresh() }
    function navigate(s)'''),('tokens.reduceMotion);deviceApi.refresh()}','tokens.reduceMotion);root.refreshData(false)}'),('Component.onCompleted:deviceApi.refresh()','Component.onCompleted:root.refreshData(false)'),('onTriggered:deviceApi.refresh()','onTriggered:root.refreshData(false)'),('onClicked:{deviceApi.refresh();root.refreshRequested()}','onClicked:{root.refreshData(true);root.refreshRequested()}'),('if(root.live)deviceApi.refresh()','if(root.live)root.refreshData(false)'),('case "Processes":return (d.processes||[])','case "Processes":return (d.processes_sampled?d.processes||[]:[])'),('case "System logs":return','''case "Performance & reliability": {
            const p=d.performance||{}, psi=p.pressure||{}, sleep=p.suspend||{};
            return ["cpu","memory","io"].map(k=>M.kv(k+" pressure · avg10",val(((psi[k]||{}).some||{}).avg10,"%"))).concat([M.kv("Suspend successes",val(sleep.success)),M.kv("Suspend failures",val(sleep.fail)),M.kv("Kernel sleep modes",val(p.sleep_modes)),M.kv("Frame pacing","Requires explicit frame trace"),M.kv("Watchdog","GUI event loop only; not display or hardware verification")]);
        }
        case "System logs":return'''),('["Processes","Hardware diagnostics","System logs"]','["Processes","Hardware diagnostics","System logs","Performance & reliability"]')])
        edit(shell/'FoundationSettings.qml',[('onClicked:deviceApi.refresh()','onClicked:deviceApi.refreshNow(false)')])
        shutil.copy2(owner/'runtime/spyder-shell-performance.conf',d/'spyder-shell-performance.conf')
        d.rename(dest)
    return dest
if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('Usage: stage_performance.py REPO OUTPUT')
    print(stage(*sys.argv[1:]))
