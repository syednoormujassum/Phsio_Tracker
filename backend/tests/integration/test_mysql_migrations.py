from __future__ import annotations

import os

import pytest

from app.core.config import Settings, validate_database_settings
from app.db.connection import connect_db, initialize_database


@pytest.mark.skipif(
    not os.getenv("TEST_MYSQL_DATABASE"),
    reason="Set TEST_MYSQL_DATABASE to a fresh, disposable MySQL schema to run MySQL integration tests.",
)
def test_mysql_migrations_create_equivalent_schema():
    settings = validate_database_settings(
        Settings(
            database_engine="mysql",
            sql_host=os.getenv("TEST_MYSQL_HOST", "127.0.0.1"),
            sql_port=int(os.getenv("TEST_MYSQL_PORT", "3306")),
            sql_db=os.environ["TEST_MYSQL_DATABASE"],
            sql_username=os.getenv("TEST_MYSQL_USERNAME", ""),
            sql_password=os.getenv("TEST_MYSQL_PASSWORD", ""),
        )
    )
    initialize_database(settings)
    db = connect_db(settings)
    try:
        migrations = db.execute("SELECT name FROM schema_migrations ORDER BY name").fetchall()
        foreign_keys = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM information_schema.REFERENTIAL_CONSTRAINTS
            WHERE CONSTRAINT_SCHEMA = ?
            """,
            (settings.sql_db,),
        ).fetchone()
        assert len(migrations) == 7
        assert foreign_keys["total"] >= 10
    finally:
        db.close()
