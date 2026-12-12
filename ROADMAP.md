# PaworaOS roadmap

[← PaworaOS](README.md) · **English** · [Русский](ROADMAP.ru.md)

CI is configured for [eight installation paths](docs/TESTING.md): both live editions, both target desktops, and BIOS/UEFI. The next milestone is to pass that matrix with new images and verify installation separately on test PCs. These are readiness criteria; code and documentation do not establish that a test passed.

| Stage | Work | Ready when |
| --- | --- | --- |
| 0 · Foundation | Two archiso editions, upstream pacman, PaworaOS identity, logo and welcome page. | Both profiles generate from a clean `releng` profile without root. Neither edition directly pulls in the other display manager. |
| 1 · Live preview | Build both ISOs on Arch. Check wallpapers, light/dark appearance and RU/EN language and keyboard settings. | Both boot in BIOS and UEFI VMs; login, network, audio, file manager and browser work. The welcome page opens offline. |
| 2 · Empty-disk installation | Test both editions in VMs and on test PCs with dedicated blank disks. Cover offline installation, optional apps, multilib, and signed helpers. The build includes `pawora-release`, `pawora-branding`, and `pawora-settings-{gnome,kde}`; verify them in newly built ISOs. | Both targets boot without the ISO and update with `pacman -Syu`. No live account, autologin or build-only hooks remain. |
| 3 · Alongside Windows | Limit the first design to UEFI/GPT, one Windows installation and known unallocated space. Preview every disk change and require confirmation. | Both systems boot after installation and updates on a test copy. Cancelling leaves the disk unchanged. |
| 4 · First release | The [signing tool and release procedure](docs/RELEASE.md), [changelog](CHANGELOG.md), and [file recovery guide](docs/RECOVERY.md) are ready. Validate the final images and sign them and the packages with the approved key. Consider Btrfs snapshots and an LTS kernel option after release. | Clean installation, dual boot, updates and documented recovery pass testing. |

## Next preview improvements

1. Check stock GNOME without Dash to Panel, the new Plymouth splash, Live bootloaders and the installed GRUB design, plus the GDM/SDDM login screens. Verify boot artwork separately on test PCs: packaged theme files do not prove correct rendering.
2. Rebuild both ISOs, pass the CI matrix, and test USB boot and first boot from disk on test PCs.
3. Check the redesigned pages together with the native Calamares screens at low resolutions. The standalone QML test already covers narrow windows, light and dark palettes, and scrolling to a focused field.
4. Verify offline installation, optional packages, and installer errors in English and Russian in the built images.

## Hardware compatibility priorities

See the [Secure Boot and ARM64 implementation and test plan](docs/PLATFORMS.md).

- **x86_64 PCs:** verify BIOS and UEFI USB boot and installation on SATA and NVMe drives. Test PCs with several disks, including an existing Windows disk separate from the PaworaOS target.
- **UEFI Secure Boot:** design a signed boot chain and test both fresh installation and updates with Secure Boot enabled. Current images do not support this.
- **ARM64:** a separate image and hardware-specific boot support are needed. Choose reference devices before promising compatibility; the x86_64 ISO cannot install natively on ARM64.

## Windows dual boot on the same disk: design constraints, not installation instructions

A [planning prototype](scripts/dualboot_plan.py) takes pre-verified evidence about one disk and Windows, rejects ambiguous input, and proposes a new partition in unallocated space without changing the existing layout. Its [tests](tests/test_dualboot_plan.py) use synthetic data. It does not read or write disks and is not connected to the installer. Reliable evidence collection, revalidation before writing, and tests on a Windows clone are still required.

- Start only after empty-disk installation is verified. Use a backed-up test VM with snapshots of **both disk and UEFI NVRAM**, a tested recovery path and the BitLocker recovery key if applicable. Do not change Secure Boot on a working computer for this preview.
- The first version must not shrink NTFS from Linux. Space must already have been freed in Windows, followed by a full shutdown. **Free space inside C:** is not unallocated disk space.
- Before writing, show the disk model and size, partition layout before and after, and exact operations. Never fall back to “erase disk.” If BitLocker, hibernation/Fast Startup, insufficient ESP space or an ambiguous layout prevents a safe decision, stop and explain why.
- Create Linux partitions only in the selected unallocated space. Reuse the EFI System Partition **without formatting**; create a separate `EFI/PaworaOS` directory and firmware entry. Preserve `EFI/Microsoft`, Windows Boot Manager, Recovery and MSR. Windows must remain bootable independently of the PaworaOS bootloader.
- Test Windows 11 UEFI/GPT with unallocated space, a full disk, a small ESP, BitLocker, hibernation, multiple disks or ESPs, and cancellation at final confirmation. Unsupported cases must stop **without writing**. On success, compare the partition changes against the plan, verify `EFI/Microsoft` checksums and boot both systems.

## Branding boundary

Brand the boot menu, artwork, system identity, welcome page, help and installer. Keep upstream tool and package names, protocols, attribution and licenses intact. PaworaOS is not an official Arch release. Reserve the project's signed repository for project-supplied packages.
