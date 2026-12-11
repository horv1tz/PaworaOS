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

    def test_gnome_live_uses_stock_shell(self):
        override = ROOT / 'live-files/gnome/usr/share/glib-2.0/schemas/99_paworaos_live.gschema.override'
        contents = override.read_text(encoding='utf-8')
        self.assertNotIn('dash-to-panel', contents)
        self.assertNotIn('enabled-extensions', contents)
        self.assertIn("'calamares.desktop'", contents)
        self.assertFalse((ROOT / 'profiles/gnome-live.packages').exists())


if __name__ == '__main__':
    unittest.main()
