"""Create or audit a manual acceptance record for an exact pair of release images."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

DESKTOPS = ('gnome', 'kde')
HARDWARE = ('usb_boot', 'graphics', 'audio', 'network', 'disk_selection', 'offline_install',
            'boot_without_usb', 'desktop_login', 'update_and_reboot', 'file_recovery')


def candidate(directory, revision):
    images = {}
    versions = set()
    for live in DESKTOPS:
        files = list(directory.glob(f'paworaos-{live}-*-x86_64.iso'))
        if len(files) != 1 or files[0].is_symlink() or not files[0].is_file() or not files[0].stat().st_size:
            raise ValueError(f'Expected one nonempty {live} ISO')
        image = files[0]
        if not re.fullmatch(r'paworaos-(gnome|kde)-[a-zA-Z0-9._-]+-x86_64\.iso', image.name):
            raise ValueError(image.name)
        versions.add(image.name.split('-', 2)[2])
        with image.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if Path(str(image) + '.sha256').read_text().rstrip('\n') != f'{digest}  {image.name}':
            raise ValueError('Checksum mismatch for ' + image.name)
        images[live] = dict(name=image.name, sha256=digest)
    if len(versions) != 1:
        raise ValueError('ISO versions differ')
    return dict(commit=revision, images=images)


def template(identity):
    runs = [f'{live}/{fw}/{target}/offline' for live in DESKTOPS
            for fw in ('bios', 'uefi') for target in DESKTOPS]
    runs += [f'{live}/uefi/{live}/online' for live in DESKTOPS]
    return dict(candidate=identity, vm={run: dict(passed=False, evidence='') for run in runs},
                hardware={live: dict(model='', firmware='', tester='', date='', evidence='',
                                     checks=dict.fromkeys(HARDWARE, False)) for live in DESKTOPS},
                blockers_reviewed=False, open_blockers=[])


def audit(record, identity):
    if record.get('candidate') != identity:
        raise ValueError('Commit, ISO filenames or hashes changed. Retest this candidate.')
    def filled(value):
        return isinstance(value, str) and bool(value.strip())
    for name in template(identity)['vm']:
        run = record['vm'][name]
        if run['passed'] is not True or not filled(run['evidence']):
            yield name
    for live in DESKTOPS:
        pc = record['hardware'][live]
        if not all(filled(pc[key]) for key in ('model', 'tester', 'date', 'evidence')) or pc['firmware'] not in ('bios', 'uefi'):
            yield live + '/hardware/details'
        for check in HARDWARE:
            if pc['checks'][check] is not True:
                yield live + '/hardware/' + check
    if record['blockers_reviewed'] is not True or record['open_blockers'] != []:
        yield 'blocker review'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('init', 'check'))
    parser.add_argument('images', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    try:
        identity = candidate(args.images, revision)
        if args.action == 'init':
            with args.report.open('x', encoding='utf-8') as stream:
                json.dump(template(identity), stream, ensure_ascii=False, indent=2)
                stream.write('\n')
            return
        pending = list(audit(json.loads(args.report.read_text(encoding='utf-8')), identity))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    if pending:
        raise SystemExit('Incomplete checks:\n' + '\n'.join(pending))
    print('Record complete. Review evidence, build provenance and release signatures manually.')


if __name__ == '__main__':
    main()
