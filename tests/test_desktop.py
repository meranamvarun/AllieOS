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


if __name__ == "__main__":
    unittest.main()
