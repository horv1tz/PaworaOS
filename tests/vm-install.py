#!/usr/bin/env python3
"""Black-box install test. Use only a newly created virtual disk, without host mounts. Networking is opt-in."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess as sp
import tempfile
import time
from contextlib import contextmanager
from hashlib import file_digest
import struct

from PIL import Image


OVMF_DIR = Path(os.environ.get('PAWORA_OVMF_DIR', '/usr/share/OVMF')).resolve()


def evidence_directory(path):
    path.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix='run-', dir=path))


def match_words(rows, tokens):
    # Tesseract restarts line numbers in each paragraph and block.
    lines = {}
    for row in rows:
        key = tuple(row[field] for field in ('page_num', 'block_num', 'par_num', 'line_num'))
        lines.setdefault(key, []).append(row)
    matches = []
    for line in lines.values():
        words = [re.sub(r'^\W+|\W+$', '', row['text'].casefold()) for row in line]
        if any(words[i:i+2] == ['installation', 'failed'] for i in range(len(words))):
            raise RuntimeError('Calamares reported installation failure')
        # The lowercase package name is commonly read as 'vic'. The
        # installed package itself is verified by pacman after reboot.
        if tokens == ['vlc']:
            words = ['vlc' if word == 'vic' else word for word in words]
        matches.extend(row for i, row in enumerate(line) if words[i:i+len(tokens)] == tokens)
    return matches


def navigation_button(path, phrase):
    """Read the enabled Calamares button alone when sparse OCR loses its label."""
    if phrase not in ('Next', 'Install'):
        return None
    with Image.open(path) as frame:
        left, top = frame.width // 2, frame.height // 2
        area = frame.crop((left, top, frame.width, frame.height)).convert('RGB')
    # Normal and hovered backgrounds from stylesheet.qss. Colour locates
    # candidates only. Require an exact label before allowing a click.
    pixels = area.load()
    for y in range(area.height - 1, 0, -3):
        for x in range(area.width - 1, 0, -6):
            colour = pixels[x, y]
            if colour not in ((191, 166, 255), (213, 197, 255), (142, 227, 205), (173, 241, 224)):
                continue
            x0 = x1 = x
            while x0 and pixels[x0 - 1, y] == colour:
                x0 -= 1
            while x1 + 1 < area.width and pixels[x1 + 1, y] == colour:
                x1 += 1
            if x1 - x0 < 35:
                continue
            anchor = x0 + 4
            y0 = y1 = y
            while y0 and pixels[anchor, y0 - 1] == colour:
                y0 -= 1
            while y1 + 1 < area.height and pixels[anchor, y1 + 1] == colour:
                y1 += 1
            w, h = x1 - x0 + 1, y1 - y0 + 1
            if h < 20 or not 1.2 < w / h < 6:
                continue
            label = area.crop((x0+2, y0+2, x1-1, y1-1)).convert('L')
            label = label.resize((label.width*3, label.height*3)).point(lambda v: 255 if v > 135 else 0)
            buf = io.BytesIO()
            label.save(buf, 'PNG')
            try:
                result = sp.check_output(['tesseract', 'stdin', 'stdout', '-l', 'eng', '--psm', '7'],
                                         input=buf.getvalue(), stderr=sp.DEVNULL, timeout=5,
                                         env={**os.environ, 'OMP_THREAD_LIMIT': '1'})
            except sp.TimeoutExpired:
                return None
            if result.strip().lower() == phrase.lower().encode():
                return left + (x0+x1)//2, top + (y0+y1)//2
            return None
    return None


class Console:
    def __init__(self, path, process, work):
        self.process = process
        self.work = work
        self.sock = socket.socket(socket.AF_UNIX)
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError(f'QEMU stopped before opening QMP (exit {process.returncode})')
                try:
                    self.sock.connect(str(path))
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    time.sleep(.1)
            else:
                raise TimeoutError(f'QEMU did not open QMP at {path}; use a short native Linux TMPDIR')
            self.sock.settimeout(30)
            self.stream = self.sock.makefile('rb')
            try:
                if 'QMP' not in self.receive():
                    raise RuntimeError('Missing QMP greeting')
                self.call('qmp_capabilities')
            except BaseException:
                self.stream.close()
                raise
        except BaseException:
            self.sock.close()
            raise

    def receive(self):
        reply = self.stream.readline()
        if not reply:
            raise RuntimeError('QEMU closed the QMP connection')
        return json.loads(reply)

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
        shifted = {'"': 'apostrophe', '&': '7', '|': 'backslash', '_': 'minus', '!': '1', '>': 'dot', '%': '5'}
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
            screen = self.snap()
            for scale in (1, 2):
                # Small Qt labels can merge at native resolution. Re-read the
                # same frame and convert click coordinates back to guest pixels.
                source = screen
                if scale == 2:
                    source = screen.with_name('ocr.pgm')
                    with Image.open(screen) as frame:
                        frame.convert('L').resize((frame.width*2, frame.height*2)).save(source)
                try:
                    raw = sp.check_output(
                        ['tesseract', str(source), 'stdout', '-l', 'eng', '--psm', '11', 'tsv'],
                        stderr=sp.DEVNULL, text=True, timeout=45,
                        env={**os.environ, 'OMP_THREAD_LIMIT': '1'})
                except sp.TimeoutExpired:
                    print(f'OCR timed out while waiting for {phrase!r}; retrying', flush=True)
                    break
                rows = [r for r in csv.DictReader(io.StringIO(raw), delimiter='\t', quoting=csv.QUOTE_NONE)
                        if r.get('text', '').strip()]
                matches = match_words(rows, tokens)
                if phrase == 'Install' and click:
                    # Sidebar and explanatory text can also say Install.
                    # Only click the enabled navigation control.
                    matches = []
                if matches:
                    if not click and phrase != 'VLC':
                        return
                    r = max(matches, key=lambda row: (int(row['top']), int(row['left'])))
                    x = int(r['left']) // scale
                    y = (int(r['top']) + int(r['height']) // 2) // scale
                    if click:
                        self.click(x + int(r['width']) // (scale * 2), y)
                    return x, y
                if scale == 1:
                    button = navigation_button(screen, phrase)
                    if button:
                        if click:
                            self.click(*button)
                        return
            time.sleep(1)
        raise TimeoutError(phrase)

    def click(self, x, y):
        self.call('input-send-event', events=[{'type': 'abs', 'data': {'axis': a, 'value': int(v*32767/(n-1))}} for a,v,n in zip(('x','y'), (x,y), self.size)])
        time.sleep(.15)  # Let the shell deliver pointer motion before the click.
        for down in (True, False):
            self.call('input-send-event', events=[{'type': 'btn', 'data': {'button': 'left', 'down': down}}])
        time.sleep(.8)


def qemu_path(path):
    # Commas otherwise introduce new QEMU options inside -drive and -qmp.
    return str(path).replace(',', ',,')


@contextmanager
def boot(work, firmware, evidence, iso=None, other_disk=None, *, accel='kvm', online=False, graphics='virtio-vga'):
    sock = work / 'qmp'; sock.unlink(missing_ok=True)
    cpu = 'host' if accel == 'kvm' else 'max'
    cmd = ['qemu-system-x86_64', '-machine', f'q35,accel={accel}', '-cpu', cpu,
           '-smp', '2', '-m', '4096', '-display', 'none', '-device', graphics,
           '-device', 'qemu-xhci', '-device', 'usb-tablet', '-nic', 'none',
           '-qmp', f'unix:{qemu_path(sock)},server=on,wait=off',
           '-drive', f'if=virtio,format=qcow2,file={qemu_path(work / "disk.qcow2")}']
    if online:
        cmd += ['-netdev', 'user,id=nat', '-device', 'virtio-net-pci,netdev=nat,romfile=']
    if os.environ.get('PAWORA_QEMU_DATA'):
        cmd += ['-L', os.environ['PAWORA_QEMU_DATA']]
    if firmware == 'uefi':
        ovmf = OVMF_DIR
        nvram = work / 'vars.fd'
        if not nvram.exists():
            shutil.copyfile(ovmf/'OVMF_VARS_4M.fd', nvram)
        cmd += ['-drive', f'if=pflash,format=raw,unit=0,readonly=on,file={qemu_path(ovmf)}/OVMF_CODE_4M.fd',
                '-drive', f'if=pflash,format=raw,unit=1,file={qemu_path(nvram)}']
    if other_disk is not None:
        cmd += ['-drive', f'if=virtio,index=1,format=raw,file={qemu_path(other_disk)}']
    if iso and firmware == 'uefi':
        # Present the hybrid ISO as a USB disk, with all writes redirected to a
        # temporary overlay. This exercises the installer USB exclusion path.
        cmd += ['-drive', f'if=none,id=installmedia,format=raw,snapshot=on,file={qemu_path(iso)}',
                '-device', 'usb-storage,drive=installmedia,bootindex=1']
    elif iso:
        cmd += ['-boot', 'order=d', '-cdrom', str(iso)]
    with sp.Popen(cmd, env={**os.environ, 'TMPDIR': str(work)}) as proc:
        console = None
        try:
            console = Console(sock, proc, work)
            yield console
        except Exception:
            if console and proc.poll() is None:
                try:
                    console.snap(evidence/'failure.png')
                except Exception as error:
                    print(f'Could not save failure screenshot: {error}', flush=True)
            raise
        finally:
            if console:
                console.stream.close(); console.sock.close()
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait()


def launch_installer(c, evidence, gnome):
    # On a cold boot the shell can become visible before its runner accepts
    # keystrokes. Keep the last attempt for diagnosis, including the typed text.
    for attempt in range(12):
        time.sleep(12)
        if attempt:
            try:
                c.find('Next', timeout=3)
                return
            except TimeoutError:
                pass
        c.key('esc')
        time.sleep(1)
        if gnome and attempt % 2:
            c.key('meta_l')
            time.sleep(2)
            c.type('install pawora')
            try:
                c.find('Install Pawora OS', timeout=8, click=True)
            except TimeoutError:
                c.snap(evidence / 'search.png')
                continue
        else:
            c.key('alt', 'f2')
            time.sleep(2)
            c.type('pkexec /usr/local/lib/pawora-launch')
            time.sleep(.5)
            c.snap(evidence / 'runner.png')
            c.key('ret')
        try:
            c.find('Next', timeout=22)
            return
        except TimeoutError:
            c.snap(evidence / 'launch.png')
    raise TimeoutError('Live desktop / installer launcher')


def checkbox_mark(path, left, center):
    # The Qt Quick checkbox indicator sits directly left of the OCR label.
    # Measure contrast inside the box, excluding its light border.
    with Image.open(path) as frame:
        box = frame.crop((left - 18, center - 5, left - 8, center + 6)).convert('L')
        low, high = box.getextrema()
        return high - low > 100


def select_vlc(c):
    for _ in range(4):
        c.key('tab')
        time.sleep(.8)
        try:
            for retry in range(3):
                left, center = c.find('VLC', timeout=6)
                if checkbox_mark(c.snap(), left, center):
                    return
                if retry < 2:
                    c.click(left - 13, center)
        except TimeoutError:
            continue
    raise TimeoutError('VLC checkbox')


def select_helper(c, helper, evidence):
    # Anchor focus at the extra package field. The popup can move while the
    # page scrolls to the combo, so select with the closed control instead.
    for _ in range(12):
        c.key('tab')
        time.sleep(.6)
        try:
            c.find('inkscape', timeout=3, click=True)
            break
        except TimeoutError:
            continue
    else:
        raise TimeoutError('Extra package field')
    c.key('tab')
    time.sleep(.8)
    c.key('down')
    if helper == 'yay':
        c.key('down')
    time.sleep(.5)
    c.snap(evidence / 'helpers.png')
    c.find(helper, timeout=15)


def installed_boots(online):
    yield 'first-boot.png', online
    if online:
        yield 'after-update.png', False


def update_guest(c, password, evidence):
    # Wait for the expanded sudo prompt before sending the disposable guest password.
    # One privileged guest command, independent of sudo timestamp caching.
    # Wait for the host to save the evidence before powering off.
    c.type("sudo -k -p 'PAWORA %u ' sh -c 'pacman -Syu --noconfirm && pacman -Dk && "
           'printf "PAWORA %s\\n" UPDATED && read -r ack && systemctl poweroff' + "'")
    c.key('ret')
    c.find('PAWORA tester', timeout=45)
    c.type(password)
    c.key('ret')
    c.find('PAWORA UPDATED', timeout=600)
    c.snap(evidence / 'update.png')
    c.key('ret')
    if c.process.wait(timeout=120) != 0:
        raise RuntimeError('Guest did not shut down cleanly after update')


def large_partition_bar(path, manual=False):
    # All preservation fixtures have a single partition or free range covering
    # more than 95% of the drive. The first wide bar is the current layout.
    with Image.open(path) as frame:
        pixels = frame.convert('RGB')
    w, h = pixels.size
    x = w * 3 // 5
    streak = 0
    for y in range(h // (6 if manual else 3), h * 9 // 10):
        color = pixels.getpixel((x, y))
        solid = (max(color) - min(color) > 30 or color == (119, 119, 119))
        if solid and all(pixels.getpixel((x + offset, y)) == color for offset in range(-160, 161, 8)):
            streak += 1
            if streak == 10:
                return x, y
        else:
            streak = 0
    raise RuntimeError('No current partition bar on the fixture disk')


def partition_guest(c, evidence, layout):
    title = {'replace': 'Replace a partition', 'free': 'Replace a partition',
             'alongside': 'Install alongside', 'manual': 'Manual partitioning',
             'erase': 'Erase disk'}[layout]
    c.find(title, click=True)
    time.sleep(2)
    if layout == 'manual':
        c.find('Next', click=True)
        c.find('New Partition Table')
    if layout != 'erase':
        time.sleep(1)
        c.snap(evidence / 'partitions.png')
        c.click(*large_partition_bar(evidence / 'partitions.png', layout == 'manual'))
        time.sleep(2)
        if layout == 'manual':
            c.find('Edit', click=True)
            c.find('Format', click=True)
            c.snap(evidence / 'edit.png')
            c.key('alt', 'm')
            c.key('ctrl', 'a')
            c.type('/')
            c.key('ret')
            time.sleep(1)
            c.snap(evidence / 'manual-root.png')
        c.snap(evidence / 'layout.png')
    c.find('Next', click=True)


def test(iso, evidence, fw, target, accel, online=False, helper='none', layout='erase'):
    dm = 'gdm' if target == 'gnome' else 'sddm'
    password = 'Vm!' + secrets.token_hex(9)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if layout != 'erase':
            import partition_fixture
            expected = partition_fixture.create(work, layout, fw == 'uefi')
        elif iso.name.startswith('paworaos-gnome-') and not online:
            # Exercise confirmed erase on a disposable disk with an existing
            # partition table. Keep the KDE coverage of completely blank media.
            raw = work / 'previous.raw'
            mbr = bytearray(512)
            mbr[450] = 0x83
            struct.pack_into('<II', mbr, 454, 2048, 32 * 2**21)
            mbr[510:512] = bytes([85, 170])
            with raw.open('xb') as disk:
                disk.write(mbr)
                disk.seek(2**20)
                disk.write(b'Pawora disposable previous installation')
                disk.truncate(40 * 2**30)
            sp.run(['qemu-img', 'convert', '-f', 'raw', '-O', 'qcow2', str(raw), str(work/'disk.qcow2')], check=True)
            print('Existing MBR partition on disposable target', flush=True)
        else:
            sp.run(['qemu-img','create','-f','qcow2',str(work/'disk.qcow2'),'40G'], check=True)
        other_disk = None
        if fw == 'uefi':
            # A second disk has a partition table, so it cannot be a target.
            # Attach it writable and verify that the installer leaves it alone.
            other_disk = work / 'other.raw'
            mbr = bytearray(512)
            mbr[450] = 0x83
            struct.pack_into('<II', mbr, 454, 2048, 32768)
            mbr[510:512] = b'\x55\xaa'
            with other_disk.open('wb') as disk:
                disk.write(mbr)
                disk.truncate(32 * 2**20)
            with other_disk.open('rb') as disk:
                checksum = file_digest(disk, 'sha256').digest()
        with boot(work, fw, evidence, iso, other_disk, accel=accel, online=online) as c:
            launch_installer(c, evidence, iso.name.startswith('paworaos-gnome-'))
            for _ in range(3):  # welcome, location, keyboard
                c.find('Next', click=True)
            # GNOME overview can consume the first click to focus Calamares.
            # Only advance again if the keyboard page is positively identified.
            try:
                c.find('Choose a desktop', timeout=8)
            except TimeoutError:
                c.find('Keyboard model', timeout=10)
                c.find('Next', click=True)
                c.find('Choose a desktop')
            c.find('KDE Plasma' if target == 'kde' else 'GNOME', click=True)
            if online:
                select_vlc(c)
            if helper != 'none':
                select_helper(c, helper, evidence)
            c.snap(evidence/'choice.png'); c.find('Next', click=True)
            partition_guest(c, evidence, layout)
            if layout == 'manual':
                # The BIOS/MBR fixture triggers a modal over the visible Users page.
                c.find('Option to use GPT on BIOS')
                c.key('ret')
                time.sleep(1)
            c.find('What is your name'); c.type('tester')
            for _ in range(3): c.key('tab')  # login and hostname are populated by Calamares
            c.type(password); c.key('tab'); c.type(password); c.find('Next', click=True)
            c.find('Installation plan')
            c.snap(evidence/'review.png')
            c.find('vlc' if online else 'Nothing')
            if helper != 'none':
                c.find(helper, timeout=20)
            c.find('Next', click=True)
            c.find('Install', click=True)
            c.snap(evidence/'confirmation.png')
            c.find('Install Now', click=True)
            c.find('All done', timeout=1500); c.snap(evidence/'installed.png')
        if layout != 'erase':
            partition_fixture.verify(work, layout, fw == 'uefi', expected)
        if other_disk is not None:
            with other_disk.open('rb') as disk:
                if file_digest(disk, 'sha256').digest() != checksum:
                    raise RuntimeError('The installer modified the non-target disk')
        graphics = 'VGA' if target == 'gnome' else 'virtio-vga'
        for shot, update in installed_boots(online):
            # New QEMU process: target disk and NVRAM only.
            if accel == 'kvm' and os.environ.get('PAWORA_HOSTED_KVM') == '1' and not os.access('/dev/kvm', os.R_OK | os.W_OK):
                # Repeat the same user-only ACL from the disposable runner setup.
                # Never elevate the VM process or the local test harness.
                import pwd
                user = pwd.getpwuid(os.getuid()).pw_name
                sp.run(['sudo', '-n', 'setfacl', '-m', f'u:{user}:rw', '/dev/kvm'], check=False)
            if accel == 'kvm' and not os.access('/dev/kvm', os.R_OK | os.W_OK):
                print('KVM unavailable after setup. Using TCG for the installed system.', flush=True)
                accel = 'tcg'
            print(f'Boot for {shot}: {accel}, {graphics}', flush=True)
            with boot(work, fw, evidence, accel=accel, graphics=graphics, online=update) as c:
                # Ctrl+Alt+F3 cancels the GRUB countdown if firmware is slow.
                # Let the default entry boot before trying to switch consoles.
                try:
                    c.find('Advanced options for', timeout=35)
                    c.snap(evidence/'grub.png')
                    c.key('ret')
                except TimeoutError:
                    pass  # The boot menu can expire before OCR sees it.
                time.sleep(25)
                c.snap(evidence/'before-console.png')
                for _ in range(30):
                    try:
                        c.find('Advanced options for', timeout=1)
                        c.key('ret')
                        time.sleep(15)
                        continue
                    except TimeoutError:
                        pass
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
                command = (f"pacman -Q pawora-release pawora-branding pawora-settings-{target} && "
                           "test -s /usr/share/wallpapers/PaworaOS-09-Dawn/contents/images/2560x1440.png && "
                           "test -s /usr/lib/modules/`uname -r`/modules.dep && "
                           f"grep -qx ID=paworaos /etc/os-release && test {efivar} /sys/firmware/efi && "
                           f"lsblk -dnro pttype /dev/vda | grep -qx {'gpt' if fw == 'uefi' else 'dos'} && "
                           f"systemctl is-active --quiet {dm} && test -x /usr/bin/{shell} && test ! -e /usr/bin/{other} && "
                           "! getent passwd live && grep -q splash /proc/cmdline && test -s /boot/grub/themes/paworaos/theme.txt && "
                           "test paworaos = `plymouth-set-default-theme` && printf 'PAWORA %s\\n' VERIFIED")
                if online:
                    command = 'pacman -Q vlc && ' + command
                if helper != 'none':
                    other_helper = 'yay' if helper == 'paru' else 'paru'
                    command = (f'pacman -Q {helper} && test ! -e /usr/bin/{other_helper} && '
                               'test ! -e /usr/share/pacman/keyrings/paworaos.gpg && ' + command)
                c.type(command); c.key('ret'); c.find('PAWORA VERIFIED', timeout=90); c.snap(evidence / shot)
                if update:
                    update_guest(c, password, evidence)



if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('live', choices=('gnome', 'kde'))
    p.add_argument('iso', type=Path)
    p.add_argument('evidence', type=Path)
    p.add_argument('--firmware', required=True, choices=('bios', 'uefi'))
    p.add_argument('--target', required=True, choices=('gnome', 'kde'))
    p.add_argument('--accel', choices=('kvm', 'tcg'), default='kvm',
                   help='KVM by default; use tcg for slower software emulation on Linux/WSL without KVM access')
    p.add_argument('--online', action='store_true', help='Install VLC, update on first boot and verify again offline')
    p.add_argument('--helper', choices=('none', 'paru', 'yay'), default='none')
    p.add_argument('--layout', choices=('erase', 'replace', 'free', 'alongside', 'manual'), default='erase')
    args = p.parse_args()
    if args.layout == 'manual' and args.firmware != 'bios':
        p.error('The scripted manual layout fixture uses BIOS')
    image = args.iso.resolve()
    if not image.is_file() or not image.name.startswith(f'paworaos-{args.live}-') or image.suffix != '.iso':
        p.error(f'expected an ISO named paworaos-{args.live}-*.iso')
    if os.name == 'nt':
        p.error('run this tester inside Linux or WSL, not with native Windows Python')
    if args.accel == 'kvm' and not os.access('/dev/kvm', os.R_OK | os.W_OK):
        p.error('/dev/kvm is not accessible; pass --accel tcg to run without KVM')
    evidence = evidence_directory(args.evidence.resolve())
    print('Screenshots:', evidence, flush=True)
    test(image, evidence, args.firmware, args.target, args.accel, args.online, args.helper, args.layout)
