from __future__ import annotations

import sqlite3

from neuralink_bot.engine import PathEntry, Session
from neuralink_bot.storage import MemorySessionStore, SqliteSessionStore


def make_session(chat_id: int = 10, user_id: int = 20) -> Session:
    return Session(chat_id=chat_id, user_id=user_id, node_id="start")


def test_memory_store_roundtrip() -> None:
    store = MemorySessionStore()
    session = make_session()
    store.put(session)

    loaded = store.get(10, 20)
    assert loaded is not None
    assert loaded.node_id == "start"

    store.delete(10, 20)
    assert store.get(10, 20) is None


def test_sqlite_store_persists_across_instances(tmp_path) -> None:
    path = tmp_path / "sessions.sqlite3"
    first = SqliteSessionStore(path)
    session = make_session()
    session.path.append(PathEntry(node_id="start", choice_id="deploy_now"))
    first.put(session)

    second = SqliteSessionStore(path)
    loaded = second.get(10, 20)
    assert loaded is not None
    assert loaded.node_id == "start"
    assert loaded.path[0].choice_id == "deploy_now"
    assert loaded.updated_at > 0


def test_sqlite_store_keeps_users_separate(tmp_path) -> None:
    store = SqliteSessionStore(tmp_path / "sessions.sqlite3")
    store.put(make_session(chat_id=1, user_id=1))
    store.put(make_session(chat_id=1, user_id=2))

    assert store.get(1, 1) is not None
    assert store.get(1, 2) is not None
    store.delete(1, 1)
    assert store.get(1, 1) is None
    assert store.get(1, 2) is not None


def test_sqlite_store_upserts(tmp_path) -> None:
    store = SqliteSessionStore(tmp_path / "sessions.sqlite3")
    store.put(make_session())
    session = store.get(10, 20)
    assert session is not None
    session.node_id = "consent_and_review"
    store.put(session)

    loaded = store.get(10, 20)
    assert loaded is not None
    assert loaded.node_id == "consent_and_review"


def test_sqlite_store_discards_corrupt_rows(tmp_path) -> None:
    path = tmp_path / "sessions.sqlite3"
    store = SqliteSessionStore(path)
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO sessions (chat_id, user_id, state, updated_at) VALUES (?, ?, ?, ?)",
            (10, 20, "{not json", 1.0),
        )

    assert store.get(10, 20) is None
    with sqlite3.connect(path) as conn:
        rows = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    assert rows == 0
