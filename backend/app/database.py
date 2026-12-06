from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from .config import settings


@contextmanager
def connection() -> Iterator[Any]:
    if settings.database_url:
        import psycopg
        from psycopg.rows import dict_row

        db = psycopg.connect(settings.database_url, connect_timeout=10, sslmode="require", row_factory=dict_row)
        try:
            yield _PostgresConnection(db)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        return

    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(settings.database_path, timeout=10, isolation_level="IMMEDIATE")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=10000")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


class _PostgresConnection:
    """Small DB-API compatibility layer for the app's SQLite-style queries."""

    def __init__(self, db: Any) -> None:
        self.db = db

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        import psycopg

        try:
            return self.db.execute(query.replace("?", "%s"), params)
        except psycopg.IntegrityError as exc:
            # Keep the route layer's existing DB-independent conflict handling.
            raise sqlite3.IntegrityError(str(exc)) from exc

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self.db.execute(statement)


def initialize_database() -> None:
    with connection() as db:
        schema = """
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, created_at INTEGER NOT NULL,
          updated_at INTEGER NOT NULL, is_active INTEGER NOT NULL DEFAULT 1
            CHECK(is_active IN (0,1))
        );
        CREATE TABLE IF NOT EXISTS auth_sessions (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          token_hash TEXT NOT NULL UNIQUE, csrf_hash TEXT NOT NULL,
          created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, revoked_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON auth_sessions(user_id, expires_at);
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          token_hash TEXT NOT NULL UNIQUE, created_at INTEGER NOT NULL,
          expires_at INTEGER NOT NULL, used_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_reset_user ON password_reset_tokens(user_id, expires_at);
        CREATE TABLE IF NOT EXISTS analysis_history (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          analysis_type TEXT NOT NULL CHECK(analysis_type IN ('url','message','screenshot')),
          classification TEXT NOT NULL, risk_level TEXT NOT NULL,
          model_version TEXT NOT NULL, summary_json TEXT NOT NULL,
          created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_history_user_created ON analysis_history(user_id, created_at DESC);
        """
        db.executescript(schema)
