from __future__ import annotations

import sqlite3
from pathlib import Path

from app.db.connection import connect_db


def backup_database(source: sqlite3.Connection, backup_path: str | Path) -> Path:
    destination = Path(backup_path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = sqlite3.connect(destination)
    try:
        source.backup(backup)
    finally:
        backup.close()
    return destination


def restore_database(backup_path: str | Path, database_path: str | Path) -> Path:
    source_path = Path(backup_path).expanduser().resolve()
    destination_path = Path(database_path).expanduser().resolve()
    if source_path == destination_path:
        raise ValueError("The backup and destination database paths must be different.")
    if not source_path.is_file():
        raise FileNotFoundError(f"Backup file does not exist: {source_path}")
    source = sqlite3.connect(f"{source_path.as_uri()}?mode=ro", uri=True)
    try:
        integrity = source.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise sqlite3.DatabaseError("Backup failed SQLite integrity validation.")
        tables = {
            row[0]
            for row in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        if not {"schema_migrations", "clinic", "users"} <= tables:
            raise sqlite3.DatabaseError("Backup does not contain a valid attendance database.")
        if source.execute("PRAGMA foreign_key_check").fetchone():
            raise sqlite3.DatabaseError("Backup contains invalid foreign-key references.")
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination = connect_db(destination_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()
    return destination_path
