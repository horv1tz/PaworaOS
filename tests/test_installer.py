import importlib.util
import tempfile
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

    def test_one_offline_desktop_per_choice(self):
        config = (ROOT / 'overlay/etc/calamares/modules/unpackfs.conf').read_text()
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs, 'DATA', Path(tmp)):
            for desktop in ('gnome', 'kde'):
                (Path(tmp) / f'target-{desktop}.sfs').touch()
            for desktop in ('gnome', 'kde'):
                payload = jobs.selected_payload(desktop == 'gnome', desktop == 'kde')
                self.assertEqual(payload.name, f'target-{desktop}.sfs')
                self.assertIn(f'source: /usr/share/paworaos/{payload.name}\n    condition: paworaInstall{desktop.title()}', config)
            (Path(tmp) / 'target-kde.sfs').unlink()
            with self.assertRaisesRegex(ValueError, 'отсутствует образ kde'):
                jobs.selected_payload(False, True)

    def test_invalid_desktop_conditions(self):
        for flags in [(None, None), (True, True), (False, False), (1, False), (True, 'false')]:
            with self.subTest(flags=flags), self.assertRaisesRegex(ValueError, 'Выберите один'):
                jobs.selected_payload(*flags)

    def test_disks(self):
        disk = dict(type='disk', path='/dev/vda', ro=False, mountpoints=[None])
        self.assertEqual(jobs.blank_disk([disk, dict(type='rom')]), '/dev/vda')
        for devices in ([], [disk, disk], [dict(disk, children=[{}])], [dict(disk, pttype='gpt')], [dict(disk, fstype='ntfs')], [dict(disk, mountpoints=['/data'])]):
            with self.subTest(devices=devices), self.assertRaises(ValueError):
                jobs.blank_disk(devices)

    def test_firmware_preflight(self):
        # Boot mode changes the partition layout, never the VM/empty-disk policy.
        for efi, variables, allowed in ((False, False, True), (True, True, True), (True, False, False)):
            with self.subTest(efi=efi, variables=variables), patch.object(jobs, 'Path') as path, patch.object(jobs, 'run_command') as run:
                path.return_value.is_dir.return_value = efi
                (path.return_value / 'efivars').is_mount.return_value = variables
                run.side_effect = ['', '{"blockdevices":[{"type":"disk","path":"/dev/vda"}]}', '', '']
                if allowed:
                    jobs.check([], 'none', '/payload')
                    self.assertEqual(run.call_args_list[2].args, ('wipefs', '--no-act', '--noheadings', '--output', 'TYPE', '/dev/vda'))
                else:
                    with self.assertRaisesRegex(ValueError, 'EFI'):
                        jobs.check([], 'none', '/payload')
                self.assertEqual(run.call_args_list[0].args, ('systemd-detect-virt', '--vm', '--quiet'))

    def test_live_root_refused(self):
        with patch.object(jobs, 'run_command') as command, self.assertRaises(ValueError):
            jobs.install('/', ['vlc'], 'paru')
        command.assert_not_called()

    def test_readonly_install_review_and_boot_artwork(self):
        settings = (ROOT / 'overlay/etc/calamares/settings.conf').read_text()
        self.assertIn('notesqml@review', settings)
        self.assertLess(settings.index('users, notesqml@review, summary'), settings.index('exec:'))
        review = (ROOT / 'overlay/etc/calamares/branding/paworaos/review.qml').read_text()
        self.assertIn('Network.checkHasInternet()', review)
        self.assertIn('firmwareType', review)
        self.assertIn('Session.disk', review)
        self.assertIn('The disk is rechecked before any changes.', review)
        self.assertTrue((ROOT / 'overlay/usr/local/lib/pawora-disk-info.py').is_file())
        self.assertTrue((ROOT / 'boot-artwork/root/usr/share/plymouth/themes/paworaos/paworaos.script').is_file())
        self.assertTrue((ROOT / 'boot-artwork/grub/theme.txt').is_file())
        partition = (ROOT / 'overlay/etc/calamares/modules/partition.conf').read_text()
        self.assertNotIn('defaultPartitionTableType: gpt', partition)
        self.assertIn('defaultPartitionTableType', partition)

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
