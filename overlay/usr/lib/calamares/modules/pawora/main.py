"""PaworaOS Calamares jobs. No shell evaluation of package selections."""
import hashlib
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

DATA = Path('/usr/share/paworaos')
KEYS = Path('/usr/share/pacman/keyrings')
BOOT_MOUNT = '/run/archiso/bootmnt'
ISO_LABELS = {'PAWORA_GNOME', 'PAWORA_KDE'}
NAME = re.compile(r'[a-z0-9@_+][a-z0-9@._+-]*', re.ASCII)


class InstallerError(ValueError):
    def __init__(self, ru, en):
        super().__init__(ru)
        self.en = en


def selection(text, helper):
    if not isinstance(text, str) or len(text) > 16384 or helper not in ('none', 'paru', 'yay'):
        raise InstallerError('Не удалось прочитать выбор со страницы «Окружение и программы».',
                             'Could not read the selections from Desktop and software.')
    packages = list(dict.fromkeys(text.split()))
    for name in packages:
        if not NAME.fullmatch(name) or name in ('paru', 'yay'):
            raise InstallerError(f'Некорректное имя «{name}». Для paru/yay используйте отдельное меню.',
                                 f'Invalid package name “{name}”. Choose paru or yay from the AUR helper menu.')
    return packages, helper


def run_command(*args):
    # Keep errors useful in the installer without blocking on interactive prompts.
    proc = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, errors='replace')
    if proc.returncode:
        raise RuntimeError(f'{args[0]}: {proc.stderr.strip()[-1800:] or proc.returncode}')
    return proc.stdout


def block_devices():
    return json.loads(run_command('lsblk', '--json', '--tree', '--output',
                                  'PATH,TYPE,MODEL,SIZE,START,PARTUUID,PTUUID,DISK-SEQ,WWN,SERIAL,FSTYPE,LABEL,UUID,PTTYPE,RO,MOUNTPOINTS',
                                  '--bytes'))['blockdevices']


def boot_media(devices, cmdline):
    # Calamares excludes ISO9660 devices from its writable-disk list. Match
    # only our live ISO, not every USB drive or disk carrying an ISO signature.
    candidates = [(disk, node) for disk in devices if disk['type'] in ('disk', 'rom')
                  for node in [disk, *(disk.get('children') or [])]
                  if node.get('fstype') == 'iso9660' and node.get('label') in ISO_LABELS]
    mounted = {disk['path'] for disk, node in candidates
               if BOOT_MOUNT in (node.get('mountpoints') or [])}
    if mounted:
        return mounted

    # Archiso may unmount bootmnt after copying the live filesystem to RAM.
    args = dict(arg.split('=', 1) for arg in cmdline.split() if '=' in arg)
    uuid = args.get('archisosearchuuid')
    key, value = ('uuid', uuid) if uuid else ('label', args.get('archisolabel', ''))
    return {disk['path'] for disk, node in candidates
            if value and (node.get(key) or '').casefold() == value.casefold()}


def writable_disk(devices, path, cmdline=''):
    media = boot_media(devices, cmdline)
    if path in media:
        raise InstallerError('Установочный носитель нельзя выбрать целевым диском.',
                             'The installation media cannot be used as the target disk.')
    disks = [disk for disk in devices if disk['type'] == 'disk' and disk['path'] == path]
    if len(disks) != 1:
        raise InstallerError('Выбранный диск не найден. Проверьте подключения и перезапустите установщик.',
                             'The selected disk was not found. Check the connections and restart the installer.')
    disk = disks[0]
    for node in [disk, *(disk.get('children') or [])]:
        if (node.get('ro') or any(node.get('mountpoints') or []) or node.get('fstype') in
                ('iso9660', 'udf', 'linux_raid_member', 'LVM2_member', 'zfs_member')
                or (node is not disk and (node.get('type') != 'part' or node.get('children')))):
            raise InstallerError(f'{path} занят, защищён от записи или содержит активный том. '
                                 'Проверьте разделы и закройте использующие их программы.',
                                 f'{path} is busy, read-only or contains a protected volume. '
                                 'Check the partitions and close applications using them.')
    return disk


def partition_target(mode, selected, planned, boot_disk, uefi):
    if mode not in ('erase', 'replace', 'alongside', 'manual') or not selected or planned != selected:
        raise InstallerError('Выберите один диск. План разметки должен соответствовать выбранному диску.',
                             'Select one disk. The partitioning plan must match the selected disk.')
    if not uefi and boot_disk != selected:
        raise InstallerError('Диск установки загрузчика BIOS должен совпадать с выбранным диском.',
                             'Install the BIOS bootloader on the selected target disk.')
    return selected


def selected_payload(gnome, kde):
    # Require exactly one selection before partitioning and extraction.
    if type(gnome) is not bool or type(kde) is not bool or gnome == kde:
        raise InstallerError('Выберите один рабочий стол: GNOME или KDE Plasma.',
                             'Choose exactly one desktop: GNOME or KDE Plasma.')
    # Both desktops must be present on every supported ISO.
    for desktop in ('gnome', 'kde'):
        if not (DATA / f'target-{desktop}.sfs').is_file():
            raise InstallerError(f'На ISO отсутствует образ {desktop}. Проверьте ISO и его SHA-256.',
                                 f'The {desktop} image is missing. Verify the ISO and its SHA-256 checksum.')
    return DATA / ('target-gnome.sfs' if gnome else 'target-kde.sfs')


def disk_identity(disk):
    fields = ('path', 'start', 'size', 'partuuid', 'uuid', 'fstype', 'pttype', 'ptuuid')
    layout = [[node.get(key) for key in fields] for node in [disk, *(disk.get('children') or [])]]
    return [disk.get(key) for key in ('disk-seq', 'wwn', 'serial', 'model', 'size')] + [layout]


def validate_target(target, cmdline, minimum=25 * 2**30):
    disk = writable_disk(block_devices(), target, cmdline)
    initial = json.loads(os.environ.get('PAWORA_DISKS', '{}'))
    identity = disk_identity(disk)
    if not identity[0] or initial.get(target) != identity:
        raise InstallerError('Диск изменился или не опознан. Перезапустите установщик.',
                             'Disk changed or could not be identified. Restart the installer.')
    if int(disk.get('size') or 0) < minimum:
        gib = (minimum + 2**30 - 1) // 2**30
        raise InstallerError(f'Для установки нужен диск от {gib} ГиБ.',
                             f'The target disk must be at least {gib} GiB.')
    signatures = set(run_command('wipefs', '--no-act', '--noheadings', '--output', 'TYPE', target).split())
    known = {disk.get('pttype'), disk.get('fstype')}
    if 'gpt' in known:
        known.add('PMBR')
    if signatures - known:
        raise InstallerError('Обнаружена неожиданная сигнатура диска. Проверьте разметку и перезапустите установщик.',
                             'Unexpected disk signature. Check the partition table and restart the installer.')


def verify_payload(payload):
    expected = payload.with_suffix('.sfs.sha256').read_text(encoding='ascii').strip()
    with payload.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if expected != f'{digest}  {payload.name}':
        raise InstallerError('Контрольная сумма образа не совпала. Проверьте ISO.',
                             'System image checksum mismatch. Verify the ISO.')
    run_command('unsquashfs', '-s', str(payload))


def required_space(local, cache):
    # pacman records the uncompressed installed size in each local desc.
    total = 0
    for desc in local.glob('*/desc'):
        fields = desc.read_text(encoding='utf-8', errors='replace').splitlines()
        # libalpm omits zero sizes for metapackages such as base.
        if '%SIZE%' not in fields:
            continue
        pos = fields.index('%SIZE%')
        if pos + 1 >= len(fields) or not fields[pos + 1].isdigit():
            raise ValueError('Invalid installed size in ' + desc.name)
        total += int(fields[pos + 1])
    archives = sum(item.stat().st_size for item in cache.iterdir() if item.is_file())
    # Allow for ext4 overhead, ESP, initramfs and working space during upgrades.
    return max(25 * 2**30, total * 12 // 10 + archives + 5 * 2**30)


def check_packages(payload, packages):
    # Extract only the selected desktop's local package database. Never
    # perform a transaction against the running live system.
    with tempfile.TemporaryDirectory() as root:
        db = Path(root) / 'var/lib/pacman'
        run_command('unsquashfs', '-no-progress', '-d', root, str(payload), 'var/lib/pacman/local')
        if not (db / 'local/ALPM_DB_VERSION').is_file() or not any((db / 'local').glob('*/desc')):
            raise InstallerError('В образе нет базы пакетов.', 'Missing target package database.')
        cache = Path(os.environ['PAWORA_CACHE'])
        pacman = ('pacman', '--root', root, '--dbpath', str(db), '--gpgdir', '/etc/pacman.d/gnupg',
                  '--cachedir', str(cache), '--logfile', root + '/pacman.log', '--noconfirm')
        run_command(*pacman, '-Sy')
        catalog = set(run_command(*pacman, '-Slq').splitlines())
        missing = set(packages) - catalog
        if missing:
            names = ', '.join(sorted(missing))
            raise InstallerError('Пакеты не найдены: ' + names, 'Packages not found: ' + names)
        # --print disables conflict checks. Prepare a real database-only
        # transaction in the disposable root, with no package scripts.
        run_command(*pacman, '-Su', '--needed', '--dbonly', '--noscriptlet', '--', *packages)
        return required_space(db / 'local', cache)


def check(packages, helper, payload, mode, selected, planned, boot_disk, root_bytes, mounts_ok):
    # BIOS has no EFI variables; a broken UEFI environment is not BIOS.
    efi = Path('/sys/firmware/efi')
    uefi = efi.is_dir()
    if uefi and not (efi / 'efivars').is_mount():
        raise InstallerError('Недоступны переменные EFI. Проверьте настройки прошивки и режим загрузки.',
                             'EFI variables are unavailable. Check your firmware settings and boot mode.')
    target = partition_target(mode, selected, planned, boot_disk, uefi)
    if mounts_ok is not True:
        raise InstallerError('Проверьте точки монтирования. В UEFI нужен раздел EFI на том же диске. '
                             'Существующий раздел EFI подключите к /boot/efi без форматирования.',
                             'Check mount points. UEFI requires an EFI partition on the target disk. '
                             'Mount the existing ESP at /boot/efi without formatting it.')
    if not root_bytes or not str(root_bytes).isdigit():
        raise InstallerError('Создайте или отформатируйте корневой раздел / в ext4, XFS или Btrfs.',
                             'Create or format the root partition / as ext4, XFS or Btrfs.')
    cmdline = Path('/proc/cmdline').read_text(encoding='utf-8')
    validate_target(target, cmdline)
    verify_payload(payload)
    if helper != 'none':
        artifact = DATA / 'helpers' / (helper + '.pkg.tar.zst')
        run_command('gpgv', '--keyring', '/usr/share/pacman/keyrings/paworaos.gpg',
                    str(artifact) + '.sig', str(artifact))
    minimum = check_packages(payload, packages) if packages else 25 * 2**30
    if int(root_bytes) < minimum - 2**30:
        raise InstallerError('Недостаточно места в корневом разделе. Увеличьте / или уберите дополнительные пакеты.',
                             'Root partition too small. Enlarge / or deselect optional packages.')
    validate_target(target, cmdline, minimum)


def extract_image(payload, root):
    # Calamares has already mounted the runtime filesystems and the ESP.
    # Do not unpack over their contents or change their permissions.
    run_command('unsquashfs', '-no-progress', '-f', '-excludes', '-d', str(root),
                str(payload), 'dev', 'proc', 'sys', 'run', 'boot/efi')
    root.chmod(0o755)
    if 'ID=paworaos' not in (root / 'etc/os-release').read_text().splitlines():
        raise InstallerError('Не найдена установленная PaworaOS.', 'Missing PaworaOS identity after extraction.')


def extract(target, selected, payload):
    if not target or not selected:
        raise InstallerError('Не указана цель распаковки.', 'Missing extraction target.')
    root = Path(target).resolve(strict=True)
    if root == root.parent or not os.path.ismount(root):
        raise InstallerError('Нужен отдельный раздел.', 'A separate root mount is required.')
    device = run_command('findmnt', '-rn', '-M', str(root), '--nofsroot', '-t', 'ext4,xfs,btrfs', '-o', 'SOURCE').strip()
    if not device.startswith('/dev/') or not device.isprintable():
        raise InstallerError('Не найден корневой раздел.', 'No supported root partition found.')
    parents = run_command('lsblk', '-snrpo', 'PATH,TYPE', device).splitlines()
    disks = [row.split()[0] for row in parents if row.endswith(' disk')]
    if disks != [selected] or any((root / d).exists() or (root / d).is_symlink()
                                   for d in ('etc', 'usr', 'bin', 'lib', 'sbin')):
        raise InstallerError('Цель распаковки не совпадает с планом.', 'Unexpected extraction target.')
    extract_image(payload, root)


def install(target, packages, helper):
    if not target:
        raise InstallerError('Calamares не указал корень установленной ОС.',
                             'Calamares did not provide the installed system root.')
    root = Path(target).resolve(strict=True)
    if root.parent == root or not os.path.ismount(root) or 'ID=paworaos' not in (root / 'etc/os-release').read_text().splitlines():
        raise InstallerError('Корень назначения не является отдельной системой PaworaOS.',
                             'The target root is not a separate PaworaOS installation.')
    def inside(*args):
        return run_command('chroot', str(root), *args)
    # The offline image intentionally contains no machine-specific GPG secrets.
    inside('pacman-key', '--init')
    inside('pacman-key', '--populate', 'archlinux')
    if packages:
        # pacman checks signatures again and downloads any changed versions.
        target_cache = root / 'var/cache/pacman/pkg'
        target_cache.mkdir(parents=True, exist_ok=True)
        for archive in Path(os.environ['PAWORA_CACHE']).glob('*.pkg.tar.*'):
            if archive.is_file() and not archive.is_symlink() and not archive.name.endswith('.part'):
                shutil.copyfile(archive, target_cache / archive.name)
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
            # Trust the ISO signer for this local transaction only. Never add
            # a disposable build key to the installed system's update keyring.
            trusted = (KEYS / 'paworaos-trusted').read_text(encoding='ascii').strip()
            if not re.fullmatch(r'[A-Fa-f0-9]{40}:4:', trusted):
                raise InstallerError('Неверный отпечаток ключа ISO.', 'Invalid ISO signer fingerprint.')
            shutil.copyfile(KEYS / 'paworaos.gpg', dest.parent / 'signer.gpg')
            directory = '/' + str(dest.parent.relative_to(root))
            keydir = directory + '/gnupg'
            key = ('pacman-key', '--gpgdir', keydir)
            inside(*key, '--init')
            inside(*key, '--add', directory + '/signer.gpg')
            inside(*key, '--lsign-key', trusted[:40])
            inside('pacman', '--gpgdir', keydir, '-U', '--needed', '--noconfirm',
                   '--', directory + '/' + dest.name)


def run():
    import libcalamares
    gs = libcalamares.globalstorage
    russian = gs.value('paworaLocale') == 'ru'
    try:
        packages, helper = selection(gs.value('paworaPackages'), gs.value('paworaHelper'))
        phase = libcalamares.job.configuration['phase']
        if phase == 'check':
            payload = selected_payload(gs.value('paworaInstallGnome'), gs.value('paworaInstallKde'))
            mode = gs.value('paworaPlanMode')
            if mode != gs.value('paworaChoice'):
                raise InstallerError('Режим установки изменился.', 'Installation mode changed.')
            check(packages, helper, payload, mode, gs.value('paworaSelectedDisk'),
                  gs.value('paworaPlanDisk'), gs.value('paworaPlanBootDisk'),
                  gs.value('paworaPlanRootBytes'), gs.value('paworaPlanMounts'))
        elif phase == 'extract':
            payload = selected_payload(gs.value('paworaInstallGnome'), gs.value('paworaInstallKde'))
            extract(gs.value('rootMountPoint'), gs.value('paworaSelectedDisk'), payload)
        elif phase == 'install':
            install(gs.value('rootMountPoint'), packages, helper)
        else:
            raise InstallerError('Неизвестный этап установки.', 'Unknown installation phase.')
    except (OSError, ValueError, RuntimeError, KeyError) as err:
        title = 'Установка PaworaOS остановлена' if russian else 'PaworaOS installation stopped'
        detail = err.en if not russian and isinstance(err, InstallerError) else str(err)
        return title, detail
    return None
