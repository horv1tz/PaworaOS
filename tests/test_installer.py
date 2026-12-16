import hashlib
import shutil
import subprocess
import json
import os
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
    def test_build_key_is_scoped_to_helper_transaction(self):
        for helper in ('none', 'paru', 'yay'):
            with self.subTest(helper=helper), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for folder in ('etc', 'var/tmp', 'helpers'):
                    (root / folder).mkdir(parents=True)
                (root / 'etc/os-release').write_text('ID=paworaos\n')
                (root / 'paworaos-trusted').write_text('A' * 40 + ':4:\n')
                (root / 'paworaos.gpg').write_bytes(b'fixture')
                for ext in ('', '.sig'):
                    (root / 'helpers' / (helper + '.pkg.tar.zst' + ext)).write_bytes(b'fixture')
                with patch.object(jobs, 'KEYS', root), patch.object(jobs, 'DATA', root), \
                        patch.object(os.path, 'ismount', return_value=True), patch.object(jobs, 'run_command') as run:
                    jobs.install(str(root), [], helper)
                calls = [call.args[2:] for call in run.call_args_list]
                self.assertEqual(calls[:2], [('pacman-key', '--init'), ('pacman-key', '--populate', 'archlinux')])
                self.assertEqual(list((root / 'var/tmp').iterdir()), [])
                if helper == 'none':
                    self.assertEqual(len(calls), 2)
                else:
                    keyring = calls[-1][2]
                    self.assertTrue(keyring.startswith('/var/tmp/'))
                    self.assertEqual(calls[-1][:4], ('pacman', '--gpgdir', keyring, '-U'))
                    for call in calls[2:]:
                        self.assertEqual(call[1:3], ('--gpgdir', keyring))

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
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs, 'DATA', Path(tmp)):
            for desktop in ('gnome', 'kde'):
                (Path(tmp) / f'target-{desktop}.sfs').touch()
            for desktop in ('gnome', 'kde'):
                payload = jobs.selected_payload(desktop == 'gnome', desktop == 'kde')
                self.assertEqual(payload.name, f'target-{desktop}.sfs')
            (Path(tmp) / 'target-kde.sfs').unlink()
            with self.assertRaisesRegex(ValueError, 'отсутствует образ kde'):
                jobs.selected_payload(False, True)

    def test_extract_refuses_live_or_wrong_disk(self):
        with patch.object(jobs, 'extract_image') as unpack, tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(jobs.InstallerError):
                jobs.extract('/', '/dev/vda', '/mock')
            with patch.object(jobs.os.path, 'ismount', return_value=True), patch.object(
                    jobs, 'run_command', side_effect=['/dev/vdb1', '/dev/vdb1 part\n/dev/vdb disk']):
                with self.assertRaises(jobs.InstallerError):
                    jobs.extract(tmp, '/dev/vda', '/mock')
            unpack.assert_not_called()

    @unittest.skipUnless(shutil.which('mksquashfs') and shutil.which('unsquashfs'), 'needs squashfs-tools')
    def test_extract_real_squashfs(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, image = (Path(tmp) / name for name in ('src', 'dst', 'root.sfs'))
            (src / 'etc').mkdir(parents=True)
            (src / 'etc/os-release').write_text('ID=paworaos\n')
            for special in ('dev', 'proc', 'sys', 'run', 'boot/efi'):
                for base in (src, dst):
                    (base / special).mkdir(parents=True)
                    (base / special / 'marker').write_text(base.name)
            subprocess.run(['mksquashfs', src, image, '-noappend', '-no-progress', '-processors', '1'],
                           check=True, stdout=subprocess.DEVNULL)
            jobs.extract_image(image, dst)
            for marker in dst.rglob('marker'):
                self.assertEqual(marker.read_text(), 'dst')
            self.assertEqual(len(list(dst.rglob('marker'))), 5)

    def test_invalid_desktop_conditions(self):
        for flags in [(None, None), (True, True), (False, False), (1, False), (True, 'false')]:
            with self.subTest(flags=flags), self.assertRaisesRegex(ValueError, 'Выберите один'):
                jobs.selected_payload(*flags)

    def test_disks(self):
        disk = dict(type='disk', path='/dev/vda', ro=False, mountpoints=[None])
        other = dict(type='disk', path='/dev/sda', pttype='gpt', children=[{}])
        self.assertEqual(jobs.writable_disk([other, disk, dict(type='rom')], disk['path']), disk)
        part = dict(type='part', path='/dev/vda1', fstype='ntfs')
        for layout in [dict(disk, pttype='gpt'), dict(disk, pttype='dos', children=[part]),
                       dict(disk, fstype='ext4')]:
            self.assertEqual(jobs.writable_disk([layout], disk['path']), layout)
        for devices in ([], [disk, disk], [dict(disk, children=[{}])], [dict(disk, ro=True)],
                        [dict(disk, mountpoints=['/data'])], [dict(disk, fstype='iso9660')]):
            with self.subTest(devices=devices), self.assertRaises(ValueError):
                jobs.writable_disk(devices, disk['path'])
        for changes in [dict(ro=True), dict(mountpoints=['/data']), dict(mountpoints=['[SWAP]']),
                        dict(fstype='LVM2_member'), dict(children=[{'type':'crypt'}])]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                jobs.writable_disk([dict(disk, children=[part | changes])], disk['path'])

    def test_existing_layout_and_changes(self):
        disk = dict(self.disk, pttype='gpt', children=[dict(type='part', path='/dev/nvme0n1p1', size=123)])
        saved = json.dumps({disk['path']: jobs.disk_identity(disk)})
        with patch.dict(os.environ, PAWORA_DISKS=saved), patch.object(jobs, 'block_devices', return_value=[disk]), \
                patch.object(jobs, 'run_command', return_value='gpt\nPMBR\n'):
            jobs.validate_target(disk['path'], '')
            disk['children'][0]['size'] += 1
            with self.assertRaises(jobs.InstallerError):
                jobs.validate_target(disk['path'], '')

    def test_invalid_mounts_and_root_capacity(self):
        with patch.object(jobs, 'validate_target'), patch.object(jobs, 'verify_payload'):
            for size, valid in (('', True), ('0', True), (2**34, True), (2**36, False)):
                with self.subTest(size=size), self.assertRaises(jobs.InstallerError):
                    jobs.check([], 'none', '/payload', 'manual', '/dev/vda', '/dev/vda', '/dev/vda', size, valid)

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
                self.assertEqual(jobs.writable_disk([medium, other, target], target['path']), target)
                with self.assertRaisesRegex(ValueError, 'Установочный носитель'):
                    jobs.writable_disk([medium, target], medium['path'])
                self.assertEqual(jobs.writable_disk([medium, target, other], other['path']), other)

        copied_to_ram = dict(usb, mountpoints=[None])
        boot_arg = f"archisosearchuuid={iso['uuid']}"
        for cmdline in (boot_arg, 'archisolabel=PAWORA_KDE'):
            with self.assertRaisesRegex(ValueError, 'Установочный носитель'):
                jobs.writable_disk([copied_to_ram, target], usb['path'], cmdline)
        for cmdline, medium in (('archisosearchuuid=other', copied_to_ram), ('', dict(usb, label='OTHER_ISO'))):
            with self.assertRaisesRegex(ValueError, 'защищён'):
                jobs.writable_disk([medium, target], medium['path'], cmdline)

    def test_partition_plan_matches_selection(self):
        target = '/dev/nvme0n1'
        for mode in ('erase', 'replace', 'alongside', 'manual'):
            self.assertEqual(jobs.partition_target(mode, target, target, target, False), target)
            self.assertEqual(jobs.partition_target(mode, target, target, '', True), target)
        for args in (('erase', target, '', '', True), ('replace', target, '/dev/sda', '', True),
                     (None, target, target, '', True), ('unknown', target, target, '', True),
                     ('manual', target, target, '/dev/sda', False)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                jobs.partition_target(*args)

    disk = {'type': 'disk', 'path': '/dev/nvme0n1', 'disk-seq': 7, 'size': 25 * 2**30}
    inventory = json.dumps({'blockdevices': [disk]})
    environment = {'PAWORA_DISKS': json.dumps({disk['path']: jobs.disk_identity(disk)})}

    def test_payload_integrity(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs, 'run_command') as run:
            payload = Path(tmp) / 'target-kde.sfs'
            payload.write_bytes(b'header-content')
            digest = hashlib.sha256(payload.read_bytes()).hexdigest()
            payload.with_suffix('.sfs.sha256').write_text(f'{digest}  {payload.name}\n')
            jobs.verify_payload(payload)
            payload.write_bytes(b'header-changed')
            with self.assertRaises(jobs.InstallerError):
                jobs.verify_payload(payload)
            run.assert_called_once()

    def test_required_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / 'local'
            (local / 'example').mkdir(parents=True)
            (local / 'base').mkdir()
            (local / 'base/desc').write_text('%NAME%\nbase\n')
            desc = local / 'example/desc'
            desc.write_text('%SIZE%\n123\n')
            self.assertEqual(jobs.required_space(local, Path(tmp)), 25 * 2**30)
            desc.write_text('%SIZE%\n' + str(20 * 2**30))
            (Path(tmp) / 'cache.pkg.tar.zst').write_bytes(b'123')
            self.assertEqual(jobs.required_space(local, Path(tmp)), 29 * 2**30 + 3)

    @patch.dict(os.environ, PAWORA_CACHE='/tmp/mock-cache')
    def test_package_conflict_before_partitioning(self):
        def simulate(*args):
            if args[0] == 'unsquashfs':
                self.assertEqual(args[-2:], ('/target-kde.sfs', 'var/lib/pacman/local'))
                db = Path(args[3]) / 'var/lib/pacman/local'
                (db / 'base-1').mkdir(parents=True)
                (db / 'ALPM_DB_VERSION').touch()
                (db / 'base-1/desc').touch()
            elif '-Slq' in args:
                return 'vlc'
            elif '-Su' in args:
                self.assertIn('--dbonly', args)
                self.assertTrue((Path(args[4]) / 'local/base-1/desc').exists())
                raise RuntimeError('conflict')
        with patch.object(jobs, 'run_command', side_effect=simulate), self.assertRaisesRegex(RuntimeError, 'conflict'):
            jobs.check_packages('/target-kde.sfs', ['vlc'])

    def test_missing_package_db(self):
        with patch.object(jobs, 'run_command') as run, self.assertRaises(jobs.InstallerError):
            jobs.check_packages('/broken.sfs', ['vlc'])
        run.assert_called_once()

    def test_disk_guards(self):
        for changes in [{'size': 25 * 2**30 - 1}, {'disk-seq': None}, {'disk-seq': 8}, {'serial': 'other'}]:
            disk = self.disk | changes
            initial = disk if 'size' in changes else self.disk
            saved = json.dumps({disk['path']: jobs.disk_identity(initial)})
            with self.subTest(changes=changes), patch.dict(os.environ, PAWORA_DISKS=saved), \
                    patch.object(jobs, 'block_devices', return_value=[disk]), self.assertRaises(jobs.InstallerError):
                jobs.validate_target(disk['path'], '')

    @patch.dict(os.environ, environment)
    def test_device_replaced_during_payload_verification(self):
        target = self.disk['path']
        replacement = self.disk | {'disk-seq': 8}
        with patch.object(jobs, 'block_devices', side_effect=[[self.disk], [replacement]]), \
                patch.object(jobs, 'run_command', return_value=''), \
                patch.object(jobs, 'verify_payload') as verify, patch.object(jobs, 'Path') as path:
            path.return_value.is_dir.return_value = False
            path.return_value.read_text.return_value = ''
            with self.assertRaisesRegex(jobs.InstallerError, 'Диск изменился'):
                jobs.check([], 'none', '/payload', 'erase', target, target, target, 25 * 2**30, True)
            verify.assert_called_once_with('/payload')

    @patch.dict(os.environ, environment)
    @patch.object(jobs, 'verify_payload', lambda payload: None)
    def test_firmware_preflight(self):
        for efi, variables, allowed in ((False, False, True), (True, True, True), (True, False, False)):
            with self.subTest(efi=efi, variables=variables), patch.object(jobs, 'Path') as path, patch.object(jobs, 'run_command') as run:
                path.return_value.is_dir.return_value = efi
                (path.return_value / 'efivars').is_mount.return_value = variables
                path.return_value.read_text.return_value = ''
                run.side_effect = [self.inventory, ''] * 2
                if allowed:
                    jobs.check([], 'none', '/payload', 'erase', '/dev/nvme0n1', '/dev/nvme0n1', '/dev/nvme0n1', 25 * 2**30, True)
                    self.assertEqual([call.args[0] for call in run.call_args_list], ['lsblk', 'wipefs'] * 2)
                    self.assertEqual(run.call_args_list[1].args,
                                     ('wipefs', '--no-act', '--noheadings', '--output', 'TYPE', '/dev/nvme0n1'))
                else:
                    with self.assertRaisesRegex(ValueError, 'EFI'):
                        jobs.check([], 'none', '/payload', 'erase', '/dev/nvme0n1', '/dev/nvme0n1', '', 25 * 2**30, True)
                    run.assert_not_called()

    @patch.dict(os.environ, environment)
    def test_preflight_refuses_disk_signature(self):
        with patch.object(jobs, 'Path') as path, patch.object(jobs, 'run_command') as run:
            path.return_value.is_dir.return_value = False
            path.return_value.read_text.return_value = ''
            run.side_effect = [self.inventory, 'ext4\n']
            with self.assertRaisesRegex(ValueError, 'сигнатура'):
                jobs.check([], 'none', '/payload', 'erase', '/dev/nvme0n1', '/dev/nvme0n1', '/dev/nvme0n1', 25 * 2**30, True)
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
        self.assertNotIn('SessionInfo.js', review)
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
        self.assertIn('exec: [ pawora@check, partition, mount, pawora@extract', settings)
        self.assertIn('prompt-install: true', settings)
        conf = (ROOT / 'overlay/etc/pacman.conf').read_text()
        self.assertIn('[multilib]\nInclude = /etc/pacman.d/mirrorlist', conf)
        self.assertNotIn('[multilib-testing]', conf)
        self.assertNotIn('TrustAll', conf)


if __name__ == '__main__':
    unittest.main()
