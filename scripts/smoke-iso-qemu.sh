#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || ! -f $1 ]]; then
  echo "Usage: $0 PATH/TO/allieos.iso" >&2
  exit 2
fi
iso=$(realpath -- "$1")
for program in qemu-system-x86_64 timeout; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done
seconds=${QEMU_SMOKE_SECONDS:-90}
[[ $seconds =~ ^[1-9][0-9]*$ ]] || { echo 'QEMU_SMOKE_SECONDS must be a positive integer' >&2; exit 2; }

run_firmware() {
  local name=$1; shift
  local log="$TMPDIR_ALLIEOS/$name.log" rc
  set +e
  timeout --foreground "${seconds}s" qemu-system-x86_64 \
    -machine accel=tcg -m 4096 -smp 2 -nic none -cdrom "$iso" -boot order=d \
    -display none -serial "file:$log" -monitor none -no-reboot -no-shutdown "$@"
  rc=$?
  set -e
  if (( rc != 124 )); then
    echo "$name QEMU boot did not remain running for ${seconds}s (exit $rc). Serial log: $log" >&2
    exit 1
  fi
  if ! grep -q 'ALLIEOS_GRUB_READY' "$log"; then
    echo "$name QEMU timed out without the ALLIEOS_GRUB_READY serial marker. Boot check failed. Serial output follows:" >&2
    cat "$log" >&2
    exit 1
  fi
  echo "$name reached GRUB (ALLIEOS_GRUB_READY) and stayed running for ${seconds}s."
}

TMPDIR_ALLIEOS=$(mktemp -d)
trap 'rm -rf -- "$TMPDIR_ALLIEOS"' EXIT
run_firmware BIOS
ovmf=${OVMF_CODE:-}
if [[ -n $ovmf ]]; then
  [[ -r $ovmf ]] || { echo "Cannot read OVMF_CODE=$ovmf" >&2; exit 2; }
  run_firmware UEFI -drive "if=pflash,format=raw,readonly=on,file=$ovmf"
else
  echo 'UEFI QEMU run skipped; set OVMF_CODE to an OVMF firmware image to enable it.'
fi
