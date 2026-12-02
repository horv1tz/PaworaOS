"""Stage PaworaOS artwork into a fresh live profile or offline installation root."""
import argparse
import json
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

from PIL import Image, ImageOps

ASSETS = Path(__file__).resolve().parents[1] / 'add_files'
BRAND = ('01-Orbit', '02-Moonrise', '03-Paw-Trail', '04-Fox', '05-Lavender-Waves')
DEFAULT = '01-Orbit'


def output(root, path):
    dest = root / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def metadata(path, kind, key, name):
    path.write_text(json.dumps({'KPackageStructure': kind, 'KPlugin': {'Id': key, 'Name': name}},
                               indent=2) + '\n', encoding='utf-8')


def install(root, desktop):
    with Image.open(ASSETS / 'pawora-os-logo.png') as original:
        logo = original.convert('RGBA')
        # Preserve the wordmark and transparency in the square system icon.
        icon = ImageOps.pad(logo.crop(logo.getchannel('A').getbbox()), (256, 256),
                            method=Image.Resampling.LANCZOS, color=(0, 0, 0, 0))
        icon.save(output(root, 'usr/share/icons/hicolor/256x256/apps/paworaos.png'))

    pack = ASSETS / 'Pawora-OS-Wallpapers'
    photos = json.loads((pack / 'nature-sources.json').read_text(encoding='utf-8'))
    images = [pack / 'Brand' / (stem + '.png') for stem in BRAND]
    images.extend(pack / 'Nature' / (photo['name'] + '.jpg') for photo in photos)
    shutil.copyfile(pack / 'CREDITS.txt', output(root, 'usr/share/doc/pawora-wallpapers/CREDITS.txt'))
    catalog = ET.Element('wallpapers')
    for image in images:
        stem = image.stem
        key = 'PaworaOS-' + stem
        name = 'PaworaOS — ' + stem.split('-', 1)[1].replace('-', ' ')
        folder = Path('usr/share/wallpapers') / key
        path = folder / 'contents/images' / ('1920x1080' + image.suffix)
        shutil.copyfile(image, output(root, path))
        metadata(root / folder / 'metadata.json', 'Wallpaper/Images', key, name)
        entry = ET.SubElement(catalog, 'wallpaper', deleted='false')
        for field, value in [('name', name), ('filename', '/' + path.as_posix()), ('options', 'zoom')]:
            ET.SubElement(entry, field).text = value

    default_key = 'PaworaOS-' + DEFAULT
    if desktop == 'gnome':
        ET.indent(catalog)
        ET.ElementTree(catalog).write(output(root, 'usr/share/gnome-background-properties/paworaos.xml'),
                                      encoding='utf-8', xml_declaration=True)
        uri = f'file:///usr/share/wallpapers/{default_key}/contents/images/1920x1080.png'
        output(root, 'usr/share/glib-2.0/schemas/99_paworaos.gschema.override').write_text(
            f"[org.gnome.desktop.background]\npicture-uri='{uri}'\npicture-uri-dark='{uri}'\n", encoding='utf-8')
    else:
        # A Plasma 6 look-and-feel package inherits missing components from Breeze.
        theme = 'org.pawora.desktop'
        folder = Path('usr/share/plasma/look-and-feel') / theme
        metadata(output(root, folder / 'metadata.json'), 'Plasma/LookAndFeel', theme, 'PaworaOS')
        output(root, folder / 'contents/defaults').write_text(f'[Wallpaper]\nImage={default_key}\n', encoding='utf-8')
        output(root, 'etc/xdg/kdeglobals').write_text(f'[KDE]\nLookAndFeelPackage={theme}\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('desktop', choices=('gnome', 'kde'))
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if root == root.parent:
        parser.error('expected a staging directory, not the running system')
    install(root, args.desktop)
