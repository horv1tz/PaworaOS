import QtQuick

Rectangle {
    id: slide
    color: "#191727"
    clip: true
    property bool activatedInCalamares: false
    property int index: 0
    readonly property bool russian: Qt.locale().name.toLowerCase().startsWith("ru")
    readonly property var scenes: [
        ["09-Dawn", "Первый запуск", "First boot",
         "Отключите установочный носитель и войдите под созданной учётной записью.",
         "Remove the installation media and sign in with the account you created."],
        ["08-Train", "Обои уже на диске", "Wallpapers are already installed",
         "Коллекция Pawora OS доступна в настройках рабочего стола и не требует интернета.",
         "The Pawora OS collection is available offline in your desktop settings."],
        ["10-Tokyo", "Обновление системы", "System updates",
         "После первого входа подключите интернет и выполните полное обновление: sudo pacman -Syu.",
         "After signing in, connect to the internet and run a full update: sudo pacman -Syu."]
    ]
    function onActivate() { index = 0 }
    function onLeave() {}
    Timer {
        interval: 8000
        running: slide.activatedInCalamares
        repeat: true
        onTriggered: slide.index = (slide.index + 1) % slide.scenes.length
    }
    Image {
        anchors.fill: parent
        asynchronous: true
        source: "file:///usr/share/wallpapers/PaworaOS-" + slide.scenes[slide.index][0] + "/contents/images/2560x1440.png"
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: caption.implicitHeight + 32
        color: "#191727"
        Column {
            id: caption
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
            spacing: 5
            Text {
                text: "Pawora OS  ·  " + (slide.index + 1) + " / " + slide.scenes.length
                color: "#BFA6FF"
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                width: parent.width
                text: slide.scenes[slide.index][slide.russian ? 1 : 2]
                color: "#F9F8FF"
                font.pixelSize: 23
                font.bold: true
                wrapMode: Text.Wrap
            }
            Text {
                width: parent.width
                text: slide.scenes[slide.index][slide.russian ? 3 : 4]
                color: "#F9F8FF"
                wrapMode: Text.Wrap
            }
        }
    }
}
