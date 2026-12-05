import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

ScrollView {
    id: root
    required property QtObject tokens
    property string kind:"security"
    signal routeRequested(string name)
    signal closeRequested()
    clip:true; contentWidth:availableWidth
    readonly property var entries: kind==="security" ? [
        {title:"Spyder ID",detail:"Identity service unavailable",symbol:"◎"},
        {title:"Isolation",detail:"System API required",symbol:"◇"},
        {title:"Lock All",detail:"System API required",symbol:"▣"},
        {title:"Privacy View",detail:"Protected content not loaded",symbol:"◈"},
        {title:"Network Radar",detail:"No verified state",symbol:"≋"},
        {title:"Trusted devices",detail:"No verified pairing",symbol:"⇄"}]
        :kind==="edge"?[{title:"Control",route:"control",symbol:"≋"},{title:"Security",route:"security",symbol:"◇"},{title:"Widgets",route:"widgets",symbol:"⊞"},{title:"Inbox",route:"inbox",symbol:"≡"},{title:"Apps",route:"apps",symbol:"▣"}]
        :kind==="inbox"?[{title:"All activity",detail:"No notification service"},{title:"Security",detail:"No verified events"},{title:"Documents",detail:"No connected service"},{title:"Finance",detail:"No connected service"}]
        :kind==="recent"?[{title:"Home",route:"home",detail:"Return to home"},{title:"Apps",route:"apps",detail:"Open application library"}]
        :[{title:"Chats"},{title:"Wallet"},{title:"Pay"},{title:"Pass"},{title:"Files"},{title:"Browser"},{title:"Kelvin"},{title:"Identity"},{title:"Camera"},{title:"Network"},{title:"Settings"}]
    ColumnLayout {
        width:root.availableWidth; spacing:8
        Item { Layout.preferredHeight:28 }
        Text { Layout.fillWidth:true; Layout.leftMargin:18; Layout.rightMargin:12; text:root.kind==="security"?"Security.":root.kind==="edge"?"Spyder Edge.":root.kind==="inbox"?"Inbox.":root.kind==="recent"?"Recent.":"Applications."; color:root.tokens.ink; font.pixelSize:31; font.weight:Font.DemiBold; wrapMode:Text.WordWrap }
        Text { Layout.fillWidth:true; Layout.leftMargin:18; Layout.rightMargin:12; text:"SPYDER OS  /  EXPERIENCE PREVIEW"; color:root.tokens.muted; font.pixelSize:10; font.letterSpacing:1.1; wrapMode:Text.WordWrap }
        Item { Layout.preferredHeight:14 }
        Repeater {
            model:root.entries
            delegate: UI.OverlayRow {
                required property var modelData
                Layout.fillWidth:true; Layout.leftMargin:16; Layout.rightMargin:10
                tokens:root.tokens; text:modelData.title; detail:modelData.detail||(!modelData.route?"Unavailable in preview":""); symbol:modelData.symbol||""; secondary:root.kind==="apps"
                enabled:!!modelData.route; onClicked:root.routeRequested(modelData.route)
            }
        }
        UI.ActionPill { Layout.fillWidth:true; Layout.margins:16; tokens:root.tokens; text:"Close"; onClicked:root.closeRequested() }
    }
}
