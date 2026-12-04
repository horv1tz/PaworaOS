# Verify a preview build

[← PaworaOS](../README.md) · **English** · [Русский](TESTING.ru.md)

## Inspect the artifacts

From the repository root on Linux, put one extracted ISO and its `.iso.sha256` per edition in `out/`. Run the matching command for each edition you have (`xorriso` and `unsquashfs` are required):

```bash
bash tests/check-iso.sh gnome out
bash tests/check-iso.sh kde out
```

The script checks the checksum, BIOS and EFI boot entries, the live desktop and Calamares branding. It inspects both offline filesystems, the installed GRUB theme and the custom Plymouth theme packed into the live and target initramfs images. **This does not boot the image.** A passing checksum verifies the download against its companion file; it is not a release signature.

## Automated smoke test

The ISO workflow exercises two offline paths on QEMU/KVM: **BIOS: GNOME → KDE Plasma** and **UEFI: KDE Plasma → GNOME**. Each uses a fresh virtual disk and no network adapter. After Calamares finishes, QEMU starts again without the ISO. The `vm-*` artifacts contain screenshots, including the last screen if automation fails. The other combinations still need the manual matrix below.

## Boot and install offline

1. Run the matrix once with legacy BIOS (e.g. SeaBIOS) and once with UEFI (e.g. OVMF, Secure Boot off **in the VM only**). Use the same firmware for installation and first boot. Give the disposable VM exactly one blank virtual disk (32 GB or more), and no physical disks passed through. Start a fresh disk for each run.
2. Boot the ISO. Check the `live` session, welcome page, wallpaper picker, browser, audio and `nmcli device status`. Start **Install PaworaOS** from the bottom panel without opening the overview or menu. Check the labelled desktop preview cards and the installation review at the VM’s native resolution.
3. Disconnect the virtual network. Leave optional apps unchecked and select no AUR helper. On the desktop cards, check the default, then test all four choices below. Complete the installation, detach the ISO and boot from disk.

| Live ISO | Target desktop | Expected login manager |
| --- | --- | --- |
| GNOME | GNOME (default) | GDM |
| GNOME | KDE Plasma | SDDM |
| KDE | KDE Plasma (default) | SDDM |
| KDE | GNOME | GDM |

Log in as the user you created and run:

```bash
grep -E '^(ID|ID_LIKE)=' /etc/os-release
printf '%s\n' "$XDG_CURRENT_DESKTOP"
readlink /etc/systemd/system/display-manager.service
pacman-conf --repo-list
pacman -Q lib32-glibc lib32-gcc-libs lib32-mesa
getent passwd live
```

Expect `ID=paworaos`, `ID_LIKE=arch`, the selected desktop and login manager, and `multilib` in the repository list. The last command should find **no** live user. Autologin should be off and the installer should no longer be pinned. In `lsblk -o NAME,PTTYPE,FSTYPE,MOUNTPOINTS`, expect `dos` (MBR) on BIOS, or `gpt` with an ESP mounted at `/boot/efi` on UEFI. Reconnect the network and test a full `sudo pacman -Syu`, then reboot.

## Exercise installer choices and refusals

- **Offline helpers:** on fresh disks choose `paru`, then `yay`. Use `pacman -Q` to confirm that only the selected helper is installed.
- **Online apps:** with networking enabled, select VLC and enter `keepassxc` by name. Check `pacman -Q vlc keepassxc` after reboot.
- **Refusal before writing:** try an unknown package, `--config` as a package name, extras without a connection, and a pre-partitioned virtual disk. Repeat for both ISOs. Compare the partition table against the pre-test snapshot; do not use a real Windows disk.

For a useful bug report, include the edition, workflow run or commit, target desktop, network state, VM firmware and the first failing step. Distinguish an ISO inspection failure from an installer or first-boot failure.
