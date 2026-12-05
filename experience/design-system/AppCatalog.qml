import QtQuick

// First-party allow-list for presentation only. Actual launch authority belongs to Core.
QtObject {
    readonly property var apps: [
        {key:"chats",title:"Chats",symbol:"◌"},{key:"wallet",title:"Wallet",symbol:"▣"},
        {key:"pay",title:"Pay",symbol:"▤"},{key:"pass",title:"Pass",symbol:"◇"},
        {key:"files",title:"Files",symbol:"▱"},{key:"inbox",title:"Inbox",symbol:"≡",route:"inbox"},
        {key:"browser",title:"Browser",symbol:"◎"},{key:"kelvin",title:"Kelvin",symbol:"✳"},
        {key:"identity",title:"Identity",symbol:"◉"},{key:"camera",title:"Camera",symbol:"◍"},
        {key:"network",title:"Network",symbol:"≋"},{key:"settings",title:"Settings",symbol:"⚙",route:"control"}
    ]
    readonly property var dockKeys: ["chats","wallet","files","settings"]
    function lookup(key) { return apps.find(a => a.key===key) || null }
    function filtered(query) { const q=String(query||"").trim().toLowerCase(); return apps.filter(a=>!q||a.title.toLowerCase().includes(q)) }
    function dock() { return dockKeys.map(k=>lookup(k)).filter(a=>a!==null) }
}
