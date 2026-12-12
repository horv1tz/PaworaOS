import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class ArtworkTests(unittest.TestCase):
    def test_generated_boot_assets_and_references(self):
        with tempfile.TemporaryDirectory(prefix='pawora-artwork-') as temporary:
            target = Path(temporary) / 'root'
            target.mkdir()
            subprocess.run([
                sys.executable, str(ROOT / 'scripts/install-artwork.py'), str(target),
                '--component', 'branding', '--target',
            ], check=True)

            plymouth = target / 'usr/share/plymouth/themes/paworaos'
            grub = target / 'boot/grub/themes/paworaos'
            for name in ('paworaos.script', 'logo.png', 'background.png',
                         'progress-track.png', 'progress-indicator.png'):
                self.assertTrue((plymouth / name).is_file(), name)
            for name in ('theme.txt', 'orbit.png', 'logo.png'):
                self.assertTrue((grub / name).is_file(), name)
            for position in ('c', 'n', 's', 'e', 'w', 'nw', 'ne', 'sw', 'se'):
                self.assertTrue((grub / f'selected_{position}.png').is_file(), position)

            with Image.open(plymouth / 'background.png') as background:
                self.assertEqual(background.size, (1920, 1080))
            with Image.open(grub / 'orbit.png') as background:
                self.assertEqual(background.size, (1920, 1080))

            script = (plymouth / 'paworaos.script').read_text(encoding='utf-8')
            for asset in re.findall(r'Image\("([^"]+)"\)', script):
                self.assertTrue((plymouth / asset).is_file(), asset)
            theme = (grub / 'theme.txt').read_text(encoding='utf-8')
            self.assertIn('file = "logo.png"', theme)
            self.assertIn('selected_item_pixmap_style = "selected_*.png"', theme)

    def test_live_profile_and_login_assets(self):
        with tempfile.TemporaryDirectory(prefix='pawora-live-artwork-') as temporary:
            base = Path(temporary)
            target = base / 'root'
            profile = base / 'profile'
            target.mkdir()
            (profile / 'grub').mkdir(parents=True)
            (profile / 'syslinux').mkdir()
            subprocess.run([
                sys.executable, str(ROOT / 'scripts/install-artwork.py'), str(target),
                'gnome', '--live-profile', str(profile),
            ], check=True)

            live_grub = profile / 'grub/themes/paworaos'
            self.assertTrue((live_grub / 'theme.txt').is_file())
            self.assertTrue((live_grub / 'logo.png').is_file())
            with Image.open(profile / 'syslinux/splash.png') as background:
                self.assertEqual(background.size, (640, 480))
            gnome = (target / 'usr/share/glib-2.0/schemas/99_paworaos.gschema.override').read_text()
            self.assertIn('[org.gnome.login-screen]', gnome)
            self.assertIn("logo='/usr/share/icons/hicolor/256x256/apps/paworaos.png'", gnome)

            self.assertIn("color-scheme='prefer-dark'", gnome)
            self.assertIn("accent-color='purple'", gnome)
            originals = list((ROOT / 'assets/Pawora-OS-Wallpapers/Dawn').glob('*.png'))
            self.assertEqual(len(originals), 10)
            for original in originals:
                path = target / 'usr/share/wallpapers' / ('PaworaOS-' + original.stem)
                installed = path / 'contents/images/2560x1440.png'
                self.assertEqual(installed.read_bytes(), original.read_bytes())

            kde_root = base / 'kde-root'
            kde_root.mkdir()
            subprocess.run([
                sys.executable, str(ROOT / 'scripts/install-artwork.py'), str(kde_root),
                'kde', '--component', 'settings',
            ], check=True)
            schemes = kde_root / 'usr/share/color-schemes'
            self.assertEqual(len(list(schemes.glob('Pawora*.colors'))), 8)
            defaults = (kde_root / 'etc/xdg/kdeglobals').read_text()
            self.assertIn('ColorScheme=PaworaDawnDark', defaults)
            self.assertIn('DecorationFocus=191,166,255', defaults)
            layout = next((kde_root / 'usr/share/plasma').rglob('*.js')).read_text()
            self.assertIn('pawora-paw', layout)
            self.assertNotIn('calamares', layout)
            sddm = (kde_root / 'usr/share/sddm/themes/breeze/theme.conf.user').read_text()
            self.assertIn('background=/usr/share/wallpapers/PaworaOS-09-Dawn/', sddm)
            selector = (kde_root / 'etc/sddm.conf.d/10-paworaos-theme.conf').read_text()
            self.assertEqual(selector, '[Theme]\nCurrent=breeze\n')

    def test_gnome_live_uses_stock_shell(self):
        override = ROOT / 'live-files/gnome/usr/share/glib-2.0/schemas/99_paworaos_live.gschema.override'
        contents = override.read_text(encoding='utf-8')
        self.assertNotIn('dash-to-panel', contents)
        self.assertNotIn('enabled-extensions', contents)
        self.assertIn("'calamares.desktop'", contents)
        self.assertFalse((ROOT / 'profiles/gnome-live.packages').exists())


if __name__ == '__main__':
    unittest.main()
