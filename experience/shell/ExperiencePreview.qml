import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../design-system" as Design
import "../components" as Components

// Isolated developer preview; not registered as the production Shell.
ApplicationWindow {
    id: window
    width: 360; height: 740; minimumWidth: 320; minimumHeight: 460
    visible: true; title: "Spyder Experience · Lock Surface preview"
    property bool showLock: true
    Design.Tokens { id: theme }
    color: theme.background
    Loader {
        anchors.fill: parent; active: window.showLock
        sourceComponent: LockSurface {
            tokens: theme; preview: true; clockRunning: window.active
            onPreviewDismissRequested: window.showLock = false
        }
    }
    ColumnLayout {
        anchors.centerIn: parent; width: parent.width - 36; spacing: 12
        visible: !window.showLock
        Text { Layout.fillWidth: true; text: "Experience Lab"; color: theme.ink; font.pixelSize: 30; font.weight: Font.DemiBold }
        Text { Layout.fillWidth: true; text: "Visual preview only. Existing production Shell remains unchanged."; wrapMode: Text.WordWrap; color: theme.muted }
        Components.ActionPill { Layout.fillWidth: true; tokens: theme; prominent: true; text: "Open lock preview"; onClicked: window.showLock = true }
        Components.ActionPill { Layout.fillWidth: true; tokens: theme; text: theme.dark ? "Light appearance" : "Dark appearance"; onClicked: theme.dark = !theme.dark }
    }
}
