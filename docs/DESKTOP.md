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
