"""PaworaOS Calamares jobs. No shell evaluation of package selections."""
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

DATA = Path('/usr/share/paworaos')
NAME = re.compile(r'[a-z0-9@_+][a-z0-9@._+-]*', re.ASCII)


def selection(text, helper):
    if not isinstance(text, str) or len(text) > 16384 or helper not in ('none', 'paru', 'yay'):
        raise ValueError('Не удалось прочитать выбор со страницы «Окружение и программы».')
    packages = list(dict.fromkeys(text.split()))
    for name in packages:
        if not NAME.fullmatch(name) or name in ('paru', 'yay'):
            raise ValueError(f'Некорректное имя «{name}». Для paru/yay используйте отдельное меню.')
    return packages, helper


def run_command(*args):
    # Keep errors useful in the installer without blocking on interactive prompts.
    proc = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, errors='replace')
    if proc.returncode:
        raise RuntimeError(f'{args[0]}: {proc.stderr.strip()[-1800:] or proc.returncode}')
    return proc.stdout


def blank_disk(devices):
    disks = [d for d in devices if d['type'] == 'disk']
    if (len(disks) != 1 or disks[0].get('children') or disks[0].get('fstype')
            or disks[0].get('pttype') or disks[0].get('ro') or any(disks[0].get('mountpoints') or [])):
        raise ValueError('Нужен один пустой виртуальный диск. Размеченные диски, в том числе Windows, не поддерживаются.')
    return disks[0]['path']


def selected_payload(gnome, kde):
    # Calamares treats non-boolean unpackfs conditions as true. Fail closed
    # before partitioning rather than unpacking zero or two roots.
    if type(gnome) is not bool or type(kde) is not bool or gnome == kde:
        raise ValueError('Выберите один рабочий стол: GNOME или KDE Plasma.')
    # unpackfs also requires every declared (even unselected) source to exist.
    for desktop in ('gnome', 'kde'):
        if not (DATA / f'target-{desktop}.sfs').is_file():
            raise ValueError(f'На ISO отсутствует образ {desktop}. Проверьте ISO и его SHA-256.')
    return DATA / ('target-gnome.sfs' if gnome else 'target-kde.sfs')


def check(packages, helper, payload):
    run_command('systemd-detect-virt', '--vm', '--quiet')
    # BIOS has no EFI variables; a broken UEFI environment is not BIOS.
    efi = Path('/sys/firmware/efi')
    if efi.is_dir() and not (efi / 'efivars').is_mount():
        raise ValueError('В UEFI-ВМ недоступны переменные EFI. Проверьте настройки прошивки ВМ.')
    devices = json.loads(run_command('lsblk', '--json', '--output',
                                     'PATH,TYPE,FSTYPE,PTTYPE,RO,MOUNTPOINTS'))['blockdevices']
    disk = blank_disk(devices)
    if run_command('wipefs', '--no-act', '--noheadings', '--output', 'TYPE', disk).strip():
        raise ValueError('На диске обнаружены данные. Установка остановлена.')
    run_command('unsquashfs', '-s', str(payload))
    if helper != 'none':
        artifact = DATA / 'helpers' / (helper + '.pkg.tar.zst')
        run_command('gpgv', '--keyring', '/usr/share/pacman/keyrings/paworaos.gpg',
                    str(artifact) + '.sig', str(artifact))
    if packages:
        # Use a private sync DB, not a partial upgrade of the live environment.
        with tempfile.TemporaryDirectory() as db:
            run_command('pacman', '--dbpath', db, '-Sy', '--noconfirm')
            catalog = set(run_command('pacman', '--dbpath', db, '-Slq').splitlines())
            missing = set(packages) - catalog
            if missing:
                raise ValueError('Пакеты не найдены: ' + ', '.join(sorted(missing)))
            run_command('pacman', '--dbpath', db, '-Sp', '--noconfirm', '--', *packages)


def install(target, packages, helper):
    if not target:
        raise ValueError('Calamares не указал корень установленной ОС.')
    root = Path(target).resolve(strict=True)
    if root.parent == root or not os.path.ismount(root) or 'ID=paworaos' not in (root / 'etc/os-release').read_text().splitlines():
        raise ValueError('Корень назначения не является отдельной системой PaworaOS.')
    def inside(*args):
        return run_command('chroot', str(root), *args)
    # The offline image intentionally contains no machine-specific GPG secrets.
    inside('pacman-key', '--init')
    inside('pacman-key', '--populate', 'archlinux', 'paworaos')
    if packages:
        # networkcfg copies the live resolved symlink, but target /run is a new tmpfs.
        resolv = root / 'etc/resolv.conf'
        resolv.unlink(missing_ok=True)
        try:
            shutil.copyfile('/etc/resolv.conf', resolv)
            inside('pacman', '-Syu', '--needed', '--noconfirm', '--', *packages)
        finally:
            resolv.unlink(missing_ok=True)
            resolv.symlink_to('../run/systemd/resolve/stub-resolv.conf')
    if helper != 'none':
        with tempfile.TemporaryDirectory(dir=root / 'var/tmp') as stage:
            dest = Path(stage) / (helper + '.pkg.tar.zst')
            for ext in ('', '.sig'):
                shutil.copyfile(DATA / 'helpers' / (dest.name + ext), str(dest) + ext)
            inside('pacman', '-U', '--needed', '--noconfirm', '--', '/' + str(dest.relative_to(root)))


def run():
    import libcalamares
    try:
        gs = libcalamares.globalstorage
        packages, helper = selection(gs.value('paworaPackages'), gs.value('paworaHelper'))
        phase = libcalamares.job.configuration['phase']
        if phase == 'check':
            payload = selected_payload(gs.value('paworaInstallGnome'), gs.value('paworaInstallKde'))
            check(packages, helper, payload)
        elif phase == 'install':
            install(gs.value('rootMountPoint'), packages, helper)
        else:
            raise ValueError('Неизвестный этап установки.')
    except (OSError, ValueError, RuntimeError, KeyError) as err:
        return 'Установка PaworaOS остановлена', str(err)
    return None
