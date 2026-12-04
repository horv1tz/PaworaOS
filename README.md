<p align="center"><img src="assets/pawora-os-logo.png" alt="PaworaOS logo" width="200"></p>

# PaworaOS

**English** · [Русский](README.ru.md)

[![Profile checks](https://github.com/horv1tz/PaworaOS/actions/workflows/profiles.yml/badge.svg?branch=main)](https://github.com/horv1tz/PaworaOS/actions/workflows/profiles.yml) · [ISO builds](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) · [Roadmap](ROADMAP.md)

PaworaOS is an Arch-based rolling Linux distribution for x86_64. Choose the desktop you want to **try** when you download an ISO. Choose the desktop you want to **keep** when you install. Both installation images are on either ISO, so switching your choice does not require a network connection.

> [!WARNING]
> **VM preview, not a production release.** Test only in an x86_64 virtual machine (UEFI or legacy BIOS) with **one empty virtual disk**. Do not pass through physical drives. Installing on hardware, reusing a partitioned disk and installing alongside Windows are not supported.

## Which ISO should I try?

| Live edition | Desktop when you boot the ISO | What you can install offline |
| --- | --- | --- |
| GNOME | GNOME with GDM | GNOME **or** KDE Plasma |
| KDE | KDE Plasma with SDDM | GNOME **or** KDE Plasma |

Calamares 3.4.2 presents labelled GNOME and KDE Plasma desktop previews; the running live desktop is marked. Choose what to install independently. A later review page lists the target disk, firmware mode, offline selection and online-only packages before Calamares's final partition-operation confirmation. The live session does not change.

## Try a preview

1. Open [installer ISO builds](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml). Choose a successful run with unexpired artifacts, or, if you have write access, select **Run workflow → main**.
2. Under **Artifacts**, download `paworaos-gnome-x86_64-…` or `paworaos-kde-x86_64-…`. Extract it and run `sha256sum -c *.iso.sha256` in the extracted directory. `installer-repo-…` contains packages, not a bootable image.
3. Attach the ISO to a BIOS or UEFI VM with a new virtual disk of **32 GB or more**. Start **Install PaworaOS** from the bottom panel or the applications menu. For boot settings and what to check after installation, follow the [VM test guide](docs/TESTING.md).

## What comes with it?

| | Included offline | Requires a connection |
| --- | --- | --- |
| Desktop | Selected desktop, browser, audio and NetworkManager | Updates from Arch repositories |
| Packages | `pacman`, stable `[multilib]`, 32-bit runtime libraries | Optional apps such as Steam or VLC; other packages by exact repository name |
| AUR | No helper by default, or one signed package: `paru` **or** `yay` | Fetching AUR recipes later; Calamares does not execute them |
| Artwork and boot | Ten wallpapers; a custom GRUB theme and Plymouth splash. **Orbit** is the default desktop background. | No image downloads |

PaworaOS identifies itself as `ID=paworaos` and `ID_LIKE=arch`. It uses upstream package names and Arch signatures; it is not an official Arch Linux release.

## Explore the project

- [Build from source](docs/BUILD.md) — prerequisites, signing and creating both ISOs.
- [Verify an image and test an installation](docs/TESTING.md) — artifact checks and the four live-to-installed desktop combinations.
- [Roadmap](ROADMAP.md) — release criteria and the limits of future Windows support.
- [Package lists](profiles/) · [Installer configuration](overlay/etc/calamares/) · [Wallpaper collection and credits](assets/Pawora-OS-Wallpapers/README.md)
