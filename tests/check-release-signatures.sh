#!/usr/bin/env bash
# Use disposable keys and small stand-in ISO files; test tooling, not bootability.
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
work=$(mktemp -d)
export GNUPGHOME="$work/keys"
trap 'gpgconf --kill gpg-agent || :; rm -rf -- "$work"' EXIT
mkdir -m 700 "$GNUPGHOME" "$work/images"
cd -- "$work/images"
make_key() {
    gpg --quiet --batch --pinentry-mode loopback --passphrase '' --quick-generate-key "$1" ed25519 sign 0
    gpg --batch --with-colons --list-secret-keys "$1" | awk -F: '$1 == "fpr" { print $10 }'
}
expect_failure() {
    local message=$1
    shift
    if "$@" > "$work/rejection" 2>&1 || ! grep -Fq "$message" "$work/rejection"; then
        echo "Expected rejection: $message" >&2
        exit 1
    fi
}
trusted=$(make_key 'Release fixture <release@pawora.invalid>')
other=$(make_key 'Untrusted fixture <other@pawora.invalid>')
for edition in gnome kde; do
    iso=paworaos-$edition-fixture-x86_64.iso
    printf '%s fixture\n' "$edition" > "$iso"
    sha256sum -- "$iso" > "$iso.sha256"
done
: > "$iso"
sha256sum -- "$iso" > "$iso.sha256"
expect_failure 'Invalid ISO' bash "$repo/scripts/sign-release.sh" . "$work/empty" "$trusted"
printf '%s fixture\n' "$edition" > "$iso"
sha256sum -- "$iso" > "$iso.sha256"
bash "$repo/scripts/sign-release.sh" . "$work/signatures" "$trusted"
ln -s "$iso" paworaos-kde-link-x86_64.iso
expect_failure 'Invalid ISO file' bash "$repo/scripts/verify-release.sh" paworaos-kde-link-x86_64.iso "$work/signatures" "$trusted"
unlink paworaos-kde-link-x86_64.iso
printf '\n' >> "$iso.sha256"
expect_failure 'Checksum mismatch' bash "$repo/scripts/sign-release.sh" . "$work/extra-line" "$trusted"
sha256sum -- "$iso" > "$iso.sha256"
verify=(bash "$repo/scripts/verify-release.sh")
"${verify[@]}" "$iso" "$work/signatures" "$trusted"
expect_failure 'exactly the trusted primary key' "${verify[@]}" "$iso" "$work/signatures" "$other"

printf 'tampered image\n' >> "$iso"
expect_failure 'Checksum mismatch' "${verify[@]}" "$iso" "$work/signatures" "$trusted"
expect_failure 'Checksum mismatch' bash "$repo/scripts/sign-release.sh" . "$work/rejected" "$trusted"
[[ ! -e $work/rejected ]]

# An attacker can bundle the trusted public key with an extra key and sign an
# altered manifest with that extra key. Verification must reject the bundle.
mkdir "$work/forged"
sha256sum -- "$iso" > "$work/forged/SHA256SUMS"
gpg --export "$trusted" "$other" > "$work/forged/paworaos-release.gpg"
gpg --local-user "$other" --armor --detach-sign "$work/forged/SHA256SUMS"
expect_failure 'exactly the trusted primary key' "${verify[@]}" "$iso" "$work/forged" "$trusted"
printf 'Release signatures: valid bundle, changed ISO and extra-key attacks checked.\n'
