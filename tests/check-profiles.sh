#!/usr/bin/env bash
# Fast structural checks; needs releng and a Linux filesystem, not root or mkarchiso.
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
make_profile=$repo/scripts/prepare-profile.sh
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
for flavor in gnome kde; do
    profile=$tmp/$flavor
    bash "$make_profile" "$flavor" "$profile"
    root=$profile/airootfs
    sys=$root/etc/systemd/system
    (declare -A file_permissions=(); source "$profile/profiledef.sh"; [[ $iso_name == paworaos-"$flavor" && ${file_permissions[/etc/shadow]} == 0:0:400 ]])
    packages=$profile/packages.x86_64
    grep -Fxq '[multilib]' "$profile/pacman.conf"
    grep -Fxq '[multilib]' "$root/etc/pacman.conf"
    [[ -s $root/etc/calamares/branding/paworaos/notesqml.qml && -f $root/usr/lib/calamares/modules/pawora/module.desc ]]
    branding=$root/etc/calamares/branding/paworaos
    grep -Fxq 'slideshow: [paworaos.svg]' "$branding/branding.desc"
    [[ -s $branding/paworaos.svg ]]
    grep -Fxq "var liveDesktop = \"$flavor\";" "$branding/LiveDefaults.js"
    for pkg in linux firefox networkmanager calamares lib32-mesa lib32-glibc; do grep -Fxq "$pkg" "$packages"; done
    if grep -Fxq archinstall "$packages"; then exit 1; fi
    case $flavor in
        kde) dm=sddm; other=gdm; grep -Fxq Session=plasma.desktop "$root/etc/sddm.conf.d/10-pawora-live.conf" ;;
        gnome) dm=gdm; other=sddm; grep -Fxq AutomaticLogin=live "$root/etc/gdm/custom.conf" ;;
    esac
    grep -Fxq "$dm" "$packages"
    if grep -Fxq "$other" "$packages"; then exit 1; fi
    [[ $(readlink "$sys/display-manager.service") == /usr/lib/systemd/system/"$dm".service ]]
    [[ $(readlink "$sys/sshd.service") == /dev/null && ! -e $sys/getty@tty1.service.d/autologin.conf ]]
    [[ -L $sys/multi-user.target.wants/NetworkManager.service ]]
    grep -q '^live:x:1000:1000:' "$root/etc/passwd"
    grep -q '^root:!:' "$root/etc/shadow"
    grep -q '^ID=paworaos$' "$root/usr/share/paworaos/os-release"
    grep -Rq "PaworaOS ${flavor^^} Live" "$profile/efiboot"
    [[ -s $root/usr/share/paworaos/welcome.html ]]
done
if bash "$make_profile" gnome "$tmp/kde" || bash "$make_profile" typo "$tmp/invalid"; then
    echo 'Expected existing path and unknown flavor to be rejected' >&2; exit 1
fi
echo 'Both profile checks passed.'
