#!/usr/bin/env bash
set -euo pipefail

source /etc/os-release
if [[ $ID != ubuntu || $VERSION_ID != 26.04 || $(dpkg --print-architecture) != amd64 ]]; then
  echo "Requires Ubuntu 26.04 LTS (amd64)." >&2
  exit 2
fi
if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root through alliectl or sudo." >&2
  exit 2
fi

install -d -m 0755 /usr/local/bin /usr/local/share/applications /usr/lib/systemd/user /opt/allieos
digest=$(PYTHONPATH=/opt/allieos /usr/bin/python3 -c 'from allieos.release import ORTHANC_DIGEST; print(ORTHANC_DIGEST)')
archive=/opt/allieos/orthanc-${digest#sha256:}
if [[ ! -s $archive/manifest.json ]]; then
  skopeo copy --preserve-digests "docker://docker.io/orthancteam/orthanc@$digest" "dir:$archive"
fi
[[ $(skopeo inspect --format '{{.Digest}}' "dir:$archive") == "$digest" ]]

cat > /usr/local/bin/allie-pathology <<'WRAPPER'
#!/usr/bin/env python3
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.pathology.server import main
raise SystemExit(main())
WRAPPER
chmod 0755 /usr/local/bin/allie-pathology

cat > /usr/local/bin/allie-pathology-launch <<'LAUNCHER'
#!/bin/sh
set -eu
umask 077
mkdir -p "$HOME/.local/share/allieos"
systemctl --user start allie-pathology.service
attempt=0
while ! curl --fail --silent http://127.0.0.1:8090/healthz >/dev/null; do
  attempt=$((attempt + 1))
  if [ "${attempt}" -ge 50 ]; then
    echo "AllieOS Pathology did not become ready." >&2
    exit 2
  fi
  sleep 0.1
done
exec xdg-open http://127.0.0.1:8090/
LAUNCHER
chmod 0755 /usr/local/bin/allie-pathology-launch

cat > /usr/lib/systemd/user/allie-pathology.service <<'UNIT'
[Unit]
Description=AllieOS local pathology workflow
Documentation=file:///opt/allieos/docs/PATHOLOGY_SYSTEM.md
After=default.target

[Service]
Type=simple
UMask=0077
ExecStart=/usr/local/bin/allie-pathology --database=%h/.local/share/allieos/pathology.db --port=8090
Restart=on-failure
RestartSec=2
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=%h/.local/share/allieos

[Install]
WantedBy=default.target
UNIT
chmod 0644 /usr/lib/systemd/user/allie-pathology.service

cat > /usr/local/share/applications/org.allieos.Pathology.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=AllieOS Pathology
Comment=Manage pathology cases, slides, and report history
Exec=/usr/local/bin/allie-pathology-launch
Icon=applications-science
Terminal=false
Categories=Science;MedicalSoftware;
StartupNotify=true
DESKTOP
chmod 0644 /usr/local/share/applications/org.allieos.Pathology.desktop

# Publish only on the host's loopback interface.
cat > /etc/systemd/system/allie-orthanc.service <<UNIT
[Unit]
Description=AllieOS local Orthanc archive
After=local-fs.target

[Service]
ExecStartPre=/usr/bin/skopeo copy dir:$archive containers-storage:localhost/allieos-orthanc:${digest#sha256:}
ExecStart=/usr/bin/podman run --rm --replace --pull=never --name allie-orthanc \\
  -p 127.0.0.1:8042:8042 -p 127.0.0.1:4242:4242 \\
  -v allie-orthanc:/var/lib/orthanc/db \\
  -e DICOM_WEB_PLUGIN_ENABLED=true -e GDCM_PLUGIN_ENABLED=true -e WSI_PLUGIN_ENABLED=true \\
  -e ORTHANC__AUTHENTICATION_ENABLED=false localhost/allieos-orthanc:${digest#sha256:}
ExecStop=/usr/bin/podman stop allie-orthanc
TimeoutStartSec=300
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
systemctl enable allie-orthanc.service
echo "Installed AllieOS Pathology. The archive starts at boot."
