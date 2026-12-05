import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI
import "Navigation.js" as Nav
Item {
    id:root
    required property QtObject tokens
    required property var snapshot
    required property string status
    signal refreshRequested()
    signal backRequested()
    Rectangle { anchors.fill:parent; color:root.tokens.background }
    ColumnLayout { anchors.fill:parent; anchors.margins:18; spacing:12
        RowLayout { Layout.fillWidth:true
            UI.ActionPill { tokens:root.tokens; text:"‹"; implicitWidth:48; onClicked:root.backRequested() }
            Text { Layout.fillWidth:true; text:"System."; color:root.tokens.ink; font.pixelSize:34; font.weight:Font.DemiBold }
            UI.ActionPill { tokens:root.tokens; text:"↻"; implicitWidth:48; onClicked:root.refreshRequested() }
        }
        Text { text:root.status; color:root.tokens.muted; font.pixelSize:13 }
        ScrollView { id:scroll; Layout.fillWidth:true; Layout.fillHeight:true; contentWidth:availableWidth; clip:true
            GridLayout { width:scroll.availableWidth; columns:2; rowSpacing:10; columnSpacing:10
                Repeater { model:[{n:"Memory",v:root.snapshot.memory_used_kib==null?"Unavailable":Math.round(root.snapshot.memory_used_kib/1024)+" MiB"},{n:"Thermal max",v:Nav.metric(root.snapshot.max_thermal_c," °C")},{n:"Battery",v:Nav.metric(root.snapshot.battery_percent,"%")},{n:"CPU policies",v:Nav.metric(root.snapshot.cpu_policies,"")},{n:"Thermal zones",v:Nav.metric(root.snapshot.thermal_zones,"")},{n:"Uptime",v:root.snapshot.uptime_seconds==null?"Unavailable":Math.floor(root.snapshot.uptime_seconds/60)+" min"},{n:"Sleep",v:Nav.metric(root.snapshot.sleep_active,"")},{n:"Battery state",v:Nav.metric(root.snapshot.battery_status,"")}]
                    delegate:Rectangle { required property var modelData; Layout.fillWidth:true; Layout.minimumWidth:0; implicitHeight:108; radius:22; color:root.tokens.surface
                        ColumnLayout { anchors.fill:parent; anchors.margins:12; spacing:6
                            Text { Layout.fillWidth:true; text:modelData.n; color:root.tokens.muted; elide:Text.ElideRight }
                            Text { Layout.fillWidth:true; text:modelData.v; color:root.tokens.ink; font.pixelSize:21; font.weight:Font.DemiBold; wrapMode:Text.WordWrap }
                            Item { Layout.fillHeight:true }
                        }
                    }
                }
            }
        }
    }
}
