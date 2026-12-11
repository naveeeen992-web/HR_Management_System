"""Minimal async DBAPI shim over stdlib sqlite3 when aiosqlite is not installed."""

import sqlite3
from types import SimpleNamespace
from typing import Any

DatabaseError = sqlite3.DatabaseError
Error = sqlite3.Error
IntegrityError = sqlite3.IntegrityError
NotSupportedError = sqlite3.NotSupportedError
OperationalError = sqlite3.OperationalError
ProgrammingError = sqlite3.ProgrammingError
sqlite_version = sqlite3.sqlite_version
sqlite_version_info = sqlite3.sqlite_version_info
paramstyle = "qmark"


class AsyncCursorShim:
    """Async wrapper around sqlite3.Cursor for SQLAlchemy's aiosqlite dialect."""

    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cursor = cursor

    @property
    def description(self):
        return self._cursor.description

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def lastrowid(self) -> int:
        return self._cursor.lastrowid

    @property
    def arraysize(self) -> int:
        return self._cursor.arraysize

    @arraysize.setter
    def arraysize(self, value: int) -> None:
        self._cursor.arraysize = value

    async def execute(self, sql: str, parameters: Any = ()) -> "AsyncCursorShim":
        self._cursor.execute(sql, parameters or ())
        return self

    async def executemany(self, sql: str, seq_of_parameters: Any) -> "AsyncCursorShim":
        self._cursor.executemany(sql, seq_of_parameters)
        return self

    async def fetchone(self):
        return self._cursor.fetchone()

    async def fetchmany(self, size: int | None = None):
        return self._cursor.fetchmany(size) if size is not None else self._cursor.fetchmany()

    async def fetchall(self):
        return self._cursor.fetchall()

    async def close(self) -> None:
        self._cursor.close()


class AsyncConnectionShim:
    """Async wrapper around sqlite3.Connection supporting awaitable DBAPI operations."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._thread = SimpleNamespace(daemon=True)

    def __await__(self):
        async def _ready():
            return self

        return _ready().__await__()

    @property
    def isolation_level(self):
        return self._conn.isolation_level

    @isolation_level.setter
    def isolation_level(self, value) -> None:
        self._conn.isolation_level = value

    async def cursor(self, server_side: bool = False) -> AsyncCursorShim:
        return AsyncCursorShim(self._conn.cursor())

    async def commit(self) -> None:
        self._conn.commit()

    async def rollback(self) -> None:
        self._conn.rollback()

    async def close(self) -> None:
        self._conn.close()

    def stop(self) -> None:
        self._conn.close()

    async def create_function(self, *args, **kwargs) -> None:
        self._conn.create_function(*args, **kwargs)


Connection = AsyncConnectionShim
Cursor = AsyncCursorShim


def connect(*args, **kwargs) -> AsyncConnectionShim:
    """Open a sqlite3 connection wrapped for SQLAlchemy async execution."""
    kwargs.setdefault("check_same_thread", False)
    return AsyncConnectionShim(sqlite3.connect(*args, **kwargs))
