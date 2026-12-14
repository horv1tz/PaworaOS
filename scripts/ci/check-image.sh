#!/usr/bin/env bash
# Verify one extracted artifact and report the digest of the ISO itself.
set -euo pipefail
export LC_ALL=C
[[ $# == 2 && ( $1 == kde || $1 == gnome ) ]] || exit 2
cd -- "$2"
shopt -s nullglob
images=(*.iso)
[[ ${#images[@]} == 1 ]] || { echo 'Expected exactly one ISO' >&2; exit 1; }
image=${images[0]}
[[ $image =~ ^paworaos-$1-[0-9]{4}\.[0-9]{2}\.[0-9]{2}\.[0-9]{6}-x86_64\.iso$ &&
    -f $image && -s $image && ! -L $image && -f $image.sha256 && ! -L $image.sha256 ]] || exit 1
line=$(sha256sum -- "$image")
printf '%s\n' "$line" | cmp -s - "$image.sha256" || { echo 'ISO checksum mismatch' >&2; exit 1; }
printf '%s\n' "$line"
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    printf '### ISO SHA-256\n\n    %s\n' "$line" >> "$GITHUB_STEP_SUMMARY"
fi
