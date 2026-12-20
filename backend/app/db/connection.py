from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from app.core.config import Settings


class DatabaseError(Exception):
    def __init__(self, message: str, *, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class DatabaseIntegrityError(DatabaseError):
    pass


DATABASE_ERRORS = (sqlite3.Error, DatabaseError)
DATABASE_INTEGRITY_ERRORS = (sqlite3.IntegrityError, DatabaseIntegrityError)


class DatabaseRow(dict):
    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class MySQLCursor:
    def __init__(self, cursor) -> None:
        self._cursor = cursor
        self._rowcount = cursor.rowcount
        self._lastrowid = cursor.lastrowid
        self._closed = False

    def fetchone(self) -> DatabaseRow | None:
        if self._closed:
            return None
        try:
            row = self._cursor.fetchone()
            return DatabaseRow(row) if row is not None else None
        except pymysql.MySQLError:
            raise DatabaseError("MySQL query result could not be read.") from None
        finally:
            self._cursor.close()

    def fetchall(self) -> list[DatabaseRow]:
        if self._closed:
            return []
        try:
            return [DatabaseRow(row) for row in self._cursor.fetchall()]
        except pymysql.MySQLError:
            raise DatabaseError("MySQL query results could not be read.") from None
        finally:
            self._cursor.close()

    @property
    def rowcount(self) -> int:
        return self._rowcount

    @property
    def lastrowid(self) -> int | None:
        return self._lastrowid

    def close(self) -> None:
        if not self._closed:
            self._cursor.close()
            self._closed = True


class MySQLConnection:
    dialect = "mysql"

    def __init__(self, connection) -> None:
        self._connection = connection

    def execute(self, sql: str, parameters=None) -> MySQLCursor:
        cursor = self._connection.cursor(DictCursor)
        try:
            cursor.execute(translate_sql_for_mysql(sql), parameters)
        except pymysql.err.IntegrityError as error:
            cursor.close()
            code = error.args[0] if error.args and isinstance(error.args[0], int) else None
            raise DatabaseIntegrityError("MySQL integrity constraint failed.", code=code) from None
        except pymysql.MySQLError as error:
            cursor.close()
            code = error.args[0] if error.args and isinstance(error.args[0], int) else None
            raise DatabaseError("MySQL query failed.", code=code) from None
        result = MySQLCursor(cursor)
        if cursor.description is None:
            result.close()
        return result

    def executemany(self, sql: str, parameter_sets) -> MySQLCursor:
        cursor = self._connection.cursor(DictCursor)
        try:
            cursor.executemany(translate_sql_for_mysql(sql), parameter_sets)
        except pymysql.err.IntegrityError as error:
            cursor.close()
            code = error.args[0] if error.args and isinstance(error.args[0], int) else None
            raise DatabaseIntegrityError("MySQL integrity constraint failed.", code=code) from None
        except pymysql.MySQLError as error:
            cursor.close()
            code = error.args[0] if error.args and isinstance(error.args[0], int) else None
            raise DatabaseError("MySQL query failed.", code=code) from None
        result = MySQLCursor(cursor)
        if cursor.description is None:
            result.close()
        return result

    def begin(self) -> None:
        try:
            self._connection.begin()
        except pymysql.MySQLError:
            raise DatabaseError("Could not begin the MySQL transaction.") from None

    def commit(self) -> None:
        try:
            self._connection.commit()
        except pymysql.MySQLError:
            raise DatabaseError("Could not commit the MySQL transaction.") from None

    def rollback(self) -> None:
        try:
            self._connection.rollback()
        except pymysql.MySQLError:
            raise DatabaseError("Could not roll back the MySQL transaction.") from None

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> MySQLConnection:
        return self

    def __exit__(self, error_type, error, _traceback) -> bool:
        if error_type is not None:
            self.rollback()
            return False
        self.commit()
        return False


DatabaseConnection = sqlite3.Connection | MySQLConnection


def translate_sql_for_mysql(sql: str) -> str:
    sql = re.sub(r"\s+COLLATE\s+NOCASE\b", "", sql, flags=re.IGNORECASE)
    return sql.replace("?", "%s")


def connect_db(database: str | Path | Settings) -> DatabaseConnection:
    if isinstance(database, Settings) and database.database_engine == "mysql":
        try:
            connection = pymysql.connect(
                host=database.sql_host,
                port=database.sql_port,
                user=database.sql_username,
                password=database.sql_password,
                database=database.sql_db,
                charset="utf8mb4",
                cursorclass=DictCursor,
                connect_timeout=5,
                read_timeout=10,
                write_timeout=10,
                autocommit=False,
            )
        except pymysql.MySQLError:
            raise DatabaseError("Could not connect to the configured MySQL database.") from None
        return MySQLConnection(connection)
    database_path = database.database_path if isinstance(database, Settings) else database
    db = sqlite3.connect(str(database_path), timeout=5.0, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 5000")
    return db


def initialize_database(database: str | Path | Settings) -> None:
    if isinstance(database, Settings) and database.database_engine == "mysql":
        db = connect_db(database)
        try:
            from app.db.migrations import run_migrations

            run_migrations(db)
        finally:
            db.close()
        return

    database_path = database.database_path if isinstance(database, Settings) else database
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = connect_db(path)
    try:
        db.execute("PRAGMA journal_mode = WAL")
        from app.db.migrations import run_migrations

        run_migrations(db)
    finally:
        db.close()
