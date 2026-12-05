"""Read-only snapshot for the installer UI. Never selects or authorizes a disk."""
import json
from pathlib import Path
import runpy


def describe():
    jobs = runpy.run_path('/usr/lib/calamares/modules/pawora/main.py')
    return {disk['path']: f"{disk['path']} · {(disk.get('model') or '').strip()} · {int(disk['size']) / 2**30:.1f} GiB"
            for disk in jobs['block_devices']() if disk['type'] == 'disk'}


if __name__ == '__main__':
    try:
        disks = describe()
    except (OSError, ValueError, KeyError, RuntimeError):
        disks = {}
    # The branding directory is root-owned in the disposable live overlay.
    dest = Path('/etc/calamares/branding/paworaos/SessionInfo.js')
    tmp = dest.with_suffix('.tmp')
    tmp.write_text('var disks = ' + json.dumps(disks) + ';\n', encoding='utf-8')
    tmp.replace(dest)
