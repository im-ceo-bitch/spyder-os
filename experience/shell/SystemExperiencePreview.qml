import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../design-system" as Design
import "../components" as UI
import "../control-center" as Control
import "../widgets" as Widgets

ApplicationWindow {
    id: win
    width:360; height:740; minimumWidth:320; minimumHeight:460; visible:true
    title:"Spyder · System Experience Lab"
    color:theme.background
    property bool lockPreview:false
    property bool minimal:false
    property bool reducedTransparency:false
    property bool enableEffects:true
    property string nextRoute:""
    property var widgetState:({wallet:true,inbox:true,files:true,companion:true,network:true,kelvin:true})
    Design.Tokens { id: theme }
    Design.OverlayProfile { id: profile }
    function edgeFor(name) { return name==="widgets"||name==="apps"||name==="inbox"?"left":name==="control"||name==="recent"?"top":"right" }
    function route(name) {
        if(name==="home") { nextRoute=""; overlay.close(); return }
        if(["widgets","control","security","edge","inbox","apps","recent"].indexOf(name)<0) return
        if(overlay.active) { if(overlay.panel===name)return; nextRoute=name; overlay.close() }
        else overlay.open(name,edgeFor(name),false)
    }
    function toggleWidget(key) { if(!(key in widgetState))return; const next=Object.assign({},widgetState); next[key]=!next[key]; widgetState=next }
    onActiveChanged: if(!active && overlay) { nextRoute=""; overlay.reset() }
    UI.GlassOverlay {
        id: overlay; anchors.fill:parent; tokens:theme; profile:profile; visible:!win.lockPreview
        reduceTransparency:win.reducedTransparency; effectsAvailable:win.enableEffects
        onClosed: { const name=win.nextRoute; win.nextRoute=""; if(name)win.route(name) }
        baseContent: Rectangle {
            color:theme.background
            // Static textured background for visible blur comparison; no animation when idle.
            Rectangle { width:parent.width*0.86; height:width; radius:width/2; x:-width*0.30; y:parent.height*0.12; color:theme.dark?"#34313e":"#c9c8e1"; opacity:0.85 }
            Rectangle { width:parent.width*0.76; height:width; radius:width/2; x:parent.width*0.58; y:parent.height*0.35; color:theme.dark?"#343039":"#ded0d4"; opacity:0.75 }
            ColumnLayout {
                anchors.fill:parent; anchors.margins:18; spacing:12
                RowLayout {
                    Layout.fillWidth:true
                    opacity:profile.originalControls(overlay.progress)
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:"Inbox"; onClicked:win.route("inbox") }
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:"Control"; onClicked:win.route("control") }
                }
                Text { Layout.fillWidth:true; text:win.minimal?"Private.":"Your world."; color:theme.ink; font.pixelSize:36; font.weight:Font.DemiBold; elide:Text.ElideRight }
                Text { Layout.fillWidth:true; text:"Experience lab · no real security state"; color:theme.muted; font.pixelSize:12; wrapMode:Text.WordWrap }
                Rectangle {
                    visible:!win.minimal; Layout.fillWidth:true; Layout.preferredHeight:108; radius:26; color:theme.surface; opacity:0.94
                    ColumnLayout { anchors.fill:parent; anchors.margins:18; spacing:5
                        Text { text:"SPYDER ID"; color:theme.muted; font.pixelSize:12; font.letterSpacing:2 }
                        Text { Layout.fillWidth:true; text:"Private by design."; color:theme.ink; font.pixelSize:23; font.weight:Font.DemiBold; elide:Text.ElideRight }
                        Text { text:"Identity service unavailable"; color:theme.muted; font.pixelSize:12 }
                    }
                }
                GridLayout {
                    visible:!win.minimal; Layout.fillWidth:true; columns:2; rowSpacing:8; columnSpacing:8
                    Repeater {
                        model:[{n:"Widgets",r:"widgets"},{n:"Security",r:"security"},{n:"Applications",r:"apps"},{n:"Spyder Edge",r:"edge"}]
                        delegate:UI.ActionPill { required property var modelData; Layout.fillWidth:true; tokens:theme; text:modelData.n; onClicked:win.route(modelData.r) }
                    }
                }
                Item { Layout.fillHeight:true; Layout.minimumHeight:0 }
                RowLayout {
                    Layout.fillWidth:true
                    opacity:profile.originalControls(overlay.progress)
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:win.minimal?"Dashboard":"Minimal"; onClicked:win.minimal=!win.minimal }
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:"Lock preview"; onClicked:win.lockPreview=true }
                }
                RowLayout {
                    Layout.fillWidth:true
                    opacity:profile.originalControls(overlay.progress)
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:theme.dark?"Light":"Dark"; onClicked:theme.dark=!theme.dark }
                    UI.ActionPill { Layout.fillWidth:true; tokens:theme; text:"Recent"; onClicked:win.route("recent") }
                }
                Rectangle { Layout.alignment:Qt.AlignHCenter; width:90; height:4; radius:2; color:theme.muted }
            }
        }
        panelContent: Loader {
            sourceComponent:overlay.panel==="control"?controlComponent:overlay.panel==="widgets"?widgetComponent:sideComponent
        }
        Component { id:controlComponent; Control.ControlPanel { tokens:theme; onCloseRequested:overlay.close(); onRouteRequested: name=>win.route(name) } }
        Component { id:widgetComponent; Widgets.WidgetPanel { tokens:theme; enabledWidgets:win.widgetState; onToggleRequested:key=>win.toggleWidget(key); onCloseRequested:overlay.close() } }
        Component { id:sideComponent; SidePanel { tokens:theme; kind:overlay.panel; onCloseRequested:overlay.close(); onRouteRequested:name=>win.route(name) } }
    }
    // Home-only edge gestures; global gesture ownership remains a Core decision.
    Repeater {
        model:[{name:"widgets",side:"left"},{name:"security",side:"right"}]
        delegate: Item {
            id:edge
            required property var modelData
            width:profile.edgeWidth; height:win.height*0.64; y:win.height*0.18
            x:modelData.side==="left"?0:win.width-width
            visible:!win.lockPreview; enabled:!overlay.active||drag.active
            DragHandler {
                id:drag; target:null; xAxis.enabled:true; yAxis.enabled:false
                onActiveChanged:{ if(active) overlay.open(edge.modelData.name,edge.modelData.side,true); else if(overlay.dragging) overlay.endDrag(centroid.velocity.x*(edge.modelData.side==="left"?1:-1)) }
                onActiveTranslationChanged:if(active) overlay.drag(activeTranslation.x*(edge.modelData.side==="left"?1:-1))
                onCanceled:overlay.cancelDrag()
            }
        }
    }
    Loader { anchors.fill:parent; active:win.lockPreview; sourceComponent:LockSurface { tokens:theme; preview:true; clockRunning:win.active; onPreviewDismissRequested:win.lockPreview=false } }
    Shortcut { sequence:"Escape"; onActivated: { if(overlay.active)overlay.close(); else if(win.lockPreview)win.lockPreview=false } }
    Shortcut { sequence:"Ctrl+M"; onActivated:theme.reduceMotion=!theme.reduceMotion }
    Shortcut { sequence:"Ctrl+T"; onActivated:win.reducedTransparency=!win.reducedTransparency }
    Shortcut { sequence:"Ctrl+B"; onActivated:win.enableEffects=!win.enableEffects }
}
