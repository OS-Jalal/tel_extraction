"""The archive on disk: one SQLite file with chats and messages, and a media folder beside it."""

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    username TEXT,
    synced_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    chat_id INTEGER NOT NULL REFERENCES chats(id),
    id INTEGER NOT NULL,
    date TEXT NOT NULL,
    data TEXT NOT NULL,
    media_state TEXT,
    PRIMARY KEY (chat_id, id)
) WITHOUT ROWID;
"""


class Store:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "archive.db")
        self.db.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def save_chat(self, chat_id: int, title: str, username: str | None) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO chats (id, title, username) VALUES (?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET title = excluded.title, username = excluded.username",
                (chat_id, title, username),
            )

    def mark_synced(self, chat_id: int, when: str) -> None:
        with self.db:
            self.db.execute("UPDATE chats SET synced_at = ? WHERE id = ?", (when, chat_id))

    def chats(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT c.id, c.title, c.username, c.synced_at, COUNT(m.id) FROM chats c "
            "LEFT JOIN messages m ON m.chat_id = c.id GROUP BY c.id ORDER BY c.title"
        )
        keys = ("id", "title", "username", "synced_at", "messages")
        return [dict(zip(keys, row, strict=True)) for row in rows]

    def last_id(self, chat_id: int) -> int:
        """The newest saved message. Messages arrive oldest first, so everything before it is saved too."""
        return (
            self.db.execute("SELECT MAX(id) FROM messages WHERE chat_id = ?", (chat_id,)).fetchone()[0] or 0
        )

    def id_before_newest(self, chat_id: int, count: int) -> int:
        """The id just below the newest `count` saved messages."""
        row = self.db.execute(
            "SELECT id FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT 1 OFFSET ?", (chat_id, count)
        ).fetchone()
        return row[0] if row else 0

    def save_message(self, chat_id: int, message: dict) -> None:
        """Adds or updates a message. A file that was already downloaded is kept."""
        old = self.message(chat_id, message["id"])
        media = message.get("media")
        if old and media and (old.get("media") or {}).get("key") == media.get("key"):
            media.update({k: old["media"][k] for k in ("path", "skipped") if k in old["media"]})
        self._write(chat_id, message)

    def _write(self, chat_id: int, message: dict) -> None:
        media = message.get("media")
        state = None
        if media:
            state = "saved" if media.get("path") else "skipped" if media.get("skipped") else "pending"
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO messages (chat_id, id, date, data, media_state) "
                "VALUES (?, ?, ?, ?, ?)",
                (chat_id, message["id"], message["date"], json.dumps(message, ensure_ascii=False), state),
            )

    def message(self, chat_id: int, message_id: int) -> dict | None:
        row = self.db.execute(
            "SELECT data FROM messages WHERE chat_id = ? AND id = ?", (chat_id, message_id)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def set_media(
        self, chat_id: int, message_id: int, *, path: str | None = None, skipped: str | None = None
    ):
        message = self.message(chat_id, message_id)
        media = message["media"]
        media.pop("skipped", None)
        media.update({"path": path} if path else {"skipped": skipped})
        self._write(chat_id, message)

    def media_waiting(self, chat_id: int, *, retry_skipped: bool = False) -> list[int]:
        states = ("pending", "skipped") if retry_skipped else ("pending", "pending")
        rows = self.db.execute(
            "SELECT id FROM messages WHERE chat_id = ? AND media_state IN (?, ?) ORDER BY id",
            (chat_id, *states),
        )
        return [row[0] for row in rows]

    def messages(self, chat_id: int) -> Iterator[dict]:
        rows = self.db.execute("SELECT data FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,))
        return (json.loads(row[0]) for row in rows)
