import sqlite3
import tempfile
import unittest
from pathlib import Path

from allieos.pathology import PathologyStore
from allieos.recovery import snapshot, verify


class RecoveryTests(unittest.TestCase):
    def test_online_backup_restore_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            source, backup, restored = [
                Path(directory) / name for name in ("live", "backup", "restored")
            ]
            store = PathologyStore(source)
            store.initialize()
            with store.connect() as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                patient = store.create_patient(
                    "TEST-1", "Synthetic Patient", actor="demo"
                )
                snapshot(source, backup)
            with self.assertRaises(FileExistsError):
                snapshot(backup, source)
            snapshot(backup, restored)
            self.assertEqual(
                PathologyStore(restored).get_patient(patient)["mrn"], "TEST-1"
            )
            verify(restored)

    def test_wrong_database_is_rejected_and_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / "wrong", Path(directory) / "copy"
            sqlite3.connect(source).close()
            with self.assertRaises(sqlite3.DatabaseError):
                snapshot(source, output)
            self.assertFalse(output.exists())
