# PaworaOS changelog

## Rolling snapshots

- Use the Dawn artwork, with ten pixel-art wallpapers and eight Plasma color schemes.
- Check the installed system before and after a full online update and cold boot.
- Add read-only desktop checks for test PCs. Keep ISO builds manual and identify them by UTC build time.

- Added a candidate-specific acceptance record for ten VM scenarios and physical USB tests of both editions.
- Reuse downloaded packages during setup, estimate space for optional software, and reject invalid build dates and package names.

- Restyled the Calamares sidebar, navigation, welcome screen, desktop selection, installation plan, and slideshow. The custom pages adapt to light and dark palettes and small windows.
- Removed Dash to Panel from GNOME Live in favor of the stock Activities overview, and refreshed the PaworaOS Plymouth splash and GRUB menu with shared Orbit artwork and a clear selection style.
- Applied the Orbit theme to the actual Live GRUB and Syslinux boot menus and added supported GDM logo and SDDM Breeze background configuration. Native systemd-boot text menus remain unchanged.
- Added separate target disk selection for clean installation with other drives connected. The preflight rejects a partitioning plan that targets a different disk or a target that already has partitions.
- Expanded the CI matrix to both firmware modes and all live-to-installed desktop paths. UEFI tests use virtual USB storage and check a second disk for modifications. Local tests can use QEMU software emulation when KVM is unavailable.
- Added first-party Arch package recipes for release identity, branding, GNOME settings, and KDE settings, and wired them into clean target builds.
- Added a Windows dual-boot planning prototype with synthetic fixtures. It does not probe disks or enable dual boot in the installer.
- Added release checksum signing and verification tools and release and file-recovery documentation. Verification pins the full release-key fingerprint and rejects key bundles containing additional keys.

These changes are in development. A signed stable release, Secure Boot, ARM64 images, and Windows dual boot on the same disk are not available yet.
