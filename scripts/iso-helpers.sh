#!/usr/bin/env bash
# Sourced by build-iso.sh and the fixture tests under set -euo pipefail.
iso_version_for() {
    local version
    # Older repositories use the shared signed database timestamp.
    if [[ -f $1/iso-version ]]; then
        read -r version < "$1/iso-version" || return 1
    else
        version=$(date -u -r "$1/paworaos.db" +%Y.%m.%d.%H%M%S)
    fi
    [[ $version =~ ^[0-9]{4}([.][0-9]{2}){2}[.][0-9]{6}$ ]] || return 1
    local stamp="${version:0:4}-${version:5:2}-${version:8:2} ${version:11:2}:${version:13:2}:${version:15:2}"
    [[ $(date -u -d "$stamp" +%Y.%m.%d.%H%M%S) == "$version" ]] || return 1
    printf '%s\n' "$version"
}

target_package_list() {
    local list
    for list in "$1/"{common,target,"$2"}.packages; do
        LC_ALL=C awk '
            { sub(/#.*/, ""); gsub(/^[[:space:]]+|[[:space:]]+$/, "") }
            !length { next }
            !/^[a-z0-9@_+][a-z0-9@._+-]*$/ { print "Invalid package in " FILENAME ":" FNR > "/dev/stderr"; exit 1 }
            { print; count++ }
            END { if (!count) { print "Empty package list: " FILENAME > "/dev/stderr"; exit 1 } }
        ' "$list" || return 1
    done | LC_ALL=C sort -u
}

publish_image() {
    local image=$1 out=$2 name staging
    name=${image##*/}
    (cd "${image%/*}" && sha256sum "$name" > "$name.sha256")
    chmod 644 "$image" "$image.sha256"
    staging=$(mktemp -d "$out/.publish.XXXXXX")
    mv -- "$image" "$image.sha256" "$staging/"
    ln -T -- "$staging/$name" "$out/$name" || {
        echo "Cannot publish $name. New files retained in $staging" >&2; return 1;
    }
    if ! ln -T -- "$staging/$name.sha256" "$out/$name.sha256"; then
        unlink "$out/$name"
        echo "Cannot publish checksum. New files retained in $staging" >&2
        return 1
    fi
    unlink "$staging/$name"
    unlink "$staging/$name.sha256"
    rmdir "$staging"
}
