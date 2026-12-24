from contextlib import contextmanager
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings

_pool: ConnectionPool | None = None


def _configure(conn: psycopg.Connection) -> None:
    register_vector(conn)


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=8,
            kwargs={"row_factory": dict_row},
            configure=_configure,
            open=True,
        )
    return _pool


@contextmanager
def connect():
    with pool().connection() as conn:
        yield conn


def migrate() -> None:
    sql = (Path(__file__).parent / "schema.sql").read_text()
    # Register the vector type only after the extension exists.
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        conn.execute(sql)
