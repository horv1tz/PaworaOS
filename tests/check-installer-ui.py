#!/usr/bin/env python3
"""Render the custom Calamares pages with stub storage; no ISO or disk writes."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PySide6.QtCore import Property, QLocale, QMetaObject, QPointF, QObject, Qt, QUrl, Slot, qInstallMessageHandler
from PySide6.QtGui import QColor, QPalette
from PySide6.QtQml import QQmlEngine, qmlRegisterSingletonInstance
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QListView, QVBoxLayout, QWidget

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / 'overlay/etc/calamares/branding/paworaos'


class Store(QObject):
    def __init__(self):
        super().__init__()
        self.data = {'paworaChoice': 'erase', 'firmwareType': 'efi', 'paworaSelectedDisk': '/dev/vda'}

    @Slot(str, 'QVariant')
    def insert(self, key, value):
        self.data[key] = value

    @Slot(str, result='QVariant')
    def value(self, key):
        return self.data.get(key)


class OfflineNetwork(QObject):
    @Property(bool, constant=True)
    def hasInternet(self):
        return False

    @Slot()
    def checkHasInternet(self):
        pass


def find_item(root, name):
    if root.objectName() == name:
        return root
    return next((found for child in root.childItems() if (found := find_item(child, name))), None)


def view_page(app, engine, fixture, name, width):
    view = QQuickView(engine, None)
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.resize(width, 420)
    view.setSource(QUrl.fromLocalFile(str(fixture / f'{name}.qml')))
    assert view.status() == QQuickView.Status.Ready, [err.toString() for err in view.errors()]
    view.show()
    app.processEvents()
    root = view.rootObject()
    assert QMetaObject.invokeMethod(root, 'onActivate')
    QTest.qWait(40)
    if name != 'show':
        assert root.property('contentWidth') <= width
        assert root.property('contentHeight') > 200
    return view, root


def check(app, fixture, store, screenshots):
    engine = QQmlEngine()
    # Cover two palettes, both languages, and both sides of the layout breakpoint.
    for language, theme, width in [('en_US', 'light', 680), ('ru_RU', 'dark', 370)]:
        QLocale.setDefault(QLocale(language))
        palette = app.style().standardPalette()
        if theme == 'dark':
            palette.setColor(QPalette.ColorRole.Window, QColor('#202a30'))
        app.setPalette(palette)
        store.data.update(paworaPackages='', paworaHelper='none')
        choice, root = view_page(app, engine, fixture, 'notesqml', width)
        assert root.property('chosen') == 'gnome'
        assert root.property('dark') == (theme == 'dark')
        kde = find_item(root, 'desktop-kde')
        gnome = find_item(root, 'desktop-gnome')
        assert kde is not None and gnome is not None
        if width < 430:
            assert kde.y() > gnome.y()
        else:
            assert kde.x() > gnome.x()
        if screenshots:
            assert choice.grabWindow().save(str(screenshots / f'choice-{theme}.png'))
        click = kde.mapToScene(QPointF(kde.width() / 2, kde.height() / 2)).toPoint()
        QTest.mouseClick(choice, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, click)
        assert root.property('chosen') == 'kde'
        extra = find_item(root, 'extra-packages')
        extra.forceActiveFocus()
        QTest.qWait(20)
        position = extra.mapToScene(QPointF(0, extra.height() / 2))
        assert 0 < position.y() < choice.height(), 'Keyboard focus is outside the viewport'
        extra.setProperty('text', '  vlc  ')
        QTest.keyClick(choice, Qt.Key.Key_Tab)
        for helper in ('paru', 'yay'):
            QTest.keyClick(choice, Qt.Key.Key_Down)
            assert QMetaObject.invokeMethod(root, 'onLeave')
            assert store.data['paworaHelper'] == helper, store.data
        assert QMetaObject.invokeMethod(root, 'onLeave')
        assert store.data['paworaInstallKde'] is True and store.data['paworaInstallGnome'] is False
        assert store.data['paworaPackages'] == 'vlc'
        assert store.data['paworaLocale'] == language.split('_')[0]
        choice.close()

        review, root = view_page(app, engine, fixture, 'review', width)
        assert root.property('disk').startswith('/dev/vda')
        for mode in ('manual', 'replace', 'alongside', 'erase'):
            store.data['paworaChoice'] = mode
            assert QMetaObject.invokeMethod(root, 'onActivate')
            assert '/dev/vda' in root.property('impact')
        assert ('удалены' if theme == 'dark' else 'deleted') in root.property('impact')
        assert root.property('desktop') == 'KDE Plasma'
        assert root.property('packages') == 'vlc'
        if screenshots:
            assert review.grabWindow().save(str(screenshots / f'review-{theme}.png'))
        store.data['paworaSelectedDisk'] = '/dev/vdb'
        assert QMetaObject.invokeMethod(root, 'onActivate')
        assert root.property('disk') == '/dev/vdb'
        store.data['paworaSelectedDisk'] = '/dev/vda'
        review.close()
        slideshow, _ = view_page(app, engine, fixture, 'show', width)
        slideshow.close()

    window = QWidget()
    layout = QVBoxLayout(window)
    sidebar = QWidget()
    sidebar.setObjectName('sidebarApp')
    side_layout = QVBoxLayout(sidebar)
    steps = QListView()
    steps.setObjectName("sidebarMenuApp")
    side_layout.addWidget(steps)
    about = QPushButton('About')
    about.setFlat(True)
    about.setObjectName('aboutButton')
    side_layout.addWidget(about)
    layout.addWidget(sidebar)
    button = QPushButton('Next')
    button.setObjectName('view-button-next')
    layout.addWidget(button)
    window.setStyleSheet((fixture / 'stylesheet.qss').read_text(encoding='utf-8'))
    window.show()
    app.processEvents()
    for base in ('#ffffff', '#111111'):
        palette = window.palette()
        palette.setColor(QPalette.Base, QColor(base))
        window.setPalette(palette)
        app.processEvents()
        image = steps.viewport().grab().toImage()
        assert image.pixelColor(image.width() // 2, image.height() // 2).name() == '#191727'
        assert about.palette().buttonText().color().name() == '#f9f8ff'
    window.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    store = Store()
    network = OfflineNetwork()
    qmlRegisterSingletonInstance(Store, 'io.calamares.core', 1, 0, 'Global', store)
    qmlRegisterSingletonInstance(OfflineNetwork, 'io.calamares.core', 1, 0, 'Network', network)
    problems = []

    def collect(_mode, _ctx, message):
        if '.qml:' in message or 'stylesheet' in message.lower():
            problems.append(message)

    previous = qInstallMessageHandler(collect)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / 'branding'
            shutil.copytree(BRANDING, fixture)
            (fixture / 'LiveDefaults.js').write_text('var liveDesktop = "gnome";\n', encoding='utf-8')
            subprocess.run([sys.executable, ROOT / 'scripts/generate-desktop-previews.py', fixture], check=True)
            # Keep slideshow backgrounds in the disposable fixture, not /usr/share.
            (fixture / 'show.qml').write_text((BRANDING / 'show.qml').read_text(encoding='utf-8').replace(
                '"file:///usr/share/wallpapers/PaworaOS-" + slide.scenes[slide.index][0] + "/contents/images/2560x1440.png"',
                '"gnome.jpg"'), encoding='utf-8')
            check(app, fixture, store, args.screenshots)
    except Exception as error:
        if problems:
            raise AssertionError('\n'.join(problems)) from error
        raise
    finally:
        qInstallMessageHandler(previous)
    assert not problems, '\n'.join(problems)
    print('Installer UI: wide and narrow, EN and RU, light and dark passed.')


if __name__ == '__main__':
    main()
