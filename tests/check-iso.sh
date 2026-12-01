#!/usr/bin/env bash
# Read-only artifact check. Verifies the final image (not just the generated profile).
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: bash tests/check-iso.sh {gnome|kde} OUTPUT_DIR' >&2; exit 2; }
case $1 in gnome) desktop=gnome-shell ;; kde) desktop=plasmashell ;; *) exit 2 ;; esac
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
unsquashfs -cat "$tmp/live.sfs" usr/share/paworaos/target.sfs > "$tmp/target.sfs"
# Check that the *offline install payload* actually contains the selected desktop.
unsquashfs -ls "$tmp/target.sfs" "usr/bin/$desktop" > "$tmp/files.txt"
grep -Fxq "squashfs-root/usr/bin/$desktop" "$tmp/files.txt" || { echo "Missing $desktop in target.sfs" >&2; exit 1; }
printf 'Verified EFI boot entry, Calamares config and %s offline payload in %s\n' "$desktop" "$iso"
