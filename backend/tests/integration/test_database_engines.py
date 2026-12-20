from __future__ import annotations

import pytest
import pymysql

from app.core.config import Settings, validate_settings
from app.db.connection import (
    DatabaseError,
    DatabaseIntegrityError,
    DatabaseRow,
    MySQLConnection,
    initialize_database,
    translate_sql_for_mysql,
)


class FakeCursor:
    def __init__(self, *, error=None):
        self.error = error
        self.sql = None
        self.parameters = None
        self.closed = False
        self.description = ("id",)
        self.rowcount = 1
        self.lastrowid = None

    def execute(self, sql, parameters):
        if self.error:
            raise self.error
        self.sql = sql
        self.parameters = parameters

    def fetchone(self):
        return {"id": "patient-1"}

    def close(self):
        self.closed = True


class FakeMySQLConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def cursor(self, _cursor_type):
        return self.fake_cursor


def test_mysql_sql_translation_handles_existing_sqlite_query_conventions():
    sql = translate_sql_for_mysql(
        "SELECT id FROM users WHERE id = ? ORDER BY display_name COLLATE NOCASE"
    )

    assert sql == "SELECT id FROM users WHERE id = %s ORDER BY display_name"


def test_database_row_supports_named_and_positional_access():
    row = DatabaseRow({"id": "patient-1", "active": 1})

    assert row["id"] == "patient-1"
    assert row[0] == "patient-1"
    assert dict(row) == {"id": "patient-1", "active": 1}


def test_mysql_connection_translates_sql_and_preserves_parameters():
    cursor = FakeCursor()
    db = MySQLConnection(FakeMySQLConnection(cursor))

    row = db.execute(
        "SELECT id FROM users WHERE id = ? ORDER BY display_name COLLATE NOCASE",
        ("patient-1",),
    ).fetchone()

    assert cursor.sql == "SELECT id FROM users WHERE id = %s ORDER BY display_name"
    assert cursor.parameters == ("patient-1",)
    assert row["id"] == "patient-1"
    assert cursor.closed


def test_mysql_constraint_errors_do_not_expose_database_values():
    cursor = FakeCursor(
        error=pymysql.err.IntegrityError(1062, "Duplicate entry 'patient@example.com'")
    )
    db = MySQLConnection(FakeMySQLConnection(cursor))

    with pytest.raises(DatabaseIntegrityError) as error:
        db.execute("INSERT INTO users (email_normalized) VALUES (?)", ("private@example.com",))

    assert error.value.code == 1062
    assert "private@example.com" not in str(error.value)
    assert "patient@example.com" not in str(error.value)
    assert cursor.closed


def test_mysql_settings_require_connection_details():
    settings = Settings(
        database_engine="mysql",
        session_secret="test-session-secret-with-more-than-32-characters",
    )

    with pytest.raises(ValueError, match="SQL_HOST, SQL_DB, and SQL_USERNAME"):
        validate_settings(settings)


def test_database_engine_rejects_unknown_values():
    settings = Settings(
        database_engine="postgres",
        session_secret="test-session-secret-with-more-than-32-characters",
    )

    with pytest.raises(ValueError, match="DATABASE_ENGINE"):
        validate_settings(settings)


def test_mysql_connection_failure_never_creates_a_sqlite_database(tmp_path):
    sqlite_path = tmp_path / "must-not-be-created.sqlite"
    settings = Settings(
        database_engine="mysql",
        database_path=str(sqlite_path),
        sql_host="127.0.0.1",
        sql_port=1,
        sql_db="physio_db",
        sql_username="test-user",
    )

    with pytest.raises(DatabaseError, match="configured MySQL database"):
        initialize_database(settings)

    assert not sqlite_path.exists()
