import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: root
    required property QtObject tokens
    property string detail: ""
    property string symbol: ""
    property bool secondary: false
    implicitHeight: detail.length ? 60 : 50
    implicitWidth: 200
    Accessible.name: text + (detail.length ? ", " + detail : "")
    background: Rectangle { radius: 15; color: root.tokens.ink; opacity: root.down ? 0.10 : root.activeFocus ? 0.07 : 0 }
    contentItem: RowLayout {
        spacing: 12
        Text { visible: root.symbol.length>0; Layout.preferredWidth: 26; text: root.symbol; font.pixelSize: 21; color: root.tokens.ink; horizontalAlignment: Text.AlignHCenter }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 3
            Text { Layout.fillWidth: true; text: root.text; color: root.tokens.ink; font.pixelSize: root.secondary ? 17 : 23; font.weight: Font.Medium; elide: Text.ElideRight }
            Text { visible: root.detail.length>0; Layout.fillWidth: true; text: root.detail; color: root.tokens.muted; font.pixelSize: 12; elide: Text.ElideRight }
        }
    }
}
