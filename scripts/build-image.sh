#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Linux x86_64" && $EUID == 0 ]] || {
  echo "Run with sudo in a disposable Ubuntu amd64 session." >&2
  exit 2
}
for program in curl xorriso unsquashfs mksquashfs python3 unshare 3cpio cpio zstd; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done
edition=${ALLIEOS_EDITION:-complete}
case $edition in complete|core|laboratory|research) ;; *) echo "Invalid ALLIEOS_EDITION: $edition" >&2; exit 2 ;; esac
export ALLIEOS_EDITION=$edition

source scripts/allieos-base.sh
mkdir -p build/live build/release
select_build_input
image=build/live/allieos-rainbow-dress-0.1.0-amd64.iso
if [[ $edition != complete ]]; then image=${image%.iso}-$edition.iso; fi
if [[ $mode == incremental ]]; then
  image=${image%.iso}-incremental.iso
  if [[ $input -ef $image ]]; then
    echo "Copy the baseline outside the output path before rebuilding." >&2
    exit 2
  fi
fi
work=$(mktemp -d "$PWD/build/allieos.XXXXXXXX")
if [[ ${ALLIEOS_CLEAN_WORK:-0} == 1 ]]; then
  # The provisioning mounts exist only inside unshare's private namespace.
  trap 'rm -rf --one-file-system -- "$work"' EXIT
fi
root=$work/root
echo "Preparing the AllieOS base image in $work"
xorriso -osirrox on -indev "$input" \
  -extract /casper/filesystem.squashfs "$work/base.squashfs" \
  -extract /casper/initrd "$work/base.initrd" \
  -extract /md5sum.txt "$work/original.md5"
unsquashfs -no-progress -d "$root" "$work/base.squashfs"
rm "$work/base.squashfs"
if [[ $mode == incremental ]]; then check_baseline_root "$root" "$edition"; fi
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
  LC_ALL=C sort > "$work/dpkg.tsv"

# Optionally enforce a reviewed, exact installed inventory for a repeat build.
if [[ -n ${ALLIEOS_EXPECTED_INVENTORY:-} ]]; then
  diff -u -- "$ALLIEOS_EXPECTED_INVENTORY" "$work/dpkg.tsv"
fi
mkdir "$work/casper"
# GRUB loads this archive directly. Keep early microcode archives byte-for-byte
# and edit only the final archive so Casper's UUID and kernel modules survive.
ramfs=$work/ramfs
mkdir "$ramfs"
3cpio --examine --raw "$work/base.initrd" > "$work/archives"
offset=$(tail -n 1 "$work/archives" | cut -f1)
[[ $offset =~ ^[0-9]+$ ]]
head -c "$offset" "$work/base.initrd" > "$work/casper/initrd"
tail -c "+$((offset + 1))" "$work/base.initrd" > "$work/main.initrd"
3cpio -x -C "$ramfs" "$work/main.initrd"
test -e "$ramfs/scripts/casper"
themes=usr/share/plymouth/themes
install -d "$ramfs/$themes/allieos" "$ramfs/etc/plymouth"
install -m644 "$root/$themes/allieos/"*.{png,script,plymouth} "$ramfs/$themes/allieos/"
install -m644 "$root/etc/plymouth/plymouthd.conf" "$ramfs/etc/plymouth/"
# Replace links themselves, including absolute links into /etc/alternatives.
for entry in default:allieos text:allieos-text; do
  cp --remove-destination "$root/$themes/allieos/${entry#*:}.plymouth" "$ramfs/$themes/${entry%:*}.plymouth"
done
for plugin in script ubuntu-text; do
  module=usr/lib/x86_64-linux-gnu/plymouth/$plugin.so
  install -Dm644 "$root/$module" "$ramfs/$module"
done
(
  cd "$ramfs"
  find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc | zstd -q -T2
) >> "$work/casper/initrd"
echo "Compressing AllieOS filesystem"
mksquashfs "$root" "$work/casper/filesystem.squashfs" -noappend -no-progress -processors 2 -comp xz
output=$work/$(basename "$image")
boot_args=()
boot_args+=( -map "$work/casper/initrd" /casper/initrd )
checks=(./casper/filesystem.squashfs ./casper/initrd)
for cfg in /boot/grub/grub.cfg /EFI/BOOT/grub.cfg /EFI/BOOT/GRUB.CFG; do
  extracted="$work$cfg"
  mkdir -p "$(dirname "$extracted")"
  if xorriso -osirrox on -indev "$input" -extract "$cfg" "$extracted" >/dev/null 2>&1; then
    sed -i 's/Kubuntu/AllieOS/g' "$extracted"
    if [[ $cfg == /boot/grub/grub.cfg ]] && ! grep -q ALLIEOS_GRUB_READY "$extracted"; then
      # A positive firmware smoke signal without depending on a graphical console.
      cat > "$extracted.header" <<'GRUB'
if serial --unit=0 --speed=115200; then
  terminal_output --append serial
  echo ALLIEOS_GRUB_READY
  terminal_output --remove serial
fi
GRUB
      cat "$extracted" >> "$extracted.header"
      mv "$extracted.header" "$extracted"
    fi
    boot_args+=( -map "$extracted" "$cfg" )
    checks+=(".$cfg")
  elif [[ $cfg == /boot/grub/grub.cfg ]]; then
    echo "Missing primary GRUB menu" >&2
    exit 1
  fi
done
(
  cd "$work"
  # xorriso patches the BIOS image during replay. Rehash every remapped file.
  awk '$2 !~ /^\.?\/(casper\/(filesystem\.squashfs|initrd)|boot\/grub\/grub\.cfg|EFI\/BOOT\/(grub\.cfg|GRUB\.CFG)|boot\/grub\/i386-pc\/eltorito\.img)$/' original.md5
  md5sum "${checks[@]}"
) > "$work/md5sum.txt"
xorriso -indev "$input" -outdev "$output" \
  -volid ALLIEOS_0_1_0 -compliance iso_9660_level=3 -map "$work/casper/filesystem.squashfs" /casper/filesystem.squashfs \
  -map "$work/md5sum.txt" /md5sum.txt "${boot_args[@]}" -boot_image any replay -commit -end
echo "Checking ISO boot records and embedded filesystem"
xorriso -indev "$output" -report_el_torito plain > "$work/boot.txt"
grep -q UEFI "$work/boot.txt"
grep -q BIOS "$work/boot.txt"
xorriso -abort_on FAILURE -return_with FAILURE 32 -indev "$output" \
  -compare "$work/casper/filesystem.squashfs" /casper/filesystem.squashfs
TMPDIR="$work" bash scripts/verify-iso.sh "$output"
cp "$work/dpkg.tsv" build/release/dpkg.tsv
printf 'mode=%s\nedition=%s\ninput_sha256=%s\n' "$mode" "$edition" "$input_sha" > build/release/build-info.txt
python3 -m allieos.cli --profile-dir config/profiles release-metadata \
  --edition "$edition" --output-dir build/release --dpkg-inventory build/release/dpkg.tsv \
  --artifact "$output" --artifact build/release/dpkg.tsv --artifact build/release/build-info.txt
mv "$output" "$image"
echo "Built $image ($mode, input SHA-256 $input_sha)"
