#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QProcess>
#include <QTimer>
#include <QJsonDocument>
#include <QJsonObject>
#include <QVariantMap>
#include <QCoreApplication>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QDebug>
#include <QFile>
#include <QJsonArray>
#include <QSGRendererInterface>
#include <memory>
#include "frame_trace.h"

class Monitor final : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantMap snapshot READ snapshot NOTIFY changed)
    Q_PROPERTY(QString status READ status NOTIFY changed)
public:
    Monitor() {
        timer.setInterval(5000);
        timeout.setSingleShot(true);
        timeout.setInterval(3000);
        connect(&timer, &QTimer::timeout, this, &Monitor::refresh);
        connect(&timeout, &QTimer::timeout, this, [this] { process.kill(); });
        connect(&process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) { timeout.stop(); unavailable(); }
        });
        connect(&process, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
                [this](int code, QProcess::ExitStatus exit) {
            timeout.stop();
            QJsonParseError error;
            const auto doc = QJsonDocument::fromJson(process.readAllStandardOutput(), &error);
            if (code != 0 || exit != QProcess::NormalExit || error.error != QJsonParseError::NoError || !doc.isObject() || doc.object().value("schema").toInt() != 1) {
                unavailable(); return;
            }
            values = doc.object().toVariantMap(); state = "Live snapshot"; emit changed();
        });
        connect(qGuiApp, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState s) {
            if (s == Qt::ApplicationActive) { timer.start(); refresh(); }
            else { timer.stop(); if (process.state() != QProcess::NotRunning) process.kill(); }
        });
        timer.start();
        refresh();
    }
    QVariantMap snapshot() const { return values; }
    QString status() const { return state; }
    Q_INVOKABLE void refresh() {
        if (process.state() != QProcess::NotRunning) return;
        const auto binary = QCoreApplication::applicationDirPath() + "/spyder-system";
        process.setProgram(binary);
        process.setArguments({"snapshot"});
        timeout.start(); process.start();
    }
signals:
    void changed();
private:
    void unavailable() { values.clear(); state = "Telemetry unavailable"; emit changed(); }
    QVariantMap values;
    QString state = "Connecting";
    QProcess process;
    QTimer timer, timeout;
};
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQuickStyle::setStyle("Basic");
    const auto args = app.arguments();
    const int benchmark = args.indexOf("--frame-trace");
    if (benchmark >= 0 && (benchmark + 1 >= args.size() || args.at(benchmark + 1).startsWith("--") || args.contains("--self-test"))) return 2;
    Monitor monitor;
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("monitor", &monitor);
    engine.rootContext()->setContextProperty("frameBenchmark", benchmark >= 0);
    engine.loadFromModule("Spyder.Shell", "Main");
    if (engine.rootObjects().isEmpty()) return 1;
    if (benchmark >= 0) {
        auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
        if (!window) return 2;
        const QString path = args.at(benchmark + 1);
        auto trace = std::make_shared<FrameTrace>();
        QObject::connect(window, &QQuickWindow::frameSwapped, &app,
                         [trace] { trace->record(); }, Qt::DirectConnection);
        QTimer::singleShot(3000, &app, [trace, window, path, &app] {
            trace->start();
            QTimer::singleShot(60000, &app, [trace, window, path, &app] {
                const auto result = trace->stop();
                QJsonArray samples;
                for (const auto ns : result.timestamps) samples.append(static_cast<double>(ns));
                QJsonObject report{{"schema", 1}, {"source", "qt-frame-swapped"},
                    {"workload", "system-card-motion-v1"}, {"overflow", result.overflow},
                    {"duration_ns", static_cast<double>(result.durationNs)},
                    {"graphics_api", static_cast<int>(window->rendererInterface()->graphicsApi())},
                    {"platform", QGuiApplication::platformName()}, {"timestamps_ns", samples}};
                QFile file(path);
                const auto data = QJsonDocument(report).toJson(QJsonDocument::Compact);
                if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly) || file.write(data) != data.size() || !file.flush()) {
                    qCritical() << "Could not write frame trace"; app.exit(4); return;
                }
                file.close(); app.exit(result.overflow ? 5 : 0);
            });
        });
        return app.exec();
    }
    if (app.arguments().contains("--self-test")) {
        auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
        if (!window) return 2;
        bool frame = false;
        auto check = [&] {
            const auto snapshot = monitor.snapshot();
            const auto total = snapshot.value("memory_total_kib");
            const auto used = snapshot.value("memory_used_kib");
            if (frame && monitor.status() == "Live snapshot" && !total.isNull() && !used.isNull()
                && total.toLongLong() > 0 && used.toLongLong() >= 0
                && used.toLongLong() <= total.toLongLong()) app.exit(0);
        };
        QObject::connect(window, &QQuickWindow::frameSwapped, &app, [&] { frame = true; check(); }, Qt::QueuedConnection);
        QObject::connect(&monitor, &Monitor::changed, &app, check);
        QTimer::singleShot(18000, &app, [&] { qCritical() << "UI self-test timed out"; app.exit(3); });
        window->update();
        return app.exec();
    }
    return app.exec();
}
#include "main.moc"
