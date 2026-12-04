import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import io.calamares.core 1.0
import "SessionInfo.js" as Session

ScrollView {
    id: page
    contentWidth: availableWidth
    property string desktop
    property string helper
    property string packages
    property string firmware
    function ui(ru, en) { return Qt.locale().name.toLowerCase().startsWith("ru") ? ru : en }
    function onActivate() {
        desktop = Global.value("paworaInstallKde") ? "KDE Plasma" : "GNOME"
        helper = Global.value("paworaHelper") || "none"
        packages = (Global.value("paworaPackages") || "").trim()
        firmware = Global.value("firmwareType") === "efi" ? "UEFI / GPT" : "BIOS / MBR"
        if (packages) Network.checkHasInternet()
    }
    function onLeave() {}
    ColumnLayout {
        width: page.availableWidth
        spacing: 12
        Label { text: page.ui("План установки", "Installation plan"); font.pointSize: 20; font.bold: true }
        Label { text: page.ui("Диск и загрузка", "Disk and boot mode"); font.bold: true }
        Label {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: Session.disk + "\n" + page.firmware + "\n" + page.ui("Диск будет повторно проверен до изменений.", "The disk is rechecked before any changes.")
            wrapMode: Text.Wrap
        }
        Label { text: page.ui("Уже есть на ISO", "Already on the ISO"); font.bold: true }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "PaworaOS · " + page.desktop + (page.helper === "none" ? " · " + page.ui("без помощника AUR", "no AUR helper") : " · " + page.helper)
        }
        Label { text: page.ui("Будет скачано", "Downloaded from repositories"); font.bold: true }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            text: page.packages || page.ui("Ничего. Интернет не нужен.", "Nothing. No internet needed.")
        }
        Label {
            Layout.fillWidth: true
            visible: page.packages.length > 0
            wrapMode: Text.Wrap
            text: Network.hasInternet
                ? page.ui("Будут скачаны отмеченные пакеты и их зависимости.", "Selected packages and dependencies will be downloaded.")
                : page.ui("Интернет недоступен. Подключитесь к сети или вернитесь и снимите дополнения.", "Internet is unavailable. Connect or go back and deselect online packages.")
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: page.ui("Диск пока не изменён. Перед установкой проверьте операции разметки.", "No disk changes have been made. Review the partition operations before installation.")
        }
    }
}
