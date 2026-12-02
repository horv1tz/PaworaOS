#!/usr/bin/env bash
# Read-only artifact check. Verifies the final image (not just the generated profile).
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: bash tests/check-iso.sh {gnome|kde} OUTPUT_DIR' >&2; exit 2; }
case $1 in gnome) live_shell=gnome-shell ;; kde) live_shell=plasmashell ;; *) exit 2 ;; esac
cd -- "$2"
shopt -s nullglob
images=(paworaos-"$1"-*-x86_64.iso)
[[ ${#images[@]} == 1 ]] || { echo "Expected exactly one $1 installer ISO" >&2; exit 1; }
iso=${images[0]}
sha256sum --strict -c "$iso.sha256"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
xorriso -indev "$iso" -report_el_torito plain > "$tmp/boot.txt"
grep -Eq 'El Torito boot img.*UEFI' "$tmp/boot.txt" || { echo 'Missing EFI boot entry' >&2; exit 1; }
xorriso -osirrox on -indev "$iso" -extract /arch/x86_64/airootfs.sfs "$tmp/live.sfs"
unsquashfs -cat "$tmp/live.sfs" etc/calamares/settings.conf > "$tmp/installer.conf"
grep -Fxq 'branding: paworaos' "$tmp/installer.conf"
unsquashfs -ls "$tmp/live.sfs" "usr/bin/$live_shell" | grep -Fx "squashfs-root/usr/bin/$live_shell" >/dev/null
for desktop in gnome kde; do
    case $desktop in
        gnome) shell=gnome-shell; other=plasmashell; dm=gdm ;;
        kde) shell=plasmashell; other=gnome-shell; dm=sddm ;;
    esac
    # Reuse the temporary file so verification needs space for only one target at a time.
    unsquashfs -cat "$tmp/live.sfs" "usr/share/paworaos/target-$desktop.sfs" > "$tmp/target.sfs"
    unsquashfs -ls "$tmp/target.sfs" usr/bin > "$tmp/files.txt"
    grep -Fxq "squashfs-root/usr/bin/$shell" "$tmp/files.txt" || { echo "Missing $shell in $desktop target" >&2; exit 1; }
    if grep -Fxq "squashfs-root/usr/bin/$other" "$tmp/files.txt"; then echo "Unexpected $other in $desktop target" >&2; exit 1; fi
    unsquashfs -ll "$tmp/target.sfs" etc/systemd/system/display-manager.service | grep -E "display-manager\\.service -> (.*/)?${dm}\\.service$" >/dev/null
done
printf 'Verified EFI, %s live desktop, Calamares and both offline targets in %s\n' "$1" "$iso"
