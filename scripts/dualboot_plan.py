"""Offline feasibility check for a *future* same-disk Windows dual boot.

This module consumes normalized evidence, not block devices or raw probe output.
The caller must supply a trustworthy, coherent snapshot with one fixed disk and
no other disks except the positively identified live medium. Unknown observations
must not be turned into positive facts.
No evidence collector is provided. In particular, seeing NTFS or not seeing a
BitLocker signature cannot establish Windows power/encryption state.

All ranges are half-open in logical sectors on the target disk. A successful
preview is not authorization: any future installer must revalidate fresh evidence,
check the actual boot payload and firmware path, and confirm the exact operations
before doing anything. This module has no Calamares integration and does no I/O.
"""

from dataclasses import dataclass, field
from uuid import UUID

MIB = 2**20
# Conservative preview floors, not a Calamares sizing policy or a payload estimate.
MIN_ROOT_BYTES = 32 * 2**30
MIN_ESP_BYTES = 300 * MIB
MIN_ESP_FREE_BYTES = 64 * MIB

ESP = UUID('c12a7328-f81f-11d2-ba4b-00a0c93ec93b')
BASIC_DATA = UUID('ebd0a0a2-b9e5-4433-87c0-68b6b72699c7')
MSR = UUID('e3c9e316-0b5c-4db8-817d-f92df00215ae')
WINRE = UUID('de94bba4-06d1-4d40-a16a-bfd50179d6ac')
SUPPORTED_TYPES = (ESP, BASIC_DATA, MSR, WINRE)


@dataclass(frozen=True)
class Extent:
    start: int
    end: int

    @property
    def sectors(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Partition:
    id: UUID
    type_id: UUID
    extent: Extent
    # Canonical name (e.g. 'fat32', not ambiguous 'vfat'); 'none' is verified
    # absence of a filesystem, whereas None is unknown.
    filesystem: str | None


@dataclass(frozen=True)
class DiskEvidence:
    """One fixed disk, identified by its GPT disk GUID, with a complete map.

    `gpt_verified` attests that both GPT copies are valid and agree, the usable
    bounds/entry count are verified, and the MBR is protective, not hybrid.
    `available` attests a writable, idle disk (no active users, not live media).
    `unallocated` lists positively verified candidate ranges with no partitions,
    conflicting signatures or known reservations. It is not NTFS free space,
    nor a list of presumed holes from an incomplete device listing.
    """

    id: UUID
    table: str
    gpt_verified: bool | None
    available: bool | None
    sector_bytes: int
    disk_sectors: int
    usable: Extent
    partition_entry_count: int
    partitions: tuple[Partition, ...]
    unallocated: tuple[Extent, ...]


@dataclass(frozen=True)
class WindowsEvidence:
    """State of the sole Windows OS and the ESP it is proven to boot from.

    'fully_decrypted' means BitLocker is off and the OS volume fully decrypted,
    not unlocked or suspended. `None` represents unverified power-state facts.
    """

    os_partition_id: UUID
    esp_partition_id: UUID
    only_installation_verified: bool | None
    bitlocker: str | None
    hibernated: bool | None
    fast_startup_enabled: bool | None
    clean_full_shutdown: bool | None


@dataclass(frozen=True)
class EspEvidence:
    """Verified observations on the referenced existing FAT32 ESP.

    `free_bytes` is usable filesystem space, not partition capacity.
    `microsoft_boot_intact` attests that the expected Windows boot assets are
    intact. `pawora_directory_absent` must account for FAT case insensitivity.
    """

    partition_id: UUID
    clean: bool | None
    free_bytes: int | None
    microsoft_boot_intact: bool | None
    pawora_directory_absent: bool | None


@dataclass(frozen=True)
class Snapshot:
    firmware: str  # Boot mode of the live session, not hardware capability.
    inventory_complete: bool | None
    disks: tuple[DiskEvidence, ...]
    windows: WindowsEvidence
    esp: EspEvidence


@dataclass(frozen=True)
class DualBootPlan:
    disk_id: UUID
    sector_bytes: int
    disk_sectors: int
    preserve: tuple[Partition, ...]  # Unchanged existing partition table entries.
    unallocated: Extent
    proposed_root: Extent  # One new root extent; no existing partition moved.
    windows_partition_id: UUID
    reuse_esp_partition_id: UUID
    esp_directory: str = field(init=False, default='EFI/PaworaOS')
    format_esp: bool = field(init=False, default=False)


class PlanRefused(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _require(condition: bool, code: str, message: str) -> None:
    if not condition:
        raise PlanRefused(code, message)


def _id_known(value: object) -> bool:
    return isinstance(value, UUID) and value.int != 0


def _int_between(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def _inside(extent: Extent, low: int, high: int) -> bool:
    return (isinstance(extent, Extent) and _int_between(extent.start, low, high - 1)
            and _int_between(extent.end, extent.start + 1, high))


def _nonoverlapping(extents: list[Extent]) -> bool:
    return all(a.end <= b.start for a, b in zip(extents, extents[1:]))


def plan_dual_boot(snapshot: Snapshot) -> DualBootPlan:
    """Return an immutable preview, or raise PlanRefused with a stable reason code."""
    _require(isinstance(snapshot, Snapshot), 'snapshot', 'A normalized snapshot is needed.')
    _require(snapshot.firmware == 'uefi', 'firmware', 'The live session must be booted in UEFI mode.')
    _require(snapshot.inventory_complete is True and type(snapshot.disks) is tuple
             and len(snapshot.disks) == 1 and isinstance(snapshot.disks[0], DiskEvidence),
             'inventory', 'Exactly one fixed disk and no other disk outside the live medium are supported.')
    disk = snapshot.disks[0]
    _require(disk.available is True and _id_known(disk.id), 'disk',
             'The target must be uniquely identified, idle, writable, and not the live medium.')
    _require(disk.table == 'gpt' and disk.gpt_verified is True, 'gpt',
             'A verified, non-hybrid GPT with matching primary and backup copies is required.')
    _require(type(disk.sector_bytes) is int and disk.sector_bytes in (512, 4096)
             and _int_between(disk.disk_sectors, 1, 2**64 - 1), 'geometry',
             'The disk size and its 512- or 4096-byte logical sector size must be known.')
    _require(type(disk.partitions) is tuple and all(isinstance(p, Partition) for p in disk.partitions),
             'partitions', 'The complete partition map is required.')
    _require(_int_between(disk.partition_entry_count, len(disk.partitions) + 1, 2**32 - 1),
             'gpt_entries', 'A free GPT partition entry must be available.')
    # Reject bounds that cannot fit even the minimum reserved array on each end
    # (16 KiB or 128 bytes per entry, whichever is larger), headers and MBR.
    array_bytes = max(16 * 1024, 128 * disk.partition_entry_count)
    array_sectors = (array_bytes + disk.sector_bytes - 1) // disk.sector_bytes
    _require(_inside(disk.usable, 2 + array_sectors, disk.disk_sectors - 1 - array_sectors),
             'geometry', 'GPT usable bounds conflict with reserved disk metadata or disk size.')

    types: dict[UUID, Partition] = {}
    ids: set[UUID] = set()
    for partition in disk.partitions:
        _require(_id_known(partition.id) and partition.id not in ids, 'partition_id',
                 'All partition GUIDs must be known and distinct.')
        ids.add(partition.id)
        _require(_id_known(partition.type_id) and partition.type_id in SUPPORTED_TYPES
                 and partition.type_id not in types, 'partition_type',
                 'Only one Windows data partition, one ESP, and at most one MSR and WinRE are supported.')
        types[partition.type_id] = partition
        _require(_inside(partition.extent, disk.usable.start, disk.usable.end), 'partition_bounds',
                 'An existing partition is outside the verified GPT usable bounds.')

    _require((MSR not in types or types[MSR].filesystem == 'none')
             and (WINRE not in types or types[WINRE].filesystem == 'ntfs'),
             'partition_type', 'The optional MSR and Windows Recovery partitions must match their expected roles.')
    preserve = tuple(sorted(disk.partitions, key=lambda p: p.extent.start))
    _require(_nonoverlapping([p.extent for p in preserve]), 'partition_overlap',
             'The existing partition map overlaps.')

    windows = snapshot.windows
    os_partition = types.get(BASIC_DATA)
    esp_partition = types.get(ESP)
    _require(isinstance(windows, WindowsEvidence) and windows.only_installation_verified is True
             and os_partition is not None and os_partition.filesystem == 'ntfs'
             and windows.os_partition_id == os_partition.id,
             'windows', 'The single Windows OS must be positively identified on the target NTFS partition.')
    _require(windows.bitlocker == 'fully_decrypted', 'bitlocker',
             'BitLocker must be known off and the Windows volume fully decrypted.')
    _require(windows.hibernated is False and windows.fast_startup_enabled is False
             and windows.clean_full_shutdown is True, 'windows_power',
             'Windows must be known not hibernated, with Fast Startup off and a clean full shutdown.')
    esp = snapshot.esp
    _require(isinstance(esp, EspEvidence) and esp_partition is not None
             and esp_partition.filesystem == 'fat32' and esp.clean is True
             and windows.esp_partition_id == esp_partition.id == esp.partition_id
             and esp.microsoft_boot_intact is True and esp.pawora_directory_absent is True, 'esp',
             'Windows must use the existing clean FAT32 ESP, with intact Microsoft files and no PaworaOS directory.')
    esp_bytes = esp_partition.extent.sectors * disk.sector_bytes
    _require(esp_bytes >= MIN_ESP_BYTES and _int_between(esp.free_bytes, MIN_ESP_FREE_BYTES, esp_bytes - 1),
             'esp_space', 'The ESP needs at least 300 MiB capacity and 64 MiB verified free space.')

    _require(type(disk.unallocated) is tuple and all(
        _inside(extent, disk.usable.start, disk.usable.end) for extent in disk.unallocated),
        'unallocated_bounds', 'Unallocated extents must be proven and within the verified GPT usable bounds.')
    # Check claims against each other and the complete map before considering size.
    ranges = sorted((*disk.unallocated, *(p.extent for p in preserve)), key=lambda extent: extent.start)
    _require(_nonoverlapping(ranges), 'unallocated_overlap',
             'A claimed unallocated extent overlaps a partition or another free extent.')

    alignment = MIB // disk.sector_bytes
    candidates = []
    contiguous = []
    for extent in sorted(disk.unallocated, key=lambda item: item.start):
        if contiguous and contiguous[-1].end == extent.start:
            contiguous[-1] = Extent(contiguous[-1].start, extent.end)
        else:
            contiguous.append(extent)
    for extent in contiguous:
        start = (extent.start + alignment - 1) // alignment * alignment
        end = extent.end // alignment * alignment
        if (end - start) * disk.sector_bytes >= MIN_ROOT_BYTES:
            candidates.append((extent, Extent(start, end)))
    _require(bool(candidates), 'unallocated_space',
             'No proven unallocated extent contains 32 GiB after 1 MiB alignment.')
    _require(len(candidates) == 1, 'unallocated_ambiguous',
             'More than one proven unallocated extent is large enough; no extent was selected.')

    unallocated, root = candidates[0]
    return DualBootPlan(disk_id=disk.id, sector_bytes=disk.sector_bytes, disk_sectors=disk.disk_sectors,
                        preserve=preserve, unallocated=unallocated, proposed_root=root,
                        windows_partition_id=os_partition.id, reuse_esp_partition_id=esp_partition.id)
