#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=${1:-/}
[[ $EUID == 0 && -d $root/usr/share/omarchy ]] || {
  echo "Run as root on Omarchy 4." >&2
  exit 2
}
target="$root/opt/allieos"
install -d "$target" "$root/usr/local/bin" "$root/usr/libexec/allieos" \
  "$root/usr/share/allieos/profiles" "$root/usr/share/backgrounds/allieos"
install -d "$target/allieos/pathology" "$target/docs/third-party"
install -m644 allieos/*.py "$target/allieos/"
install -m644 allieos/pathology/*.py "$target/allieos/pathology/"
install -m644 docs/*.md "$target/docs/"
install -m644 docs/third-party/*.md "$target/docs/third-party/"
install -m644 config/profiles/*.toml "$root/usr/share/allieos/profiles/"
install -m755 scripts/install-{micromanager,pathology-platform}.sh "$root/usr/libexec/allieos/"
install -m644 branding/allieos-wallpaper.svg "$root/usr/share/backgrounds/allieos/"
printf 'AllieOS 0.1.0 (Rainbow Dress) on Omarchy\n' > "$root/etc/allieos-release"
cat > "$root/usr/local/bin/alliectl" <<'PY'
#!/usr/bin/python
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.cli import main
raise SystemExit(main())
PY
chmod 755 "$root/usr/local/bin/alliectl"
