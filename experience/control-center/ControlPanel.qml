import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

ScrollView {
    id: root
    required property QtObject tokens
    signal closeRequested()
    signal routeRequested(string name)
    property int brightness: 45
    property int volume: 70
    property bool wifi: true
    property bool bluetooth: false
    property string mode: "Network"
    clip: true
    contentWidth: availableWidth
    component Tile: AbstractButton {
        id: tile
        property string detail: ""
        property bool selected: false
        Layout.fillWidth: true; implicitHeight: 78
        background: Rectangle { radius: 23; color: tile.selected ? root.tokens.ink : root.tokens.glass; opacity: tile.down ? 0.75 : 0.92 }
        contentItem: ColumnLayout {
            spacing: 4
            Text { Layout.fillWidth: true; text: tile.text; font.pixelSize: 17; font.weight: Font.DemiBold; color: tile.selected?root.tokens.background:root.tokens.ink; elide: Text.ElideRight }
            Text { Layout.fillWidth: true; text: tile.detail; font.pixelSize: 12; color: tile.selected?root.tokens.background:root.tokens.muted; elide: Text.ElideRight }
        }
    }
    component VerticalControl: Item {
        id: reg
        property string title: ""
        property int value: 45
        signal changed(int amount)
        Layout.fillWidth: true; Layout.preferredHeight: 174
        Rectangle { anchors.fill: parent; radius: 25; color: root.tokens.glass; opacity: 0.96 }
        Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: Math.max(0,parent.height*reg.value/100); radius: Math.min(25,height/2); color: root.tokens.ink }
        Slider {
            anchors.fill: parent; orientation: Qt.Vertical; from: 0; to: 100; value: reg.value
            background: Item {}; handle: Item { width: 0; height: 0 }
            Accessible.name: reg.title + " (preview)"
            onMoved: reg.changed(Math.round(value))
        }
        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.top; anchors.topMargin: 12; text: reg.title; font.pixelSize: 12; color: reg.value>88?root.tokens.background:root.tokens.ink }
        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 12; text: reg.value+"%"; font.pixelSize: 18; font.weight: Font.DemiBold; color: reg.value>24?root.tokens.background:root.tokens.ink }
    }
    ColumnLayout {
        width: root.availableWidth; spacing: 12
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 14
            Text { Layout.fillWidth:true; text:"Control."; color:root.tokens.ink; font.pixelSize:34; font.weight:Font.DemiBold }
            UI.ActionPill { tokens:root.tokens; text:"Done"; onClicked:root.closeRequested() }
        }
        Text { Layout.fillWidth:true; Layout.leftMargin:18; Layout.rightMargin:18; text:"Preview · controls do not change device settings"; color:root.tokens.muted; font.pixelSize:12; wrapMode:Text.WordWrap }
        Rectangle {
            Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; implicitHeight:142; radius:28; color:root.tokens.glass; opacity:0.97
            ColumnLayout {
                anchors.fill:parent; anchors.margins:14; spacing:8
                Text { text:"CONNECTION MODE"; color:root.tokens.muted; font.pixelSize:11; font.letterSpacing:1.2 }
                Text { text:root.mode; color:root.tokens.ink; font.pixelSize:28; font.weight:Font.DemiBold }
                RowLayout {
                    Layout.fillWidth:true; spacing:5
                    Repeater {
                        model:["Network","Local","Isolation"]
                        delegate: UI.ActionPill { required property string modelData; Layout.fillWidth:true; Layout.minimumWidth:0; implicitWidth:65; tokens:root.tokens; text:modelData; prominent:root.mode===modelData; onClicked:root.mode=modelData }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; spacing:10
            ColumnLayout {
                Layout.fillWidth:true; spacing:8
                Tile { text:"Wi-Fi"; detail:root.wifi?"On · demo":"Off · demo"; selected:root.wifi; onClicked:root.wifi=!root.wifi }
                Tile { text:"Bluetooth"; detail:root.bluetooth?"On · demo":"Off · demo"; selected:root.bluetooth; onClicked:root.bluetooth=!root.bluetooth }
            }
            VerticalControl { title:"Display"; value:root.brightness; onChanged: amount=>root.brightness=amount }
            VerticalControl { title:"Sound"; value:root.volume; onChanged: amount=>root.volume=amount }
        }
        RowLayout {
            Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; spacing:8
            Tile { text:"OneSIM"; detail:"Unavailable"; enabled:false }
            Tile { text:"Security"; detail:"Open center"; onClicked:root.routeRequested("security") }
        }
        UI.ActionPill { Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:16; tokens:root.tokens; text:"Spyder Edge"; onClicked:root.routeRequested("edge") }
        Item { Layout.preferredHeight:16 }
    }
}
