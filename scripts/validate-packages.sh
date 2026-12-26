#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
packages=$(python3 -m allieos.cli --profile-dir config/profiles packages)
mapfile -t targets <<< "$packages"
pacman -Sp --print-format '%n %v' --noconfirm "${targets[@]}"
