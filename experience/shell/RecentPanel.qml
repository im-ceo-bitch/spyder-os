import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components" as UI

Item {
    id:root
    required property QtObject tokens
    required property var routes
    signal routeRequested(string name)
    signal clearRequested()
    signal closeRequested()
    ColumnLayout {
        anchors.fill:parent; anchors.margins:16; spacing:12
        RowLayout { Layout.fillWidth:true
            Text { Layout.fillWidth:true; text:"Recent."; color:root.tokens.ink; font.pixelSize:32; font.weight:Font.DemiBold; elide:Text.ElideRight }
            UI.ActionPill { tokens:root.tokens; text:"Clear"; enabled:root.routes.length>0; onClicked:root.clearRequested() }
        }
        Text { Layout.fillWidth:true; text:"Preview navigation history, not running system tasks. No content snapshots."; color:root.tokens.muted; font.pixelSize:12; wrapMode:Text.WordWrap }
        ListView { id:list; Layout.fillWidth:true; Layout.fillHeight:true; clip:true; model:root.routes; spacing:8
            delegate:UI.OverlayRow { required property var modelData; width:list.width; tokens:root.tokens; text:modelData.title; detail:"Return to panel"; onClicked:root.routeRequested(modelData.route) }
        }
        Text { visible:list.count===0; Layout.fillWidth:true; text:"No recent panels"; color:root.tokens.muted }
        UI.ActionPill { Layout.fillWidth:true; tokens:root.tokens; text:"Home"; onClicked:root.closeRequested() }
    }
}
