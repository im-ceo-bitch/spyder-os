import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

Item {
    id:root
    required property QtObject tokens
    property string filter:"All"
    signal closeRequested()
    ColumnLayout {
        anchors.fill:parent; anchors.margins:16; spacing:12
        Text { Layout.fillWidth:true; text:"Inbox."; color:root.tokens.ink; font.pixelSize:34; font.weight:Font.DemiBold }
        Text { Layout.fillWidth:true; text:"Private communications"; color:root.tokens.muted; font.pixelSize:13; wrapMode:Text.WordWrap }
        GridLayout { Layout.fillWidth:true; columns:2; rowSpacing:6; columnSpacing:6
            Repeater { model:["All","Security","Documents","Finance"]
                delegate:UI.ActionPill { required property string modelData; Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:modelData; prominent:root.filter===modelData; onClicked:root.filter=modelData }
            }
        }
        Item { Layout.fillHeight:true }
        Text { Layout.fillWidth:true; text:"No connected service"; color:root.tokens.ink; font.pixelSize:23; horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap }
        Text { Layout.fillWidth:true; text:root.filter+" · notification history unavailable. No message contents are loaded."; color:root.tokens.muted; font.pixelSize:13; horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap }
        Item { Layout.fillHeight:true }
        UI.ActionPill { Layout.fillWidth:true; tokens:root.tokens; text:"Close"; onClicked:root.closeRequested() }
    }
}
