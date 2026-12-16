# PaworaOS

**English** · [Русский](README.ru.md)

Pawora OS is an experimental rolling distribution based on Arch Linux for x86_64. Installation images carry a UTC build timestamp. Update an existing installation with `sudo pacman -Syu`. A new ISO does not require a reinstall.

Arch repositories deliver Arch package updates. There is no public update channel for `pawora-*` packages yet. An older installation may lack artwork changes found on a newer image.

There are two installer images: **GNOME** and **KDE**. The name tells you which desktop starts when you boot the ISO. Both images include both desktops, so you can choose either one in Calamares. Optional apps and updates require an internet connection.

> [!WARNING]
> **Back up your data before installing.** Choose full-disk erase, partition replacement, installation alongside a resizable partition or manual partitioning. Review the [disk requirements](docs/INSTALL.md#partitioning) before confirming. The available choices depend on your firmware and disk layout.

## Try PaworaOS

Open the [ISO builds in GitHub Actions](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) and pick the desktop you want to start with. The [installation guide](docs/INSTALL.md) shows which file to download, how to check it, and how to boot from USB on a PC or from the ISO in a virtual machine.

## Documentation

| To… | Read |
| --- | --- |
| Try PaworaOS and install it on a PC or in a VM | [Installation guide](docs/INSTALL.md) |
| Build an ISO locally or in CI | [Build from source](docs/BUILD.md) |
| Check the ISO, installer, and first boot | [Test a preview build](docs/TESTING.md) |
| Sign or verify installation images | [ISO checks](docs/RELEASE.md) |
| Copy files from a system that will not boot | [File recovery](docs/RECOVERY.md) |
| See what is planned next | [Roadmap](ROADMAP.md) |

PaworaOS is an independent project, not an official Arch Linux release. [Wallpapers, credits, and licenses](assets/Pawora-OS-Wallpapers/README.md).
