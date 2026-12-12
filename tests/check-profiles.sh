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
    for dir in usr usr/local usr/local/share usr/local/share/applications; do
        [[ $(stat -c %a "$root/$dir") == 755 ]]
    done
    [[ $(stat -c %a "$root/usr/local/share/applications/calamares.desktop") == 644 ]]
    sys=$root/etc/systemd/system
    (declare -A file_permissions=(); source "$profile/profiledef.sh"; [[ $iso_name == paworaos-"$flavor" && ${file_permissions[/etc/shadow]} == 0:0:400 ]])
    packages=$profile/packages.x86_64
    grep -Fxq '[multilib]' "$profile/pacman.conf"
    grep -Fxq '[multilib]' "$root/etc/pacman.conf"
    [[ -s $root/etc/calamares/branding/paworaos/notesqml.qml && -f $root/usr/lib/calamares/modules/pawora/module.desc ]]
    branding=$root/etc/calamares/branding/paworaos
    grep -Fxq plymouth "$packages"
    for asset in paworaos.script logo.png background.png progress-track.png progress-indicator.png; do
        [[ -s $root/usr/share/plymouth/themes/paworaos/$asset ]]
    done
    if [[ -d $profile/grub ]]; then
        [[ -s $profile/grub/themes/paworaos/theme.txt && -s $profile/grub/themes/paworaos/logo.png ]]
        grep -Fxq 'set theme=/boot/grub/themes/paworaos/theme.txt' "$profile/grub/grub.cfg"
    fi
    if [[ -d $profile/syslinux ]]; then
        [[ -s $profile/syslinux/splash.png ]]
        grep -Rqx 'MENU BACKGROUND splash.png' "$profile/syslinux"
    fi
    grep -REiq 'quiet splash archisobasedir=' "$profile/efiboot" "$profile/syslinux"
    grep -Fxq "phase: extract" "$root/etc/calamares/modules/pawora-extract.conf"
    grep -Fxq 'qmlFilename: review' "$root/etc/calamares/modules/pawora-review.conf"
    [[ -s $branding/review.qml && -s $branding/gnome.jpg && -s $branding/kde.jpg ]]
    [[ -s $branding/InstallerPage.qml && -s $branding/stylesheet.qss ]]
    grep -Fxq 'slideshow: show.qml' "$branding/branding.desc"
    [[ -s $branding/show.qml && -s $branding/welcome.svg && -f $root/usr/local/share/applications/calamares.desktop ]]
    if [[ $flavor == gnome ]]; then
        if grep -Fxq gnome-shell-extension-dash-to-panel "$packages"; then exit 1; fi
        ! grep -Fq 'dash-to-panel' "$root/usr/share/glib-2.0/schemas/99_paworaos_live.gschema.override"
        grep -q "favorite-apps=.*'calamares.desktop'" "$root/usr/share/glib-2.0/schemas/99_paworaos_live.gschema.override"
    else
        grep -Fq 'applications:calamares.desktop' "$root/usr/share/plasma/look-and-feel/org.pawora.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"
    fi
    cmp "$branding/paworaos.png" "$root/usr/share/icons/hicolor/256x256/apps/paworaos.png"
    pack=$repo/assets/Pawora-OS-Wallpapers
    cmp "$pack/CREDITS.txt" "$root/usr/share/doc/pawora-wallpapers/CREDITS.txt"
    for image in "$pack"/Brand/{01-Orbit,02-Moonrise,03-Paw-Trail,04-Fox,05-Lavender-Waves}.png \
                 "$pack"/Nature/{06-Yosemite,07-Grand-Teton,08-Grand-Canyon,09-Zion,10-Olympic}.jpg; do
        file=${image##*/}
        wall=/usr/share/wallpapers/PaworaOS-${file%.*}/contents/images/1920x1080.${file##*.}
        cmp "$image" "$root$wall"
        if [[ $flavor == gnome ]]; then grep -Fq "$wall" "$root/usr/share/gnome-background-properties/paworaos.xml"; fi
    done
    for image in "$pack"/Dawn/*.png; do
        file=${image##*/}
        cmp "$image" "$root/usr/share/wallpapers/PaworaOS-${file%.*}/contents/images/2560x1440.png"
    done
    if [[ $flavor == kde ]]; then
        grep -Fxq 'LookAndFeelPackage=org.pawora.desktop' "$root/etc/xdg/kdeglobals"
        grep -Fxq 'Image=PaworaOS-09-Dawn' "$root/usr/share/plasma/look-and-feel/org.pawora.desktop/contents/defaults"
        grep -Fxq 'Current=breeze' "$root/etc/sddm.conf.d/10-paworaos-theme.conf"
        grep -Fq 'background=/usr/share/wallpapers/PaworaOS-09-Dawn/' "$root/usr/share/sddm/themes/breeze/theme.conf.user"
    else
        for key in picture-uri picture-uri-dark; do
            grep -Fxq "$key='file:///usr/share/wallpapers/PaworaOS-09-Dawn/contents/images/2560x1440.png'" "$root/usr/share/glib-2.0/schemas/99_paworaos.gschema.override"
        done
        grep -Fxq "logo='/usr/share/icons/hicolor/256x256/apps/paworaos.png'" "$root/usr/share/glib-2.0/schemas/99_paworaos.gschema.override"
    fi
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
