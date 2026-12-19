"""PostgreSQL database layer with connection pooling for the Flask web app."""

import os
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def get_db_config():
    return {
        "host": os.environ.get("POSTGRES_HOST", "localhost"),
        "port": int(os.environ.get("POSTGRES_PORT", "5432")),
        "database": os.environ.get("POSTGRES_DB", "autocare"),
        "user": os.environ.get("POSTGRES_USER", "postgres"),
        "password": os.environ.get("POSTGRES_PASSWORD", "password"),
    }


class Database:
    """Thread-safe connection pool wrapper for PostgreSQL."""

    def __init__(self, config=None, minconn=1, maxconn=10):
        self.config = config or get_db_config()
        self.minconn = minconn
        self.maxconn = maxconn
        self._pool = None

    def init_pool(self):
        if self._pool is None:
            self._pool = pool.ThreadedConnectionPool(
                self.minconn, self.maxconn, **self.config
            )
        return self._pool

    @contextmanager
    def connection(self):
        self.init_pool()
        conn = self._pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._pool.putconn(conn)

    def fetch_all(self, query, params=None):
        with self.connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def fetch_one(self, query, params=None):
        with self.connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                return cur.fetchone()

    def execute(self, query, params=None):
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.rowcount

    def execute_returning(self, query, params=None):
        with self.connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                return cur.fetchone()

    def log_operation(self, user_id, username, action, entity_type, entity_id=None, details=None, ip_address=None):
        """Record an audit log entry safely without breaking the primary workflow."""
        try:
            self.execute(
                """
                INSERT INTO operation_logs (user_id, username, action, entity_type, entity_id, details, ip_address)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (user_id, username or "system", action, entity_type, entity_id, details, ip_address),
            )
        except psycopg2.Error:
            pass
