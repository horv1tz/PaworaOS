import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import io.calamares.core 1.0
import "LiveDefaults.js" as Defaults

InstallerPage {
    id: page
    property string chosen: Defaults.liveDesktop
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
        Global.insert("paworaLocale", russian ? "ru" : "en")
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 10

        Label {
            Layout.fillWidth: true
            text: page.ui("Рабочий стол", "Choose a desktop")
            font.pixelSize: 26
            font.bold: true
            color: page.ink
            wrapMode: Text.Wrap
        }
        Label {
            Layout.fillWidth: true
            text: page.ui("Оба окружения можно установить без интернета. Ваш выбор не изменит текущую Live-сессию.",
                          "Both desktops can be installed offline. Your choice won't change this live session.")
            color: page.muted
            wrapMode: Text.Wrap
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth < 430 ? 1 : 2
            rowSpacing: 10
            columnSpacing: 10
            Repeater {
                model: ["gnome", "kde"]
                delegate: Button {
                    id: card
                    required property string modelData
                    readonly property string title: modelData === "gnome" ? "GNOME" : "KDE Plasma"
                    objectName: "desktop-" + modelData
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: 230
                    padding: 10
                    hoverEnabled: true
                    checkable: true
                    ButtonGroup.group: desktops
                    checked: page.chosen === modelData
                    onClicked: page.chosen = modelData
                    onActiveFocusChanged: page.reveal(card)
                    Accessible.name: title
                    background: Rectangle {
                        radius: 12
                        color: card.checked || card.hovered ? page.accentedSurface : page.surface
                        border.color: card.checked || card.activeFocus ? page.accent : page.outline
                        border.width: card.checked || card.activeFocus ? 2 : 1
                    }
                    contentItem: ColumnLayout {
                        spacing: 6
                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: page.availableWidth < 430 ? 96 : 118
                            radius: 6
                            color: page.canvas
                            Image {
                                anchors.fill: parent
                                anchors.margins: 3
                                source: card.modelData + ".jpg"
                                fillMode: Image.PreserveAspectFit
                            }
                        }
                        RowLayout {
                            spacing: 8
                            Label {
                                Layout.fillWidth: true
                                text: card.title
                                color: page.ink
                                font.pixelSize: 18
                                font.bold: true
                                wrapMode: Text.Wrap
                            }
                            Rectangle {
                                implicitWidth: 18
                                implicitHeight: 18
                                radius: 9
                                border.width: 2
                                border.color: card.checked ? page.accent : page.outline
                                color: "transparent"
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 8; height: 8; radius: 4
                                    color: page.accent
                                    visible: card.checked
                                }
                            }
                        }
                        Label {
                            Layout.fillWidth: true
                            text: card.modelData === Defaults.liveDesktop
                                ? page.ui("Текущая Live-сессия", "Current live session")
                                : page.ui("Другое окружение", "Alternative desktop")
                            color: page.muted
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }

        Frame {
            Layout.fillWidth: true
            padding: 14
            background: Rectangle { radius: 12; color: page.surface; border.color: page.outline }
            ColumnLayout {
                anchors.fill: parent
                spacing: 6
                Label {
                    Layout.fillWidth: true
                    text: page.ui("Дополнительные программы", "Optional software")
                    font.pixelSize: 18
                    font.bold: true
                    color: page.ink
                    wrapMode: Text.Wrap
                }
                Label {
                    Layout.fillWidth: true
                    text: page.ui("Для этих пакетов нужен интернет. Браузер и основные библиотеки уже входят в образ.",
                                  "These packages need a connection. A browser and core libraries are already on the ISO.")
                    color: page.muted
                    wrapMode: Text.Wrap
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: page.availableWidth < 350 ? 1 : 2
                    columnSpacing: 12
                    Repeater {
                        id: apps
                        model: [["Steam", "steam"], ["VLC", "vlc"], ["LibreOffice", "libreoffice-fresh"],
                                ["Krita", "krita"], ["OBS Studio", "obs-studio"], ["Thunderbird", "thunderbird"]]
                        delegate: CheckBox {
                            id: app
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData[0]
                            onActiveFocusChanged: page.reveal(app)
                        }
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: page.ui("Другие пакеты (имена через пробел)", "Other packages (names separated by spaces)")
                    color: page.ink
                    wrapMode: Text.Wrap
                }
                TextField {
                    id: extra
                    objectName: "extra-packages"
                    Layout.fillWidth: true
                    Accessible.name: page.ui("Имена дополнительных пакетов", "Additional package names")
                    placeholderText: "keepassxc inkscape"
                    maximumLength: 8192
                    selectByMouse: true
                    onActiveFocusChanged: page.reveal(extra)
                }
            }
        }

        Frame {
            Layout.fillWidth: true
            padding: 14
            background: Rectangle { radius: 12; color: page.surface; border.color: page.outline }
            ColumnLayout {
                anchors.fill: parent
                spacing: 6
                Label { text: page.ui("Помощник AUR", "AUR helper"); font.pixelSize: 18; font.bold: true; color: page.ink }
                ComboBox {
                    id: helper
                    Accessible.name: page.ui("Помощник AUR", "AUR helper")
                    model: [page.ui("Без помощника", "None (default)"), "paru", "yay"]
                    onActiveFocusChanged: page.reveal(helper)
                }
                Label {
                    Layout.fillWidth: true
                    text: page.ui("Помощник устанавливается с ISO. Перед сборкой пакетов AUR проверяйте PKGBUILD и не запускайте помощник от root.",
                                  "The helper is on the ISO. Check PKGBUILDs before building AUR packages and don't run the helper as root.")
                    color: page.muted
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
