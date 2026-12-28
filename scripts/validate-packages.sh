#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
packages=$(python3 -m allieos.cli --profile-dir config/profiles packages --edition "${ALLIEOS_EDITION:-complete}")
mapfile -t targets <<< "$packages"
mapfile -t prompt_deps < <(bash scripts/build-live-prompt.sh --print-deps)
apt-get --simulate install --no-remove kubuntu-desktop "${prompt_deps[@]}" "${targets[@]}"
