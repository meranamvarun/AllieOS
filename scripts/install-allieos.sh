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
apt-get install -y --no-install-recommends plymouth librsvg2-bin python3-pyside6.qtwidgets
target="/opt/allieos"
install -d "$target" "/usr/local/bin" "/usr/libexec/allieos" \
  "/usr/share/allieos/profiles" "/usr/share/backgrounds/allieos" \
  "/usr/share/plymouth/themes/allieos"
install -d "$target/allieos/pathology" "$target/docs/third-party"
install -m644 allieos/*.py "$target/allieos/"
install -m644 allieos/pathology/*.py "$target/allieos/pathology/"
install -m644 docs/*.md "$target/docs/"
install -m644 docs/third-party/*.md "$target/docs/third-party/"
install -m644 config/profiles/*.toml "/usr/share/allieos/profiles/"
install -m755 scripts/install-{micromanager,pathology-platform}.sh "/usr/libexec/allieos/"
install -m644 branding/allieos-wallpaper.svg "/usr/share/backgrounds/allieos/"
install -m644 branding/plymouth/allieos/* "/usr/share/plymouth/themes/allieos/"
for asset in field cell nucleus focus-ring scan-line; do
  rsvg-convert -o "/usr/share/plymouth/themes/allieos/$asset.png" \
    "branding/plymouth/allieos/$asset.svg"
done
cat > "/usr/share/plymouth/themes/allieos/allieos.plymouth" <<'EOF'
[Plymouth Theme]
Name=AllieOS
Description=AllieOS boot animation
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/allieos
ScriptFile=/usr/share/plymouth/themes/allieos/allieos.script
UseFirmwareBackground=false
EOF
themes=/usr/share/plymouth/themes
cat > "$themes/allieos/allieos-text.plymouth" <<'EOF'
[Plymouth Theme]
Name=AllieOS
Description=AllieOS text boot progress
ModuleName=ubuntu-text

[ubuntu-text]
title=AllieOS
black=0x070b13
white=0xe8f7f5
brown=0x82d1cc
blue=0x111b25
EOF
if command -v update-alternatives >/dev/null; then
  update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth \
    /usr/share/plymouth/themes/allieos/allieos.plymouth 100
  update-alternatives --set default.plymouth /usr/share/plymouth/themes/allieos/allieos.plymouth
  if compgen -G '/usr/lib/*/plymouth/ubuntu-text.so' >/dev/null; then
    update-alternatives --install "$themes/text.plymouth" text.plymouth "$themes/allieos/allieos-text.plymouth" 100
    update-alternatives --set text.plymouth "$themes/allieos/allieos-text.plymouth"
  fi
fi
install -d /etc/plymouth
cat > /etc/plymouth/plymouthd.conf <<'EOF'
[Daemon]
Theme=allieos
ShowDelay=0
EOF
if [[ -e /etc/default/grub ]]; then
  if grep -q '^GRUB_DISTRIBUTOR=' /etc/default/grub; then
    sed -i 's/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="AllieOS"/' /etc/default/grub
  else
    printf '\nGRUB_DISTRIBUTOR="AllieOS"\n' >> /etc/default/grub
  fi
fi
if [[ -e /etc/os-release ]]; then
  sed -i 's/^NAME=.*/NAME="AllieOS"/; s/^PRETTY_NAME=.*/PRETTY_NAME="AllieOS 0.1.0 (Rainbow Dress)"/' /etc/os-release
fi
if [[ -e /etc/lsb-release ]]; then
  sed -i 's/^DISTRIB_ID=.*/DISTRIB_ID=AllieOS/; s/^DISTRIB_DESCRIPTION=.*/DISTRIB_DESCRIPTION="AllieOS 0.1.0 (Rainbow Dress)"/' /etc/lsb-release
fi
cat > "/etc/allieos-release" <<'EOF'
AllieOS 0.1.0 — a pathology and laboratory workstation.

Explore microscopy and whole-slide imaging, manage local DICOM studies with an
offline-capable archive, and choose from six profiles for clinical, laboratory,
research, engineering, and student workflows. Use alliectl to view profiles and
apply one to this system.
EOF
cat > "/usr/local/bin/alliectl" <<'PY'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.cli import main
raise SystemExit(main())
PY
chmod 755 "/usr/local/bin/alliectl"
bash scripts/install-desktop.sh "$PWD"
cat > /usr/local/bin/allie-recovery <<'PY'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/allieos")
from allieos.recovery import main
raise SystemExit(main())
PY
chmod 755 /usr/local/bin/allie-recovery
# The live image has no root block device. build-image.sh updates its GRUB menus.
if [[ ${ALLIEOS_IMAGE_BUILD:-0} != 1 ]] && command -v update-grub >/dev/null; then
  update-grub
fi
if command -v update-initramfs >/dev/null && compgen -G '/boot/initrd.img-*' >/dev/null; then
  update-initramfs -u -k all
fi
