#!/usr/bin/env bash
# Verify one image against a signed manifest and an independently trusted key ID.
set -euo pipefail
export LC_ALL=C
if [[ $# != 3 || ! $3 =~ ^[[:xdigit:]]{40}$ ]]; then
    echo 'Usage: bash scripts/verify-release.sh IMAGE SIGNATURE_DIR TRUSTED_PRIMARY_FINGERPRINT' >&2
    exit 2
fi
image=${1##*/}
[[ $image =~ ^paworaos-(gnome|kde)-[a-zA-Z0-9._-]+-x86_64\.iso$ && -f $1 && -s $1 && ! -L $1 ]] || {
    echo "Invalid ISO file: $1" >&2; exit 1;
}
metadata=$(realpath -e -- "$2")
keyring=$metadata/paworaos-release.gpg
manifest=$metadata/SHA256SUMS
signature=$metadata/SHA256SUMS.asc
trusted=${3^^}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

# Work with one consistent copy. Reject keyrings with an additional primary
# key; merely finding the trusted fingerprint somewhere is not sufficient.
cp -- "$keyring" "$manifest" "$signature" "$work/"
actual=$(gpg --no-options --homedir "$work" --batch --with-colons --show-keys "$work/paworaos-release.gpg" |
    awk -F: '$1 == "pub" { primary=1 } primary && $1 == "fpr" { print toupper($10); primary=0 }')
[[ $actual == "$trusted" ]] || { echo 'Release keyring does not contain exactly the trusted primary key' >&2; exit 1; }
gpgv --homedir "$work" --keyring "$work/paworaos-release.gpg" "$work/SHA256SUMS.asc" "$work/SHA256SUMS"

expected=$(awk -v image="$image" 'substr($0, 65, 2) == "  " && substr($0, 67) == image {
    print substr($0, 1, 64); count++
} END { if (count != 1) exit 1 }' "$work/SHA256SUMS") || {
    echo "Expected exactly one checksum for $image in the signed manifest" >&2; exit 1;
}
[[ $expected =~ ^[a-f0-9]{64}$ ]] || { echo 'Invalid SHA-256 entry in the signed manifest' >&2; exit 1; }
actual=$(sha256sum < "$1")
[[ ${actual%% *} == "$expected" ]] || { echo "Checksum mismatch: $image" >&2; exit 1; }
printf '%s: OK\n' "$image"
