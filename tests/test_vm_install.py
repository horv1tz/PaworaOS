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


class OcrTests(unittest.TestCase):
    def test_transient_ocr_timeout_is_retried(self):
        vm = load_vm_module()
        console = vm.Console.__new__(vm.Console)
        console.snap = lambda: Path('screen.ppm')
        timeout = sp.TimeoutExpired(['tesseract'], 45)
        with patch.object(vm.sp, 'check_output', side_effect=[timeout, 'text\nNext\n']) as ocr, \
                patch.object(vm.time, 'sleep'):
            console.find('Next', timeout=5)
        self.assertEqual(ocr.call_count, 2)
        command = ocr.call_args.args[0]
        self.assertEqual(command[command.index('-l') + 1], 'eng')
        self.assertEqual(ocr.call_args.kwargs['timeout'], 45)
        self.assertEqual(ocr.call_args.kwargs['env']['OMP_THREAD_LIMIT'], '1')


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
                str(self.disk), str(self.work / 'vars.fd'), '/usr/share/OVMF/OVMF_CODE_4M.fd',
            })


if __name__ == '__main__':
    unittest.main()
