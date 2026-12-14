#!/usr/bin/env bash
# Sign a pair of reviewed ISO artifacts on a trusted machine, not in preview CI.
set -euo pipefail
export LC_ALL=C
if [[ $# != 3 || ! $3 =~ ^[[:xdigit:]]{40}$ ]]; then
    echo 'Usage: bash scripts/sign-release.sh ISO_DIR NEW_SIGNATURE_DIR PRIMARY_KEY_FINGERPRINT' >&2
    exit 2
fi
images_dir=$(realpath -e -- "$1")
result=$(realpath -m -- "$2")
key=${3^^}
[[ ! -e $result && ! -L $result ]] || { echo "Already exists: $result" >&2; exit 1; }
cd -- "$images_dir"
shopt -s nullglob
images=()
for edition in gnome kde; do
    entries=(paworaos-"$edition"-*-x86_64.iso)
    [[ ${#entries[@]} == 1 ]] || { echo "Expected exactly one $edition ISO" >&2; exit 1; }
    image=${entries[0]}
    [[ $image =~ ^paworaos-(gnome|kde)-[a-zA-Z0-9._-]+-x86_64\.iso$ && -f $image && -s $image && ! -L $image && -f $image.sha256 && ! -L $image.sha256 && -s $image.sha256 ]] || {
        echo "Invalid ISO or missing checksum: $image" >&2; exit 1;
    }
    images+=("$image")
done
[[ ${images[0]#paworaos-gnome-} == "${images[1]#paworaos-kde-}" ]] || {
    echo 'ISO filenames have different version suffixes' >&2; exit 1;
}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for image in "${images[@]}"; do
    line=$(sha256sum -- "$image")
    printf '%s\n' "$line" | cmp -s - "$image.sha256" || { echo "Checksum mismatch: $image" >&2; exit 1; }
    printf '%s\n' "$line" >> "$work/SHA256SUMS"
done
gpg --export "$key" > "$work/paworaos-release.gpg"
[[ -s $work/paworaos-release.gpg ]] || { echo 'Release key not found' >&2; exit 1; }
gpg --local-user "$key" --armor --detach-sign --output "$work/SHA256SUMS.asc" "$work/SHA256SUMS"
gpgv --keyring "$work/paworaos-release.gpg" "$work/SHA256SUMS.asc" "$work/SHA256SUMS"
mkdir -- "$result"
install -m 644 "$work/"{SHA256SUMS,SHA256SUMS.asc,paworaos-release.gpg} "$result/"
printf 'Signed checksums: %s\n' "$result"
