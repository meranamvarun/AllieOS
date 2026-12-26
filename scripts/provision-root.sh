#!/usr/bin/env bash
set -euo pipefail
root=${1:?expected Omarchy target root}
cd /builder/allieos
bash scripts/install-allieos.sh "$root"
cp -r orthanc-* "$root/opt/allieos/"
arch-chroot "$root" /usr/libexec/allieos/install-micromanager.sh
arch-chroot "$root" /usr/libexec/allieos/install-pathology-platform.sh
arch-chroot "$root" test -x /usr/local/bin/micromanager
arch-chroot "$root" /usr/local/bin/alliectl list
# Query the actual installed database, including architecture for 'any' packages.
awk '/^%NAME%$/ {getline name} /^%VERSION%$/ {getline version}
     /^%ARCH%$/ {getline arch; print name "\t" version "\t" arch}' \
  "$root"/var/lib/pacman/local/*/desc | LC_ALL=C sort > /out/pacman.tsv
