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
