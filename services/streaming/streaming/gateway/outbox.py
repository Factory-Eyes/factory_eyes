"""Durable local buffer (SQLite) between the HTTP endpoint and Kafka.

Every accepted or dead-lettered event is written here first. A background
forwarder sends rows to Kafka in id order and deletes them only after Kafka
confirms delivery. If Kafka is down, rows simply wait here (on disk), so a
Kafka outage or a gateway restart loses nothing.
"""
import sqlite3
import threading


class Outbox:
    def __init__(self, path: str):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS outbox ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " topic TEXT NOT NULL, key TEXT, value BLOB NOT NULL)"
        )

    def add_many(self, rows: list[tuple[str, str | None, bytes]]) -> None:
        with self._lock:
            self._db.execute("BEGIN")
            self._db.executemany("INSERT INTO outbox (topic, key, value) VALUES (?, ?, ?)", rows)
            self._db.execute("COMMIT")

    def peek(self, limit: int) -> list[tuple[int, str, str | None, bytes]]:
        with self._lock:
            return self._db.execute(
                "SELECT id, topic, key, value FROM outbox ORDER BY id LIMIT ?", (limit,)
            ).fetchall()

    def delete(self, ids: list[int]) -> None:
        if not ids:
            return
        with self._lock:
            self._db.executemany("DELETE FROM outbox WHERE id = ?", [(i,) for i in ids])

    def count(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
