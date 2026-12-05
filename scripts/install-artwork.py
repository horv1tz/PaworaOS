"""Stage PaworaOS artwork for a live profile or a first-party package."""
import argparse
import json
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageOps

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
BRAND = ('01-Orbit', '02-Moonrise', '03-Paw-Trail', '04-Fox', '05-Lavender-Waves')
DEFAULT = '01-Orbit'
WALLPAPERS = ASSETS / 'Pawora-OS-Wallpapers'
BOOT = ASSETS.parent / 'boot-artwork'


def output(root, path):
    dest = root / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def metadata(path, kind, key, name):
    path.write_text(json.dumps({'KPackageStructure': kind, 'KPlugin': {'Id': key, 'Name': name}},
                               indent=2) + '\n', encoding='utf-8')


def wallpapers():
    photos = json.loads((WALLPAPERS / 'nature-sources.json').read_text(encoding='utf-8'))
    images = [WALLPAPERS / 'Brand' / (stem + '.png') for stem in BRAND]
    images.extend(WALLPAPERS / 'Nature' / (photo['name'] + '.jpg') for photo in photos)
    for image in images:
        stem = image.stem
        key = 'PaworaOS-' + stem
        name = 'PaworaOS — ' + stem.split('-', 1)[1].replace('-', ' ')
        folder = Path('usr/share/wallpapers') / key
        path = folder / 'contents/images' / ('1920x1080' + image.suffix)
        yield image, key, name, folder, path


def install_branding(root, grub=False):
    shutil.copytree(BOOT / 'root/usr', root / 'usr', dirs_exist_ok=True)
    mkinitcpio = 'etc/mkinitcpio.conf.d/zz-pawora-splash.conf'
    shutil.copyfile(BOOT / 'root' / mkinitcpio, output(root, mkinitcpio))
    with Image.open(ASSETS / 'pawora-os-logo.png') as original:
        logo = original.convert('RGBA')
        # Preserve the wordmark and transparency in the square system icon.
        icon = ImageOps.pad(logo.crop(logo.getchannel('A').getbbox()), (256, 256),
                            method=Image.Resampling.LANCZOS, color=(0, 0, 0, 0))
        icon.save(output(root, 'usr/share/icons/hicolor/256x256/apps/paworaos.png'))
        splash = root / 'usr/share/plymouth/themes/paworaos'
        icon.save(splash / 'logo.png')
        light = Image.new('RGBA', (64, 4))
        ImageDraw.Draw(light).rounded_rectangle((0, 0, 63, 3), radius=2, fill='#d8c8ff')
        light.save(splash / 'light.png')

    if grub:
        theme = root / 'boot/grub/themes/paworaos'
        shutil.copytree(BOOT / 'grub', theme, dirs_exist_ok=True)
        with Image.open(WALLPAPERS / f'Brand/{DEFAULT}.png') as bg:
            bg = ImageOps.fit(bg.convert('RGB'), (1024, 768), method=Image.Resampling.LANCZOS)
            Image.blend(bg, Image.new('RGB', bg.size, '#201d32'), 0.72).save(theme / 'orbit.png')
        Image.new('RGB', (8, 8), '#57446e').save(theme / 'selected_c.png')
    shutil.copyfile(WALLPAPERS / 'CREDITS.txt', output(root, 'usr/share/doc/pawora-wallpapers/CREDITS.txt'))
    for image, key, name, folder, path in wallpapers():
        shutil.copyfile(image, output(root, path))
        metadata(root / folder / 'metadata.json', 'Wallpaper/Images', key, name)


def install_settings(root, desktop):
    default_key = 'PaworaOS-' + DEFAULT
    if desktop == 'gnome':
        catalog = ET.Element('wallpapers')
        for _, _, name, _, path in wallpapers():
            entry = ET.SubElement(catalog, 'wallpaper', deleted='false')
            for field, value in [('name', name), ('filename', '/' + path.as_posix()), ('options', 'zoom')]:
                ET.SubElement(entry, field).text = value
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


def install(root, desktop, target=False):
    install_branding(root, grub=target)
    install_settings(root, desktop)
    # The unowned Live staging uses the early hook and default config from the
    # overlay. An installed package must not claim plymouth's plymouthd.conf.
    for path in ('etc/plymouth/plymouthd.conf', 'etc/pacman.d/hooks/85-pawora-plymouth.hook'):
        shutil.copyfile(BOOT / 'root' / path, output(root, path))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('desktop', nargs='?', choices=('gnome', 'kde'))
    parser.add_argument('--component', choices=('full', 'branding', 'settings'), default='full')
    parser.add_argument('--target', action='store_true', help='also stage the installed GRUB theme')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if root == root.parent:
        parser.error('expected a staging directory, not the running system')
    if args.component == 'branding':
        if args.desktop:
            parser.error('branding is shared and does not take a desktop')
        install_branding(root, grub=args.target)
    elif not args.desktop:
        parser.error('a desktop is required for full or settings staging')
    elif args.component == 'settings':
        if args.target:
            parser.error('--target stages GRUB assets, not desktop settings')
        install_settings(root, args.desktop)
    else:
        install(root, args.desktop, args.target)
