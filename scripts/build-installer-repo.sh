#!/usr/bin/env bash
# Run as a normal build user in a clean Arch VM, after reviewing pinned AUR recipes.
set -euo pipefail
[[ $EUID != 0 && $# == 2 && $2 =~ ^[[:xdigit:]]{40}$ ]] || { echo 'Usage (non-root): bash scripts/build-installer-repo.sh NEW_DIR PRIMARY_GPG_FINGERPRINT' >&2; exit 2; }
out=$(realpath -m -- "$1"); key=${2^^}
mkdir -p "$(dirname "$out")"; mkdir "$out"
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
export PKGDEST=$work/packages
mkdir "$PKGDEST"
# PKGBUILDs are executable build inputs. Never follow a moving AUR HEAD.
names=(calamares paru yay)
refs=(167151beb537c06cb75c8dbfd409799ba308bb66 f8bb12fcd306aef6a6a8f8790d63e729a76849c9 a856562dc26bb1ea060e167983cd22ca6bcac9ec)
for i in "${!names[@]}"; do
    name=${names[i]}
    git clone --quiet "https://aur.archlinux.org/$name.git" "$work/$name"
    git -C "$work/$name" checkout --quiet --detach "${refs[i]}"
    (cd "$work/$name" && makepkg --syncdeps --cleanbuild --sign --key "$key")
    found=false
    for pkg in "$PKGDEST"/"$name"-*.pkg.tar.zst; do
        [[ $(pacman -Qqp "$pkg") == "$name" ]] || continue
        cp "$pkg" "$pkg.sig" "$out/"; found=true
    done
    "$found" || { echo "Missing signed $name package (use PKGEXT=.pkg.tar.zst)" >&2; exit 1; }
done
gpg --export-options export-minimal --export "$key" > "$out/paworaos.gpg"
printf '%s:4:\n' "$key" > "$out/paworaos-trusted"
(cd "$out" && repo-add --sign --key "$key" paworaos.db.tar.gz ./*.pkg.tar.zst)
printf 'Signed repository: %s\n' "$out"
