# Verify a preview build

[← PaworaOS](../README.md) · **English** · [Русский](TESTING.ru.md)

For download links and setup on a PC or in a VM, see the [installation guide](INSTALL.md).

## Inspect the artifacts

From the repository root on Linux, put one extracted ISO and its `.iso.sha256` per edition in `out/`. Run the matching command for each edition you have. It requires `xorriso`, `unsquashfs`, and `lsinitcpio` (the Arch packages are `libisoburn`, `squashfs-tools`, and `mkinitcpio`):

```bash
bash tests/check-iso.sh gnome out
bash tests/check-iso.sh kde out
```

The script checks the checksum, BIOS and EFI boot entries, the live desktop and Calamares branding. It inspects both offline filesystems, the installed GRUB theme and the custom Plymouth theme packed into the live and target initramfs images. **This does not boot the image.** A passing checksum verifies the download against its companion file; it is not a release signature.

## Automated smoke test

The ISO workflow runs eight offline paths on QEMU/KVM: it tests both target desktops for each firmware mode (**BIOS** or **UEFI**) and live edition (**GNOME** or **KDE**). BIOS boots from a virtual CD; UEFI boots from virtual USB storage. Each test uses a blank target disk and no networking. UEFI tests also check the SHA-256 of a second, partitioned disk. QEMU then starts again with only the target disk. The `vm-*` artifacts contain screenshots, including the last screen if automation fails.

Run `PAWORA_VM_INTEGRATION=1 python3 tests/test_vm_install.py` to check BIOS and UEFI media handling without an ISO or KVM. Set `PAWORA_OVMF_DIR` and `PAWORA_QEMU_DATA` for custom firmware paths. Each test creates a fresh `run-*` subdirectory. Two additional UEFI jobs use `--online` to install VLC over NAT and verify it after reboot without a NIC.

For a local run on Linux with QEMU, OVMF, Tesseract (English), Pillow, and KVM access:

```bash
python tests/vm-install.py kde out/paworaos-kde-*-x86_64.iso evidence --firmware uefi --target gnome
```

If KVM is unavailable (for example in WSL), add `--accel tcg` to use slower software emulation. Run the test in Linux or WSL, not with native Windows Python. Use a short path on the Linux filesystem for the test disks and socket, such as `TMPDIR=/tmp`.

To check the QEMU harness without a PaworaOS ISO, run `PAWORA_VM_INTEGRATION=1 python -m unittest discover -s tests -p test_vm_install.py`. It uses fixture media and does not check whether the OS boots. For Windows, see the [WSL guide](LOCAL-VM.md).

To check the custom QML pages without an ISO, install `PySide6-Essentials==6.8.3` and `pillow` in a Python environment, then run:

```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python tests/check-installer-ui.py --screenshots evidence/ui
```

The UI test covers wide and narrow windows, English and Russian, and light and dark palettes with fixture data. It does not replace testing a real installation.

## Boot and install offline

1. Run the matrix once with legacy BIOS (e.g. SeaBIOS) and once with UEFI (e.g. OVMF, Secure Boot off **in the VM only**). Use the same firmware for installation and first boot. Give the disposable VM exactly one blank virtual disk (32 GB or more), and no physical disks passed through. Start a fresh disk for each run.
2. Boot the ISO. Check the actual Live GRUB or Syslinux menu and Plymouth splash, the `live` session, welcome page, wallpaper picker, browser, audio and `nmcli device status`. Start **Install PaworaOS** from the applications menu (through **Activities** in GNOME). Check the labelled desktop preview cards and the installation review at the VM’s native resolution.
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

Expect `ID=paworaos`, `ID_LIKE=arch`, the selected desktop and login manager, and `multilib` in the repository list. The PaworaOS GRUB and Plymouth themes should appear when booting from disk, with the GDM logo or SDDM Orbit background on the login screen. The last command should find **no** live user. Autologin should be off and the installer should no longer be pinned. In `lsblk -o NAME,PTTYPE,FSTYPE,MOUNTPOINTS`, expect `dos` (MBR) on BIOS, or `gpt` with an ESP mounted at `/boot/efi` on UEFI. Reconnect the network and test a full `sudo pacman -Syu`, then reboot.

## Exercise installer choices and refusals

- **Offline helpers:** on fresh disks choose `paru`, then `yay`. Use `pacman -Q` to confirm that only the selected helper is installed.
- **Online apps:** with networking enabled, select VLC and enter `keepassxc` by name. Check `pacman -Q vlc keepassxc` after reboot.
- **Multiple disks:** attach a partitioned and a blank virtual disk to a test VM. Select the blank disk and complete the install. Compare the other disk image's checksum before and after. Repeat with a fresh blank disk but select the partitioned one: the installer should refuse before writing. Check both BIOS and UEFI.
- **Refusal before writing:** try an unknown package, `--config` as a package name, extras without a connection, and a pre-partitioned virtual disk. Repeat for both ISOs. Compare the partition table against the pre-test snapshot; do not use a real Windows disk.

## Additional checks on a PC

Use a test PC with one blank disk and a bootable USB prepared as described in the [installation guide](INSTALL.md). Check the live session, graphics, audio, and networking. Before installing, verify that the Calamares summary shows the model and size of the intended disk, not the USB drive. Install offline, remove the USB drive, and check that the PC boots from disk and signs in to the selected desktop. Test refusals for partitioned disks in a VM, not on drives with real data.

In a bug report, include the edition, workflow run or commit, target desktop, network state, firmware mode, and first failing step. Include the PC model and how you wrote the USB image, or the hypervisor if you used a VM. Distinguish an ISO inspection failure from an installer or first-boot failure. Include the exact error message or a screenshot.

### Retesting the same images

After a test harness fix, dispatch Build PaworaOS installer ISOs on the same branch with the previous manual build ID in `iso_run`. Both ISO artifacts must still be available. Record the original build commit and the separate test run. Leave the field empty to build fresh images whenever image inputs change.


## Rolling update checks

Two additional UEFI runs with `--online` install VLC on GNOME and KDE. After login each disposable VM runs `sudo pacman -Syu --noconfirm`, checks the database with `pacman -Dk`, powers off and boots without networking or installation media. Compare `first-boot.png`, `update.png` and `after-update.png`. A no-op upgrade only tests the update path. Check graphical login and devices separately.

On a test PC run `bash scripts/check-installed.sh kde` or `bash scripts/check-installed.sh gnome` from the checkout for the installed desktop. Repeat after a full update and reboot. The script runs offline without sudo and makes no changes. Exit codes are 0 for success, 1 for deviations from a fresh install and 2 for invalid arguments. Save both outputs for comparison. Check audio, display and connectivity manually.

For the two extra offline UEFI helper checks, set `iso_run` to a completed build on the same branch and enable `helpers_only` in GitHub Actions. GNOME tests `paru` and KDE tests `yay`. Locally, append `--helper paru` or `--helper yay` to the `vm-install.py` command. These checks require images with isolated build key trust.
