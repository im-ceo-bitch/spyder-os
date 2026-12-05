import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 360; height: 740
    minimumWidth: 320; minimumHeight: 460
    visible: true
    title: "Spyder OS"
    color: dark ? "#101010" : "#F6F6F6"
    property bool dark: false
    property int page: 0
    readonly property color ink: dark ? "#F5F5F5" : "#161616"
    readonly property color subtle: dark ? "#A0A0A0" : "#626262"
    readonly property color surface: dark ? "#202020" : "#FFFFFF"
    function metric(value, suffix) {
        return value === null || value === undefined ? "Unavailable" : String(value) + suffix
    }
    component Heading: Text {
        color: root.ink; font.pixelSize: 34; font.weight: Font.DemiBold
        Layout.fillWidth: true; wrapMode: Text.WordWrap
    }
    component Detail: Text {
        color: root.subtle; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
    }
    component Metric: Rectangle {
        id: tile
        property string label: ""
        property string value: ""
        radius: 20; color: root.surface
        // Only the explicit diagnostic run drives continuous motion.
        transform: Translate { id: traceMotion }
        SequentialAnimation {
            running: frameBenchmark && tile.visible
            loops: Animation.Infinite
            NumberAnimation { target: traceMotion; property: "y"; from: 0; to: 6; duration: 500; easing.type: Easing.InOutQuad }
            NumberAnimation { target: traceMotion; property: "y"; from: 6; to: 0; duration: 500; easing.type: Easing.InOutQuad }
        }
        Layout.fillWidth: true; Layout.preferredHeight: 112
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: 6
            Text { text: tile.label; color: root.subtle; font.pixelSize: 14 }
            Text { text: tile.value; color: root.ink; font.pixelSize: 23; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
            Item { Layout.fillHeight: true }
        }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 20; spacing: 16
        RowLayout {
            Layout.fillWidth: true
            Text { text: "Spyder."; color: root.ink; font.pixelSize: 24; font.weight: Font.Bold }
            Item { Layout.fillWidth: true }
            Text { text: "0.1"; color: root.subtle; font.pixelSize: 14 }
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: availableWidth
            clip: true
            ColumnLayout {
                width: scroll.availableWidth; spacing: 14
                Heading { text: root.page === 0 ? "System" : "Settings" }
                Detail { text: root.page === 0 ? "Foundation 0.1 · " + monitor.status : "System preferences" }
                GridLayout {
                    visible: root.page === 0
                    columns: 2; rowSpacing: 10; columnSpacing: 10; Layout.fillWidth: true
                    Metric { label: "Memory"; value: monitor.snapshot.memory_used_kib === null || monitor.snapshot.memory_used_kib === undefined ? "Unavailable" : (monitor.snapshot.memory_used_kib / 1024).toFixed(0) + " MiB" }
                    Metric { label: "Thermal max"; value: root.metric(monitor.snapshot.max_thermal_c, " °C") }
                    Metric { label: "Battery"; value: root.metric(monitor.snapshot.battery_percent, "%") }
                    Metric { label: "CPU policies"; value: root.metric(monitor.snapshot.cpu_policies, "") }
                    Metric { label: "Sleep mode"; value: root.metric(monitor.snapshot.sleep_active, "") }
                    Metric { label: "Power advisory"; value: root.metric(monitor.snapshot.advisory, "") }
                }
                Detail { visible: root.page === 0; text: "Sleep mode is a configured kernel mode, not evidence of successful suspend. Performance and battery targets require physical measurements." }
                Button { visible: root.page === 0; text: "Refresh"; Layout.fillWidth: true; onClicked: monitor.refresh() }
                Rectangle {
                    visible: root.page === 1; Layout.fillWidth: true; Layout.preferredHeight: 76; radius: 20; color: root.surface
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 16
                        Text { text: "Dark appearance"; color: root.ink; font.pixelSize: 17; Layout.fillWidth: true }
                        Switch { checked: root.dark; onToggled: root.dark = checked }
                    }
                }
                Detail { visible: root.page === 1; text: "Appearance applies to this session. Hardware power controls are locked until device validation." }
                Detail { visible: root.page === 1; text: "About · Spyder OS Foundation 0.1 / engineering build" }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Button { text: "System"; checked: root.page === 0; checkable: true; Layout.fillWidth: true; onClicked: root.page = 0 }
            Button { text: "Settings"; checked: root.page === 1; checkable: true; Layout.fillWidth: true; onClicked: root.page = 1 }
        }
    }
}
