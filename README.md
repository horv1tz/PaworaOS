# PaworaOS

**English** · [Русский](README.ru.md)

PaworaOS is an experimental Arch Linux–based distribution for x86_64. It offers an offline graphical installation of GNOME or KDE Plasma and uses `pacman` and the Arch Linux repositories for updates.

There are two installer images: **GNOME** and **KDE**. The name tells you which desktop starts when you boot the ISO. Both images include both desktops, so you can choose either one in Calamares. Optional apps and updates require an internet connection.

> [!WARNING]
> **PaworaOS can be installed on a PC or in a virtual machine.** This is a preview. The installer requires a blank target disk, but other drives can remain connected. Installation alongside another OS on the same disk is not supported yet.

## Try PaworaOS

Open the [ISO builds in GitHub Actions](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) and pick the desktop you want to start with. The [installation guide](docs/INSTALL.md) shows which file to download, how to check it, and how to boot from USB on a PC or from the ISO in a virtual machine.

## Documentation

| To… | Read |
| --- | --- |
| Try PaworaOS and install it on a PC or in a VM | [Installation guide](docs/INSTALL.md) |
| Build an ISO locally or in CI | [Build from source](docs/BUILD.md) |
| Check the ISO, installer, and first boot | [Test a preview build](docs/TESTING.md) |
| Prepare or verify a signed release | [Release guide](docs/RELEASE.md) |
| Copy files from a system that will not boot | [File recovery](docs/RECOVERY.md) |
| See what is planned next | [Roadmap](ROADMAP.md) |

PaworaOS is an independent project, not an official Arch Linux release. [Wallpapers, credits, and licenses](assets/Pawora-OS-Wallpapers/README.md).
