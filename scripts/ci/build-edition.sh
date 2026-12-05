#!/usr/bin/env bash
# Inside the privileged, disposable ISO container, with the checkout mounted at /work.
set -euo pipefail
[[ $# == 2 && ( $1 == kde || $1 == gnome ) && $2 =~ ^[0-9A-F]{40}$ ]] || exit 2
edition=$1
signer=$2
pacman-key --init
pacman-key --populate archlinux
# mkinitcpio provides lsinitcpio for inspecting the finished image, not just its build chroot.
pacman -Syu --needed --noconfirm archiso arch-install-scripts squashfs-tools libisoburn mkinitcpio python-pillow
bash tests/check-iso.sh --check-tools

tar -C build -xf build/input/installer-repo.tar
pub=build/installer-repo/paworaos.gpg
# Only trust a single primary key, matching the package job's independent output.
actual=$(gpg --batch --with-colons --show-keys "$pub" | awk -F: '$1 == "pub" { primary=1 } primary && $1 == "fpr" { print $10; primary=0 }')
[[ $actual == "$signer" ]] || { echo 'Unexpected CI repository signer' >&2; exit 1; }
pacman-key --add "$pub"
pacman-key --lsign-key "$signer"
PAWORA_COMPACT_BUILD=1 bash scripts/build-iso.sh "$edition"
bash tests/check-iso.sh "$edition" out
