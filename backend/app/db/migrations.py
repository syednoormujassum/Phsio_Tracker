from __future__ import annotations

import sqlite3
from pathlib import Path

from app.db.connection import MySQLConnection

MIGRATIONS_DIRECTORY = Path(__file__).with_name("migrations")
MYSQL_MIGRATIONS_DIRECTORY = MIGRATIONS_DIRECTORY / "mysql"


def _migration_files(directory: Path):
    return sorted(
        path
        for path in directory.glob("[0-9][0-9][0-9]_[a-z0-9_]*.sql")
        if path.is_file()
    )


def _run_mysql_migrations(db: MySQLConnection) -> None:
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
          name VARCHAR(255) PRIMARY KEY,
          applied_at VARCHAR(32) NOT NULL
            DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ'))
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )
    db.commit()
    applied = {row["name"] for row in db.execute("SELECT name FROM schema_migrations").fetchall()}
    for migration in _migration_files(MYSQL_MIGRATIONS_DIRECTORY):
        if migration.name in applied:
            continue
        for statement in migration.read_text(encoding="utf-8").split(";"):
            if statement.strip():
                db.execute(statement)
        db.execute("INSERT INTO schema_migrations (name) VALUES (?)", (migration.name,))
        db.commit()


def run_migrations(db: sqlite3.Connection | MySQLConnection) -> None:
    if isinstance(db, MySQLConnection):
        _run_mysql_migrations(db)
        return
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
          name TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        )
        """
    )
    applied = {row["name"] for row in db.execute("SELECT name FROM schema_migrations")}
    for migration in _migration_files(MIGRATIONS_DIRECTORY):
        if migration.name in applied:
            continue
        sql = migration.read_text(encoding="utf-8")
        script = (
            "BEGIN IMMEDIATE;\n"
            f"{sql}\n"
            "INSERT INTO schema_migrations (name) VALUES ("
            f"'{migration.name}');\nCOMMIT;"
        )
        try:
            db.executescript(script)
        except sqlite3.Error:
            if db.in_transaction:
                db.rollback()
            raise


def transaction(db: sqlite3.Connection | MySQLConnection):
    class Transaction:
        def __enter__(self):
            if isinstance(db, MySQLConnection):
                db.begin()
            else:
                db.execute("BEGIN IMMEDIATE")
            return db

        def __exit__(self, error_type, error, _traceback):
            if error_type is not None:
                db.rollback()
                return False
            db.commit()
            return False

    return Transaction()
