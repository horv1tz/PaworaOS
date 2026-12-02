# PaworaOS roadmap

[← PaworaOS](README.md) · **English** · [Русский](ROADMAP.ru.md)

The next milestone is to pass [all four installation paths in both BIOS and UEFI VMs](docs/TESTING.md). The gates below describe what must be demonstrated, not features already certified for release.

| Stage | Work | Ready when |
| --- | --- | --- |
| 0 · Foundation | Two archiso editions, upstream pacman, PaworaOS identity, logo and welcome page. | Both profiles generate from a clean `releng` profile without root. Neither edition directly pulls in the other display manager. |
| 1 · Live preview | Build both ISOs on Arch. Check wallpapers, light/dark appearance and RU/EN language and keyboard settings. | Both boot in BIOS and UEFI VMs; login, network, audio, file manager and browser work. The welcome page opens offline. |
| 2 · Empty-disk installation | Exercise offline Calamares installs, optional apps, multilib and signed helpers. Package `pawora-release`, `pawora-branding` and `pawora-settings-{gnome,kde}`. | Both targets boot without the ISO and update with `pacman -Syu`. No live account, autologin or build-only hooks remain. |
| 3 · Alongside Windows | Limit the first design to UEFI/GPT, one Windows installation and known unallocated space. Preview every disk change and require confirmation. | Both systems boot after installation and updates on a test copy. Cancelling leaves the disk unchanged. |
| 4 · First release | Sign images and packages; publish SHA-256 files, release notes and recovery instructions. Consider pre-update Btrfs snapshots and an LTS kernel option afterwards. | Clean installation, dual boot, updates and documented recovery pass testing. |

## Next preview improvements

1. Automate the boot and first-reboot tests with SeaBIOS and OVMF. Save screenshots of the live panel and installer with each run.
2. Add a read-only preflight card **before confirmation** showing firmware mode, target disk size and the chosen desktop. Flag online-only options when the VM is offline.
3. Translate the custom installer pages and errors into English and Russian; test keyboard navigation and a small display in each language.

## Windows dual boot: design constraints, not installation instructions

- Start only after the empty-disk VM gate. Use a backed-up test VM with snapshots of **both disk and UEFI NVRAM**, a tested recovery path and the BitLocker recovery key if applicable. Do not change Secure Boot on a working computer for this preview.
- The first version must not shrink NTFS from Linux. Space must already have been freed in Windows, followed by a full shutdown. **Free space inside C:** is not unallocated disk space.
- Before writing, show the disk model and size, partition layout before and after, and exact operations. Never fall back to “erase disk.” If BitLocker, hibernation/Fast Startup, insufficient ESP space or an ambiguous layout prevents a safe decision, stop and explain why.
- Create Linux partitions only in the selected unallocated space. Reuse the EFI System Partition **without formatting**; create a separate `EFI/PaworaOS` directory and firmware entry. Preserve `EFI/Microsoft`, Windows Boot Manager, Recovery and MSR. Windows must remain bootable independently of the PaworaOS bootloader.
- Test Windows 11 UEFI/GPT with unallocated space, a full disk, a small ESP, BitLocker, hibernation, multiple disks or ESPs, and cancellation at final confirmation. Unsupported cases must stop **without writing**. On success, compare the partition changes against the plan, verify `EFI/Microsoft` checksums and boot both systems.

## Branding boundary

Brand the boot menu, artwork, system identity, welcome page, help and installer. Keep upstream tool and package names, protocols, attribution and licenses intact. PaworaOS is not an official Arch release. Reserve the project's signed repository for project-supplied packages.
