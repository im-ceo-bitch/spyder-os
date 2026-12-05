import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

ScrollView {
    id: root
    required property QtObject tokens
    required property var enabledWidgets
    signal toggleRequested(string key)
    signal closeRequested()
    property bool editing:false
    clip:true; contentWidth:availableWidth
    ColumnLayout {
        width:root.availableWidth; spacing:12
        Text { Layout.fillWidth:true; Layout.margins:16; text:"Your space."; color:root.tokens.ink; font.pixelSize:32; font.weight:Font.DemiBold; wrapMode:Text.WordWrap }
        UI.ActionPill { Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; tokens:root.tokens; text:root.editing?"Done editing":"Edit widgets"; onClicked:root.editing=!root.editing }
        Repeater {
            model:[{key:"wallet",title:"Spyder Pay",value:"••••••",detail:"Balance hidden"},{key:"inbox",title:"Private Inbox",value:"—",detail:"Service unavailable"},{key:"files",title:"Files",value:"—",detail:"Private storage"},{key:"companion",title:"My iPhone",value:"—",detail:"No paired device verified"},{key:"network",title:"Spyder Network",value:"—",detail:"State unavailable"},{key:"kelvin",title:"Kelvin",value:"—",detail:"Service unavailable"}]
            delegate: Rectangle {
                id: card
                required property var modelData
                Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; implicitHeight:112; radius:23
                visible:root.editing||Boolean(root.enabledWidgets[modelData.key]); color:root.tokens.glass; opacity:0.94
                ColumnLayout {
                    anchors.fill:parent; anchors.margins:12; spacing:4
                    Text { Layout.fillWidth:true; text:card.modelData.title; color:root.tokens.muted; font.pixelSize:12; elide:Text.ElideRight }
                    Text { Layout.fillWidth:true; text:card.modelData.value; color:root.tokens.ink; font.pixelSize:25; font.weight:Font.DemiBold }
                    Text { Layout.fillWidth:true; text:card.modelData.detail; color:root.tokens.muted; font.pixelSize:11; elide:Text.ElideRight }
                    CheckBox { visible:root.editing; text:"Show"; checked:Boolean(root.enabledWidgets[card.modelData.key]); onClicked:root.toggleRequested(card.modelData.key) }
                }
            }
        }
        UI.ActionPill { Layout.fillWidth:true; Layout.margins:16; tokens:root.tokens; text:"Close"; onClicked:root.closeRequested() }
    }
}
