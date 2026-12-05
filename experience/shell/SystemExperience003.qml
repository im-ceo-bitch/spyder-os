import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../design-system" as Design
import "../components" as UI
import "../control-center" as Control
import "../widgets" as Widgets
import "../applications" as Apps

ApplicationWindow {
    id: win
    width:360; height:740; minimumWidth:320; minimumHeight:460; visible:true
    title:"Spyder · System Experience 003"
    color:theme.background
    property bool lockPreview:false
    property bool minimal:false
    property bool reducedTransparency:false
    property bool enableEffects:true
    property string nextRoute:""
    property string selectedApp:""
    Design.AppCatalog { id:appCatalog }
    NavigationHistory { id:history }
    property var widgetState:({wallet:true,inbox:true,files:true,companion:true,network:true,kelvin:true})
    Design.Tokens { id: theme }
    Design.OverlayProfile { id: profile }
    function edgeFor(name) { return name==="widgets"||name==="apps"||name==="inbox"?"left":name==="control"||name==="recent"||name==="app"?"top":"right" }
    function route(name) {
        if(name==="home") { nextRoute=""; overlay.close(); return }
        if(["widgets","control","security","edge","inbox","apps","recent","app"].indexOf(name)<0) return
        if(overlay.active) { if(overlay.panel===name)return; nextRoute=name; overlay.close() }
        else { overlay.open(name,edgeFor(name),false); history.remember(name) }
    }
    function requestApp(key) { const a=appCatalog.lookup(key); if(!a)return; if(a.route)route(a.route); else { selectedApp=key; route("app") } }
    function showLock() { nextRoute=""; overlay.reset(); history.clear(); selectedApp=""; lockPreview=true }
    function toggleWidget(key) { if(!(key in widgetState))return; const next=Object.assign({},widgetState); next[key]=!next[key]; widgetState=next }
    onActiveChanged: if(!active && overlay) { nextRoute=""; overlay.reset() }
    UI.GlassOverlay {
        id: overlay; anchors.fill:parent; tokens:theme; profile:profile; visible:!win.lockPreview
        reduceTransparency:win.reducedTransparency; effectsAvailable:win.enableEffects
        onClosed: { const name=win.nextRoute; win.nextRoute=""; if(name)win.route(name) }
        baseContent: HomeSurface {
            tokens:theme; catalog:appCatalog; minimal:win.minimal; controlsOpacity:profile.originalControls(overlay.progress)
            onRouteRequested:name=>win.route(name)
            onAppRequested:key=>win.requestApp(key)
            onMinimalRequested:win.minimal=!win.minimal
            onLockRequested:win.showLock()
            onThemeRequested:theme.dark=!theme.dark
        }
        panelContent: Loader {
            sourceComponent:overlay.panel==="control"?controlComponent:overlay.panel==="widgets"?widgetComponent:overlay.panel==="apps"?appsComponent:overlay.panel==="inbox"?inboxComponent:overlay.panel==="recent"?recentComponent:overlay.panel==="app"?appComponent:sideComponent
        }
        Component { id:controlComponent; Control.ControlPanel { tokens:theme; onCloseRequested:overlay.close(); onRouteRequested: name=>win.route(name) } }
        Component { id:widgetComponent; Widgets.WidgetPanel { tokens:theme; enabledWidgets:win.widgetState; onToggleRequested:key=>win.toggleWidget(key); onCloseRequested:overlay.close() } }
        Component { id:appsComponent; Apps.ApplicationLibrary { tokens:theme; catalog:appCatalog; onAppRequested:key=>win.requestApp(key); onCloseRequested:overlay.close() } }
        Component { id:inboxComponent; ActivityPanel { tokens:theme; onCloseRequested:overlay.close() } }
        Component { id:recentComponent; RecentPanel { tokens:theme; routes:history.entries; onRouteRequested:name=>win.route(name); onClearRequested:history.clear(); onCloseRequested:overlay.close() } }
        Component { id:appComponent; Apps.AppUnavailable { tokens:theme; app:appCatalog.lookup(win.selectedApp); onCloseRequested:overlay.close() } }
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
                onActiveChanged:{ if(active) overlay.open(edge.modelData.name,edge.modelData.side,true); else if(overlay.dragging) { const name=overlay.panel; overlay.endDrag(centroid.velocity.x*(edge.modelData.side==="left"?1:-1)); if(overlay.desiredOpen)history.remember(name) } }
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
