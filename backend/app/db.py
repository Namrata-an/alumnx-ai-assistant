"""A small wrapper around the PostgreSQL connection pool."""
from contextlib import contextmanager
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

pool = ConnectionPool(
    config.DATABASE_URL,
    min_size=1,
    max_size=5,
    open=False,
    check=ConnectionPool.check_connection,  # Neon closes idle connections
    kwargs={"row_factory": dict_row, "prepare_threshold": None},
)


def _connect():
    pool.open()  # does nothing when it is already open
    return pool.connection()


def start():
    pool.open(wait=True, timeout=60)
    with pool.connection() as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


@contextmanager
def transaction():
    with _connect() as conn:
        yield conn


def rows(sql, params=()):
    with _connect() as conn:
        return conn.execute(sql, params).fetchall()


def one(sql, params=()):
    with _connect() as conn:
        return conn.execute(sql, params).fetchone()


def run(sql, params=()):
    with _connect() as conn:
        return conn.execute(sql, params).rowcount
