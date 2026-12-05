import QtQuick
import QtQuick.Layouts
import "../components" as UI
Item {
    id:root
    required property QtObject tokens
    required property var app
    signal closeRequested()
    ColumnLayout {
        anchors.fill:parent; anchors.margins:20; spacing:12
        Item { Layout.fillHeight:true }
        Text { Layout.fillWidth:true; text:root.app?root.app.symbol:"◇"; color:root.tokens.ink; font.pixelSize:48; horizontalAlignment:Text.AlignHCenter }
        Text { Layout.fillWidth:true; text:root.app?root.app.title:"Application"; color:root.tokens.ink; font.pixelSize:30; horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap }
        Text { Layout.fillWidth:true; text:"System application not connected. This preview cannot launch an application or access protected data."; color:root.tokens.muted; font.pixelSize:14; horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap }
        Item { Layout.fillHeight:true }
        UI.ActionPill { Layout.fillWidth:true; tokens:root.tokens; text:"Close"; onClicked:root.closeRequested() }
    }
}
