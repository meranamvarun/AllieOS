import json
import tempfile
import tarfile
import os
import unittest
from unittest.mock import patch
from pathlib import Path

from allieos.desktop import backup_user_settings, storage_summary


class DesktopTests(unittest.TestCase):
    def test_storage_summary_is_text(self):
        self.assertIsInstance(storage_summary(), str)

    def test_settings_backup_uses_selected_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            home = base / "home"
            home.mkdir()
            (home / ".config").mkdir()
            (home / ".config" / "prefs").write_text("ok", encoding="utf-8")
            (home / ".config" / "kdeglobals").write_text(
                "[General]\n", encoding="utf-8"
            )
            with patch("pathlib.Path.home", return_value=home):
                target = base / "backup"
                archive = backup_user_settings(target)
            self.assertEqual(archive.parent, target)
            self.assertTrue(archive.is_file())
            self.assertTrue(archive.name.startswith("kde-appearance-"))
            with tarfile.open(archive) as saved:
                self.assertEqual(saved.getnames(), [".config/kdeglobals"])
            if os.name == "posix":
                self.assertEqual(archive.stat().st_mode & 0o777, 0o600)


class PlasmaSetupTests(unittest.TestCase):
    def test_live_desktop(self):
        from allieos.plasma import customize_live_links

        with tempfile.TemporaryDirectory() as folder:
            desktop = Path(folder)
            for name in ("HOW-TO Guides", "Kubuntu Website", "My notes"):
                (desktop / (name + ".desktop")).write_text(
                    f"[Desktop Entry]\nName={name}\n", encoding="utf-8"
                )
            installer = desktop / "kubuntu-calamares.desktop"
            installer.write_text(
                "[Desktop Entry]\nName=Install Kubuntu 26.04\nName[fr]=Installer Kubuntu\n"
                "Exec=kubuntu-calamares --install\n[Desktop Action Help]\nName=Help\n",
                encoding="utf-8",
            )
            customize_live_links(desktop)
            self.assertEqual(sorted(p.name for p in desktop.iterdir()),
                             ["My notes.desktop", installer.name])
            text = installer.read_text(encoding="utf-8")
            self.assertIn("Name=Install AllieOS", text)
            self.assertIn("Name[fr]=Install AllieOS", text)
            self.assertIn("Exec=kubuntu-calamares --install", text)
            self.assertIn("Name=Help", text)

    @patch("allieos.plasma.time.sleep")
    @patch("allieos.plasma.subprocess.run")
    def test_first_login(self, run, sleep):
        from allieos import plasma

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            desktop = root / "Desktop"
            marker = root / "state" / "done"
            app = root / "control.desktop"
            app.write_bytes(b"control")
            run.return_value.returncode = 1
            with patch.object(plasma, "LAUNCHERS", (app, root / "missing.desktop")):
                with self.assertRaises(RuntimeError):
                    plasma.setup(desktop, marker, False)
                self.assertFalse(marker.exists())
                self.assertEqual(list(desktop.iterdir()), [desktop / app.name])
                with patch.object(plasma, "current_wallpaper", side_effect=[
                    None, plasma.WALLPAPER, "/usr/share/wallpapers/Kubuntu/",
                    plasma.WALLPAPER, plasma.WALLPAPER,
                ]):
                    run.reset_mock()
                    run.return_value.returncode = 0
                    plasma.setup(desktop, marker, False)
                self.assertEqual(run.call_count, 2)
                self.assertTrue(marker.exists())
                run.assert_called_with(["plasma-apply-wallpaperimage", plasma.WALLPAPER])
                run.reset_mock()
                (desktop / app.name).unlink()
                plasma.setup(desktop, marker, False)
                run.assert_not_called()
                self.assertEqual(list(desktop.iterdir()), [])

    @patch("allieos.plasma.time.sleep")
    @patch("allieos.plasma.subprocess.run")
    def test_wallpaper_without_desktop_folder(self, run, sleep):
        from allieos import plasma

        run.return_value.returncode = 0
        settings = {"wallpaperPlugin": {"type": "s", "data": "org.kde.image"},
                    "Image": {"type": "s", "data": "file://" + plasma.WALLPAPER}}
        run.return_value.stdout = json.dumps({"type": "a{sv}", "data": [settings]})
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / "done"
            plasma.setup(None, marker, False)
            self.assertTrue(marker.exists())
            self.assertEqual(run.call_count, 2)
            self.assertEqual(run.call_args.args[0][0], "busctl")
            settings["Image"]["data"] = "file:///usr/share/wallpapers/AllieOS/"
            run.return_value.stdout = json.dumps({"type": "a{sv}", "data": [settings]})
            self.assertEqual(plasma.current_wallpaper(), plasma.WALLPAPER)


if __name__ == "__main__":
    unittest.main()
