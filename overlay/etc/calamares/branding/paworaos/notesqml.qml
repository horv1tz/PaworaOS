import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import io.calamares.core 1.0

ScrollView {
    id: page
    contentWidth: availableWidth
    function onActivate() {}
    function onLeave() {
        let names = []
        for (let i = 0; i < apps.count; ++i)
            if (apps.itemAt(i).checked) names.push(apps.model[i][1])
        Global.insert("paworaPackages", names.concat(extra.text.trim()).join(" "))
        Global.insert("paworaHelper", ["none", "paru", "yay"][helper.currentIndex])
    }
    ColumnLayout {
        width: page.availableWidth
        Label { text: "Программы PaworaOS"; font.bold: true; font.pointSize: 16 }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Рабочий стол и 32-битные библиотеки входят в базовую систему. Дополнительные пакеты загружаются из официальных репозиториев и требуют интернета." }
        GridLayout {
            columns: 2
            Repeater {
                id: apps
                model: [["Steam", "steam"], ["VLC", "vlc"], ["LibreOffice", "libreoffice-fresh"], ["Krita", "krita"], ["OBS Studio", "obs-studio"], ["Thunderbird", "thunderbird"]]
                delegate: CheckBox { required property var modelData; text: modelData[0] }
            }
        }
        Label { text: "Другие пакеты (точные имена через пробел)" }
        TextField { id: extra; Layout.fillWidth: true; placeholderText: "Например: keepassxc inkscape lib32-mesa"; maximumLength: 8192; selectByMouse: true }
        Label { text: "Помощник для AUR"; font.bold: true }
        ComboBox { id: helper; model: ["Без помощника", "paru", "yay"] }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Помощник устанавливается с ISO. AUR — пользовательские рецепты, не официальные пакеты: после установки проверяйте PKGBUILD и запускайте помощник под обычным пользователем." }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Тестовая версия: установка разрешена только в UEFI-ВМ на единственный пустой диск. Диски Windows не поддерживаются этим режимом." }
    }
}
