"""Disposable file-backed guest layouts. No host block devices or loop mounts."""
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess as sp

MIB = 1024**2
MARKER = b'Pawora OS preservation test\n'


def sparse_copy(src, dst, start, offset, length):
    """Copy only data extents of the large sparse test files."""
    with src.open('rb') as source, dst.open('r+b') as target:
        pos = start
        while pos < start + length:
            try:
                pos = os.lseek(source.fileno(), pos, os.SEEK_DATA)
            except OSError as err:
                if err.errno == errno.ENXIO:
                    return
                raise
            if pos >= start + length:
                return
            end = min(os.lseek(source.fileno(), pos, os.SEEK_HOLE), start + length)
            source.seek(pos)
            target.seek(offset + pos - start)
            while pos < end:
                chunk = source.read(min(MIB, end - pos))
                if not chunk:
                    raise EOFError(src)
                target.write(chunk)
                pos += len(chunk)


def table(raw):
    result = sp.check_output(['sfdisk', '--json', str(raw)], text=True)
    layout = json.loads(result)['partitiontable']
    assert layout['sectorsize'] == 512
    return [(p['start'] * 512, p['size'] * 512) for p in layout['partitions']]


def digest(raw, region):
    with raw.open('rb') as disk:
        disk.seek(region[0])
        return sha256(disk.read(region[1])).digest()


def create(work, layout, uefi):
    raw = work / 'fixture.raw'
    with raw.open('xb') as disk:
        disk.truncate(66 * 1024 * MIB)
    script = 'label: gpt\nsize=512MiB,type=U\n' if uefi else 'label: dos\n'
    script += 'size=64MiB,type=L\n'
    if layout != 'free':
        script += 'size=64GiB,type=L\n'
    sp.run(['sfdisk', '--no-reread', '--no-tell-kernel', str(raw)], input=script,
           text=True, check=True, stdout=sp.DEVNULL)
    parts = table(raw)
    files = work / 'files'
    files.mkdir()
    (files / 'keep.txt').write_bytes(MARKER)
    if uefi:
        esp = work / 'esp.fat'
        sp.run(['mkfs.fat', '-F', '32', '-C', str(esp), str(parts[0][1] // 1024)], check=True)
        sp.run(['mcopy', '-i', str(esp), str(files / 'keep.txt'), '::KEEP.TXT'], check=True)
        sparse_copy(esp, raw, 0, *parts[0])
    for name, (start, size) in zip(('KEEP', 'PREVIOUS'), parts[int(uefi):]):
        image = work / (name + '.ext4')
        with image.open('xb') as disk:
            disk.truncate(size)
        sp.run(['mkfs.ext4', '-q', '-L', name, '-d', str(files), str(image)], check=True)
        sparse_copy(image, raw, 0, start, size)
    sp.run(['qemu-img', 'create', '-f', 'qcow2', '-F', 'raw', '-b', str(raw.resolve()),
            str(work / 'disk.qcow2')], check=True)
    return parts, digest(raw, parts[int(uefi)])


def verify(work, layout, uefi, expected):
    original, checksum = expected
    raw = work / 'installed.raw'
    sp.run(['qemu-img', 'convert', '-O', 'raw', str(work / 'disk.qcow2'), str(raw)], check=True)
    parts = table(raw)
    keep = original[int(uefi)]
    if keep not in parts or digest(raw, keep) != checksum:
        raise RuntimeError('Adjacent partition changed')
    if uefi:
        if original[0] not in parts:
            raise RuntimeError('ESP boundaries changed')
        spec = str(raw) + '@@' + str(original[0][0])
        if sp.check_output(['mtype', '-i', spec, '::KEEP.TXT']) != MARKER:
            raise RuntimeError('ESP contents lost')
    if layout == 'alongside':
        start, previous = original[-1]
        size = next(length for offset, length in parts if offset == start)
        if not 0 < size < previous:
            raise RuntimeError('Expected a smaller filesystem')
        image = work / 'resized.ext4'
        with image.open('xb') as disk:
            disk.truncate(size)
        sparse_copy(raw, image, start, 0, size)
        if sp.check_output(['debugfs', '-R', 'cat /keep.txt', str(image)]) != MARKER:
            raise RuntimeError('File on resized filesystem lost')
    print('Verified same-disk preservation:', layout, flush=True)
