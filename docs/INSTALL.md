# Install PaworaOS

[← PaworaOS](../README.md) · **English** · [Русский](INSTALL.ru.md)

> [!WARNING]
> Experimental x86_64 installation. Back up your files to another device and verify the backup before partitioning. Older blank-disk-only images require a new ISO to use these modes.

## 1. Download and verify the ISO

1. Open [ISO builds in GitHub Actions](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml). Choose a successful run with files still listed under **Artifacts**. Artifacts expire after seven days; the workflow does not automatically publish a **Release**. Sign in to GitHub to download them.
2. Download `paworaos-gnome-x86_64-…` to start in GNOME or `paworaos-kde-x86_64-…` to start in KDE Plasma. You can install **either GNOME or KDE Plasma** offline from either image. The `installer-repo-…` archive contains packages, not a bootable image.
3. Extract the archive. It should contain an `.iso` and a matching `.iso.sha256` file. On Linux, run this in the directory containing those files:

   ```bash
   sha256sum -c ./*.iso.sha256
   ```

   On Windows, run `Get-FileHash -Algorithm SHA256 .\image-name.iso` in PowerShell, replacing `image-name.iso` with the actual name. Compare `Hash` with the checksum on the first line of the `.iso.sha256` file (ignore letter case and the filename). If they differ, do not boot the image; download it again. A matching checksum verifies the download against the companion file, not a release signature.

## 2. Boot the installer image

Use a target disk of **at least 32 GB** and at least **2 GB of RAM**. The image boots in **UEFI** without Secure Boot or in **legacy BIOS** mode. Keep the same firmware mode for installation and first boot.

The minimum target size is 25 GiB. If you select additional packages, the installer checks for conflicts using a temporary copy of the selected desktop’s package database. This may require extra downloads and temporary storage in the live session.

### On a PC

1. Write the ISO to a spare USB drive as a disk image instead of copying it as a file. For example, use **Restore Disk Image** in GNOME Disks on Linux or Rufus in **DD** mode on Windows. Writing the image erases the USB drive, so double-check which drive you selected.
2. Attach the USB and target drive before starting Calamares. Do not reconnect drives during installation.
3. Select the USB drive from the computer's boot menu. If booting it would require changing Secure Boot on a machine you rely on, use a VM instead. Testing across different hardware models is still pending.

### In a virtual machine

Create an x86_64 VM with one blank virtual disk and attach the ISO as a virtual optical disc. Choose BIOS or UEFI; for UEFI, disable Secure Boot **in the VM settings**. There is no need to pass through physical drives.

Changes made in the live session do not survive a reboot.

## 3. Install PaworaOS

1. Open **Install PaworaOS** from the applications menu; in GNOME, open **Activities** and start typing its name. Choose a language and keyboard layout. On the **Desktop and software** page, select GNOME or KDE Plasma. The running live desktop will not change.
2. To install offline, leave the optional apps unchecked and the package-name field empty. Firefox, NetworkManager, audio support, and core 32-bit libraries are already included. You can also choose `paru` **or** `yay`: the helper itself is on the ISO, but the installer does not build AUR packages.
3. Check the drive model and capacity, choose a [partitioning method](#partitioning) and create your account. Verify the device path, mode and every pending deletion and format operation. Go back or cancel if the plan affects files you want to keep.
4. After installation, shut down the PC or VM, remove the USB drive or detach the ISO, and boot from the target disk. Sign in with the account you created, not the live session's `live` account.

## 4. After the first boot

Connect to the internet and run `sudo pacman -Syu` for a full system update. Do not refresh the package database with `pacman -Sy` before installing individual packages: Arch does not support partial upgrades.

If setup stops, check for mounted partitions and active swap. Restart Calamares after layout changes. Inspect the actual partition table before retrying a failed write.

## Partitioning

| Goal | Choice | Effect |
|---|---|---|
| Start over on any suitable drive | Erase disk | Deletes **all** partitions on that disk, including Windows, recovery and EFI partitions. |
| Reinstall in one partition | Replace a partition | Recreates the selected partition. All files there, including a home directory on that partition, are lost. |
| Use unallocated space | Replace a partition on the free range where available, or Manual partitioning | Free space within a filesystem is different from unallocated disk space. |
| Shrink a supported partition | Install alongside | Check both resulting sizes. Power loss during resizing can cause data loss. |
| Choose mount points | Manual partitioning | Create or format `/` as ext4, XFS or Btrfs. To keep a separate `/home`, mount it **without formatting**. |

Use one drive of at least 25 GiB with at least 24 GiB for root. Extra packages can require more. Allow 40 GiB or more where possible. Separate home, newly formatted boot, swap and EFI mounts are supported. Multi-disk plans, active stacked volumes and encrypted root are outside this scope.

**UEFI.** For replacement or alongside, use a suitable existing ESP on the target disk. In manual mode mount the existing FAT32 ESP (minimum 96 MiB) at `/boot/efi` without formatting. Check remaining free space. If missing, create a 512 MiB FAT32 ESP with the ESP flag. For BIOS install GRUB to the same whole disk. BIOS on GPT needs a `bios_grub` partition.

**Keeping Windows.** Save the BitLocker recovery key, disable Fast Startup, shrink the volume in Windows and shut Windows down completely. Boot in the same firmware mode and use only unallocated space. Leave MSR, recovery, Windows and the existing ESP unformatted. Check both boot entries from firmware. Real Windows and BitLocker coexistence remains unverified.

For the full test matrix and what to include in a bug report, see the [testing guide](TESTING.md).
