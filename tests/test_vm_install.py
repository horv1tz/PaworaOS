#!/usr/bin/env python3
"""Opt-in, no-ISO integration test of the VM install harness (not of PaworaOS)."""
import importlib.util
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch


def load_vm_module():
    spec = importlib.util.spec_from_file_location('vm_install', Path(__file__).with_name('vm-install.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RollingTests(unittest.TestCase):
    def test_slow_launch_never_opens_second_installer(self):
        vm = load_vm_module()
        c = unittest.mock.Mock()
        c.find.side_effect = [TimeoutError, None]
        with patch.object(vm.time, 'sleep'):
            vm.launch_installer(c, Path('.'), True)
        c.type.assert_called_once_with('pkexec /usr/local/lib/pawora-launch')

    def test_gnome_fallback_selects_desktop_entry(self):
        vm = load_vm_module()
        c = unittest.mock.Mock()
        c.find.side_effect = [TimeoutError, TimeoutError, None, None]
        with patch.object(vm.time, 'sleep'):
            vm.launch_installer(c, Path('.'), True)
        c.find.assert_any_call('Install Pawora OS', timeout=8, click=True)
        self.assertEqual(c.find.call_args.args[0], 'Next')

    def test_only_online_install_updates_then_reboots_offline(self):
        vm = load_vm_module()
        self.assertEqual(list(vm.installed_boots(False)), [('first-boot.png', False)])
        self.assertEqual(list(vm.installed_boots(True)),
                         [('first-boot.png', True), ('after-update.png', False)])

    def test_no_password_without_sudo_prompt(self):
        vm = load_vm_module()
        c = unittest.mock.Mock()
        c.find.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            vm.update_guest(c, 'secret', Path('.'))
        c.type.assert_called_once()
        self.assertNotIn('secret', c.type.call_args.args[0])

    def test_update_requires_success_before_shutdown(self):
        vm = load_vm_module()
        c = unittest.mock.Mock()
        c.find.side_effect = [None, TimeoutError]
        with patch.object(vm.time, 'sleep'), self.assertRaises(TimeoutError):
            vm.update_guest(c, 'secret', Path('.'))
        command = c.type.call_args_list[0].args[0]
        self.assertIn('pacman -Syu --noconfirm && pacman -Dk &&', command)
        self.assertNotIn('PAWORA UPDATED', command)
        c.process.wait.assert_not_called()
        self.assertEqual(c.key.call_count, 2)

    def test_guest_transaction_is_valid_shell_and_waits_for_evidence(self):
        import shlex
        vm = load_vm_module()
        c = unittest.mock.Mock()
        c.process.wait.return_value = 0
        vm.update_guest(c, 'secret', Path('.'))
        command = c.type.call_args_list[0].args[0]
        parts = shlex.split(command)
        self.assertEqual(parts[:-1], ['sudo', '-k', '-p', 'PAWORA %u ', 'sh', '-c'])
        self.assertIn('read -r ack && systemctl poweroff', parts[-1])
        sp.run(['sh', '-n', '-c', parts[-1]], check=True)
        self.assertEqual(c.key.call_count, 3)
        c.snap.assert_called_once_with(Path('update.png'))


class OcrTests(unittest.TestCase):
    def test_select_helper_by_keyboard(self):
        vm = load_vm_module()
        for helper, count in [('paru', 1), ('yay', 2)]:
            c = unittest.mock.Mock()
            with patch.object(vm.time, 'sleep'):
                vm.select_helper(c, helper, Path('.'))
            self.assertEqual([call.args[0] for call in c.key.call_args_list],
                             ['tab', 'tab'] + ['down'] * count)
            c.find.assert_called_with(helper, timeout=15)

    def test_partition_preview_prefers_current_wide_range(self):
        from PIL import Image, ImageDraw
        vm = load_vm_module()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'layout.png'
            frame = Image.new('RGB', (1280, 800), 'white')
            draw = ImageDraw.Draw(frame)
            draw.rectangle((380, 420, 1080, 449), fill='#777777')
            draw.rectangle((380, 550, 1080, 579), fill='#3daee9')
            frame.save(path)
            self.assertEqual(vm.large_partition_bar(path), (768, 429))
            frame.paste('white', (0, 0, 1280, 800))
            frame.save(path)
            with self.assertRaises(RuntimeError):
                vm.large_partition_bar(path)

    def test_checkbox_mark_excludes_border(self):
        from PIL import Image, ImageDraw
        vm = load_vm_module()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'box.png'
            frame = Image.new('RGB', (100, 50), 'white')
            draw = ImageDraw.Draw(frame)
            draw.rectangle((30, 18, 44, 32), outline='#c0c0c0')
            frame.save(path)
            self.assertFalse(vm.checkbox_mark(path, 50, 25))
            draw.line([(33, 25), (36, 28), (41, 22)], fill='black', width=2)
            frame.save(path)
            self.assertTrue(vm.checkbox_mark(path, 50, 25))

    def test_button_requires_exact_label(self):
        from PIL import Image, ImageDraw
        vm = load_vm_module()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'screen.png'
            for colour in ('#BFA6FF', '#D5C5FF', '#8ee3cd', '#adf1e0'):
                frame = Image.new('RGB', (800, 600), 'white')
                ImageDraw.Draw(frame).rectangle((600, 500, 679, 539), fill=colour)
                frame.save(path)
                with patch.object(vm.sp, 'check_output', return_value=b'Next\n'):
                    self.assertEqual(vm.navigation_button(path, 'Next'), (639, 519))
                    self.assertIsNone(vm.navigation_button(path, 'Install'))
                    self.assertIsNone(vm.navigation_button(path, 'Install Now'))

    def test_transient_ocr_timeout_is_retried(self):
        vm = load_vm_module()
        console = vm.Console.__new__(vm.Console)
        console.snap = lambda: Path('screen.ppm')
        timeout = sp.TimeoutExpired(['tesseract'], 45)
        with patch.object(vm.sp, 'check_output', side_effect=[timeout, 'page_num\tblock_num\tpar_num\tline_num\ttext\n1\t1\t1\t1\tNext\n']) as ocr, \
                patch.object(vm.time, 'sleep'):
            console.find('Next', timeout=5)
        self.assertEqual(ocr.call_count, 2)
        command = ocr.call_args.args[0]
        self.assertEqual(command[command.index('-l') + 1], 'eng')
        self.assertEqual(ocr.call_args.kwargs['timeout'], 45)
        self.assertEqual(ocr.call_args.kwargs['env']['OMP_THREAD_LIMIT'], '1')


class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('vm_install', Path(__file__).with_name('vm-install.py'))
        cls.vm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.vm)

    def test_phrase_boundaries(self):
        row = dict(page_num=1, block_num=1, par_num=1, line_num=1, text='PAWORA')
        end = dict(row, text='VERIFIED')
        tokens = ['pawora', 'verified']
        self.assertEqual(self.vm.match_words([row, end], tokens), [row])
        for key in ('block_num', 'par_num', 'line_num'):
            self.assertFalse(self.vm.match_words([row, end | {key: 2}], tokens))
        with self.assertRaises(RuntimeError):
            self.vm.match_words([row, end, dict(row, text='Installation'), dict(row, text='failed')], tokens)

    def test_repeated_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = self.vm.evidence_directory(Path(tmp))
            self.assertNotEqual(first, self.vm.evidence_directory(Path(tmp)))
            (first / 'failure.png').touch()
            second = self.vm.evidence_directory(Path(tmp))
            self.assertFalse(any(second.iterdir()))
            self.assertTrue((first / 'failure.png').exists())


@unittest.skipUnless(os.environ.get('PAWORA_VM_INTEGRATION') == '1',
                     'set PAWORA_VM_INTEGRATION=1 on Linux/WSL to exercise QEMU')
class VmHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vm = load_vm_module()
        langs = sp.check_output(['tesseract', '--list-langs'], text=True).splitlines()
        if 'eng' not in langs:
            raise RuntimeError('Tesseract needs English OCR data')

    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory(prefix='pawora,vm-'))
        self.work = Path(scratch)
        self.disk = self.work / 'disk.qcow2'
        self.iso = self.work / 'dummy,media.iso'
        self.iso.write_bytes(bytes(1024 * 1024))  # deliberately not bootable
        sp.run(['qemu-img', 'create', '-q', '-f', 'qcow2', self.disk, '1G'], check=True)

    def check_console(self, console):
        self.assertTrue(console.call('query-status')['running'])
        self.assertEqual(console.call('query-rx-filter'), [])
        self.assertTrue(console.snap(self.work / 'screen.png').is_file())
        return [entry['inserted'] for entry in console.call('query-block') if 'inserted' in entry]

    def test_opt_in_network(self):
        with self.vm.boot(self.work, 'bios', self.work, self.iso, accel='tcg', online=True) as console:
            self.assertTrue(console.call('query-rx-filter'))

    def test_standard_vga_boot(self):
        with self.vm.boot(self.work, 'uefi', self.work, accel='tcg', graphics='VGA') as console:
            self.check_console(console)

    def test_bios_cd_is_read_only(self):
        with self.vm.boot(self.work, 'bios', self.work, self.iso, accel='tcg') as console:
            disks = self.check_console(console)
            self.assertEqual({disk['file']: disk['ro'] for disk in disks},
                             {str(self.disk): False, str(self.iso): True})

    def test_uefi_usb_uses_overlay_and_is_removed_on_reboot(self):
        other = self.work / 'other.raw'
        other.write_bytes(bytes(1024 * 1024))
        with self.vm.boot(self.work, 'uefi', self.work, self.iso, other, accel='tcg') as console:
            disks = self.check_console(console)
            usb, = [disk for disk in disks if 'backing-image' in disk['image']]
            self.assertEqual(usb['image']['backing-image']['filename'], str(self.iso))
            self.assertFalse(usb['ro'])
            self.assertIn(str(other), {disk['file'] for disk in disks})
        with self.vm.boot(self.work, 'uefi', self.work, accel='tcg') as console:
            disks = self.check_console(console)
            self.assertEqual({disk['file'] for disk in disks}, {
                str(self.disk), str(self.work / 'vars.fd'), str(self.vm.OVMF_DIR / 'OVMF_CODE_4M.fd'),
            })


if __name__ == '__main__':
    unittest.main()
