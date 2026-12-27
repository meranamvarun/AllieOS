#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
packages=$(python3 -m allieos.cli --profile-dir config/profiles packages --edition "${ALLIEOS_EDITION:-complete}")
mapfile -t targets <<< "$packages"
apt-get --simulate install --no-remove kubuntu-desktop "${targets[@]}"
