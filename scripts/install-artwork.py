"""Stage PaworaOS artwork for a live profile or a first-party package."""
import argparse
import json
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageOps

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
BRAND = ('01-Orbit', '02-Moonrise', '03-Paw-Trail', '04-Fox', '05-Lavender-Waves')
DEFAULT = '09-Dawn'
WALLPAPERS = ASSETS / 'Pawora-OS-Wallpapers'
DAWN = WALLPAPERS / 'Dawn'
PALETTES = json.loads((DAWN / 'Palettes.json').read_text(encoding='utf-8'))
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
    images = sorted(DAWN.glob('*.png')) + [WALLPAPERS / 'Brand' / (stem + '.png') for stem in BRAND]
    images.extend(WALLPAPERS / 'Nature' / (photo['name'] + '.jpg') for photo in photos)
    for image in images:
        stem = image.stem
        key = 'PaworaOS-' + stem
        name = ('Pawora OS · Pixel Art — ' if image.parent == DAWN else 'Pawora OS — ') + stem.split('-', 1)[1].replace('-', ' ')
        folder = Path('usr/share/wallpapers') / key
        resolution = '2560x1440' if image.parent == DAWN else '1920x1080'
        path = folder / 'contents/images' / (resolution + image.suffix)
        yield image, key, name, folder, path


def scaled_logo(max_size):
    with Image.open(ASSETS / 'pawora-os-logo.png') as original:
        logo = original.convert('RGBA')
        logo = logo.crop(logo.getchannel('A').getbbox())
        logo.thumbnail(max_size, Image.Resampling.LANCZOS)
        return logo


def boot_background(size):
    with Image.open(DAWN / f'{DEFAULT}.png') as source:
        background = ImageOps.fit(source.convert('RGB'), size, method=Image.Resampling.NEAREST, centering=(0.8, 0.5))
    # Keep menu entries and the splash logo readable without losing the Dawn scene.
    return Image.blend(background, Image.new('RGB', size, '#191727'), 0.65)


def install_grub_theme(theme):
    shutil.copytree(BOOT / 'grub', theme, dirs_exist_ok=True)
    boot_background((1920, 1080)).save(theme / 'orbit.png', optimize=True)
    scaled_logo((240, 180)).save(theme / 'logo.png')
    selection = Image.new('RGBA', (36, 36))
    ImageDraw.Draw(selection).rounded_rectangle(
        (0, 0, 35, 35), radius=8, fill=(48, 47, 64, 255),
        outline=(191, 166, 255, 255), width=2)
    slices = {
        'nw': (0, 0, 12, 12), 'n': (12, 0, 24, 12), 'ne': (24, 0, 36, 12),
        'w': (0, 12, 12, 24), 'c': (12, 12, 24, 24), 'e': (24, 12, 36, 24),
        'sw': (0, 24, 12, 36), 's': (12, 24, 24, 36), 'se': (24, 24, 36, 36),
    }
    for name, box in slices.items():
        selection.crop(box).save(theme / f'selected_{name}.png')


def install_live_profile(profile):
    # Archiso copies profile/grub to /boot/grub on the ISO. Syslinux uses its
    # own VESA background, while systemd-boot has no equivalent theme support.
    if (profile / 'grub').is_dir():
        install_grub_theme(profile / 'grub/themes/paworaos')
    if (profile / 'syslinux').is_dir():
        boot_background((640, 480)).save(profile / 'syslinux/splash.png', optimize=True)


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
        scaled_logo((420, 300)).save(splash / 'logo.png')
        boot_background((1920, 1080)).save(splash / 'background.png', optimize=True)
        track = Image.new('RGBA', (240, 6))
        ImageDraw.Draw(track).rounded_rectangle((0, 0, 239, 5), radius=3, fill=(48, 47, 64, 255))
        track.save(splash / 'progress-track.png')
        indicator = Image.new('RGBA', (64, 6))
        ImageDraw.Draw(indicator).rounded_rectangle((0, 0, 63, 5), radius=3, fill='#BFA6FF')
        indicator.save(splash / 'progress-indicator.png')

    if grub:
        install_grub_theme(root / 'boot/grub/themes/paworaos')
    shutil.copyfile(WALLPAPERS / 'CREDITS.txt', output(root, 'usr/share/doc/pawora-wallpapers/CREDITS.txt'))
    shutil.copyfile(DAWN / 'Palettes.json', output(root, 'usr/share/paworaos/Palettes.json'))
    for image, key, name, folder, path in wallpapers():
        shutil.copyfile(image, output(root, path))
        metadata(root / folder / 'metadata.json', 'Wallpaper/Images', key, name)


def plasma_schemes(root):
    for name, modes in PALETTES.items():
        for mode, colors in modes.items():
            def rgb(key):
                return ','.join(str(v) for v in bytes.fromhex(colors[key][1:]))
            title = f'Pawora {name} {mode.title()}'
            sections = [f'[General]\nName={title}\nColorScheme={title.replace(" ", "")}']
            for group in ('Window', 'View', 'Button', 'Selection', 'Tooltip', 'Complementary', 'Header'):
                bg, fg = ('accent', 'onAccent') if group == 'Selection' else (
                    'background' if group in ('Window', 'Header') else 'surface', 'text')
                sections.append(f'[Colors:{group}]\nBackgroundNormal={rgb(bg)}\n'
                                f'BackgroundAlternate={rgb(bg if group == "Selection" else "surface")}\n'
                                f'ForegroundNormal={rgb(fg)}\nForegroundActive={rgb(fg)}\n'
                                f'ForegroundLink={rgb("accent" if group != "Selection" else fg)}\n'
                                f'DecorationFocus={rgb("accent")}\nDecorationHover={rgb("accent")}')
            sections.append(f'[WM]\nactiveBackground={rgb("background")}\nactiveForeground={rgb("text")}\n'
                            f'inactiveBackground={rgb("surface")}\ninactiveForeground={rgb("text")}')
            yield title.replace(' ', ''), '\n\n'.join(sections) + '\n'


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
        uri = f'file:///usr/share/wallpapers/{default_key}/contents/images/2560x1440.png'
        output(root, 'usr/share/glib-2.0/schemas/99_paworaos.gschema.override').write_text(
            "[org.gnome.desktop.interface]\ncolor-scheme='prefer-dark'\naccent-color='purple'\n"
            f"[org.gnome.desktop.background]\npicture-uri='{uri}'\npicture-uri-dark='{uri}'\n"
            "[org.gnome.login-screen]\n"
            "logo='/usr/share/icons/hicolor/256x256/apps/paworaos.png'\n", encoding='utf-8')
    else:
        for key, scheme in plasma_schemes(root):
            output(root, f'usr/share/color-schemes/{key}.colors').write_text(scheme, encoding='utf-8')
            if key == 'PaworaDawnDark':
                default_scheme = scheme.replace('Name=Pawora Dawn Dark', 'font=Noto Sans,10,-1,5,50,0,0,0,0,0')
        # A Plasma 6 look-and-feel package inherits missing components from Breeze.
        theme = 'org.pawora.desktop'
        folder = Path('usr/share/plasma/look-and-feel') / theme
        if not (root / folder / 'contents/layouts/org.kde.plasma.desktop-layout.js').exists():
            shutil.copyfile(BOOT / 'plasma-layout.js', output(root, folder / 'contents/layouts/org.kde.plasma.desktop-layout.js'))
        metadata(output(root, folder / 'metadata.json'), 'Plasma/LookAndFeel', theme, 'PaworaOS')
        output(root, folder / 'contents/defaults').write_text(f'[Wallpaper]\nImage={default_key}\n', encoding='utf-8')
        output(root, 'etc/xdg/kdeglobals').write_text(default_scheme + f'\n[KDE]\nLookAndFeelPackage={theme}\n', encoding='utf-8')
        wallpaper = f'/usr/share/wallpapers/{default_key}/contents/images/2560x1440.png'
        output(root, 'usr/share/sddm/themes/breeze/theme.conf.user').write_text(
            f'[General]\nbackground={wallpaper}\ntype=image\ncolor=#191727\n', encoding='utf-8')
        output(root, 'etc/sddm.conf.d/10-paworaos-theme.conf').write_text(
            '[Theme]\nCurrent=breeze\n', encoding='utf-8')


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
    parser.add_argument('--live-profile', type=Path, help='also stage GRUB and Syslinux artwork into an archiso profile')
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
    if args.live_profile:
        profile = args.live_profile.resolve(strict=True)
        if profile == profile.parent:
            parser.error('expected an archiso profile, not the filesystem root')
        install_live_profile(profile)
