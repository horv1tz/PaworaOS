#!/usr/bin/env bash
# Generate a disposable archiso profile. Never modify the installed releng tree.
set -euo pipefail
export LC_ALL=C
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
usage() { echo "Usage: bash scripts/prepare-profile.sh {gnome|kde} NEW_DIRECTORY" >&2; exit 2; }
[[ $# == 2 ]] || usage
case $1 in gnome|kde) edition=$1 ;; *) usage ;; esac
base=${ARCHISO_RELENG:-/usr/share/archiso/configs/releng}
[[ -f $base/profiledef.sh && -f $base/packages.x86_64 && -f $base/airootfs/etc/shadow ]] || { echo "Missing archiso releng profile: $base" >&2; exit 1; }
base=$(realpath -- "$base")
out=$(realpath -m -- "$2")
[[ -n $2 && $out != "$base" && $out != "$base/"* ]] || usage
mkdir -p -- "$(dirname -- "$out")"
# mkdir without -p: a previous or partial build must never be reused.
mkdir -- "$out"
cp -a -- "$base/." "$out/"
root=$out/airootfs
cp -a -- "$repo/overlay/." "$root/"
# Session defaults here must never be copied into an offline target.
cp -a -- "$repo/live-files/$edition/." "$root/"

# Archiso's transaction config is separate from the live/target pacman config.
if ! grep -Fxq '[multilib]' "$out/pacman.conf"; then
    printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> "$out/pacman.conf"
fi
local_repo=$(realpath -m -- "${PAWORA_REPO:-$repo/build/installer-repo}")
printf '\n[paworaos]\nSigLevel = Required DatabaseRequired\nServer = file://%s\n' "$local_repo" >> "$out/pacman.conf"
cp "$root/etc/pacman.conf" "$root/usr/share/paworaos/pacman.conf"
branding=$root/etc/calamares/branding/paworaos
python3 "$repo/scripts/install-artwork.py" "$root" "$edition" --live-profile "$out"
python3 "$repo/scripts/generate-desktop-previews.py" "$branding"
cp "$root/usr/share/icons/hicolor/256x256/apps/paworaos.png" "$branding/"
printf 'var liveDesktop = "%s";\n' "$edition" > "$branding/LiveDefaults.js"
printf '\nfile_permissions["/usr/local/lib/pawora-launch"]="0:0:755"\n' >> "$out/profiledef.sh"

# A private checkout can have 0700 directories and 0600 desktop files.
for dir in usr usr/local usr/local/share usr/local/share/applications; do
    chmod 755 "$root/$dir"
done
chmod 644 "$root/usr/local/share/applications/calamares.desktop"

# Keep upstream boot hooks, archiso parameters, and file permissions intact.
printf '\niso_name="paworaos-%s"\niso_label="PAWORA_%s"\niso_publisher="PaworaOS Project"\niso_application="PaworaOS %s Live"\n' \
    "$edition" "${edition^^}" "${edition^^}" >> "$out/profiledef.sh"
for dir in efiboot syslinux grub; do
    [[ -d $out/$dir ]] || continue
    find "$out/$dir" -type f \( -name '*.conf' -o -name '*.cfg' \) -exec sed -i \
        -e "s/Arch Linux install medium/PaworaOS ${edition^^} Live/g" \
        -e 's/^MENU TITLE Arch Linux$/MENU TITLE PaworaOS/' \
        -e '/accessibility=/! s/archisobasedir=/quiet splash archisobasedir=/' \
        -e 's/It allows you to install Arch Linux or perform system maintenance./Try the PaworaOS desktop without installing./' \
        -e 's/It allows you to install Arch Linux or perform system maintenance with speech feedback./Try the PaworaOS desktop with speech feedback./' {} +
done
# Use the real PaworaOS theme in Live GRUB and the generated VESA background
# in Syslinux. systemd-boot intentionally keeps its native text interface.
if [[ -f $out/grub/grub.cfg ]]; then
    printf '\nset theme=/boot/grub/themes/paworaos/theme.txt\nexport theme\n' >> "$out/grub/grub.cfg"
fi
if [[ -f $out/syslinux/syslinux.cfg ]] && ! grep -Fxq 'MENU BACKGROUND splash.png' "$out/syslinux/syslinux.cfg"; then
    printf '\nMENU BACKGROUND splash.png\n' >> "$out/syslinux/syslinux.cfg"
fi
# No upstream guided installer in the preview.
awk 'NF && $0 !~ /^#/ && $1 != "archinstall"' "$base/packages.x86_64" \
    "$repo/profiles/common.packages" "$repo/profiles/live.packages" "$repo/profiles/$edition.packages" | sort -u > "$out/packages.x86_64"

# archiso populates /home/live using the UID/GID in this passwd file.
printf 'live:x:1000:1000:PaworaOS Live:/home/live:/bin/bash\n' >> "$root/etc/passwd"
printf 'live:x:1000:\n' >> "$root/etc/group"
sed -i 's/^root:[^:]*:/root:!:/' "$root/etc/shadow"
printf 'live::14871::::::\n' >> "$root/etc/shadow"
sys=$root/etc/systemd/system
rm -f -- "$sys/getty@tty1.service.d/autologin.conf"
mkdir -p -- "$root/etc/cloud" "$sys/multi-user.target.wants"
touch "$root/etc/cloud/cloud-init.disabled"
# Do not inherit the rescue image's SSH server or competing network managers.
for unit in sshd.service systemd-networkd.service systemd-networkd.socket systemd-networkd-wait-online.service iwd.service; do
    find "$sys" -type l -name "$unit" -delete
done
rm -f -- "$sys/dbus-org.freedesktop.network1.service"
ln -sfn /dev/null "$sys/sshd.service"
ln -sfn /usr/lib/systemd/system/NetworkManager.service "$sys/multi-user.target.wants/NetworkManager.service"
ln -sfn /usr/lib/systemd/system/graphical.target "$sys/default.target"
case $edition in
    gnome)
        dm=gdm
        mkdir -p -- "$root/etc/gdm"
        printf '[daemon]\nAutomaticLoginEnable=True\nAutomaticLogin=live\n' > "$root/etc/gdm/custom.conf"
        ;;
    kde)
        dm=sddm
        mkdir -p -- "$root/etc/sddm.conf.d"
        printf '[Autologin]\nUser=live\nSession=plasma.desktop\n' > "$root/etc/sddm.conf.d/10-pawora-live.conf"
        ;;
esac
ln -sfn "/usr/lib/systemd/system/$dm.service" "$sys/display-manager.service"
printf 'PaworaOS %s profile: %s\n' "$edition" "$out"
