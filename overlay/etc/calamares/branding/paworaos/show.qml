import QtQuick

Rectangle {
    id: slide
    color: "#252138"
    clip: true
    property bool activatedInCalamares: false
    property int index: 0
    readonly property var scenes: [
        ["01-Orbit", "Ваш рабочий стол", "После перезагрузки войдите под созданным пользователем."],
        ["02-Moonrise", "Обои уже на диске", "Все десять обоев доступны в настройках GNOME и Plasma без сети."],
        ["05-Lavender-Waves", "Система готова к обновлениям", "После входа подключитесь к сети и обновляйте пакеты через pacman."]
    ]
    function onActivate() { index = 0 }
    function onLeave() { }
    Timer {
        interval: 8000
        running: slide.activatedInCalamares
        repeat: true
        onTriggered: slide.index = (slide.index + 1) % slide.scenes.length
    }
    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/PaworaOS-" + slide.scenes[slide.index][0] + "/contents/images/1920x1080.png"
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: caption.implicitHeight + 32
        color: "#ec252138"
        Column {
            id: caption
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
            spacing: 4
            Text { text: "PAWORAOS   /   ROLLING"; color: "#dfcfff"; font.bold: true; font.pixelSize: 13 }
            Text { width: parent.width; text: slide.scenes[slide.index][1]; color: "white"; font.pixelSize: 22; wrapMode: Text.Wrap }
            Text { width: parent.width; text: slide.scenes[slide.index][2]; color: "white"; wrapMode: Text.Wrap }
        }
    }
}
