#!/usr/bin/env bash
base=allieos-base-26.04.1-amd64.iso
sha=831e4d4bb85098339ba43d3502cd6619b27e76daf37246a084cd68a6413090b8

fetch_base_iso() {
  local file="$1/$base" url="https://cdimage.ubuntu.com/kubuntu/releases/26.04/release/kubuntu-26.04.1-desktop-amd64.iso"
  if [[ -f $file ]]; then
    printf '%s  %s\n' "$sha" "$file" | sha256sum -c -
    return
  fi
  echo "Downloading $base"
  curl -fL --retry 5 --connect-timeout 30 --speed-time 120 --speed-limit 1024 \
    --proto '=https' --proto-redir '=https' -o "$file.part" "$url"
  printf '%s  %s\n' "$sha" "$file.part" | sha256sum -c -
  mv "$file.part" "$file"
}

select_build_input() {
  mode=clean
  if [[ -z ${ALLIEOS_BASELINE_ISO:-} && -z ${ALLIEOS_BASELINE_SHA256:-} ]]; then
    fetch_base_iso build
    input="build/$base"
    input_sha=$sha
    return
  fi
  if [[ ! -f ${ALLIEOS_BASELINE_ISO:-} || ! ${ALLIEOS_BASELINE_SHA256:-} =~ ^[[:xdigit:]]{64}$ ]]; then
    echo "Incremental builds require a trusted AllieOS ISO and its SHA-256." >&2
    return 2
  fi
  input=$(realpath -e -- "$ALLIEOS_BASELINE_ISO")
  input_sha=${ALLIEOS_BASELINE_SHA256,,}
  # Hash via stdin so even unusual filenames cannot alter the checksum record.
  local actual
  actual=$(sha256sum < "$input") || return 2
  if [[ ${actual:0:64} != "$input_sha" ]]; then
    echo "Baseline SHA-256 mismatch." >&2
    return 2
  fi
  mode=incremental
}

check_baseline_root() {
  local tree=$1 expected=$2 actual
  local os_release="$tree/etc/os-release"
  if [[ -L $os_release ]]; then os_release="$tree/usr/lib/os-release"; fi
  if ! grep -q '^AllieOS 0\.1\.0 ' "$tree/etc/allieos-release" ||
     ! grep -Eq '^VERSION_ID="?26\.04"?$' "$os_release" ||
     [[ ! -x $tree/usr/local/bin/alliectl ]]; then
    echo "Expected an AllieOS 0.1.0 Ubuntu 26.04 live filesystem." >&2
    return 2
  fi
  # Releases before edition support were Complete only.
  if [[ -f $tree/etc/allieos-edition ]]; then
    actual=$(<"$tree/etc/allieos-edition")
  elif [[ ( -L $tree/usr/local/bin/micromanager || -x $tree/usr/local/bin/micromanager ) &&
          -x $tree/usr/local/bin/allie-pathology &&
          -x $tree/usr/bin/kicad ]]; then
    actual=complete
  else
    echo "Cannot identify baseline edition. Use a clean build." >&2
    return 2
  fi
  if [[ $actual != "$expected" ]]; then
    echo "Baseline edition differs from $expected. Use a clean build." >&2
    return 2
  fi
}
