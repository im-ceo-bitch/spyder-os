#pragma once
#include <QObject>
#include <QProcess>
#include <QTimer>
#include <QSettings>
#include <QJsonDocument>
#include <QJsonObject>
#include <QVariantMap>
#include <QCoreApplication>
#include <QDir>
class DeviceBridge final : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantMap data READ data NOTIFY changed)
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
    Q_PROPERTY(QString message READ message NOTIFY changed)
    Q_PROPERTY(QVariantMap preferences READ preferences NOTIFY preferencesChanged)
public:
    DeviceBridge(): prefs(QDir::homePath()+"/foundation-011.ini", QSettings::IniFormat) {
        deadline.setSingleShot(true); deadline.setInterval(4000);
        connect(&deadline,&QTimer::timeout,this,[this]{process.kill();});
        connect(&process,&QProcess::errorOccurred,this,[this](QProcess::ProcessError e){if(e==QProcess::FailedToStart){deadline.stop(); working=false; note="Device API unavailable"; emit changed();}});
        connect(&process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished),this,[this](int code,QProcess::ExitStatus status){
            deadline.stop(); working=false;
            const auto doc=QJsonDocument::fromJson(process.readAllStandardOutput()); const auto obj=doc.object();
            if(status!=QProcess::NormalExit||code!=0||!doc.isObject()||obj.contains("error")){note=obj.value("error").toString("Device API unavailable"); if(operation=="snapshot") values.clear();}
            else if(operation=="snapshot" && obj.value("schema").toInt()==1){values=obj.toVariantMap();note="Live snapshot";}
            else if(operation=="brightness" && obj.contains("brightness")){values.insert("brightness",obj.value("brightness").toObject().toVariantMap());note="Brightness readback verified";}
            else {note="Invalid device API response"; if(operation=="snapshot") values.clear();}
            emit changed();
        });
    }
    QVariantMap data() const{return values;} bool busy() const{return working;} QString message() const{return note;}
    QVariantMap preferences() const {return {{"dark",prefs.value("dark",true).toBool()},{"reduceMotion",prefs.value("reduceMotion",false).toBool()},{"reducedTransparency",prefs.value("reducedTransparency",false).toBool()}};}
    Q_INVOKABLE void savePreference(const QString &key,bool value){if(key!="dark"&&key!="reduceMotion"&&key!="reducedTransparency")return; prefs.setValue(key,value);prefs.sync();if(prefs.status()!=QSettings::NoError){note="Preference storage unavailable";emit changed();}emit preferencesChanged();}
    Q_INVOKABLE void refresh(){run({"snapshot"});}
    Q_INVOKABLE void brightness(int percent){if(percent>=5&&percent<=100)run({"brightness",QString::number(percent)});}
 signals: void changed();void preferencesChanged();
 private:
    void run(QStringList args){if(working)return;working=true;operation=args.first();note="Reading device…";emit changed();process.setProgram("/usr/bin/python3");args.prepend(QCoreApplication::applicationDirPath()+"/device-api/device.py");process.setArguments(args);deadline.start();process.start();}
    QSettings prefs;QProcess process;QTimer deadline;QVariantMap values;QString note="Not sampled",operation;bool working=false;
};
