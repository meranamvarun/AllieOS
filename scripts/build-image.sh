#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Linux x86_64" && $EUID == 0 ]] || {
  echo "Run with sudo in a disposable Ubuntu amd64 session." >&2
  exit 2
}
for program in curl xorriso unsquashfs mksquashfs python3 unshare; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done

source scripts/allieos-base.sh
mkdir -p build/live build/release
fetch_base_iso build
work=$(mktemp -d "$PWD/build/allieos.XXXXXXXX")
root=$work/root
echo "Preparing the AllieOS base image in $work"
xorriso -osirrox on -indev "build/$base" \
  -extract /casper/filesystem.squashfs "$work/base.squashfs" \
  -extract /md5sum.txt "$work/original.md5"
unsquashfs -no-progress -d "$root" "$work/base.squashfs"
rm "$work/base.squashfs"
# Namespace teardown releases all mounts even if a component build fails.
unshare --mount --propagation private bash -eu -s -- "$root" <<'PROVISION'
root=$1
mount -t proc proc "$root/proc"
mount -t sysfs -o ro sysfs "$root/sys"
# Give package scripts standard devices without exposing host disks in /dev.
mount -t tmpfs -o mode=755 tmpfs "$root/dev"
for dev in null zero full random urandom tty; do
  touch "$root/dev/$dev"
  mount --bind "/dev/$dev" "$root/dev/$dev"
done
mkdir "$root/dev/pts" "$root/dev/shm"
mount -t devpts -o newinstance,ptmxmode=0666,mode=0620,gid=5 devpts "$root/dev/pts"
ln -s pts/ptmx "$root/dev/ptmx"
ln -s /proc/self/fd "$root/dev/fd"
ln -s /proc/self/fd/0 "$root/dev/stdin"
ln -s /proc/self/fd/1 "$root/dev/stdout"
ln -s /proc/self/fd/2 "$root/dev/stderr"
chmod 1777 "$root/dev/shm"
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
rm "$policy" "$root/etc/resolv.conf"
if [[ -e $root/run/policy.original || -L $root/run/policy.original ]]; then
  mv "$root/run/policy.original" "$policy"
fi
if [[ -e $root/run/resolv.original || -L $root/run/resolv.original ]]; then
  mv "$root/run/resolv.original" "$root/etc/resolv.conf"
fi
PROVISION

chroot "$root" /usr/bin/dpkg-query -W -f='${db:Status-Status}\t${Package}\t${Version}\t${Architecture}\n' |
  awk -F '\t' '$1 == "installed" && ($4 == "amd64" || $4 == "all") {print $2 "\t" $3 "\t" $4}' |
  sort > build/release/dpkg.tsv

mkdir "$work/casper"
echo "Compressing AllieOS filesystem"
mksquashfs "$root" "$work/casper/filesystem.squashfs" -noappend -no-progress -processors 2 -comp xz
(
  cd "$work"
  # The BIOS boot image is patched when the boot layout is replayed.
  sed -E '\|[ /]casper/filesystem\.squashfs$|d; \|/boot/grub/i386-pc/eltorito\.img$|d' original.md5
  md5sum ./casper/filesystem.squashfs
) > "$work/md5sum.txt"
image=build/live/allieos-rainbow-dress-0.1.0-amd64.iso
output=$work/$(basename "$image")
boot_args=()
for cfg in /boot/grub/grub.cfg /EFI/BOOT/grub.cfg /EFI/BOOT/GRUB.CFG; do
  extracted="$work/$(echo "$cfg" | tr '/ ' '__')"
  if xorriso -osirrox on -indev "build/$base" -extract "$cfg" "$extracted" >/dev/null 2>&1; then
    sed -i 's/Kubuntu/AllieOS/g; s/kubuntu/allieos/g' "$extracted"
    boot_args+=( -map "$extracted" "$cfg" )
  fi
done
xorriso -indev "build/$base" -outdev "$output" \
  -compliance iso_9660_level=3 -map "$work/casper/filesystem.squashfs" /casper/filesystem.squashfs \
  -map "$work/md5sum.txt" /md5sum.txt "${boot_args[@]}" -boot_image any replay -commit -end
echo "Checking ISO boot records and embedded filesystem"
xorriso -indev "$output" -report_el_torito plain > "$work/boot.txt"
grep -q UEFI "$work/boot.txt"
grep -q BIOS "$work/boot.txt"
xorriso -abort_on FAILURE -return_with FAILURE 32 -indev "$output" \
  -compare "$work/casper/filesystem.squashfs" /casper/filesystem.squashfs
python3 -m allieos.cli --profile-dir config/profiles release-metadata \
  --output-dir build/release --dpkg-inventory build/release/dpkg.tsv \
  --artifact "$output"
mv "$output" "$image"
echo "Built $image from $base"
