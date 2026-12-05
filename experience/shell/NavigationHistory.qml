import QtQuick
QtObject {
    property var entries: []
    readonly property var titles: ({widgets:"Widgets",control:"Control",security:"Security",edge:"Spyder Edge",inbox:"Inbox",apps:"Applications"})
    function remember(name) { if(!Object.prototype.hasOwnProperty.call(titles,name))return; entries=[{route:name,title:titles[name]}].concat(entries.filter(e=>e.route!==name)).slice(0,6) }
    function clear() { entries=[] }
}
