#!/usr/bin/env bash
set -euo pipefail
checker=$(realpath "$(dirname "$0")/../scripts/ci/check-image.sh")
source "$(dirname "$0")/../scripts/iso-helpers.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir input out
echo 2026.01.01.000000 > iso-version
[[ $(TZ=UTC+12 iso_version_for .) == $(TZ=UTC-12 iso_version_for .) ]]
echo common > common.packages
echo target > target.packages
if target_package_list . kde; then exit 1; fi
touch kde.packages
if target_package_list . kde; then exit 1; fi
printf 'kde\ncommon\n' > kde.packages
[[ $(target_package_list . kde) == $'common\nkde\ntarget' ]]
printf '# ignored\r\n gdm  # display manager\r\n\n' > gnome.packages
[[ $(target_package_list . gnome) == $'common\ngdm\ntarget' ]]
for bad in '# comment' '--invalid' 'two names'; do
    echo "$bad" > gnome.packages
    if target_package_list . gnome; then exit 1; fi
done
for bad in 2026.02.29.000000 2026.01.01.250000 2026.99.99.256199; do
    echo "$bad" > iso-version
    if iso_version_for .; then exit 1; fi
done
echo 2024.02.29.235959 > iso-version
[[ $(iso_version_for .) == 2024.02.29.235959 ]]
echo original > input/test.iso
publish_image input/test.iso out
echo changed > input/test.iso
if publish_image input/test.iso out; then exit 1; fi
[[ $(< out/test.iso) == original ]]
(cd out && sha256sum -c test.iso.sha256)
echo existing > out/other.iso.sha256
echo changed > input/other.iso
if publish_image input/other.iso out; then exit 1; fi
[[ ! -e out/other.iso && $(< out/other.iso.sha256) == existing ]]
echo 'ISO helper checks passed.'
mkdir downloaded
(
    cd downloaded
    iso=paworaos-kde-2026.01.01.000000-x86_64.iso
    echo test > "$iso"
    sha256sum "$iso" > "$iso.sha256"
    GITHUB_STEP_SUMMARY=summary bash "$checker" kde . > digest
    cmp digest "$iso.sha256"
    grep -Fq "$(cat digest)" summary
    if bash "$checker" gnome .; then exit 1; fi
    echo changed >> "$iso"
    if bash "$checker" kde .; then exit 1; fi
    sha256sum "$iso" > "$iso.sha256"
    touch duplicate.iso
    if bash "$checker" kde .; then exit 1; fi
)
echo 'Single-image digest checks passed.'
