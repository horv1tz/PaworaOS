#!/usr/bin/env bash
# Read-only artifact check. Verifies the final image (not just the generated profile).
set -euo pipefail
check_tools() {
    local tool
    for tool in sha256sum xorriso unsquashfs lsinitcpio; do
        command -v "$tool" >/dev/null || {
            printf 'Missing ISO inspection tool: %s (Arch packages: coreutils libisoburn squashfs-tools mkinitcpio)\n' "$tool" >&2
            return 1
        }
    done
}
if [[ $# == 1 && $1 == --check-tools ]]; then check_tools; exit; fi
[[ $# == 2 ]] || { echo 'Usage: bash tests/check-iso.sh {gnome|kde} OUTPUT_DIR' >&2; exit 2; }
case $1 in gnome) live_shell=gnome-shell ;; kde) live_shell=plasmashell ;; *) exit 2 ;; esac
check_tools
cd -- "$2"
shopt -s nullglob
images=(paworaos-"$1"-*-x86_64.iso)
[[ ${#images[@]} == 1 ]] || { echo "Expected exactly one $1 installer ISO" >&2; exit 1; }
iso=${images[0]}
sha256sum --strict -c "$iso.sha256"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
xorriso -indev "$iso" -report_el_torito plain > "$tmp/boot.txt"
grep -Eq 'El Torito boot img.*BIOS' "$tmp/boot.txt" || { echo 'Missing legacy BIOS boot entry' >&2; exit 1; }
grep -Eq 'El Torito boot img.*UEFI' "$tmp/boot.txt" || { echo 'Missing EFI boot entry' >&2; exit 1; }
xorriso -osirrox on -indev "$iso" -extract /arch/x86_64/airootfs.sfs "$tmp/live.sfs"
xorriso -osirrox on -indev "$iso" -extract /arch/boot/x86_64/initramfs-linux.img "$tmp/initramfs"
check_splash() {
    lsinitcpio -l "$tmp/initramfs" > "$tmp/initramfs-files"
    for asset in paworaos.script logo.png background.png progress-track.png progress-indicator.png; do
        grep -Eq "(^|/)usr/share/plymouth/themes/paworaos/$asset$" "$tmp/initramfs-files" || {
            echo "Missing Plymouth asset $asset in initramfs" >&2; exit 1;
        }
    done
}
check_splash
unsquashfs -cat "$tmp/live.sfs" etc/calamares/settings.conf > "$tmp/installer.conf"
grep -Fxq 'branding: paworaos' "$tmp/installer.conf"
grep -Fq "mount, pawora@extract, machineid" "$tmp/installer.conf"
unsquashfs -cat "$tmp/live.sfs" etc/calamares/modules/pawora-extract.conf | grep -Fx "phase: extract" >/dev/null
for asset in InstallerPage.qml stylesheet.qss welcome.svg notesqml.qml review.qml show.qml; do
    unsquashfs -cat "$tmp/live.sfs" "etc/calamares/branding/paworaos/$asset" > "$tmp/branding-asset"
    [[ -s $tmp/branding-asset ]]
done
unsquashfs -ls "$tmp/live.sfs" "usr/bin/$live_shell" | grep -Fx "squashfs-root/usr/bin/$live_shell" >/dev/null
unsquashfs -ls "$tmp/live.sfs" var/lib/pacman/local > "$tmp/live-packages.txt"
if [[ $1 == gnome ]] && grep -Eq '^squashfs-root/var/lib/pacman/local/gnome-shell-extension-dash-to-panel-[0-9][^/]*/desc$' "$tmp/live-packages.txt"; then
    echo 'Dash to Panel leaked into the GNOME live image' >&2; exit 1
fi
for desktop in gnome kde; do
    case $desktop in
        gnome) shell=gnome-shell; other=plasmashell; dm=gdm ;;
        kde) shell=plasmashell; other=gnome-shell; dm=sddm ;;
    esac
    # Reuse the temporary file so verification needs space for only one target at a time.
    unsquashfs -cat "$tmp/live.sfs" "usr/share/paworaos/target-$desktop.sfs" > "$tmp/target.sfs"
    expected=$(unsquashfs -cat "$tmp/live.sfs" "usr/share/paworaos/target-$desktop.sfs.sha256")
    actual=$(sha256sum < "$tmp/target.sfs")
    [[ $expected == "${actual%% *}  target-$desktop.sfs" ]]
    icon=usr/share/icons/hicolor/256x256/apps/paworaos.png
    orbit=usr/share/wallpapers/PaworaOS-09-Dawn/contents/images/2560x1440.png
    bios=usr/lib/grub/i386-pc/modinfo.sh
    unsquashfs -cat "$tmp/target.sfs" boot/initramfs-linux.img > "$tmp/initramfs"
    check_splash
    unsquashfs -ls "$tmp/target.sfs" usr boot/grub/themes/paworaos var/lib/pacman/local > "$tmp/files.txt"
    if grep -Eq '^squashfs-root/usr/share/pacman/keyrings/paworaos(\.gpg|-trusted)$' "$tmp/files.txt"; then
        echo "Unexpected build key in $desktop target" >&2; exit 1
    fi
    for package in pawora-release pawora-branding "pawora-settings-$desktop"; do
        grep -Eq "^squashfs-root/var/lib/pacman/local/$package-[0-9][^/]*/desc$" "$tmp/files.txt" || {
            echo "Missing installed package $package in $desktop target" >&2; exit 1;
        }
    done
    case $desktop in gnome) other_settings=kde ;; kde) other_settings=gnome ;; esac
    if grep -Eq "^squashfs-root/var/lib/pacman/local/pawora-settings-$other_settings-[0-9][^/]*/desc$" "$tmp/files.txt"; then
        echo "Unexpected $other_settings settings in $desktop target" >&2; exit 1;
    fi
    if [[ $desktop == gnome ]]; then
        unsquashfs -cat "$tmp/target.sfs" usr/share/glib-2.0/schemas/99_paworaos.gschema.override > "$tmp/login-settings"
        grep -Fxq "logo='/usr/share/icons/hicolor/256x256/apps/paworaos.png'" "$tmp/login-settings"
    else
        unsquashfs -cat "$tmp/target.sfs" etc/sddm.conf.d/10-paworaos-theme.conf > "$tmp/login-settings"
        grep -Fxq 'Current=breeze' "$tmp/login-settings"
        unsquashfs -cat "$tmp/target.sfs" usr/share/sddm/themes/breeze/theme.conf.user > "$tmp/login-settings"
        grep -Fq 'background=/usr/share/wallpapers/PaworaOS-09-Dawn/' "$tmp/login-settings"
    fi
    unsquashfs -cat "$tmp/target.sfs" usr/share/paworaos/os-release > "$tmp/target-os-release"
    grep -Fxq 'ID=paworaos' "$tmp/target-os-release"
    unsquashfs -ll "$tmp/target.sfs" etc/os-release > "$tmp/target-os-release-link"
    grep -Fq 'squashfs-root/etc/os-release -> ../usr/share/paworaos/os-release' "$tmp/target-os-release-link"
    unsquashfs -cat "$tmp/target.sfs" etc/pacman.conf > "$tmp/target-pacman.conf"
    if grep -Fxq '[paworaos]' "$tmp/target-pacman.conf"; then
        echo "Build-only repository leaked into $desktop target" >&2; exit 1;
    fi
    if grep -Fxq squashfs-root/usr/local/share/applications/calamares.desktop "$tmp/files.txt"; then echo 'Live installer leaked into target' >&2; exit 1; fi
    for asset in "$icon" "$orbit" "$bios" boot/grub/themes/paworaos/{theme.txt,orbit.png,logo.png,selected_c.png,selected_n.png,selected_s.png,selected_e.png,selected_w.png,selected_nw.png,selected_ne.png,selected_sw.png,selected_se.png}; do grep -Fxq "squashfs-root/$asset" "$tmp/files.txt" || { echo "Missing $asset in $desktop target" >&2; exit 1; }; done
    grep -Fxq "squashfs-root/usr/bin/$shell" "$tmp/files.txt" || { echo "Missing $shell in $desktop target" >&2; exit 1; }
    if grep -Fxq "squashfs-root/usr/bin/$other" "$tmp/files.txt"; then echo "Unexpected $other in $desktop target" >&2; exit 1; fi
    unsquashfs -ll "$tmp/target.sfs" etc/systemd/system/display-manager.service | grep -E "display-manager\\.service -> (.*/)?${dm}\\.service$" >/dev/null
done
printf 'Verified BIOS/EFI, %s live desktop, Calamares and both offline targets in %s\n' "$1" "$iso"
