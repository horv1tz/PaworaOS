import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import io.calamares.core 1.0

InstallerPage {
    id: page
    property string desktop
    property string helper
    property string packages
    property string firmware
    property string disk

    function onActivate() {
        desktop = Global.value("paworaInstallKde") ? "KDE Plasma" : "GNOME"
        const selected = Global.value("paworaSelectedDisk")
        disk = selected || page.ui("Диск не выбран", "No disk selected")
        helper = Global.value("paworaHelper") || "none"
        packages = (Global.value("paworaPackages") || "").trim()
        firmware = Global.value("firmwareType") === "efi" ? "UEFI / GPT" : "BIOS / MBR"
        if (packages) Network.checkHasInternet()
    }
    function onLeave() {}

    component SummaryCard: Frame {
        id: card
        required property string heading
        required property string details
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 230
        padding: 14
        background: Rectangle { radius: 12; color: page.surface; border.color: page.outline }
        ColumnLayout {
            anchors.fill: parent
            spacing: 6
            Label {
                Layout.fillWidth: true
                text: card.heading
                textFormat: Text.PlainText
                color: page.muted
                font.bold: true
                wrapMode: Text.Wrap
            }
            Label {
                Layout.fillWidth: true
                text: card.details
                textFormat: Text.PlainText
                color: page.ink
                font.pixelSize: 16
                wrapMode: Text.Wrap
            }
        }
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 10
        Label {
            Layout.fillWidth: true
            text: page.ui("План установки", "Installation plan")
            font.pixelSize: 26
            font.bold: true
            color: page.ink
            wrapMode: Text.Wrap
        }
        Label {
            Layout.fillWidth: true
            text: page.ui("Проверьте диск и состав системы. На следующем экране будет точный список операций разметки.",
                          "Check the disk and software below. The next screen lists the exact partition operations.")
            color: page.muted
            wrapMode: Text.Wrap
        }
        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth < 430 ? 1 : 2
            rowSpacing: 10
            columnSpacing: 10
            SummaryCard {
                heading: page.ui("Целевой диск", "Target disk")
                details: page.disk + "\n" + page.firmware
            }
            SummaryCard {
                heading: page.ui("Установка с ISO", "Installed from ISO")
                details: page.desktop + "\n" + (page.helper === "none" ? page.ui("Без помощника AUR", "No AUR helper") : page.helper)
            }
        }
        SummaryCard {
            heading: page.ui("Загрузка из сети", "Repository downloads")
            details: page.packages || page.ui("Ничего. Интернет не нужен.", "Nothing. No internet needed.")
        }
        Frame {
            Layout.fillWidth: true
            padding: 14
            visible: page.packages.length > 0 && !Network.hasInternet
            background: Rectangle { radius: 12; color: page.warningSurface }
            Label {
                anchors.fill: parent
                text: page.ui("Подключение не подтверждено. Подключитесь к интернету или вернитесь и уберите дополнительные пакеты.",
                              "No connection confirmed. Connect to the internet or go back and deselect the optional packages.")
                color: page.warning
                wrapMode: Text.Wrap
            }
        }
        Label {
            Layout.fillWidth: true
            color: page.muted
            wrapMode: Text.Wrap
            text: page.ui("Диск ещё не изменён. Перед записью установщик снова проверит цель разметки. После переподключения диска перезапустите установщик.",
                          "The disk is rechecked before any changes. Restart the installer if you reconnect a disk.")
        }
    }
}
