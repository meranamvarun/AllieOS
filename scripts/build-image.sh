#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Linux x86_64" && $EUID == 0 ]] || {
  echo "Run with sudo in a disposable Ubuntu amd64 VM." >&2
  exit 2
}
for program in curl xorriso unsquashfs mksquashfs python3 unshare; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done

base=kubuntu-26.04.1-desktop-amd64.iso
sha=831e4d4bb85098339ba43d3502cd6619b27e76daf37246a084cd68a6413090b8
mkdir -p build/live build/release
if [[ ! -f build/$base ]]; then
  curl -fL --retry 3 -o "build/$base.part" "https://cdimage.ubuntu.com/kubuntu/releases/26.04/release/$base"
  mv "build/$base.part" "build/$base"
fi
printf '%s  %s\n' "$sha" "build/$base" | sha256sum -c -
work=$(mktemp -d "$PWD/build/kubuntu.XXXXXXXX")
root=$work/root
xorriso -osirrox on -indev "build/$base" \
  -extract /casper/filesystem.squashfs "$work/base.squashfs" \
  -extract /md5sum.txt "$work/original.md5"
unsquashfs -d "$root" "$work/base.squashfs"

# Namespace teardown releases all mounts even if a component build fails.
unshare --mount --propagation private bash -eu -s -- "$root" <<'PROVISION'
root=$1
mount -t proc proc "$root/proc"
mount -t sysfs -o ro sysfs "$root/sys"
mount --rbind /dev "$root/dev"
mount -t tmpfs tmpfs "$root/run"
mkdir "$root/run/allieos"
cp -r allieos branding config docs scripts "$root/run/allieos/"
if [[ -L $root/etc/resolv.conf || -e $root/etc/resolv.conf ]]; then
  mv "$root/etc/resolv.conf" "$root/run/resolv.original"
fi
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
policy=$root/usr/sbin/policy-rc.d
if [[ -e $policy || -L $policy ]]; then mv "$policy" "$root/run/policy.original"; fi
printf '#!/bin/sh\nexit 101\n' > "$policy"
chmod 755 "$policy"
chroot "$root" /bin/bash /run/allieos/scripts/provision-root.sh
cp "$root/run/dpkg.tsv" build/release/dpkg.tsv
rm "$policy" "$root/etc/resolv.conf"
if [[ -e $root/run/policy.original || -L $root/run/policy.original ]]; then
  mv "$root/run/policy.original" "$policy"
fi
if [[ -e $root/run/resolv.original || -L $root/run/resolv.original ]]; then
  mv "$root/run/resolv.original" "$root/etc/resolv.conf"
fi
PROVISION

mkdir "$work/casper"
mksquashfs "$root" "$work/casper/filesystem.squashfs" -noappend -comp xz
(
  cd "$work"
  # The BIOS boot image is patched when the boot layout is replayed.
  sed -E '\|[ /]casper/filesystem\.squashfs$|d; \|/boot/grub/i386-pc/eltorito\.img$|d' original.md5
  md5sum ./casper/filesystem.squashfs
) > "$work/md5sum.txt"
image=build/live/allieos-rainbow-dress-0.1.0-amd64.iso
output=$work/$(basename "$image")
xorriso -indev "build/$base" -outdev "$output" \
  -compliance iso_9660_level=3 -map "$work/casper/filesystem.squashfs" /casper/filesystem.squashfs \
  -map "$work/md5sum.txt" /md5sum.txt -boot_image any replay -commit -end
python3 -m allieos.cli --profile-dir config/profiles release-metadata \
  --output-dir build/release --dpkg-inventory build/release/dpkg.tsv \
  --artifact "$output"
mv "$output" "$image"
echo "Built $image from $base"
