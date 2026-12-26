#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
builder=$(realpath "${1:?expected Omarchy ISO checkout}")/builder
payload="$builder/allieos"
mkdir "$payload"
cp -r allieos config branding docs scripts "$payload/"
python3 -m allieos.cli --profile-dir config/profiles packages > "$payload/packages"
printf '\n' >> "$builder/image.packages"
cat "$payload/packages" >> "$builder/image.packages"

# Extend the installed root before upstream generates hardware layers and checksums.
# Keep staging on disk because all six roles can exceed upstream's 16 GiB tmpfs.
python3 - "$builder/build-root-image.sh" <<'PY'
from pathlib import Path
import sys
script = Path(sys.argv[1])
text = script.read_text()
anchor = 'pacstrap -C "$effective_pacman_conf" -c -G -M "$root" "${packages[@]}"'
mount = '  mount -t tmpfs -o size=16G,mode=0755 omarchy-root-stage "$stage_parent" 2>/dev/null || true'
if text.count(anchor) != 1 or text.count(mount) != 1:
    sys.exit("Unexpected Omarchy root builder. Review integration before upgrading.")
hook = 'bash /builder/allieos/scripts/provision-root.sh "$root" || exit 1'
script.write_text(text.replace(mount, "  :").replace(anchor, anchor + "\n" + hook))
PY
