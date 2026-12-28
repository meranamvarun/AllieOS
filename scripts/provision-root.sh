#!/usr/bin/env bash
# Runs inside the extracted AllieOS base filesystem in a private mount namespace.
set -euo pipefail
cd /run/allieos
export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C.UTF-8 HOME=/root GIT_TERMINAL_PROMPT=0
export DEBCONF_NONINTERACTIVE_SEEN=true
[[ -x /usr/bin/plasmashell ]] || { echo "Missing Plasma desktop" >&2; exit 1; }

# Live media can ship with only a cdrom source. Keep build sources temporary.
cat > /run/ubuntu.list <<'EOF'
deb http://archive.ubuntu.com/ubuntu resolute main restricted universe multiverse
deb http://archive.ubuntu.com/ubuntu resolute-updates main restricted universe multiverse
deb http://security.ubuntu.com/ubuntu resolute-security main restricted universe multiverse
EOF
apt_options=(-o Acquire::Retries=4 -o APT::Update::Error-Mode=any -o Dir::Etc::sourcelist=/run/ubuntu.list -o Dir::Etc::sourceparts=-)
apt-get "${apt_options[@]}" update
edition=${ALLIEOS_EDITION:-complete}
packages=$(python3 -m allieos.cli --profile-dir config/profiles packages --edition "$edition")
components=$(python3 -m allieos.cli --profile-dir config/profiles components --edition "$edition")
mapfile -t targets <<< "$packages"
apt-get "${apt_options[@]}" --simulate install --no-remove -- "${targets[@]}"
apt-get "${apt_options[@]}" install -y --no-remove -- "${targets[@]}"
ALLIEOS_IMAGE_BUILD=1 bash scripts/install-allieos.sh
bash scripts/build-live-prompt.sh "${apt_options[@]}"
printf '%s\n' "$edition" > /etc/allieos-edition
for component in $components; do
  case "$component" in
    micro-manager) /usr/libexec/allieos/install-micromanager.sh; test -x /usr/local/bin/micromanager ;;
    pathology-platform) /usr/libexec/allieos/install-pathology-platform.sh; test -x /usr/local/bin/allie-pathology ;;
    *) echo "Unknown component: $component" >&2; exit 1 ;;
  esac
done
command -v plasma-apply-wallpaperimage
command -v busctl
command -v xdg-user-dir
# Kubuntu seeds these links into both live and installed user accounts.
rm -f /etc/skel/Desktop/org.kfocus.web.howtos.desktop \
      /etc/skel/Desktop/org.kubuntu.web.home.desktop
rsvg-convert -o /usr/share/backgrounds/allieos/allieos-wallpaper.png branding/allieos-wallpaper.svg
# Give Plasma a native wallpaper package before it creates the first desktop.
wallpaper=/usr/share/wallpapers/AllieOS
install -Dm644 /usr/share/backgrounds/allieos/allieos-wallpaper.png \
  "$wallpaper/contents/images/1920x1080.png"
cat > "$wallpaper/metadata.json" <<'EOF'
{"KPlugin":{"Id":"AllieOS","Name":"AllieOS Rainbow Dress"}}
EOF
for defaults in /usr/share/plasma/look-and-feel/*/contents/defaults; do
  [[ -f "$defaults" ]] || continue
  if grep -q '^Image=Kubuntu$' "$defaults"; then
    sed -i '/^\[Wallpaper\]$/,/^\[/s/^Image=Kubuntu$/Image=AllieOS/' "$defaults"
  fi
done
cat > /etc/xdg/autostart/allieos-plasma.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=AllieOS Desktop Setup
OnlyShowIn=KDE;
Exec=/usr/bin/python3 /opt/allieos/allieos/plasma.py
X-KDE-autostart-phase=2
EOF
apt-get clean
test -x /usr/local/bin/allieos-welcome
/usr/bin/python3 -c 'from PySide6 import QtWidgets'
/usr/local/bin/alliectl list
dpkg-query -W -f='${db:Status-Status}\t${Package}\t${Version}\t${Architecture}\n' |
  awk -F '\t' '$1 == "installed" && ($4 == "amd64" || $4 == "all") {print $2 "\t" $3 "\t" $4}' |
  sort > /run/dpkg.tsv
