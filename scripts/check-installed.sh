#!/usr/bin/env bash
# Read-only checks for a fresh installation. No root, uploads or network requests.
set -uo pipefail

check() {
    local label=$1
    shift
    if "$@" >/dev/null 2>&1; then
        printf 'OK    %s\n' "$label"
    else
        printf 'FAIL  %s\n' "$label"
        failed=1
    fi
}

repositories() {
    local repos repo
    repos=$(pacman-conf --repo-list) || return 1
    for repo in core extra multilib; do
        grep -Fxq "$repo" <<< "$repos" || return 1
    done
    ! grep -Fxq paworaos <<< "$repos"
}

installed_checks() {
    local root=$1 desktop=$2 manager shell failed=0
    case $desktop in
        gnome) manager=gdm; shell=gnome-shell ;;
        kde) manager=sddm; shell=plasmashell ;;
        *) return 2 ;;
    esac
    check 'Pawora OS' grep -Fxq ID=paworaos "$root/etc/os-release"
    check 'Arch Linux base' grep -Fxq ID_LIKE=arch "$root/etc/os-release"
    check 'Kernel modules' test -s "$root/usr/lib/modules/$(uname -r)/modules.dep"
    check 'Package database (pacman -Dk)' pacman -Dk
    check 'Repositories (core, extra, multilib, no build repo)' repositories
    check 'Pawora packages' pacman -Q pawora-release pawora-branding "pawora-settings-$desktop"
    check 'Arch keyring and multilib' pacman -Q archlinux-keyring lib32-glibc lib32-gcc-libs lib32-mesa
    check "$manager" systemctl is-active --quiet "$manager.service"
    check "$shell" test -x "$root/usr/bin/$shell"
    check 'NetworkManager' systemctl is-active --quiet NetworkManager.service
    check 'systemd-resolved' systemctl is-active --quiet systemd-resolved.service
    check 'DNS configuration' test -s "$root/etc/resolv.conf"
    check 'Dawn' test -s "$root/usr/share/wallpapers/PaworaOS-09-Dawn/contents/images/2560x1440.png"
    check 'No local Live account' awk -F: '$1=="live" {exit 1}' "$root/etc/passwd"
    return "$failed"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    if [[ $# != 1 || ( $1 != gnome && $1 != kde ) ]]; then
        echo 'Usage: bash scripts/check-installed.sh {gnome|kde}' >&2
        exit 2
    fi
    installed_checks '' "$1"
fi
