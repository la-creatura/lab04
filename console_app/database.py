"""Database connection helper for the AutoCare Pro console application."""

import os
from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def get_db_config():
    """Return PostgreSQL connection parameters from environment variables."""
    return {
        "host": os.environ.get("POSTGRES_HOST", "localhost"),
        "port": int(os.environ.get("POSTGRES_PORT", "5432")),
        "database": os.environ.get("POSTGRES_DB", "autocare"),
        "user": os.environ.get("POSTGRES_USER", "postgres"),
        "password": os.environ.get("POSTGRES_PASSWORD", "password"),
    }


class Database:
    """Thin wrapper around psycopg2 providing safe parameterized queries."""

    def __init__(self, config=None):
        self.config = config or get_db_config()
        self.conn = None

    def connect(self):
        """Establish a connection to PostgreSQL."""
        self.conn = psycopg2.connect(**self.config)
        self.conn.autocommit = False
        return self.conn

    def close(self):
        """Close the active database connection."""
        if self.conn and not self.conn.closed:
            self.conn.close()

    @contextmanager
    def cursor(self, dict_rows=True):
        """Yield a cursor inside a transaction, rolling back on errors."""
        cur_factory = RealDictCursor if dict_rows else None
        cur = self.conn.cursor(cursor_factory=cur_factory)
        try:
            yield cur
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cur.close()

    def fetch_all(self, query, params=None):
        """Execute a SELECT query and return all rows as dicts."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()

    def fetch_one(self, query, params=None):
        """Execute a SELECT query and return a single row as dict."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone()

    def execute(self, query, params=None):
        """Execute an INSERT/UPDATE/DELETE query and return affected row count."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.rowcount

    def execute_returning(self, query, params=None):
        """Execute a mutating query with RETURNING and return the first row."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone()
