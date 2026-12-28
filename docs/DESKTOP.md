# AllieOS Welcome and Control Center

The KDE desktop installer adds **AllieOS Control Center** to the application
menu and opens **AllieOS Welcome** at the first login for each user. It provides profile previews and
applies a selected role through `pkexec /usr/local/bin/alliectl apply PROFILE --yes`, so package changes
always use the standard administrator authorization dialog.

The Services tab shows running service status. Diagnostics show the AllieOS
release, applied profile state, and system information. Updates remain managed
by Ubuntu Discover or `sudo apt update` and `sudo apt upgrade`; the Control
Center does not silently install updates. Storage reports the home filesystem.
The settings recovery action saves KDE appearance preferences from `kdeglobals`, `plasmarc` and `kcminputrc` under `~/AllieOS-Recovery` for the current user. The
pathology database recovery action asks `allie-recovery` to write a `.db` backup
to the selected path as the logged-in user.

Install as part of a root-run image installation:

```sh
scripts/install-desktop.sh [path/to/AllieOS/source]
```

PySide6 must be installed by the image package configuration. The installer
does not add packages or change privileges. Remove
`/etc/xdg/autostart/allieos-welcome.desktop` to disable the welcome window at
login while keeping the Control Center available in the menu.

## Desktop after login

On the ISO, the first Plasma login sets the AllieOS Rainbow Dress wallpaper
and adds Control Center. Laboratory and Complete also show AllieOS Pathology
and Micro-Manager. In the live session, Install AllieOS runs the base image's
Calamares command. The image omits the Kubuntu Website and HOW-TO Guides
links from the desktop template for both live and installed accounts.

To verify, boot offline, choose Try AllieOS and check the desktop on each
display. Open the installer and cancel before making disk changes. On a fresh
installation, check that the live installer is absent. Change the wallpaper,
remove a shortcut and log in again. Both changes should persist. The setup
marker is stored at `~/.local/state/allieos/plasma-configured`. Setup checks
the first screen twice, two seconds apart, before saving the marker. The
wallpaper is also available in Plasma's wallpaper picker as **AllieOS Rainbow
Dress**. On older images that already completed setup, run this once in
Konsole as the logged-in user to replace the Kubuntu background:

```sh
plasma-apply-wallpaperimage /usr/share/backgrounds/allieos/allieos-wallpaper.png
```
