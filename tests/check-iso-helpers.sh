#!/usr/bin/env bash
set -euo pipefail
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
