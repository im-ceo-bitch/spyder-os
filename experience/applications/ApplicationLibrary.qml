import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

Item {
    id:root
    required property QtObject tokens
    required property QtObject catalog
    signal appRequested(string key)
    signal closeRequested()
    ColumnLayout {
        anchors.fill:parent; anchors.margins:16; spacing:12
        Text { Layout.fillWidth:true; text:"Applications."; color:root.tokens.ink; font.pixelSize:29; font.weight:Font.DemiBold; wrapMode:Text.WordWrap }
        TextField {
            id:query; Layout.fillWidth:true; placeholderText:"Search"; color:root.tokens.ink; placeholderTextColor:root.tokens.muted
            Accessible.name:"Search first-party applications"; font.pixelSize:16; implicitHeight:48
            background:Rectangle { radius:24; color:root.tokens.glass; border.color:root.tokens.outline; border.width:1 }
        }
        Text { Layout.fillWidth:true; text:"First-party catalog · preview only"; color:root.tokens.muted; font.pixelSize:11; wrapMode:Text.WordWrap }
        ListView {
            id:list; Layout.fillWidth:true; Layout.fillHeight:true; clip:true; spacing:6; model:root.catalog.filtered(query.text)
            delegate:UI.OverlayRow { required property var modelData; width:list.width; tokens:root.tokens; text:modelData.title; symbol:modelData.symbol; secondary:true; onClicked:root.appRequested(modelData.key) }
        }
        Text { visible:list.count===0; Layout.fillWidth:true; text:"No matching applications"; color:root.tokens.muted; wrapMode:Text.WordWrap }
        UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:"Close"; onClicked:root.closeRequested() }
    }
}
