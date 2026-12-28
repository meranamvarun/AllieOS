"""Set up each AllieOS image user's Plasma desktop once, after Casper runs."""

import json
from pathlib import Path
import re
import subprocess
import time
from tempfile import NamedTemporaryFile


WALLPAPER = "/usr/share/backgrounds/allieos/allieos-wallpaper.png"
WALLPAPER_PACKAGE = "/usr/share/wallpapers/AllieOS"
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


def setup_links(desktop, live):
    desktop.mkdir(parents=True, exist_ok=True)
    if live:
        customize_live_links(desktop)
    for source in LAUNCHERS:
        target = desktop / source.name
        if source.is_file() and not target.exists() and not target.is_symlink():
            with target.open("xb") as stream:
                stream.write(source.read_bytes())
            target.chmod(0o755)


def current_wallpaper():
    result = subprocess.run(
        ["busctl", "--user", "--timeout=3s", "--json=short", "call",
         "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell",
         "wallpaper", "u", "0"], capture_output=True, text=True,
    )
    if result.returncode:
        return None
    settings = json.loads(result.stdout)["data"][0]
    if settings.get("wallpaperPlugin", {}).get("data") != "org.kde.image":
        return None
    image = settings.get("Image", {}).get("data", "").removeprefix("file://")
    if image.rstrip("/") in ("AllieOS", WALLPAPER_PACKAGE) or image.startswith(WALLPAPER_PACKAGE + "/contents/"):
        return WALLPAPER
    return image or None


def setup(desktop, marker, live):
    if marker.exists():
        return
    if desktop is not None:
        setup_links(desktop, live)

    # The command can succeed before Plasma has finished loading its layout.
    # Wait for the active desktop to retain the image across two reads.
    confirmed = False
    for _ in range(15):
        image = current_wallpaper()
        if image == WALLPAPER and confirmed:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()
            return
        confirmed = image == WALLPAPER
        if not confirmed:
            subprocess.run(["plasma-apply-wallpaperimage", WALLPAPER])
        time.sleep(2)
    raise RuntimeError("Plasma wallpaper unavailable, will retry at next login")


if __name__ == "__main__":
    marker = Path.home() / ".local/state/allieos/plasma-configured"
    if not marker.exists():
        desktop = Path(subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip())
        if not desktop.is_absolute() or desktop == Path.home():
            desktop = None
        live = Path("/cdrom/.disk/info").is_file() or "boot=casper" in Path("/proc/cmdline").read_text().split()
        setup(desktop, marker, live)
