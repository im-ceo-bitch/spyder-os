import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI
import "../core-motion" as Motion
import "SettingsModel.js" as M
Item {
    id:root
    required property QtObject tokens
    required property var snapshot
    required property string status
    signal refreshRequested()
    signal backRequested()
    property string section:""
    readonly property var deviceData:deviceApi.data || ({})
    property var history:[]
    property bool live:true
    Motion.MotionDriver { id:pageMotion; progress:1 }
    function navigate(s){section=s;scroll.contentItem.contentY=0;pageMotion.snap(0);pageMotion.settle(0,1,0,width,240,tokens.reduceMotion);deviceApi.refresh()}
    function back(){if(section!==""){navigate("");return true}return false}
    function val(v,u){return M.value(v,u)}
    function rows(){const d=deviceData,b=(d.battery||[])[0]||{},mem=d.memory||{},load=d.cpu_load||{};
        switch(section){
        case "Processor":return Object.keys(load).map(k=>M.kv(k,val(load[k],"%"))).concat((d.cpu_policies||[]).map(x=>M.kv(x.name,val(x.frequency_khz," kHz")+" · "+val(x.governor))));
        case "Memory":return Object.keys(mem).map(k=>M.kv(k,val(mem[k]," KiB")));
        case "Graphics":return (d.gpu||[]).map(x=>M.kv(x.name,val(x.frequency_hz," Hz"))).concat([M.kv("GPU utilization / FPS","Not measured in this view")]);
        case "Thermal":return (d.thermal||[]).map(x=>M.kv(x.name,val(x.celsius," °C")));
        case "Battery":return M.rows("Battery",d).concat([M.kv("Current",val(b.current_ua," µA")),M.kv("Deep sleep",val(snapshot.sleep_active))]);
        case "Storage":return M.rows("Storage",d);
        case "Processes":return (d.processes||[]).map(x=>M.kv(x.name+" · PID "+x.pid,val(x.rss_kib," KiB RSS")));
        case "Hardware diagnostics":return Object.keys(d.devices||{}).map(k=>M.kv(k,val(d.devices[k]," entries"))).concat([M.kv("Interpretation","Enumeration only — not a functional hardware test")]);
        case "System logs":return [M.kv("Pstore entries",val((d.devices||{}).pstore)),M.kv("Crash attribution","Not available; raw logs are not exposed"),M.kv("Kernel",val(d.kernel))];
        default:return [];
        }
    }
    Component.onCompleted:deviceApi.refresh()
    Timer { interval:5000; repeat:true; running:root.visible&&root.live&&Qt.application.state===Qt.ApplicationActive; onTriggered:deviceApi.refresh() }
    Connections { target:deviceApi; function onChanged(){const v=(root.deviceData.cpu_load||{}).cpu;if(deviceApi.message==="Live snapshot"&&v!==undefined){root.history=root.history.concat([v]).slice(-30)}} }
    Rectangle { anchors.fill:parent; color:root.tokens.background }
    ColumnLayout { anchors.fill:parent; anchors.margins:18; spacing:12
        RowLayout { Layout.fillWidth:true
            UI.ActionPill { tokens:root.tokens; text:"‹"; implicitWidth:48; onClicked:root.backRequested() }
            Text { Layout.fillWidth:true; text:root.section||"System."; color:root.tokens.ink; font.pixelSize:30; font.weight:Font.DemiBold; elide:Text.ElideRight }
            UI.ActionPill { tokens:root.tokens; text:"↻"; implicitWidth:48; enabled:!deviceApi.busy; onClicked:{deviceApi.refresh();root.refreshRequested()} }
        }
        Text { Layout.fillWidth:true; text:deviceApi.message; color:root.tokens.muted; wrapMode:Text.WordWrap }
        ScrollView { id:scroll; Layout.fillWidth:true; Layout.fillHeight:true; contentWidth:availableWidth; clip:true
            ColumnLayout { width:scroll.availableWidth; spacing:10; opacity:pageMotion.progress; transform:Translate { x:root.tokens.reduceMotion?0:18*(1-pageMotion.progress) }
                Rectangle { Layout.fillWidth:true; visible:root.section===""; implicitHeight:112; radius:22; color:root.tokens.surface
                    ColumnLayout { anchors.fill:parent; anchors.margins:12
                        Text { text:"CPU · "+root.val((root.deviceData.cpu_load||{}).cpu,"%"); color:root.tokens.ink; font.pixelSize:22; font.weight:Font.DemiBold }
                        Row { Layout.fillWidth:true; Layout.fillHeight:true; spacing:3
                            Repeater { model:root.history; delegate:Item { required property real modelData; width:Math.max(2,(parent.width-87)/30); height:parent.height; Rectangle { anchors.bottom:parent.bottom; width:parent.width; height:Math.max(1,parent.height*modelData/100); radius:2; color:root.tokens.accent } } }
                        }
                    }
                }
                GridLayout { Layout.fillWidth:true; columns:2; visible:root.section===""; rowSpacing:8; columnSpacing:8
                    Repeater { model:[{n:"Memory",v:root.snapshot.memory_used_kib==null?"Unavailable":Math.round(root.snapshot.memory_used_kib/1024)+" MiB"},{n:"Thermal",v:root.val(root.snapshot.max_thermal_c," °C")},{n:"Battery",v:root.val(root.snapshot.battery_percent,"%")},{n:"Graphics",v:"Details"},{n:"Processor",v:root.val((root.deviceData.cpu_load||{}).cpu,"%")},{n:"Storage",v:M.mb((root.deviceData.storage||{}).free)+" free"}]
                        delegate:Rectangle { required property var modelData; Layout.fillWidth:true; Layout.minimumWidth:0; implicitHeight:100; radius:20; color:root.tokens.surface
                            ColumnLayout { anchors.fill:parent; anchors.margins:12; Text { Layout.fillWidth:true; text:modelData.n; color:root.tokens.muted; elide:Text.ElideRight }
                            Text { Layout.fillWidth:true; text:modelData.v; color:root.tokens.ink; font.pixelSize:19; wrapMode:Text.WordWrap }
                            Item { Layout.fillHeight:true } }
                            TapHandler { onTapped:root.navigate(modelData.n) }
                        }
                    }
                }
                Repeater { model:root.section===""?["Processes","Hardware diagnostics","System logs"]:[]; delegate:UI.OverlayRow { required property string modelData; Layout.fillWidth:true; tokens:root.tokens; text:modelData; onClicked:root.navigate(modelData) } }
                UI.ActionPill { Layout.fillWidth:true; visible:root.section===""; tokens:root.tokens; text:root.live?"Pause sampling":"Resume sampling"; onClicked:{root.live=!root.live;if(root.live)deviceApi.refresh()} }
                Repeater { model:root.rows(); delegate:Rectangle { required property var modelData; Layout.fillWidth:true; implicitHeight:info.implicitHeight+24; radius:18; color:root.tokens.surface
                    ColumnLayout { id:info; anchors.left:parent.left; anchors.right:parent.right; anchors.top:parent.top; anchors.margins:12; Text { Layout.fillWidth:true; text:modelData.n; color:root.tokens.muted; wrapMode:Text.WordWrap }
                            Text { Layout.fillWidth:true; text:modelData.v; color:root.tokens.ink; font.pixelSize:16; wrapMode:Text.WordWrap } }
                } }
                Text { Layout.fillWidth:true; visible:root.section!==""&&root.rows().length===0; text:"No data reported by the current kernel"; color:root.tokens.muted; wrapMode:Text.WordWrap }
            }
        }
    }
}
