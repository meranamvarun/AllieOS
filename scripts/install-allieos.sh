#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source /etc/os-release
[[ $EUID == 0 && $ID == ubuntu && $VERSION_ID == 26.04 && $(dpkg --print-architecture) == amd64 ]] || {
  echo "Run as root on Ubuntu 26.04 LTS (amd64)." >&2
  exit 2
}
if [[ ! -x /usr/bin/plasmashell ]]; then
  apt-get install --no-remove kubuntu-desktop
fi
target="/opt/allieos"
install -d "$target" "/usr/local/bin" "/usr/libexec/allieos" \
  "/usr/share/allieos/profiles" "/usr/share/backgrounds/allieos"
install -d "$target/allieos/pathology" "$target/docs/third-party"
install -m644 allieos/*.py "$target/allieos/"
install -m644 allieos/pathology/*.py "$target/allieos/pathology/"
install -m644 docs/*.md "$target/docs/"
install -m644 docs/third-party/*.md "$target/docs/third-party/"
install -m644 config/profiles/*.toml "/usr/share/allieos/profiles/"
install -m755 scripts/install-{micromanager,pathology-platform}.sh "/usr/libexec/allieos/"
install -m644 branding/allieos-wallpaper.svg "/usr/share/backgrounds/allieos/"
printf 'AllieOS 0.1.0 (Rainbow Dress) on Ubuntu 26.04 LTS with KDE Plasma\n' > "/etc/allieos-release"
cat > "/usr/local/bin/alliectl" <<'PY'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.cli import main
raise SystemExit(main())
PY
chmod 755 "/usr/local/bin/alliectl"
