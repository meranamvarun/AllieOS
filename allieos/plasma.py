"""Set up each AllieOS image user's Plasma desktop once, after Casper runs."""

from pathlib import Path
import re
import subprocess
import time
from tempfile import NamedTemporaryFile


WALLPAPER = "/usr/share/backgrounds/allieos/allieos-wallpaper.png"
LAUNCHERS = (
    Path("/usr/share/applications/allieos-control-center.desktop"),
    Path("/usr/local/share/applications/org.allieos.Pathology.desktop"),
    Path("/usr/local/share/applications/org.micro-manager.MicroManager.desktop"),
)


def customize_live_links(desktop):
    for entry in desktop.glob("*.desktop"):
        if not entry.is_file():
            continue
        text = entry.read_text(encoding="utf-8", errors="surrogateescape")
        if re.search(r"^Name=(?:HOW-TO Guides|Kubuntu Website)$", text, re.M | re.I):
            entry.unlink()
        elif entry.name == "kubuntu-calamares.desktop":
            # Preserve the original command, icon and any separate desktop actions.
            header, sep, actions = text.partition("\n[")
            header = re.sub(r"^(Name(?:\[.*?\])?)=.*$", r"\1=Install AllieOS",
                            header, flags=re.M)
            header = re.sub(r"^(Comment(?:\[.*?\])?=.*?)Kubuntu", r"\1AllieOS",
                            header, flags=re.M | re.I)
            with NamedTemporaryFile(mode="w", dir=desktop, delete=False,
                                    encoding="utf-8", errors="surrogateescape") as stream:
                stream.write(header + sep + actions)
                replacement = Path(stream.name)
            replacement.chmod(0o755)
            replacement.replace(entry)


def setup(desktop, marker, live):
    if marker.exists():
        return
    desktop.mkdir(parents=True, exist_ok=True)
    if live:
        customize_live_links(desktop)
    for source in LAUNCHERS:
        target = desktop / source.name
        if source.is_file() and not target.exists() and not target.is_symlink():
            with target.open("xb") as stream:
                stream.write(source.read_bytes())
            target.chmod(0o755)

    # The session bus may be running before plasmashell accepts requests.
    for _ in range(15):
        if subprocess.run(["plasma-apply-wallpaperimage", WALLPAPER]).returncode == 0:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()
            return
        time.sleep(2)
    raise RuntimeError("Plasma wallpaper unavailable, will retry at next login")


if __name__ == "__main__":
    marker = Path.home() / ".local/state/allieos/plasma-configured"
    if not marker.exists():
        desktop = Path(subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip())
        if desktop.is_absolute() and desktop != Path.home():
            live = Path("/cdrom/.disk/info").is_file() or "boot=casper" in Path("/proc/cmdline").read_text().split()
            setup(desktop, marker, live)
