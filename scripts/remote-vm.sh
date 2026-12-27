#!/usr/bin/env bash
# Runs as the SSH user, in a new private directory created by remote-build.ps1.
set -euo pipefail
edition=$1
baseline_sha=${2:-}
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(uname -m) == x86_64 ]] || {
  echo "Use an Ubuntu 26.04 amd64 build VM." >&2; exit 2
}
cache=$(realpath ../cache)
source scripts/allieos-base.sh
mkdir -p build/release
exec 9>"$cache/build.lock"
flock -n 9 || { echo "Another build is using the VM cache." >&2; exit 2; }
args=("ALLIEOS_EDITION=$edition" ALLIEOS_CLEAN_WORK=1)
if [[ -n $baseline_sha ]]; then
  [[ $baseline_sha =~ ^[a-f0-9]{64}$ ]]
  cached="$cache/$baseline_sha.iso"
  if [[ -f upload.iso ]]; then
    printf '%s  upload.iso\n' "$baseline_sha" | sha256sum -c -
    mv upload.iso "$cached"
  fi
  args+=("ALLIEOS_BASELINE_ISO=$cached" "ALLIEOS_BASELINE_SHA256=$baseline_sha")
else
  if [[ -f upload.iso ]]; then
    printf '%s  upload.iso\n' "$sha" | sha256sum -c -
    mv upload.iso "$cache/$base"
  fi
  fetch_base_iso "$cache"
  ln "$cache/$base" "build/$base"
fi
sudo -n env "${args[@]}" bash scripts/build-image.sh </dev/null
# Keep release files recoverable if the SSH transfer is interrupted.
sudo -n ln build/live/*.iso build/release/
(cd build/release && sha256sum -c SHA256SUMS)
