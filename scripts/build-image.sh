#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Linux x86_64" ]] || { echo "Use an x86_64 Linux VM." >&2; exit 2; }
for program in git python3 docker skopeo; do
  command -v "$program" >/dev/null || { echo "Missing $program" >&2; exit 2; }
done

# Use a fresh tree so a prior ISO or local builder edits cannot enter this release.
revision=9fbb58eed0f0759555bd07daa93c92dd9cdb2216
mkdir -p build/live build/release
work=$(mktemp -d "$PWD/build/omarchy.XXXXXXXX")
git -C "$work" init -q
git -C "$work" fetch --depth=1 https://github.com/omacom/omarchy-iso.git "$revision"
git -C "$work" checkout -q --detach "$revision"
[[ $(git -C "$work" rev-parse HEAD) == "$revision" ]]
bash scripts/prepare-omarchy.sh "$work"

digest=$(python3 -c 'from allieos.release import ORTHANC_DIGEST; print(ORTHANC_DIGEST)')
skopeo copy --preserve-digests "docker://docker.io/orthancteam/orthanc@$digest" \
  "dir:$work/builder/allieos/orthanc-${digest#sha256:}"
(cd "$work" && OMARCHY_MIRROR=stable bash bin/omarchy-iso-make --arch x86_64 --no-boot-offer)
shopt -s nullglob
images=("$work"/release/omarchy-*.iso)
[[ ${#images[@]} == 1 && -s ${images[0]} ]]
image=build/live/allieos-rainbow-dress-0.1.0-x86_64.iso
mv "${images[0]}" "$image"
cp "$work/release/pacman.tsv" build/release/
python3 -m allieos.cli --profile-dir config/profiles release-metadata \
  --pacman-inventory build/release/pacman.tsv --output-dir build/release --artifact "$image"
echo "Built $image using Omarchy ISO $revision"
