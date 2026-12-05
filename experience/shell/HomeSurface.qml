import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

Item {
    id:root
    required property QtObject tokens
    required property QtObject catalog
    property bool minimal:false
    property real controlsOpacity:1
    signal routeRequested(string route)
    signal appRequested(string key)
    signal minimalRequested()
    signal lockRequested()
    signal themeRequested()
    Rectangle { anchors.fill:parent; color:root.tokens.background }
    Rectangle { width:parent.width*0.9; height:width; radius:width/2; x:-width*0.4; y:parent.height*0.08; color:root.tokens.dark?"#34313e":"#d1cfe1"; opacity:0.72 }
    Rectangle { width:parent.width*0.8; height:width; radius:width/2; x:parent.width*0.64; y:parent.height*0.38; color:root.tokens.dark?"#343039":"#ded0d4"; opacity:0.65 }
    ColumnLayout {
        anchors.fill:parent; anchors.margins:16; spacing:10
        RowLayout {
            Layout.fillWidth:true; opacity:root.controlsOpacity
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:"Inbox"; onClicked:root.routeRequested("inbox") }
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:"Control"; onClicked:root.routeRequested("control") }
        }
        ScrollView {
            id:scroll; Layout.fillWidth:true; Layout.fillHeight:true; clip:true; contentWidth:availableWidth
            ColumnLayout {
                width:scroll.availableWidth; spacing:12
                Text { Layout.fillWidth:true; text:root.minimal?"Private.":"Your world."; color:root.tokens.ink; font.pixelSize:36; font.weight:Font.DemiBold; elide:Text.ElideRight }
                Text { Layout.fillWidth:true; text:"Experience preview · no verified security state"; color:root.tokens.muted; font.pixelSize:11; wrapMode:Text.WordWrap }
                Rectangle {
                    visible:!root.minimal; Layout.fillWidth:true; implicitHeight:104; radius:26; color:root.tokens.surface
                    ColumnLayout { anchors.fill:parent; anchors.margins:15; spacing:5
                        Text { text:"SPYDER ID"; color:root.tokens.muted; font.pixelSize:11; font.letterSpacing:2 }
                        Text { Layout.fillWidth:true; text:"Private by design."; color:root.tokens.ink; font.pixelSize:23; font.weight:Font.DemiBold; elide:Text.ElideRight }
                        Text { Layout.fillWidth:true; text:"Identity service unavailable"; color:root.tokens.muted; font.pixelSize:12; elide:Text.ElideRight }
                    }
                }
                GridLayout {
                    visible:!root.minimal; Layout.fillWidth:true; columns:4; columnSpacing:4; rowSpacing:4
                    Repeater { model:root.catalog.apps
                        delegate:UI.AppTile { required property var modelData; Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; app:modelData; onClicked:root.appRequested(app.key) }
                    }
                }
                GridLayout {
                    Layout.fillWidth:true; columns:2; columnSpacing:8; rowSpacing:8
                    Repeater { model:[{n:"Widgets",r:"widgets"},{n:"Security",r:"security"},{n:"Applications",r:"apps"},{n:"Spyder Edge",r:"edge"}]
                        delegate:UI.ActionPill { required property var modelData; Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:modelData.n; onClicked:root.routeRequested(modelData.r) }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth:true; opacity:root.controlsOpacity
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:root.minimal?"Dashboard":"Minimal"; onClicked:root.minimalRequested() }
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:"Lock preview"; onClicked:root.lockRequested() }
        }
        Rectangle {
            visible:!root.minimal; Layout.fillWidth:true; implicitHeight:78; radius:26; color:root.tokens.surface; border.color:root.tokens.outline; border.width:1; opacity:root.controlsOpacity
            RowLayout { anchors.fill:parent; anchors.margins:6; spacing:4
                Repeater { model:root.catalog.dock(); delegate:UI.AppTile { required property var modelData; Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; app:modelData; compact:true; onClicked:root.appRequested(app.key) } }
            }
        }
        RowLayout {
            Layout.fillWidth:true; opacity:root.controlsOpacity
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:root.tokens.dark?"Light":"Dark"; onClicked:root.themeRequested() }
            UI.ActionPill { Layout.fillWidth:true; Layout.minimumWidth:0; tokens:root.tokens; text:"Recent"; onClicked:root.routeRequested("recent") }
        }
        Rectangle { Layout.alignment:Qt.AlignHCenter; width:88; height:4; radius:2; color:root.tokens.muted }
    }
}
