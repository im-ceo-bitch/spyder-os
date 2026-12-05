import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: root
    required property QtObject tokens
    required property var app
    property bool compact: false
    implicitWidth: 66; implicitHeight: compact ? 66 : 86
    Accessible.name: app.title
    background: Rectangle { radius: 18; color:root.tokens.ink; opacity:root.down?0.10:root.activeFocus?0.07:0; border.color:root.tokens.outline; border.width:root.activeFocus?1:0 }
    contentItem: ColumnLayout {
        spacing: 4
        Rectangle {
            Layout.alignment:Qt.AlignHCenter; Layout.preferredWidth:Math.min(54,root.width-6); Layout.preferredHeight:width
            radius:16; color:root.tokens.glass; border.color:root.tokens.outline; border.width:1
            Text { anchors.centerIn:parent; text:root.app.symbol; color:root.tokens.ink; font.pixelSize:25 }
        }
        Text { visible:!root.compact; Layout.fillWidth:true; text:root.app.title; color:root.tokens.ink; font.pixelSize:11; horizontalAlignment:Text.AlignHCenter; elide:Text.ElideRight }
    }
}
