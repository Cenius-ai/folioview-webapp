"""SQLite access helpers.

One connection per unit of work keeps the async handlers simple and avoids the
cross-thread pitfalls of a shared sqlite connection. All values are bound as
parameters — see the individual call sites.
"""

from __future__ import annotations

import pathlib
from contextlib import asynccontextmanager
from typing import AsyncIterator

import aiosqlite

from . import config


async def connect() -> aiosqlite.Connection:
    conn = await aiosqlite.connect(config.DATABASE_PATH)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON")
    await conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@asynccontextmanager
async def db() -> AsyncIterator[aiosqlite.Connection]:
    conn = await connect()
    try:
        yield conn
    finally:
        await conn.close()


async def init_schema() -> None:
    """Create the data directory and every table. Safe to run repeatedly."""
    pathlib.Path(config.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    schema_sql = (config.PACKAGE_DIR / "schema.sql").read_text(encoding="utf-8")
    async with db() as conn:
        await conn.execute("PRAGMA journal_mode = WAL")
        await conn.executescript(schema_sql)
        await conn.commit()
