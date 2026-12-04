"""Read-only snapshot for the installer UI. Never selects or authorizes a disk."""
import json
from pathlib import Path
import subprocess


def describe(devices):
    disks = [d for d in devices if d['type'] == 'disk']
    if len(disks) != 1:
        return 'Требуется один пустой виртуальный диск'
    disk = disks[0]
    return f"{disk['path']} · {(disk.get('model') or 'Диск').strip()} · {int(disk['size']) / 2**30:.1f} GiB"


if __name__ == '__main__':
    try:
        raw = subprocess.check_output(['lsblk', '-bdnJ', '-o', 'PATH,MODEL,SIZE,TYPE'], timeout=5)
        caption = describe(json.loads(raw)['blockdevices'])
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        caption = 'Не удалось прочитать сведения о диске'
    # The branding directory is root-owned in the disposable live overlay.
    dest = Path('/etc/calamares/branding/paworaos/SessionInfo.js')
    tmp = dest.with_suffix('.tmp')
    tmp.write_text('var disk = ' + json.dumps(caption) + ';\n', encoding='utf-8')
    tmp.replace(dest)
