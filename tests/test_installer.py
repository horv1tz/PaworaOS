import importlib.util
import tempfile
from types import SimpleNamespace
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

    def test_invalid_selection_uses_installer_language(self):
        data = dict(paworaPackages='--config', paworaHelper='none')
        api = SimpleNamespace(globalstorage=SimpleNamespace(value=data.get))
        with patch.dict('sys.modules', libcalamares=api):
            data['paworaLocale'] = 'en'
            self.assertIn('Invalid package name', jobs.run()[1])
            data['paworaLocale'] = 'ru'
            self.assertIn('Некорректное имя', jobs.run()[1])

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
        other = dict(type='disk', path='/dev/sda', pttype='gpt', children=[{}])
        self.assertEqual(jobs.blank_disk([other, disk, dict(type='rom')], disk['path']), disk)
        for devices in ([], [disk, disk], [dict(disk, children=[{}])], [dict(disk, pttype='gpt')],
                        [dict(disk, fstype='ntfs')], [dict(disk, ro=True)], [dict(disk, mountpoints=['/data'])]):
            with self.subTest(devices=devices), self.assertRaises(ValueError):
                jobs.blank_disk(devices, disk['path'])
        with self.assertRaises(ValueError):
            jobs.blank_disk([other, disk], other['path'])

    def test_physical_disk_with_install_usb(self):
        target = dict(type='disk', path='/dev/nvme0n1')
        iso = dict(fstype='iso9660', label='PAWORA_KDE', uuid='2026-01-02-03-04-05-00',
                   mountpoints=[jobs.BOOT_MOUNT])
        usb = dict(iso, type='disk', path='/dev/sda')
        partitioned_usb = dict(type='disk', path='/dev/sda', pttype='gpt',
                               children=[dict(iso, type='part', path='/dev/sda1')])
        for medium in (usb, partitioned_usb):
            with self.subTest(medium=medium):
                other = dict(target, path='/dev/sdb', pttype='gpt')
                self.assertEqual(jobs.blank_disk([medium, other, target], target['path']), target)
                with self.assertRaisesRegex(ValueError, 'Установочный носитель'):
                    jobs.blank_disk([medium, target], medium['path'])
                with self.assertRaises(ValueError):
                    jobs.blank_disk([medium, target, other], other['path'])

        copied_to_ram = dict(usb, mountpoints=[None])
        boot_arg = f"archisosearchuuid={iso['uuid']}"
        for cmdline in (boot_arg, 'archisolabel=PAWORA_KDE'):
            with self.assertRaisesRegex(ValueError, 'Установочный носитель'):
                jobs.blank_disk([copied_to_ram, target], usb['path'], cmdline)
        for cmdline, medium in (('archisosearchuuid=other', copied_to_ram), ('', dict(usb, label='OTHER_ISO'))):
            with self.assertRaisesRegex(ValueError, 'Выберите пустой диск'):
                jobs.blank_disk([medium, target], medium['path'], cmdline)

    def test_partition_plan_matches_selection(self):
        target = '/dev/nvme0n1'
        self.assertEqual(jobs.partition_target(True, target, target, target, False), target)
        self.assertEqual(jobs.partition_target(True, target, target, '', True), target)
        for args in ((True, target, '', '', True), (True, target, '/dev/sda', '', True),
                     (None, target, target, '', True), (False, target, target, '', True),
                     (True, target, target, '/dev/sda', False)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                jobs.partition_target(*args)

    def test_firmware_preflight(self):
        for efi, variables, allowed in ((False, False, True), (True, True, True), (True, False, False)):
            with self.subTest(efi=efi, variables=variables), patch.object(jobs, 'Path') as path, patch.object(jobs, 'run_command') as run:
                path.return_value.is_dir.return_value = efi
                (path.return_value / 'efivars').is_mount.return_value = variables
                path.return_value.read_text.return_value = ''
                run.side_effect = ['{"blockdevices":[{"type":"disk","path":"/dev/nvme0n1"}]}', '', '']
                if allowed:
                    jobs.check([], 'none', '/payload', True, '/dev/nvme0n1', '/dev/nvme0n1', '/dev/nvme0n1')
                    self.assertEqual([call.args[0] for call in run.call_args_list], ['lsblk', 'wipefs', 'unsquashfs'])
                    self.assertEqual(run.call_args_list[1].args,
                                     ('wipefs', '--no-act', '--noheadings', '--output', 'TYPE', '/dev/nvme0n1'))
                else:
                    with self.assertRaisesRegex(ValueError, 'EFI'):
                        jobs.check([], 'none', '/payload', True, '/dev/nvme0n1', '/dev/nvme0n1', '')
                    run.assert_not_called()

    def test_preflight_refuses_disk_signature(self):
        with patch.object(jobs, 'Path') as path, patch.object(jobs, 'run_command') as run:
            path.return_value.is_dir.return_value = False
            path.return_value.read_text.return_value = ''
            run.side_effect = ['{"blockdevices":[{"type":"disk","path":"/dev/nvme0n1"}]}', 'ext4\n']
            with self.assertRaisesRegex(ValueError, 'обнаружены данные'):
                jobs.check([], 'none', '/payload', True, '/dev/nvme0n1', '/dev/nvme0n1', '/dev/nvme0n1')
            self.assertEqual([call.args[0] for call in run.call_args_list], ['lsblk', 'wipefs'])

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
        self.assertIn('Session.disks[selected]', review)
        self.assertIn('paworaSelectedDisk', review)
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
