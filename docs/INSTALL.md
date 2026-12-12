# Install PaworaOS

[← PaworaOS](../README.md) · **English** · [Русский](INSTALL.ru.md)

> [!WARNING]
> This is an experimental build for x86_64 PCs and virtual machines. The installer partitions **the selected blank disk**. Other drives may remain connected, but back up important data. Installation that preserves existing partitions on the target disk is not supported yet.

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
2. Connect the bootable USB and the blank target disk. Do not connect or disconnect drives after starting the installer. If you only want to try the live desktop, do not start the installer or mount internal drives for writing.
3. Select the USB drive from the computer's boot menu. If booting it would require changing Secure Boot on a machine you rely on, use a VM instead. Testing across different hardware models is still pending.

### In a virtual machine

Create an x86_64 VM with one blank virtual disk and attach the ISO as a virtual optical disc. Choose BIOS or UEFI; for UEFI, disable Secure Boot **in the VM settings**. There is no need to pass through physical drives.

Changes made in the live session do not survive a reboot.

## 3. Install PaworaOS

1. Open **Install PaworaOS** from the applications menu; in GNOME, open **Activities** and start typing its name. Choose a language and keyboard layout. On the **Desktop and software** page, select GNOME or KDE Plasma. The running live desktop will not change.
2. To install offline, leave the optional apps unchecked and the package-name field empty. Firefox, NetworkManager, audio support, and core 32-bit libraries are already included. You can also choose `paru` **or** `yay`: the helper itself is on the ISO, but the installer does not build AUR packages.
3. On the partitioning page, select the intended blank disk and choose **Erase disk**. If prompted for a BIOS bootloader location, select the same disk. Create your user account. On the **Installation plan** page, check the disk, boot mode, desktop, and any packages to download. Review the final disk operations before confirming.
4. After installation, shut down the PC or VM, remove the USB drive or detach the ISO, and boot from the target disk. Sign in with the account you created, not the live session's `live` account.

## 4. After the first boot

Connect to the internet and run `sudo pacman -Syu` for a full system update. Do not refresh the package database with `pacman -Sy` before installing individual packages: Arch does not support partial upgrades.

If the image does not boot, check its checksum, how it was written to USB or attached to the VM, and the boot settings. If the installer rejects the disk, go back to partitioning and check that you selected the blank disk. Do not erase a drive with data you need to get past the check. If optional packages fail to download, check the connection or deselect them. If partitioning has already started, you will need a blank disk to retry.

For the full test matrix and what to include in a bug report, see the [testing guide](TESTING.md).
