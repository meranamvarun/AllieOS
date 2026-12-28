#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || ! -f $1 ]]; then
  echo "Usage: $0 PATH/TO/allieos.iso" >&2
  exit 2
fi
iso=$(realpath -- "$1")
for program in xorriso md5sum 3cpio; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
xorriso -indev "$iso" -pvd_info > "$tmp/pvd.txt"
grep -q 'ALLIEOS_0_1_0' "$tmp/pvd.txt" || { echo 'Unexpected ISO volume label' >&2; exit 1; }
xorriso -indev "$iso" -report_el_torito plain > "$tmp/boot.txt"
grep -qi BIOS "$tmp/boot.txt" || { echo 'BIOS boot entry missing' >&2; exit 1; }
grep -qi UEFI "$tmp/boot.txt" || { echo 'UEFI boot entry missing' >&2; exit 1; }
mkdir "$tmp/iso"
xorriso -osirrox on -indev "$iso" -extract / "$tmp/iso" >/dev/null
test -s "$tmp/iso/casper/filesystem.squashfs"
test -s "$tmp/iso/md5sum.txt"
(
  cd "$tmp/iso"
  grep -q 'AllieOS' boot/grub/grub.cfg
  grep -q 'ALLIEOS_GRUB_READY' boot/grub/grub.cfg
  grep -Eq '^[[:xdigit:]]{32}  \./casper/filesystem\.squashfs$' md5sum.txt
  grep -Fqx "$(md5sum ./casper/initrd)" md5sum.txt
  themes=usr/share/plymouth/themes
  3cpio -x --to-stdout casper/initrd "$themes/default.plymouth" | grep -Fx "ScriptFile=/$themes/allieos/allieos.script"
  3cpio -x --to-stdout casper/initrd "$themes/text.plymouth" | grep -Fx 'title=AllieOS'
  3cpio -t casper/initrd > "$tmp/initrd.list"
  grep -Fx usr/lib/x86_64-linux-gnu/plymouth/script.so "$tmp/initrd.list"
  for asset in allieos.script field.png cell.png nucleus.png focus-ring.png scan-line.png; do
    grep -Fx "$themes/allieos/$asset" "$tmp/initrd.list"
  done
  for path in boot/grub/grub.cfg EFI/BOOT/grub.cfg EFI/BOOT/GRUB.CFG; do
    if [[ -f $path ]]; then
      grep -Fqx "$(md5sum "./$path")" md5sum.txt
    fi
  done
  md5sum --check --strict --quiet md5sum.txt
)
echo "ISO contents, embedded checksums, volume label and BIOS/UEFI boot entries verified."
