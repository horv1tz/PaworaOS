#!/usr/bin/env bash
# Exercise the WSL wrapper with tiny fixture artifacts, without Docker or root.
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export MOCK_DOCKER="$tmp/docker-state" DOCKER_HOST=unix:///mock.sock DOCKER_CONTEXT=
mkdir -p "$tmp/bin" "$MOCK_DOCKER"
export PATH="$tmp/bin:$PATH"
cat > "$tmp/bin/docker" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
cd "$MOCK_DOCKER"
key=1234567890ABCDEF1234567890ABCDEF12345678
if [[ $1 == context ]]; then
    printf '%s\r\n' 'npipe:////./pipe/dockerDesktopLinuxEngine'
    exit 0
fi
[[ $1 == --host ]]
case ${0##*/}:$2 in
    docker:unix:///mock.sock|docker.exe:npipe:////./pipe/dockerDesktopLinuxEngine) ;;
    *) exit 99 ;;
esac
shift 2
case $1 in
    info) echo linux/x86_64 ;;
    pull) ;;
    image) printf 'sha256:%064d\n' 0 ;;
    volume)
        case $2 in
            create) mkdir "${@: -1}" ;;
            rm) rm -r -- "$3" ;;
            *) exit 99 ;;
        esac ;;
    run)
        privileged=0 src= work= result=
        shift
        while [[ $1 != sha256:* ]]; do
            case $1 in
                --rm|-i) shift ;;
                --privileged) privileged=1; shift ;;
                --network|-w) shift 2 ;;
                -v)
                    case $2 in
                        *:/src*) src=${2%%:*} ;;
                        *:/result*) result=${2%%:*} ;;
                        *:/work*) work=${2%%:*} ;;
                        *) exit 99 ;;
                    esac
                    shift 2 ;;
                *) exit 99 ;;
            esac
        done
        shift
        case $* in
            *losetup*) [[ $privileged == 1 && ${MOCK_NO_LOOP:-0} == 0 ]] ;;
            tar*) tar -xf - -C "$src"; [[ -f $src/packages/PKGBUILD && -f $src/scripts/build-wsl.sh ]] ;;
            'bash /src/scripts/ci/build-repository.sh')
                [[ $privileged == 0 ]]
                echo "$key" > "$result/fingerprint"
                touch "$result/installer-repo.tar"
                echo repo >> calls ;;
            *'/result/fingerprint'*) printf '%s\n' "$(<"$result/fingerprint")" ;;
            *'cp -a /src'*) [[ -s $src/profiles/common.packages && -f $result/installer-repo.tar && $privileged == 0 ]] ;;
            'bash scripts/ci/build-edition.sh '*)
                [[ $privileged == 1 && $4 == "$key" ]]
                echo "$3" >> calls
                cd "$work"
                iso="paworaos-$3-test-x86_64.iso"
                printf '%s preview fixture\n' "$3" > "$iso"
                sha256sum "$iso" > "$iso.sha256"
                if [[ ${MOCK_CORRUPT:-0} == 1 ]]; then echo changed >> "$iso"; fi ;;
            *'export-iso '*)
                [[ $privileged == 0 ]]
                tar -C "$work" -cf - "paworaos-$5-test-x86_64.iso" "paworaos-$5-test-x86_64.iso.sha256" ;;
            *) exit 99 ;;
        esac ;;
    *) exit 99 ;;
esac
MOCK
chmod +x "$tmp/bin/docker"
ln -s docker "$tmp/bin/docker.exe"

output="$tmp/output with spaces"
DOCKER_HOST= WSL_DISTRO_NAME=TestDistro bash "$repo/scripts/build-wsl.sh" all "$output"
[[ $(<"$MOCK_DOCKER/calls") == $'repo\ngnome\nkde' ]]
shopt -s nullglob dotglob
runs=("$output"/*)
[[ ${#runs[@]} == 1 ]]
(cd "${runs[0]}" && sha256sum -c ./*.iso.sha256)
[[ -f ${runs[0]}/paworaos-gnome-test-x86_64.iso && -f ${runs[0]}/paworaos-kde-test-x86_64.iso ]]

if MOCK_CORRUPT=1 bash "$repo/scripts/build-wsl.sh" kde "$output" > "$tmp/corrupt.log" 2>&1; then
    echo 'Corrupted export was accepted' >&2; exit 1
fi
grep -q 'Checksum mismatch after export' "$tmp/corrupt.log"
runs=("$output"/*)
[[ ${#runs[@]} == 1 ]]

if MOCK_NO_LOOP=1 bash "$repo/scripts/build-wsl.sh" gnome "$tmp/no-loop" > "$tmp/loop.log" 2>&1; then
    echo 'Missing loop support was accepted' >&2; exit 1
fi
grep -q 'cannot attach loop devices' "$tmp/loop.log"
[[ ! -e $tmp/no-loop ]]

if DOCKER_HOST=tcp://example.invalid:2375 bash "$repo/scripts/build-wsl.sh" gnome "$tmp/remote" > "$tmp/remote.log" 2>&1; then
    echo 'Remote Docker endpoint was accepted' >&2; exit 1
fi
grep -q 'will not be sent to a remote daemon' "$tmp/remote.log"
[[ ! -e $tmp/remote ]]
volumes=("$MOCK_DOCKER"/pawora-wsl-*)
[[ ${#volumes[@]} == 0 ]]
echo 'WSL wrapper: Docker Desktop pipe and Unix socket checked; bad exports, missing loops and remote endpoints rejected.'
