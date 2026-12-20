import sqlite3
from contextlib import closing

import pytest

from app.db.connection import connect_db
from app.db.migrations import run_migrations


def test_ordered_migrations_enable_foreign_keys_and_create_all_tables(tmp_path):
    database_path = tmp_path / "schema.sqlite"
    with closing(connect_db(str(database_path))) as db:
        run_migrations(db)
        tables = {
            row["name"]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert {"clinic", "users", "login_sessions", "attendance_records", "session_feedback"} <= tables


def test_unique_email_and_foreign_key_constraints_are_enforced(tmp_path):
    with closing(connect_db(str(tmp_path / "schema.sqlite"))) as db:
        run_migrations(db)
        db.execute(
            """INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
               VALUES ('doctor-1', 'doctor', 'doctor@example.com', 'Doctor', 'hash', 1)"""
        )
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(
                """INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
                   VALUES ('doctor-2', 'patient', 'doctor@example.com', 'Other', 'hash', 1)"""
            )
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(
                """INSERT INTO login_sessions (id, user_id, token_hash, expires_at)
                   VALUES ('session-1', 'missing-user', 'token-hash', '2030-01-01T00:00:00Z')"""
            )


def test_transaction_rolls_back_related_writes(tmp_path):
    with closing(connect_db(str(tmp_path / "schema.sqlite"))) as db:
        run_migrations(db)
        with pytest.raises(RuntimeError, match="forced failure"):
            with db:
                db.execute(
                    """INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
                       VALUES ('doctor-1', 'doctor', 'doctor@example.com', 'Doctor', 'hash', 1)"""
                )
                raise RuntimeError("forced failure")
        assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 0
