import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import io.calamares.core 1.0
import "LiveDefaults.js" as Defaults

ScrollView {
    id: page
    contentWidth: availableWidth
    property string chosen: Defaults.liveDesktop
    function ui(ru, en) { return Qt.locale().name.toLowerCase().startsWith("ru") ? ru : en }
    ButtonGroup { id: desktops }
    function onActivate() {}
    function onLeave() {
        // unpackfs conditions are boolean GlobalStorage values, not desktop names.
        Global.insert("paworaInstallGnome", page.chosen === "gnome")
        Global.insert("paworaInstallKde", page.chosen === "kde")
        let names = []
        for (let i = 0; i < apps.count; ++i)
            if (apps.itemAt(i).checked) names.push(apps.model[i][1])
        Global.insert("paworaPackages", names.concat(extra.text.trim()).join(" "))
        Global.insert("paworaHelper", ["none", "paru", "yay"][helper.currentIndex])
    }
    ColumnLayout {
        width: page.availableWidth
        spacing: 8
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: heading.implicitHeight + 24
            radius: 10
            color: "#252138"
            Column {
                id: heading
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
                spacing: 4
                Label { text: "PAWORAOS   /   ROLLING"; color: "#dfcfff"; font.bold: true }
                Label { width: parent.width; text: page.ui("Настройте свою систему", "Choose your PaworaOS setup"); color: "white"; font.pointSize: 18; wrapMode: Text.Wrap }
            }
        }
        Label { text: page.ui("01   Рабочий стол", "01   Desktop"); font.bold: true; font.pointSize: 14 }
        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth < 470 ? 1 : 2
            Repeater {
                model: ["gnome", "kde"]
                delegate: Button {
                    id: card
                    required property string modelData
                    readonly property string title: modelData === "gnome" ? "GNOME" : "KDE Plasma"
                    Layout.fillWidth: true
                    Layout.preferredWidth: 200
                    checkable: true
                    ButtonGroup.group: desktops
                    checked: page.chosen === modelData
                    onClicked: page.chosen = modelData
                    Accessible.name: title + (checked ? page.ui(", будет установлено", ", selected for installation") : "")
                    contentItem: ColumnLayout {
                        Image { Layout.fillWidth: true; Layout.preferredHeight: 82; source: card.modelData + ".jpg"; fillMode: Image.PreserveAspectFit }
                        Label { text: card.title; font.bold: true }
                        Label { text: card.checked ? page.ui("✓ Будет установлено", "✓ Selected for installation") : page.ui("Выбрать", "Choose desktop") }
                        Label { text: card.modelData === Defaults.liveDesktop ? page.ui("Сейчас в Live", "Currently running") : page.ui("Доступно с ISO", "Included on this ISO") }
                    }
                }
            }
        }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.ui("На диск будет установлен только выбранный стол. Оба доступны без сети; Live-сессия не изменится.", "Only the selected desktop is installed. Both are on the ISO; the live session does not change.") }
        Label { text: page.ui("02   Программы из сети", "02   Online software"); font.bold: true; font.pointSize: 14 }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.ui("32-битные библиотеки уже входят в систему. Для дополнительных пакетов нужен интернет.", "32-bit libraries are included. Optional repository packages need an internet connection.") }
        GridLayout {
            columns: page.availableWidth < 360 ? 1 : 2
            Repeater {
                id: apps
                model: [["Steam", "steam"], ["VLC", "vlc"], ["LibreOffice", "libreoffice-fresh"], ["Krita", "krita"], ["OBS Studio", "obs-studio"], ["Thunderbird", "thunderbird"]]
                delegate: CheckBox { required property var modelData; text: modelData[0] }
            }
        }
        Label { text: page.ui("Другие пакеты (точные имена через пробел)", "Other packages (exact names, separated by spaces)") }
        TextField { id: extra; Layout.fillWidth: true; placeholderText: "keepassxc inkscape lib32-mesa"; maximumLength: 8192; selectByMouse: true }
        Label { text: page.ui("03   Помощник AUR", "03   AUR helper"); font.bold: true; font.pointSize: 14 }
        ComboBox { id: helper; model: [page.ui("Без помощника", "None (default)"), "paru", "yay"] }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.ui("Помощник устанавливается с ISO. AUR — пользовательские рецепты: проверяйте PKGBUILD и запускайте помощник под обычным пользователем.", "The helper is included on the ISO. AUR recipes are user-maintained: inspect PKGBUILDs and run the helper as your regular user.") }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: page.ui("Тестовая версия: только ВМ (BIOS или UEFI) и один пустой диск. Windows и размеченные диски не поддерживаются.", "Preview build: virtual machines only (BIOS or UEFI), with one empty disk. Windows and partitioned disks are not supported.") }
    }
}
