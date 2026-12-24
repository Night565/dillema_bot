"""Session persistence: SQLite by default, in-memory for tests."""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from .engine import Session

logger = logging.getLogger(__name__)


class SessionStore(Protocol):
    def get(self, chat_id: int, user_id: int) -> Session | None: ...

    def put(self, session: Session) -> None: ...

    def delete(self, chat_id: int, user_id: int) -> None: ...


class MemorySessionStore:
    """Simple dict-backed store, used by tests and local experiments."""

    def __init__(self) -> None:
        self._sessions: dict[tuple[int, int], Session] = {}

    def get(self, chat_id: int, user_id: int) -> Session | None:
        return self._sessions.get((chat_id, user_id))

    def put(self, session: Session) -> None:
        session.updated_at = time.time()
        self._sessions[(session.chat_id, session.user_id)] = session

    def delete(self, chat_id: int, user_id: int) -> None:
        self._sessions.pop((chat_id, user_id), None)


class SqliteSessionStore:
    """Survives bot restarts and keeps one row per (chat, user) pair."""

    def __init__(self, db_path: str | Path) -> None:
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    chat_id    INTEGER NOT NULL,
                    user_id    INTEGER NOT NULL,
                    state      TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (chat_id, user_id)
                )
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def get(self, chat_id: int, user_id: int) -> Session | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT state FROM sessions WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            ).fetchone()
        if row is None:
            return None
        try:
            return Session.from_dict(json.loads(row["state"]))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            logger.warning("Discarding unreadable session for chat=%s user=%s", chat_id, user_id)
            self.delete(chat_id, user_id)
            return None

    def put(self, session: Session) -> None:
        session.updated_at = time.time()
        payload = json.dumps(session.to_dict(), ensure_ascii=False)
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (chat_id, user_id, state, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    state = excluded.state,
                    updated_at = excluded.updated_at
                """,
                (session.chat_id, session.user_id, payload, session.updated_at),
            )

    def delete(self, chat_id: int, user_id: int) -> None:
        with self._connection() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            )
