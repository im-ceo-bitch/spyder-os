import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI
import "../core-motion" as Motion
Item {
    id:root
    required property QtObject tokens
    required property bool reducedTransparency
    signal transparencyRequested(bool value)
    signal backRequested()
    signal lockRequested()
    property string section:""
    Motion.MotionDriver { id:pageMotion; progress:1 }
    function navigate(name) { section=name; pageMotion.snap(0); pageMotion.settle(0,1,0,width,240,tokens.reduceMotion) }
    function back() { if(section!==""){navigate("");return true}return false }
    Rectangle { anchors.fill:parent; color:root.tokens.background }
    ColumnLayout { anchors.fill:parent; anchors.margins:18; spacing:12
        RowLayout { Layout.fillWidth:true
            UI.ActionPill { tokens:root.tokens; text:"‹"; implicitWidth:48; onClicked:root.backRequested() }
            Text { Layout.fillWidth:true; text:root.section||"Settings"; color:root.tokens.ink; font.pixelSize:30; font.weight:Font.DemiBold; elide:Text.ElideRight }
        }
        TextField { id:query; Layout.fillWidth:true; visible:root.section===""; placeholderText:"Search settings"; color:root.tokens.ink; placeholderTextColor:root.tokens.muted; background:Rectangle { color:root.tokens.surface; radius:18 } }
        ScrollView { id:scroll; Layout.fillWidth:true; Layout.fillHeight:true; clip:true; contentWidth:availableWidth
            ColumnLayout { width:scroll.availableWidth; spacing:8; opacity:pageMotion.progress; transform:Translate { x:root.tokens.reduceMotion?0:18*(1-pageMotion.progress) }
                Repeater { model:root.section===""?["Display","Gestures & navigation","Accessibility","Lock screen","About Spyder"].filter(s=>s.toLowerCase().includes(query.text.toLowerCase())):[]
                    delegate:UI.OverlayRow { required property string modelData; Layout.fillWidth:true; tokens:root.tokens; text:modelData; onClicked:{query.focus=false;Qt.inputMethod.hide();root.navigate(modelData)} }
                }
                UI.ActionPill { Layout.fillWidth:true; visible:root.section==="Display"; tokens:root.tokens; text:root.tokens.dark?"Light appearance":"Dark appearance"; onClicked:root.tokens.dark=!root.tokens.dark }
                UI.ActionPill { Layout.fillWidth:true; visible:root.section==="Gestures & navigation"||root.section==="Accessibility"; tokens:root.tokens; text:root.tokens.reduceMotion?"Enable motion":"Reduce motion"; onClicked:root.tokens.reduceMotion=!root.tokens.reduceMotion }
                UI.ActionPill { Layout.fillWidth:true; visible:root.section==="Accessibility"; tokens:root.tokens; text:root.reducedTransparency?"Enable transparency":"Reduce transparency"; onClicked:root.transparencyRequested(!root.reducedTransparency) }
                UI.ActionPill { Layout.fillWidth:true; visible:root.section==="Lock screen"; tokens:root.tokens; text:"Open preview"; onClicked:root.lockRequested() }
                Text { Layout.fillWidth:true; visible:root.section==="Lock screen"; text:"Device authentication is not implemented in this build."; wrapMode:Text.WordWrap; color:root.tokens.muted }
                Text { Layout.fillWidth:true; visible:root.section==="About Spyder"; text:"Spyder OS · Foundation 0.1\nExperience 010\nARM64 target: Samsung starlte"; wrapMode:Text.WordWrap; color:root.tokens.ink; font.pixelSize:18 }
                Text { Layout.fillWidth:true; visible:root.section===""; text:"Hardware settings will appear after system API integration."; wrapMode:Text.WordWrap; color:root.tokens.muted }
            }
        }
    }
}
