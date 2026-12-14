#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../scripts/check-installed.sh"
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
pacman-conf() { printf '%s\n' core extra multilib "$extra"; }
pacman() { [[ $1 == -Q || ( $1 == -Dk && $healthy == yes ) ]]; }
systemctl() { [[ $3 != "$inactive" ]]; }
extra= inactive= healthy=yes
mkdir -p "$fixture"/{etc,usr/bin,usr/lib/modules/"$(uname -r)",usr/share/wallpapers/PaworaOS-09-Dawn/contents/images}
printf 'ID=paworaos\nID_LIKE=arch\n' > "$fixture/etc/os-release"
echo tester:x > "$fixture/etc/passwd"
echo stub > "$fixture/etc/resolv.conf"
echo modules > "$fixture/usr/lib/modules/$(uname -r)/modules.dep"
echo image > "$fixture/usr/share/wallpapers/PaworaOS-09-Dawn/contents/images/2560x1440.png"
touch "$fixture"/usr/bin/{plasmashell,gnome-shell}
chmod +x "$fixture"/usr/bin/*
installed_checks "$fixture" kde >/dev/null
installed_checks "$fixture" gnome >/dev/null
extra=paworaos inactive=gdm.service healthy=no
echo live:x >> "$fixture/etc/passwd"
if report=$(installed_checks "$fixture" gnome); then exit 1; fi
[[ $(grep -c ^FAIL <<< "$report") == 4 ]]
echo 'Installed system checks passed.'
