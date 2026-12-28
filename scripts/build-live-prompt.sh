#!/usr/bin/env bash
# Run inside the ISO chroot. The live session loads compiled Qt resources.
set -euo pipefail
package=kubuntu-installer-prompt
version=26.04.3
revision=$version+allieos1
sha=c66d1ace10a929992fd1d03824610f340e60eed1dac76dccfd872353eebc2c82
deps=(curl build-essential cmake debhelper extra-cmake-modules libkf6config-bin
      libkf6networkmanagerqt-dev qt6-base-dev qt6-tools-dev)
if [[ ${1:-} == --print-deps ]]; then
  printf '%s\n' "${deps[@]}"
  exit 0
fi
case $(dpkg-query -W -f='${Version}' "$package") in
  "$version"|"$revision") ;;
  *) echo "Review the live prompt source before changing its version." >&2; exit 1 ;;
esac
apt-get "$@" install -y --no-remove --no-install-recommends "${deps[@]}"
art=$PWD/branding
cd /run
archive=${package}_$version.tar.xz
curl -fsSL --retry 4 "https://mirrors.edge.kernel.org/ubuntu/pool/universe/k/$package/$archive" -o "$archive"
echo "$sha  $archive" | sha256sum -c -
tar -xf "$archive"
cd "$package"
# Keep widget names (tryKubuntu/installKubuntu) and session commands intact.
sed -i '/<string[ >]/s/Kubuntu/AllieOS/g' src/*.ui
sed -i 's/Kubuntu/AllieOS/g' src/translations/*.ts
grep -Fq 'Try AllieOS</string>' src/installerprompt.ui
grep -Fq 'Install AllieOS</string>' src/installerprompt.ui
rsvg-convert -o img/kubuntu-logo.png "$art/live-logo.svg"
rsvg-convert -o img/background.png "$art/live-background.svg"
cat > debian/changelog.new <<EOF
$package ($revision) resolute; urgency=medium

  * Brand the live prompt, dialogs and translations for AllieOS.

 -- AllieOS Developers <developers@allieos.invalid>  Mon, 28 Dec 2026 00:00:00 +0000

EOF
cat debian/changelog >> debian/changelog.new
mv debian/changelog.new debian/changelog
install -d /usr/src
tar -cJf "/usr/src/$package-allieos.tar.xz" -C /run "$package"
dpkg-buildpackage -B -us -uc -j2
dpkg -i "../${package}_${revision}_amd64.deb"
