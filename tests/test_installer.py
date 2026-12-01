import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('pawora', ROOT / 'overlay/usr/lib/calamares/modules/pawora/main.py')
jobs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jobs)


class InstallerTests(unittest.TestCase):
    def test_selection(self):
        for helper in ('none', 'paru', 'yay'):
            self.assertEqual(jobs.selection('vlc  lib32-mesa vlc\n0ad', helper), (['vlc', 'lib32-mesa', '0ad'], helper))
        self.assertEqual(jobs.selection('', 'none'), ([], 'none'))

    def test_invalid_inputs(self):
        for text, helper in [('--config', 'none'), ('https://host/foo', 'none'), ('a;b', 'yay'), ('abc', 'both'), ('paru', 'none'), (None, 'none')]:
            with self.subTest(text=text, helper=helper), self.assertRaises(ValueError):
                jobs.selection(text, helper)

    def test_disks(self):
        disk = dict(type='disk', path='/dev/vda', ro=False, mountpoints=[None])
        self.assertEqual(jobs.blank_disk([disk, dict(type='rom')]), '/dev/vda')
        for devices in ([], [disk, disk], [dict(disk, children=[{}])], [dict(disk, pttype='gpt')], [dict(disk, fstype='ntfs')], [dict(disk, mountpoints=['/data'])]):
            with self.subTest(devices=devices), self.assertRaises(ValueError):
                jobs.blank_disk(devices)

    def test_live_root_refused(self):
        with patch.object(jobs, 'run_command') as command, self.assertRaises(ValueError):
            jobs.install('/', ['vlc'], 'paru')
        command.assert_not_called()

    def test_sequence_and_multilib(self):
        settings = (ROOT / 'overlay/etc/calamares/settings.conf').read_text()
        self.assertIn('exec: [ pawora@check, partition, mount, unpackfs', settings)
        self.assertIn('prompt-install: true', settings)
        conf = (ROOT / 'overlay/etc/pacman.conf').read_text()
        self.assertIn('[multilib]\nInclude = /etc/pacman.d/mirrorlist', conf)
        self.assertNotIn('[multilib-testing]', conf)
        self.assertNotIn('TrustAll', conf)


if __name__ == '__main__':
    unittest.main()
