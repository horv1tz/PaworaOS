"""Synthetic only: python -m unittest discover -s tests -p test_dualboot_plan.py"""

from dataclasses import FrozenInstanceError, replace
import unittest
from unittest.mock import patch
from uuid import UUID

from scripts.dualboot_plan import (
    BASIC_DATA, ESP, MIB, MIN_ESP_FREE_BYTES, MIN_ROOT_BYTES, MSR, WINRE,
    DiskEvidence, EspEvidence, Extent, Partition, PlanRefused, Snapshot,
    WindowsEvidence, plan_dual_boot,
)


def fixture(sector_bytes=512):
    """One 256 GiB GPT disk; extent coordinates below are in MiB."""
    alignment = MIB // sector_bytes
    disk_sectors = 256 * 1024 * alignment
    table_sectors = 16 * 1024 // sector_bytes

    def extent(start, end):
        return Extent(start * alignment, end * alignment)

    esp = Partition(UUID(int=2), ESP, extent(1, 513), 'fat32')
    msr = Partition(UUID(int=3), MSR, extent(513, 529), 'none')
    windows = Partition(UUID(int=4), BASIC_DATA, extent(529, 105000), 'ntfs')
    winre = Partition(UUID(int=5), WINRE, extent(105000, 106024), 'ntfs')
    free = Extent(107000 * alignment + 1, 150000 * alignment - 1)
    disk = DiskEvidence(id=UUID(int=1), table='gpt', gpt_verified=True, available=True,
                        sector_bytes=sector_bytes, disk_sectors=disk_sectors,
                        usable=Extent(2 + table_sectors, disk_sectors - 1 - table_sectors),
                        partition_entry_count=128, partitions=(esp, msr, windows, winre),
                        unallocated=(free,))
    return Snapshot(firmware='uefi', inventory_complete=True, disks=(disk,),
                    windows=WindowsEvidence(os_partition_id=windows.id, esp_partition_id=esp.id,
                                            only_installation_verified=True, bitlocker='fully_decrypted',
                                            hibernated=False, fast_startup_enabled=False,
                                            clean_full_shutdown=True),
                    esp=EspEvidence(partition_id=esp.id, clean=True, free_bytes=90 * MIB,
                                    microsoft_boot_intact=True, pawora_directory_absent=True))


def with_disk(snapshot, **changes):
    return replace(snapshot, disks=(replace(snapshot.disks[0], **changes),))


class DualBootPlanTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = fixture()
        self.disk = self.snapshot.disks[0]

    def refuses(self, code, snapshot):
        with self.assertRaises(PlanRefused) as refused:
            plan_dual_boot(snapshot)
        self.assertEqual(refused.exception.code, code)

    def test_preview_is_read_only_and_preserves_existing_partitions(self):
        for sector_bytes in (512, 4096):
            with self.subTest(sector_bytes=sector_bytes):
                snapshot = fixture(sector_bytes)
                disk = snapshot.disks[0]
                alignment = MIB // sector_bytes
                # The preview uses no subprocess or filesystem access.
                with patch('builtins.open', side_effect=AssertionError('file I/O')), \
                     patch('os.open', side_effect=AssertionError('device I/O')), \
                     patch('subprocess.Popen', side_effect=AssertionError('subprocess')):
                    plan = plan_dual_boot(snapshot)
                self.assertEqual(plan.disk_id, disk.id)
                self.assertEqual(plan.sector_bytes, sector_bytes)
                self.assertEqual(plan.disk_sectors, disk.disk_sectors)
                self.assertEqual(plan.preserve, disk.partitions)
                self.assertEqual(plan.unallocated, disk.unallocated[0])
                self.assertEqual(plan.proposed_root, Extent(107001 * alignment, 149999 * alignment))
                self.assertEqual(plan.windows_partition_id, snapshot.windows.os_partition_id)
                self.assertEqual(plan.reuse_esp_partition_id, snapshot.esp.partition_id)
                self.assertIs(plan.format_esp, False)
                self.assertEqual(plan.esp_directory, 'EFI/PaworaOS')
                with self.assertRaises(FrozenInstanceError):
                    plan.format_esp = True
                shuffled = with_disk(snapshot, partitions=disk.partitions[::-1])
                self.assertEqual(plan_dual_boot(shuffled), plan)

    def test_requires_unambiguous_inventory_and_available_target(self):
        for changes in ({'inventory_complete': None}, {'inventory_complete': 1}, {'disks': ()},
                        {'disks': (self.disk, self.disk)},
                        {'disks': (self.disk, replace(self.disk, id=UUID(int=20)))}):
            with self.subTest(changes=changes):
                self.refuses('inventory', replace(self.snapshot, **changes))
        for changes in ({'available': False}, {'available': None}, {'id': UUID(int=0)}):
            with self.subTest(changes=changes):
                self.refuses('disk', with_disk(self.snapshot, **changes))

    def test_requires_uefi_and_verified_gpt_with_spare_entry(self):
        for mode in ('bios', None):
            with self.subTest(mode=mode):
                self.refuses('firmware', replace(self.snapshot, firmware=mode))
        for changes in ({'table': 'dos'}, {'gpt_verified': None}, {'gpt_verified': False}):
            with self.subTest(changes=changes):
                self.refuses('gpt', with_disk(self.snapshot, **changes))
        self.refuses('gpt_entries', with_disk(self.snapshot, partition_entry_count=len(self.disk.partitions)))

    def test_rejects_bad_geometry(self):
        usable = self.disk.usable
        for changes in ({'sector_bytes': 512.0}, {'sector_bytes': 1024}, {'disk_sectors': True},
                        {'usable': replace(usable, start=usable.start - 1)},
                        {'usable': replace(usable, end=usable.end + 1)},
                        {'partition_entry_count': 256}):
            with self.subTest(changes=changes):
                self.refuses('geometry', with_disk(self.snapshot, **changes))

    def test_refuses_ambiguous_or_inconsistent_partitions(self):
        esp, msr, windows, winre = self.disk.partitions
        for duplicate in (esp, windows, msr, winre):
            with self.subTest(duplicate=duplicate.type_id):
                extra = replace(duplicate, id=UUID(int=21), extent=self.disk.unallocated[0])
                self.refuses('partition_type', with_disk(self.snapshot, partitions=(*self.disk.partitions, extra)))
        for code, partition in (
            ('partition_type', replace(msr, type_id=UUID(int=40))),
            ('partition_type', replace(msr, filesystem=None)),
            ('partition_id', replace(msr, id=esp.id)),
            ('partition_bounds', replace(msr, extent=Extent(self.disk.usable.start - 1, esp.extent.start))),
            ('partition_overlap', replace(msr, extent=replace(msr.extent, start=msr.extent.start - 1))),
        ):
            with self.subTest(code=code):
                self.refuses(code, with_disk(self.snapshot, partitions=(esp, partition, windows, winre)))

    def test_requires_verified_windows_identity_bound_to_ntfs(self):
        for changes in ({'os_partition_id': self.snapshot.esp.partition_id}, {'only_installation_verified': None},
                        {'only_installation_verified': False}):
            with self.subTest(changes=changes):
                self.refuses('windows', replace(self.snapshot, windows=replace(self.snapshot.windows, **changes)))
        esp, msr, windows, winre = self.disk.partitions
        for wrong_map in ((esp, msr, winre), (esp, msr, replace(windows, filesystem=None), winre)):
            self.refuses('windows', with_disk(self.snapshot, partitions=wrong_map))

    def test_requires_explicit_decryption_and_safe_windows_power_state(self):
        for bitlocker in (None, 'on', 'suspended', 'unlocked', 'decrypting', 'off'):
            with self.subTest(bitlocker=bitlocker):
                windows = replace(self.snapshot.windows, bitlocker=bitlocker)
                self.refuses('bitlocker', replace(self.snapshot, windows=windows))
        for changes in ({'hibernated': True}, {'hibernated': None}, {'hibernated': 0},
                        {'fast_startup_enabled': True}, {'fast_startup_enabled': None},
                        {'clean_full_shutdown': False}, {'clean_full_shutdown': None}):
            with self.subTest(changes=changes):
                windows = replace(self.snapshot.windows, **changes)
                self.refuses('windows_power', replace(self.snapshot, windows=windows))

    def test_esp_must_be_existing_clean_fat32_bound_to_windows(self):
        esp, *rest = self.disk.partitions
        self.refuses('esp', with_disk(self.snapshot, partitions=tuple(rest)))
        self.refuses('esp', with_disk(self.snapshot, partitions=(replace(esp, filesystem='vfat'), *rest)))
        wrong_boot = replace(self.snapshot.windows, esp_partition_id=UUID(int=99))
        self.refuses('esp', replace(self.snapshot, windows=wrong_boot))
        for changes in ({'partition_id': UUID(int=99)}, {'clean': None}, {'clean': False},
                        {'microsoft_boot_intact': None}, {'microsoft_boot_intact': False},
                        {'pawora_directory_absent': None}, {'pawora_directory_absent': False}):
            with self.subTest(changes=changes):
                self.refuses('esp', replace(self.snapshot, esp=replace(self.snapshot.esp, **changes)))

    def test_esp_capacity_and_real_filesystem_free_space(self):
        esp, *rest = self.disk.partitions
        alignment = MIB // self.disk.sector_bytes
        exact_min = replace(esp, extent=replace(esp.extent, end=esp.extent.start + 300 * alignment))
        snap = with_disk(self.snapshot, partitions=(exact_min, *rest))
        at_floor = replace(snap, esp=replace(snap.esp, free_bytes=MIN_ESP_FREE_BYTES))
        self.assertFalse(plan_dual_boot(at_floor).format_esp)
        small = replace(esp, extent=replace(exact_min.extent, end=exact_min.extent.end - 1))
        self.refuses('esp_space', with_disk(self.snapshot, partitions=(small, *rest)))
        for free in (None, MIN_ESP_FREE_BYTES - 1, esp.extent.sectors * self.disk.sector_bytes):
            with self.subTest(free=free):
                self.refuses('esp_space', replace(self.snapshot, esp=replace(self.snapshot.esp, free_bytes=free)))

    def test_never_infers_unallocated_space_and_rejects_full_disk(self):
        # An obvious hole in a partition listing is not positive evidence.
        self.refuses('unallocated_space', with_disk(self.snapshot, unallocated=()))
        *rest, winre = self.disk.partitions
        full = replace(winre, extent=replace(winre.extent, end=self.disk.usable.end))
        self.refuses('unallocated_space', with_disk(self.snapshot, partitions=(*rest, full), unallocated=()))
        # Even 32 GiB reported as free inside C: is still owned by that partition.
        windows_start = self.disk.partitions[2].extent.start
        ntfs_free = Extent(windows_start, windows_start + MIN_ROOT_BYTES // self.disk.sector_bytes)
        self.refuses('unallocated_overlap', with_disk(self.snapshot, unallocated=(ntfs_free,)))

    def test_unallocated_bounds_and_ambiguity(self):
        free = self.disk.unallocated[0]
        for extent in (Extent(True, free.end), Extent(free.end, free.start),
                       Extent(free.start, self.disk.usable.end + 1),
                       Extent(self.disk.usable.start - 1, free.start), Extent(free.end, free.end)):
            with self.subTest(extent=extent):
                self.refuses('unallocated_bounds', with_disk(self.snapshot, unallocated=(extent,)))
        self.refuses('unallocated_overlap', with_disk(self.snapshot, unallocated=(free, free)))
        second = Extent(free.end + 1, self.disk.usable.end)
        self.refuses('unallocated_ambiguous', with_disk(self.snapshot, unallocated=(second, free)))

    def test_alignment_and_minimum_root_space(self):
        alignment = MIB // self.disk.sector_bytes
        start = 107000 * alignment
        exact = Extent(start, start + MIN_ROOT_BYTES // self.disk.sector_bytes)
        left = Extent(start, start + exact.sectors // 2 + 1)
        right = Extent(left.end, exact.end)
        self.assertEqual(plan_dual_boot(with_disk(self.snapshot, unallocated=(right, left))).proposed_root, exact)
        tiny = Extent(self.disk.partitions[-1].extent.end, start - 1)
        self.assertEqual(plan_dual_boot(with_disk(self.snapshot, unallocated=(tiny, exact))).proposed_root, exact)
        # This range has enough bytes before alignment, but not after.
        shifted = Extent(exact.start + 1, exact.end + 1)
        self.refuses('unallocated_space', with_disk(self.snapshot, unallocated=(tiny, shifted)))
