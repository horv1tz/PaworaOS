#!/usr/bin/env bash
# Run as a normal build user in a clean Arch VM, after reviewing pinned AUR recipes.
set -euo pipefail
[[ $EUID != 0 && $# == 2 && $2 =~ ^[[:xdigit:]]{40}$ ]] || { echo 'Usage (non-root): bash scripts/build-installer-repo.sh NEW_DIR PRIMARY_GPG_FINGERPRINT' >&2; exit 2; }
out=$(realpath -m -- "$1"); key=${2^^}
mkdir -p "$(dirname "$out")"; mkdir "$out"
# One version per shared package repository, including builds spanning midnight.
date -u -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d.%H%M%S > "$out/iso-version"
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
export PKGDEST=$work/packages
mkdir "$PKGDEST"
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
patch_file=$repo/scripts/patches/calamares-partition-plan.patch

copy_signed_package() {
    local name=$1 pkg
    local -a matches=()
    for pkg in "$PKGDEST"/"$name"-*.pkg.tar.zst; do
        [[ -f $pkg && $(pacman -Qqp "$pkg") == "$name" ]] || continue
        matches+=("$pkg")
    done
    if [[ ${#matches[@]} != 1 || ! -s ${matches[0]}.sig ]]; then
        echo "Expected exactly one signed $name package (use PKGEXT=.pkg.tar.zst)" >&2
        return 1
    fi
    cp -- "${matches[0]}" "${matches[0]}.sig" "$out/"
}

# Snapshot the first-party inputs from this checkout, without writing into it.
first_party=$work/pawora-desktop
mkdir "$first_party"
cp -- "$repo/packages/PKGBUILD" "$repo/packages/pawora-release.install" "$first_party/"
tar -C "$repo" -czf "$first_party/pawora-packaging.tar.gz" -- \
    assets/pawora-os-logo.png assets/Pawora-OS-Wallpapers boot-artwork \
    overlay/usr/share/paworaos/os-release scripts/install-artwork.py
(cd "$first_party" && makepkg --syncdeps --cleanbuild --sign --key "$key")
for name in pawora-release pawora-branding pawora-settings-gnome pawora-settings-kde; do
    copy_signed_package "$name"
done

# PKGBUILDs are executable build inputs. Never follow a moving AUR HEAD.
names=(calamares paru yay)
refs=(167151beb537c06cb75c8dbfd409799ba308bb66 f8bb12fcd306aef6a6a8f8790d63e729a76849c9 a856562dc26bb1ea060e167983cd22ca6bcac9ec)
for i in "${!names[@]}"; do
    name=${names[i]}
    git clone --quiet "https://aur.archlinux.org/$name.git" "$work/$name"
    git -C "$work/$name" checkout --quiet --detach "${refs[i]}"
    if [[ $name == calamares ]]; then
        cp "$patch_file" "$work/$name/pawora-partition-plan.patch"
        patch_hash=$(sha256sum "$patch_file")
        printf '\nsource+=(pawora-partition-plan.patch)\nsha256sums+=(%s)\npkgrel+=.1\n' "${patch_hash%% *}" >> "$work/$name/PKGBUILD"
        # The pinned PKGBUILD defines _pkgsrc_dir only inside build(), not prepare().
        printf 'prepare() {\n    patch -d "$srcdir/$_pkgname-$pkgver" --fuzz=0 -p1 -i "$srcdir/pawora-partition-plan.patch"\n}\n' >> "$work/$name/PKGBUILD"
    fi
    (cd "$work/$name" && makepkg --syncdeps --cleanbuild --sign --key "$key")
    copy_signed_package "$name"
done
gpg --export-options export-minimal --export "$key" > "$out/paworaos.gpg"
printf '%s:4:\n' "$key" > "$out/paworaos-trusted"
(cd "$out" && repo-add --sign --key "$key" paworaos.db.tar.gz ./*.pkg.tar.zst)
printf 'Signed repository: %s\n' "$out"
