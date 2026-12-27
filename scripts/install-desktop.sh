#!/usr/bin/env bash
set -euo pipefail
source_root=${1:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}
[[ -d "$source_root/allieos" && -f "$source_root/allieos/desktop.py" ]] || {
  echo "Usage: $0 [AllieOS source root]" >&2; exit 2;
}
[[ $EUID == 0 ]] || { echo "Run this installer as root." >&2; exit 2; }
install -d /opt/allieos/allieos /usr/local/bin /usr/share/applications /etc/xdg/autostart
install -m 644 "$source_root/allieos/desktop.py" /opt/allieos/allieos/desktop.py
cat > /usr/local/bin/allieos-welcome <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.desktop import main
raise SystemExit(main())
EOF
chmod 755 /usr/local/bin/allieos-welcome
cat > /usr/share/applications/allieos-control-center.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=AllieOS Control Center
Comment=Manage AllieOS profiles, diagnostics, and recovery
Exec=/usr/local/bin/allieos-welcome
Icon=preferences-system
Terminal=false
Categories=System;Settings;
StartupNotify=true
EOF
cat > /etc/xdg/autostart/allieos-welcome.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=AllieOS Welcome
Comment=Welcome and role profile setup
Exec=/usr/local/bin/allieos-welcome --first-run
Icon=preferences-system
Terminal=false
X-KDE-autostart-phase=2
EOF
