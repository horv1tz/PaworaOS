#!/usr/bin/env bash
# Runs inside the unprivileged (no --privileged) Arch container: /src is read-only.
set -euo pipefail
cd /src
pacman-key --init
pacman-key --populate archlinux
# Install dependencies up front: the AUR builder needs no sudo or release credentials.
pacman -Syu --needed --noconfirm archiso base-devel git python python-pillow python-yaml python-jsonschema \
    polkit-qt6 rust go extra-cmake-modules cmake libglvnd ninja qt6-tools qt6-translations \
    kcoreaddons kpmcore libpwquality qt6-declarative qt6-svg yaml-cpp
bash tests/check-profiles.sh
python -B -m unittest discover -s tests -p 'test_*.py'

useradd -m builder
runuser -u builder -- env HOME=/home/builder CMAKE_BUILD_PARALLEL_LEVEL=2 CARGO_BUILD_JOBS=2 bash <<'BUILDER'
set -euo pipefail
cd "$HOME"
printf 'MAKEFLAGS="-j2"\n' > .makepkg.conf
# A fresh, passwordless CI-only key. Its private part never leaves this disposable container.
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
    'PaworaOS CI (test images) <ci@pawora.invalid>' ed25519 sign 0
key=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1 == "fpr" { print $10 }')
[[ $key =~ ^[0-9A-F]{40}$ ]]
bash /src/scripts/build-installer-repo.sh "$HOME/installer-repo" "$key"
printf '%s\n' "$key" > "$HOME/fingerprint"
BUILDER
# Ship only the public package repository, never .gnupg, caches or the home directory.
tar -C /home/builder -cf /result/installer-repo.tar installer-repo
install -m 644 /home/builder/fingerprint /result/fingerprint
