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
    property string mode
    readonly property string impact: {
        switch (mode) {
        case "erase": return page.ui("Стереть весь диск %1. Все разделы и данные на нём будут удалены.",
                                     "Erase all of %1. All partitions and data on this disk will be deleted.").arg(disk)
        case "replace": return page.ui("Замена раздела на %1. Данные в выбранном разделе будут удалены. Проверьте его границы на следующем экране.",
                                       "Replace a partition on %1. Data in the selected partition will be lost. Check its boundaries on the next page.").arg(disk)
        case "alongside": return page.ui("Установка рядом на %1. Размер существующего раздела изменится. Перед продолжением сделайте резервную копию.",
                                         "Install alongside on %1. An existing partition will be resized. Back up your files before proceeding.").arg(disk)
        case "manual": return page.ui("Ручная разметка %1. Отформатируйте / (от 24 ГиБ). Для сохранения данных не форматируйте /home и существующий EFI-раздел.",
                                      "Manual partitioning of %1. Format / (at least 24 GiB). To preserve data, leave /home and an existing ESP unformatted.").arg(disk)
        default: return page.ui("Вернитесь и выберите способ установки.", "Go back and select an installation method.")
        }
    }

    function onActivate() {
        desktop = Global.value("paworaInstallKde") ? "KDE Plasma" : "GNOME"
        mode = Global.value("paworaChoice") || ""
        const selected = Global.value("paworaSelectedDisk")
        disk = selected || page.ui("Диск не выбран", "No disk selected")
        helper = Global.value("paworaHelper") || "none"
        packages = (Global.value("paworaPackages") || "").trim()
        firmware = Global.value("firmwareType") === "efi" ? "UEFI" : "BIOS"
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
            text: page.impact
            font.bold: true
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
