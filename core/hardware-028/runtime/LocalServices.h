#pragma once
#include <QObject>
#include <QProcess>
#include <QTimer>
#include <QCoreApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QVariantMap>
#include <QByteArray>
#include <QStringList>
class LocalServices final : public QObject {
    Q_OBJECT
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
    Q_PROPERTY(QVariantMap response READ response NOTIFY changed)
public:
    LocalServices() {
        deadline.setSingleShot(true);deadline.setInterval(28000);
        connect(&deadline,&QTimer::timeout,this,[this]{process.kill();});
        connect(&process,&QProcess::started,this,[this]{process.write(payload);payload.clear();process.closeWriteChannel();});
        connect(&process,&QProcess::errorOccurred,this,[this](QProcess::ProcessError e){if(e==QProcess::FailedToStart)finish({{"ok",false},{"error",QStringLiteral("Service unavailable")}});});
        connect(&process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished),this,[this](int,QProcess::ExitStatus status){
            const auto bytes=process.readAllStandardOutput();const auto doc=QJsonDocument::fromJson(bytes);
            if(status!=QProcess::NormalExit||bytes.size()>131072||!doc.isObject()||!doc.object().value("ok").isBool())finish({{"ok",false},{"error",QStringLiteral("Service unavailable")}});
            else finish(doc.object().toVariantMap());
        });
    }
    bool busy() const{return working;} QVariantMap response() const{return result;}
    Q_INVOKABLE bool request(const QString &service,const QVariantMap &request) {
        if(working|| (service!="hardware"&&service!="connectivity"))return false;
        const auto raw=QJsonDocument::fromVariant(request).toJson(QJsonDocument::Compact);
        if(raw.size()>4095)return false;
        payload=raw+'\n';working=true;result.clear();emit changed();
        process.setProgram("/usr/bin/python3");process.setArguments({QCoreApplication::applicationDirPath()+"/hardware-028/service_client.py",service});deadline.start();process.start();return true;
    }
signals:void changed();
private:
    void finish(const QVariantMap &r){deadline.stop();payload.clear();working=false;result=r;emit changed();}
    QProcess process;QTimer deadline;QByteArray payload;QVariantMap result;bool working=false;
};
