#!/usr/bin/env python3
"""Black-box install test. Use only a newly created virtual disk, with no NIC or host mounts."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess as sp
import tempfile
import time
from contextlib import contextmanager

from PIL import Image


class Console:
    def __init__(self, path, process, work):
        self.work = work
        self.sock = socket.socket(socket.AF_UNIX)
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError('QEMU stopped before opening QMP')
            try:
                self.sock.connect(str(path))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(.1)
        self.sock.settimeout(30)
        self.stream = self.sock.makefile('rb')
        assert 'QMP' in self.receive()
        self.call('qmp_capabilities')

    def receive(self):
        return json.loads(self.stream.readline())

    def call(self, cmd, **args):
        self.sock.sendall(json.dumps({'execute': cmd, 'arguments': args}).encode() + b'\n')
        while True:
            reply = self.receive()
            if 'error' in reply:
                raise RuntimeError(reply['error'])
            if 'return' in reply:
                return reply['return']

    def key(self, *keys):
        self.call('send-key', keys=[{'type': 'qcode', 'data': k} for k in keys], **{'hold-time': 35})
        time.sleep(.07)

    def type(self, text):
        plain = dict(zip(" /-.'=;[]`\\", ('spc', 'slash', 'minus', 'dot', 'apostrophe', 'equal', 'semicolon', 'bracket_left', 'bracket_right', 'grave_accent', 'backslash')))
        shifted = {'&': '7', '|': 'backslash', '_': 'minus', '!': '1', '>': 'dot', '%': '5'}
        for char in text:
            if char.isupper():
                self.key('shift', char.lower())
            elif char in shifted:
                self.key('shift', shifted[char])
            else:
                self.key(plain.get(char, char))

    def snap(self, dest=None):
        path = self.work / 'screen.ppm'
        self.call('screendump', filename=str(path))
        with Image.open(path) as im:
            self.size = im.size
            if dest:
                im.save(dest)
        return path

    def find(self, phrase, timeout=90, click=False):
        # Match complete OCR words, not pixels tied to a particular VM resolution.
        print('Waiting for:', phrase, flush=True)
        tokens = phrase.casefold().split()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            raw = sp.check_output(['tesseract', str(self.snap()), 'stdout', '-l', 'eng+rus', '--psm', '11', 'tsv'], stderr=sp.DEVNULL, text=True, timeout=20)
            rows = [r for r in csv.DictReader(io.StringIO(raw), delimiter='\t', quoting=csv.QUOTE_NONE) if r.get('text', '').strip()]
            words = [re.sub(r'^\W+|\W+$', '', r['text'].casefold()) for r in rows]
            matches = [rows[i] for i in range(len(words)) if words[i:i+len(tokens)] == tokens]
            if matches:
                if click:
                    r = max(matches, key=lambda row: (int(row['top']), int(row['left'])))
                    self.click(int(r['left']) + int(r['width'])//2, int(r['top']) + int(r['height'])//2)
                return
            if 'installation failed' in ' '.join(words):
                raise RuntimeError('Calamares reported installation failure')
            time.sleep(2)
        raise TimeoutError(phrase)

    def click(self, x, y):
        self.call('input-send-event', events=[{'type': 'abs', 'data': {'axis': a, 'value': int(v*32767/(n-1))}} for a,v,n in zip(('x','y'), (x,y), self.size)])
        for down in (True, False):
            self.call('input-send-event', events=[{'type': 'btn', 'data': {'button': 'left', 'down': down}}])
        time.sleep(.8)


@contextmanager
def boot(work, firmware, evidence, iso=None):
    sock = work / 'qmp'; sock.unlink(missing_ok=True)
    cmd = ['qemu-system-x86_64', '-machine', 'q35,accel=kvm', '-cpu', 'host', '-smp', '2', '-m', '4096', '-display', 'none', '-device', 'virtio-vga', '-device', 'qemu-xhci', '-device', 'usb-tablet', '-nic', 'none', '-qmp', f'unix:{sock},server=on,wait=off', '-drive', f'if=virtio,format=qcow2,file={work}/disk.qcow2']
    if firmware == 'uefi':
        ovmf = Path('/usr/share/OVMF')
        nvram = work / 'vars.fd'
        if not nvram.exists():
            shutil.copyfile(ovmf/'OVMF_VARS_4M.fd', nvram)
        cmd += ['-drive', f'if=pflash,format=raw,unit=0,readonly=on,file={ovmf}/OVMF_CODE_4M.fd', '-drive', f'if=pflash,format=raw,unit=1,file={nvram}']
    if iso:
        cmd += ['-boot', 'order=d', '-cdrom', str(iso)]
    with sp.Popen(cmd) as proc:
        console = None
        try:
            console = Console(sock, proc, work)
            yield console
        except Exception:
            if console and proc.poll() is None:
                console.snap(evidence/'failure.png')
            raise
        finally:
            if console:
                console.stream.close(); console.sock.close()
            proc.terminate(); proc.wait(timeout=20)


def test(iso, live, evidence):
    target, fw, dm = ('kde', 'bios', 'sddm') if live == 'gnome' else ('gnome', 'uefi', 'gdm')
    password = 'Vm!' + secrets.token_hex(9)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        sp.run(['qemu-img','create','-f','qcow2',str(work/'disk.qcow2'),'40G'], check=True)
        with boot(work, fw, evidence, iso) as c:
            # Both live shells expose their command runner with Alt+F2.
            for _ in range(12):
                time.sleep(12); c.key('alt','f2'); time.sleep(1)
                c.type('pkexec /usr/local/lib/pawora-launch'); c.key('ret')
                try:
                    c.find('Next', timeout=18); break
                except TimeoutError:
                    pass
            else:
                raise TimeoutError('Live desktop / installer launcher')
            for _ in range(3):  # welcome, location, keyboard
                c.find('Next', click=True)
            c.find('KDE Plasma' if target == 'kde' else 'GNOME', click=True)
            c.snap(evidence/'choice.png'); c.find('Next', click=True)
            c.find('Erase disk', click=True); c.find('Next', click=True)
            c.find('What is your name'); c.type('tester')
            for _ in range(3): c.key('tab')  # login and hostname are populated by Calamares
            c.type(password); c.key('tab'); c.type(password); c.find('Next', click=True)
            c.find('Installation plan'); c.find('Nothing'); c.snap(evidence/'review.png')
            c.find('Next', click=True); c.find('Install', click=True); c.find('Install Now', click=True)
            c.find('All done', timeout=1500); c.snap(evidence/'installed.png')
        # New QEMU process: same virtual disk/NVRAM, absolutely no optical media.
        with boot(work, fw, evidence) as c:
            for _ in range(18):
                time.sleep(6); c.key('ctrl','alt','f3')
                try:
                    c.find('login', timeout=6); break
                except TimeoutError:
                    pass
            else:
                raise TimeoutError('First boot without the ISO')
            c.type('tester'); c.key('ret'); time.sleep(1); c.type(password); c.key('ret'); time.sleep(2)
            shell, other = ('plasmashell','gnome-shell') if target == 'kde' else ('gnome-shell','plasmashell')
            efivar = '-d' if fw == 'uefi' else '! -d'
            # Do not echo the complete success marker in the typed command.
            command = (f"grep -qx ID=paworaos /etc/os-release && test {efivar} /sys/firmware/efi && "
                       f"lsblk -dnro pttype /dev/vda | grep -qx {'gpt' if fw == 'uefi' else 'dos'} && "
                       f"systemctl is-active --quiet {dm} && test -x /usr/bin/{shell} && test ! -e /usr/bin/{other} && "
                       "! getent passwd live && grep -q splash /proc/cmdline && test -s /boot/grub/themes/paworaos/theme.txt && "
                       "test paworaos = `plymouth-set-default-theme` && printf 'PAWORA %s\\n' VERIFIED")
            c.type(command); c.key('ret'); c.find('PAWORA VERIFIED', timeout=90); c.snap(evidence/'first-boot.png')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('live', choices=('gnome','kde')); p.add_argument('iso',type=Path); p.add_argument('evidence',type=Path)
    args = p.parse_args(); image = args.iso.resolve(strict=True)
    if not image.is_file() or image.suffix != '.iso': p.error('expected a regular ISO file')
    args.evidence.mkdir(parents=True,exist_ok=True); test(image,args.live,args.evidence.resolve())
