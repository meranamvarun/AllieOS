"""Create and restore consistent snapshots without replacing an existing database."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys

from .pathology import PathologyStore

DEFAULT_DATABASE = Path.home() / ".local/share/allieos/pathology.db"


def verify(path: Path) -> None:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("database integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("broken references")
        if db.execute("SELECT version FROM schema_version").fetchall() != [(1,)]:
            raise ValueError("unsupported database schema")
        for table in (
            "patients",
            "cases",
            "doctors",
            "specimens",
            "blocks",
            "slides",
            "reports",
            "report_versions",
            "audit_events",
        ):
            db.execute(f"SELECT 1 FROM {table} LIMIT 0")
    if not PathologyStore(path).verify_audit_chain():
        raise ValueError("audit verification failed")


def snapshot(source: Path, destination: Path) -> None:
    """SQLite online backup includes committed WAL pages. Never overwrite a file."""
    if not source.is_file():
        raise ValueError(f"database does not exist: {source}")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            with closing(sqlite3.connect(destination)) as copy:
                db.backup(copy)
        verify(destination)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("action", choices=("backup", "restore", "verify"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "verify":
            verify(args.file)
        elif args.action == "backup":
            snapshot(args.database, args.file)
        else:
            snapshot(args.file, args.database)
    except (OSError, sqlite3.Error, ValueError) as error:
        print(f"allie-recovery: {error}", file=sys.stderr)
        return 2
    print(f"{args.action} verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
