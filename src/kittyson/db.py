"""The PostgreSQL database: the connections to it, and the tables (schema.sql).

The SQL is where its data belongs: the cats' in cats/daily.py, the quotes' in quotes/daily.py, the
votes' in ratings.py. Each of them is handed this one Database. It takes only SQL written out in
the code (LiteralString): what comes from outside goes into `params`, never into the text.
"""

from pathlib import Path
from typing import Any, LiteralString

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")


class Database:
    def __init__(self, url: str):
        self._pool = AsyncConnectionPool(
            url,
            min_size=1,
            max_size=5,
            open=False,
            timeout=5,  # seconds a request waits for a connection while the database is down
            kwargs={"autocommit": True, "row_factory": dict_row},
            check=AsyncConnectionPool.check_connection,  # after the database restarted, old connections are replaced
        )

    async def open(self) -> None:
        """Connect and see to it that the tables are there. Raises when the database does not answer."""
        await self._pool.open(wait=True, timeout=30)
        async with self._pool.connection() as conn:
            await conn.execute(SCHEMA.read_bytes())

    async def close(self) -> None:
        await self._pool.close()

    async def run(self, sql: LiteralString, params: dict[str, Any] | None = None) -> None:
        async with self._pool.connection() as conn:
            await conn.execute(sql, params)

    async def all(self, sql: LiteralString, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        async with self._pool.connection() as conn:
            return await (await conn.execute(sql, params)).fetchall()

    async def one(self, sql: LiteralString, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        async with self._pool.connection() as conn:
            return await (await conn.execute(sql, params)).fetchone()
