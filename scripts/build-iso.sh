#!/usr/bin/env bash
# Run in a disposable, trusted Arch build VM on a native Linux filesystem.
set -euo pipefail
[[ $EUID == 0 && $# == 1 && ( $1 == kde || $1 == gnome ) ]] || { echo 'Usage (root): bash scripts/build-iso.sh {gnome|kde}' >&2; exit 2; }
edition=$1
repo=$(cd "$(dirname "$0")/.." && pwd)
PAWORA_REPO=$(realpath -e "${PAWORA_REPO:-$repo/build/installer-repo}")
export PAWORA_REPO
source "$repo/scripts/iso-helpers.sh"
version=$(iso_version_for "$PAWORA_REPO")
for f in paworaos.db paworaos.db.sig paworaos.gpg paworaos-trusted; do [[ -s $PAWORA_REPO/$f ]] || { echo "Missing $f in PAWORA_REPO" >&2; exit 1; }; done
# Check the repository signature before building; pacstrap also requires trust.
pacman-key --verify "$PAWORA_REPO/paworaos.db.sig" "$PAWORA_REPO/paworaos.db"
mkdir -p "$repo/build" "$repo/out"; run=$(mktemp -d "$repo/build/$edition.XXXXXX"); chmod 755 "$run"
bash "$repo/scripts/prepare-profile.sh" "$edition" "$run/profile"
printf '\niso_version="%s"\n' "$version" >> "$run/profile/profiledef.sh"
live=$run/profile/airootfs; data=$live/usr/share/paworaos
mkdir -p "$data/helpers" "$live/usr/share/pacman/keyrings"
cp "$PAWORA_REPO"/paworaos{.gpg,-trusted} "$live/usr/share/pacman/keyrings/"
for name in paru yay; do
    files=("$PAWORA_REPO"/"$name"-[0-9]*.pkg.tar.zst)
    [[ ${#files[@]} == 1 && $(pacman -Qqp "${files[0]}") == "$name" ]]
    gpgv --keyring "$PAWORA_REPO/paworaos.gpg" "${files[0]}.sig" "${files[0]}"
    cp "${files[0]}" "$data/helpers/$name.pkg.tar.zst"; cp "${files[0]}.sig" "$data/helpers/$name.pkg.tar.zst.sig"
done
# The local repo is only reachable on the builder; never ship its file:// URL.
cp "$live/etc/pacman.conf" "$run/target-pacman.conf"
printf '\n[paworaos]\nSigLevel = Required DatabaseRequired\nServer = file://%s\n' "$PAWORA_REPO" >> "$run/target-pacman.conf"
# Both ISOs offer both clean targets. Only the live profile above uses $edition.
for desktop in gnome kde; do
    target=$run/target-$desktop
    mkdir "$target"
    target_package_list "$repo/profiles" "$desktop" > "$run/$desktop.list"
    mapfile -t packages < "$run/$desktop.list"
    # Install first-party files in the pacstrap transaction so GLib and hicolor
    # see them when refreshing their caches. Pacstrap verifies with the trusted
    # builder keyring; -K initializes a separate keyring inside the target.
    pacstrap -K -c -C "$run/target-pacman.conf" "$target" "${packages[@]}" \
        paworaos/pawora-release paworaos/pawora-branding "paworaos/pawora-settings-$desktop"
    grep -Fxq 'ID=paworaos' "$target/etc/os-release"
    install -m 644 "$live/etc/pacman.conf" "$target/etc/pacman.conf"
    cp "$live/usr/share/pacman/keyrings/"paworaos* "$target/usr/share/pacman/keyrings/"
    dm=gdm; [[ $desktop != kde ]] || dm=sddm
    systemctl --root="$target" enable NetworkManager.service systemd-resolved.service "$dm.service"
    systemctl --root="$target" set-default graphical.target
    cat >> "$target/etc/default/grub" <<'GRUB'

GRUB_DISTRIBUTOR="PaworaOS"
GRUB_THEME="/boot/grub/themes/paworaos/theme.txt"
GRUB_TERMINAL_OUTPUT="gfxterm"
GRUB_TIMEOUT_STYLE="menu"
GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} quiet splash"
GRUB
    # Plymouth owns its config; select the packaged theme before regenerating
    # the initramfs. Fail rather than shipping a splash that cannot load at boot.
    arch-chroot "$target" plymouth-set-default-theme paworaos
    [[ $(arch-chroot "$target" plymouth-set-default-theme) == paworaos ]]
    arch-chroot "$target" mkinitcpio -P
    # Do not ship host-specific state or the private local pacman signing key.
    if findmnt -rn -o TARGET | grep -F -- "$target/" >/dev/null; then echo 'Target still has mounts; refusing to package it.' >&2; exit 1; fi
    rm -rf "$target/etc/pacman.d/gnupg"; rm -f "$target/var/lib/systemd/random-seed"; : > "$target/etc/machine-id"
    rm -f "$target/var/lib/pacman/sync/paworaos.db"{,.sig}
    find "$target/var/cache/pacman/pkg" -type f -delete
    mksquashfs "$target" "$data/target-$desktop.sfs" -noappend -comp zstd
    (cd "$data" && sha256sum "target-$desktop.sfs" > "target-$desktop.sfs.sha256")
    if [[ ${PAWORA_COMPACT_BUILD:-0} == 1 ]]; then rm -rf --one-file-system -- "$target"; fi
done
iso_args=(-v)
if [[ ${PAWORA_COMPACT_BUILD:-0} == 1 ]]; then iso_args+=(-r); fi
mkarchiso "${iso_args[@]}" -w "$run/iso-work" -o "$run/out" "$run/profile"
# Publish without overwriting an earlier build, even with concurrent writers.
for image in "$run/out/"*.iso; do
    publish_image "$image" "$repo/out"
done
