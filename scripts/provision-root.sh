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
packages=$(python3 -m allieos.cli --profile-dir config/profiles packages)
mapfile -t targets <<< "$packages"
apt-get "${apt_options[@]}" --simulate install --no-remove -- "${targets[@]}"
apt-get "${apt_options[@]}" install -y --no-remove -- "${targets[@]}"
bash scripts/install-allieos.sh
/usr/libexec/allieos/install-micromanager.sh
/usr/libexec/allieos/install-pathology-platform.sh
apt-get clean
test -x /usr/local/bin/micromanager
test -x /usr/local/bin/allie-pathology
/usr/local/bin/alliectl list
dpkg-query -W -f='${db:Status-Status}\t${Package}\t${Version}\t${Architecture}\n' |
  awk -F '\t' '$1 == "installed" && ($4 == "amd64" || $4 == "all") {print $2 "\t" $3 "\t" $4}' |
  sort > /run/dpkg.tsv
