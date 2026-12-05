#!/usr/bin/env bash
# Build PaworaOS from WSL 2 using a local Linux Docker daemon.
set -euo pipefail

usage() {
    printf '%s\n' 'Usage: bash scripts/build-wsl.sh {gnome|kde|all} [OUTPUT_PARENT]' \
        'Build in temporary Docker volumes; export verified ISO files into a new directory.' \
        'Default output parent: out/wsl in the PaworaOS checkout. Requires a local x86_64 Linux Docker daemon.'
}
fail() { printf 'build-wsl: %s\n' "$*" >&2; exit 1; }

if [[ $# == 1 && ( $1 == --help || $1 == -h ) ]]; then usage; exit 0; fi
[[ $# -ge 1 && $# -le 2 ]] || { usage >&2; exit 2; }
case $1 in
    gnome|kde) editions=("$1") ;;
    all) editions=(gnome kde) ;;
    *) usage >&2; exit 2 ;;
esac
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || fail 'Run this in x86_64 WSL 2 (not PowerShell or Git Bash).'
command -v docker >/dev/null || fail 'Docker CLI not found. Enable WSL integration for this distribution in Docker Desktop, or use a local Docker Engine.'

if [[ -n ${DOCKER_CONTEXT:-} || -z ${DOCKER_HOST:-} ]]; then
    endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}') || fail 'Could not read the Docker context.'
else
    endpoint=$DOCKER_HOST
fi
endpoint=${endpoint%$'\r'}
case $endpoint in
    unix:///*) docker_cli=(docker) ;;
    npipe:////./pipe/dockerDesktopLinuxEngine|npipe:////./pipe/docker_engine)
        # The Windows CLI can use the local pipe from WSL interop. It does
        # not need to translate host paths: this build uses volumes and pipes.
        [[ -n ${WSL_DISTRO_NAME:-} ]] && command -v docker.exe >/dev/null ||
            fail 'Local Docker Desktop pipe detected, but docker.exe interop is unavailable. Enable Docker Desktop WSL integration.'
        docker_cli=(docker.exe)
        ;;
    *) fail 'Use a local Docker Unix socket or Docker Desktop pipe; the checkout will not be sent to a remote daemon.' ;;
esac
# Use the endpoint we checked throughout the build, even if the context changes.
unset DOCKER_HOST DOCKER_CONTEXT
run_docker() { "${docker_cli[@]}" --host "$endpoint" "$@"; }
daemon=$(run_docker info --format '{{.OSType}}/{{.Architecture}}') || fail 'Cannot reach Docker. Start the Linux engine and check WSL integration.'
daemon=${daemon%$'\r'}
[[ $daemon == linux/x86_64 || $daemon == linux/amd64 ]] || fail "Expected a native x86_64 Linux Docker engine, got $daemon."

repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
output=${2:-$repo/out/wsl}
reference=archlinux:base-devel
prefix="pawora-wsl-$$-$RANDOM"
volumes=()
staging=''
cleanup() {
    if [[ -n $staging ]]; then rm -rf -- "$staging" || true; fi
    for volume in "${volumes[@]}"; do
        run_docker volume rm "$volume" >/dev/null || printf 'build-wsl: could not remove temporary volume %s\n' "$volume" >&2
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

create_volume() {
    run_docker volume create --label os.pawora.build=wsl "$1" >/dev/null
    volumes+=("$1")
}

# Pull once: all stages use the same local image ID, not a moving tag.
run_docker pull --platform linux/amd64 "$reference"
image=$(run_docker image inspect --format '{{.Id}}' "$reference")
image=${image%$'\r'}
[[ $image =~ ^sha256:[a-f0-9]{64}$ ]] || fail 'Could not pin the Arch container image ID.'

printf 'Checking loop devices and mounts before the long build…\n'
if ! run_docker run --rm --network none --privileged "$image" bash -euc '
    tmp=$(mktemp -d)
    loop=""
    cleanup() {
        if mountpoint -q "$tmp/mnt"; then umount "$tmp/mnt"; fi
        if [[ -n $loop ]]; then losetup --detach "$loop"; fi
        rm -rf -- "$tmp"
    }
    trap cleanup EXIT
    mkdir "$tmp/mnt"
    truncate -s 1M "$tmp/loop-test"
    loop=$(losetup --find --show --read-only "$tmp/loop-test")
    mount -t tmpfs -o size=1m tmpfs "$tmp/mnt"
'; then
    fail 'The Docker Linux backend cannot attach loop devices or mount filesystems. Use a WSL 2 backend with loop support or the Arch VM build guide.'
fi

mkdir -p -- "$output"
output=$(cd -- "$output" && pwd -P)
staging=$(mktemp -d -- "$output/.pawora-wsl.XXXXXX")
source_volume="$prefix-src"
repository_volume="$prefix-repo"
create_volume "$source_volume"
create_volume "$repository_volume"

# Use the current working tree, including local edits. No .git, keys, or
# existing build output are sent. Staging works even for a checkout on /mnt/c.
tar -C "$repo" --exclude=__pycache__ -cf - -- assets boot-artwork live-files overlay packages profiles scripts tests |
    run_docker run --rm -i --network none -v "$source_volume:/src" "$image" \
        tar --no-same-owner -xf - -C /src

printf 'Building and signing the shared installer repository…\n'
run_docker run --rm -v "$source_volume:/src:ro" -v "$repository_volume:/result" "$image" \
    bash /src/scripts/ci/build-repository.sh
signer=$(run_docker run --rm --network none -v "$repository_volume:/result:ro" "$image" \
    bash -euc 'read -r key < /result/fingerprint; printf "%s\n" "$key"')
signer=${signer%$'\r'}
[[ $signer =~ ^[0-9A-F]{40}$ ]] || fail 'The repository did not provide a valid test-key fingerprint.'

for edition in "${editions[@]}"; do
    work_volume="$prefix-$edition"
    create_volume "$work_volume"
    run_docker run --rm --network none -v "$source_volume:/src:ro" -v "$repository_volume:/result:ro" \
        -v "$work_volume:/work" "$image" bash -euc '
            cp -a /src/. /work/
            mkdir -p /work/build/input
            cp /result/installer-repo.tar /work/build/input/
        '
    printf 'Building and inspecting the %s ISO…\n' "$edition"
    # mkarchiso requires mounts and loop devices. No checkout, Docker socket,
    # or Windows disk is bind-mounted into this privileged container.
    run_docker run --rm --privileged -v "$work_volume:/work" -w /work "$image" \
        bash scripts/ci/build-edition.sh "$edition" "$signer"
    run_docker run --rm --network none -v "$work_volume:/work:ro" "$image" bash -euc '
        cd /work/out
        shopt -s nullglob
        files=(paworaos-"$1"-*-x86_64.iso)
        [[ ${#files[@]} == 1 ]]
        iso=${files[0]}
        [[ $iso =~ ^paworaos-(gnome|kde)-[a-zA-Z0-9._-]+-x86_64\.iso$ ]]
        [[ -f $iso && ! -L $iso && -f $iso.sha256 && ! -L $iso.sha256 ]]
        tar -cf - -- "$iso" "$iso.sha256"
    ' export-iso "$edition" | tar --no-same-owner --no-same-permissions -xf - -C "$staging"
    # Release the largest intermediate volume before building another edition.
    run_docker volume rm "$work_volume" >/dev/null
    unset 'volumes[${#volumes[@]}-1]'
done

for checksum in "$staging/"*.iso.sha256; do
    iso=${checksum##*/}
    iso=${iso%.sha256}
    actual=$(cd -- "$staging" && sha256sum -- "$iso")
    [[ $actual == "$(<"$checksum")" ]] || fail "Checksum mismatch after export: $iso"
done
result="$output/$(date -u +%Y%m%d-%H%M%S)-${staging##*.}"
mv -T -- "$staging" "$result"
staging=''
printf 'Verified ISO files and SHA-256 checksums: %s\n' "$result"
