import QtQuick

QtObject {
    property bool dark: true
    property bool reduceMotion: false
    readonly property color background: dark ? "#101013" : "#F1F1F4"
    readonly property color surface: dark ? "#202025" : "#FFFFFF"
    readonly property color glass: dark ? "#303034" : "#E4E4E9"
    readonly property color ink: dark ? "#F5F5F7" : "#17171A"
    readonly property color muted: dark ? "#A5A5AF" : "#61616B"
    readonly property color outline: dark ? "#494950" : "#D1D1D8"
    readonly property color accent: "#E43848"
    readonly property int radius: 26
    readonly property int touch: 48
    readonly property int transitionMs: reduceMotion ? 0 : 240
}
