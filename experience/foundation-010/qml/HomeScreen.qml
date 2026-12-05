import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI
import "Navigation.js" as Nav
Item {
    id: root
    required property QtObject tokens
    required property var snapshot
    signal appRequested(string name)
    signal panelRequested(string name)
    Rectangle { anchors.fill:parent; color:root.tokens.background }
    ColumnLayout {
        anchors.fill:parent; anchors.topMargin:62; anchors.bottomMargin:14; anchors.leftMargin:20; anchors.rightMargin:20; spacing:16
        RowLayout { Layout.fillWidth:true
            Text { Layout.fillWidth:true; text:"Spyder."; color:root.tokens.ink; font.pixelSize:42; font.weight:Font.DemiBold }
            UI.ActionPill { tokens:root.tokens; text:"Control"; implicitWidth:92; onClicked:root.panelRequested("control") }
        }
        Text { text:"FOUNDATION 0.1"; color:root.tokens.muted; font.pixelSize:11; font.letterSpacing:2 }
        Rectangle { Layout.fillWidth:true; implicitHeight:140; radius:28; color:root.tokens.surface
            ColumnLayout { anchors.fill:parent; anchors.margins:16; spacing:6
                Text { text:"System overview"; color:root.tokens.ink; font.pixelSize:19; font.weight:Font.DemiBold }
                RowLayout { Layout.fillWidth:true
                    ColumnLayout { Layout.fillWidth:true; Text { text:"Memory"; color:root.tokens.muted }; Text { text:root.snapshot.memory_used_kib==null?"—":Math.round(root.snapshot.memory_used_kib/1024)+" MiB"; color:root.tokens.ink; font.pixelSize:22 } }
                    ColumnLayout { Layout.fillWidth:true; Text { text:"Thermal"; color:root.tokens.muted }; Text { text:Nav.metric(root.snapshot.max_thermal_c," °C"); color:root.tokens.ink; font.pixelSize:22 } }
                }
                Item { Layout.fillHeight:true }
            }
            TapHandler { onTapped:root.appRequested("system") }
        }
        RowLayout { Layout.fillWidth:true; spacing:12
            Repeater { model:[{key:"settings",title:"Settings",symbol:"⚙"},{key:"system",title:"System",symbol:"≋"}]
                delegate:UI.AppTile { required property var modelData; Layout.fillWidth:true; tokens:root.tokens; app:modelData; onClicked:root.appRequested(app.key) }
            }
        }
        Item { Layout.fillHeight:true }
        UI.ActionPill { Layout.fillWidth:true; tokens:root.tokens; text:"Recent applications"; onClicked:root.panelRequested("recent") }
    }
}
