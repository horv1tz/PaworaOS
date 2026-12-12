import QtQuick
import QtQuick.Controls

ScrollView {
    id: page
    padding: width < 500 ? 12 : 20
    contentWidth: availableWidth
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    SystemPalette { id: systemPalette }
    readonly property bool dark: 0.2126 * systemPalette.window.r + 0.7152 * systemPalette.window.g + 0.0722 * systemPalette.window.b < 0.5
    readonly property color canvas: dark ? "#191727" : "#F6F2FF"
    readonly property color surface: dark ? "#302F40" : "#ffffff"
    readonly property color ink: dark ? "#F9F8FF" : "#191727"
    readonly property color muted: dark ? "#CDC6DF" : "#554966"
    readonly property color outline: dark ? "#625A79" : "#C9BDE1"
    readonly property color accent: dark ? "#BFA6FF" : "#6236A6"
    readonly property color accentedSurface: dark ? "#42345F" : "#EAE1FF"
    readonly property color warning: dark ? "#ffd598" : "#7d480a"
    readonly property color warningSurface: dark ? "#493120" : "#fff0d9"
    readonly property bool russian: Qt.locale().name.toLowerCase().startsWith("ru")

    palette.window: canvas
    palette.base: surface
    palette.button: surface
    palette.windowText: ink
    palette.buttonText: ink
    palette.text: ink
    palette.highlight: accent
    palette.highlightedText: dark ? "#191727" : "#ffffff"
    palette.placeholderText: muted
    background: Rectangle { color: page.canvas }

    function ui(ru, en) { return russian ? ru : en }

    // Keyboard focus must not move to a control hidden by the scroll viewport.
    function reveal(control) {
        const view = contentItem
        if (!control.activeFocus || !view || !view.contentItem || view.height <= 0) return
        const top = control.mapToItem(view.contentItem, 0, 0).y
        const bottom = top + control.height
        if (top < view.contentY) view.contentY = top
        else if (bottom > view.contentY + view.height) view.contentY = bottom - view.height
    }
}
