# Recover files when PaworaOS does not boot

[← PaworaOS](../README.md) · **English** · [Русский](RECOVERY.ru.md)

This guide applies to the default PaworaOS installation on an unencrypted ext4 partition. It does not reinstall the system or change partitions. Use the appropriate recovery procedure for BitLocker, encrypted disks, or custom layouts.

1. Start a live session from a [verified ISO](INSTALL.md). Do not open the installer or open the affected partition in the file manager, which might mount it read-write.
2. Identify the installed PaworaOS partition:

   ```bash
   lsblk -o NAME,PATH,SIZE,FSTYPE,LABEL,MOUNTPOINTS,MODEL
   ```

   Check the model, size, and filesystem type. Stop if you are unsure which partition to use. Do not select the installer USB drive or the EFI partition.
3. Mount the ext4 partition read-only, without replaying its journal. Substitute **your** path from `lsblk`; `/dev/nvme0n1p2` is only an example:

   ```bash
   sudo mkdir -p /mnt/pawora-recovery
   sudo mount -t ext4 -o ro,noload /dev/nvme0n1p2 /mnt/pawora-recovery
   findmnt /mnt/pawora-recovery
   sudo ls /mnt/pawora-recovery/home
   ```

   If mounting fails or the drive reports read errors, do not try a writable mount or filesystem repair without a backup. For a failing drive, work from a copy instead.
4. Copy the files you need from `/mnt/pawora-recovery/home/` to a separate drive. Verify the copy and unmount the source: `sudo umount /mnt/pawora-recovery`.

If the drive is healthy, check that the BIOS/UEFI mode matches what you used for installation and that PaworaOS or its drive appears in the boot menu. If it does not, include the `lsblk` output and the exact error in a bug report. This guide does not reinstall the bootloader or change firmware boot order.
