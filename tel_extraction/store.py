"""The archive on disk: one SQLite file with chats and messages, and a media folder beside it."""

import json
import shutil
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .text import fold

VERSION = 2
TABLES = (
    "CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY, title TEXT NOT NULL, username TEXT,"
    " synced_at TEXT, media INTEGER NOT NULL DEFAULT 1, max_size INTEGER, every_hours INTEGER)",
    "CREATE TABLE IF NOT EXISTS messages (pk INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL,"
    " id INTEGER NOT NULL, date TEXT NOT NULL, data TEXT NOT NULL, media_state TEXT,"
    " folded TEXT NOT NULL, kind TEXT, has_link INTEGER NOT NULL, UNIQUE (chat_id, id))",
    "CREATE INDEX IF NOT EXISTS messages_by_date ON messages (date, chat_id, id)",
    "CREATE INDEX IF NOT EXISTS messages_by_chat_date ON messages (chat_id, date, id)",
    "CREATE TABLE IF NOT EXISTS marks (chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL,"
    " note TEXT NOT NULL, tags TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY (chat_id, message_id))",
    "CREATE TABLE IF NOT EXISTS topics (chat_id INTEGER NOT NULL, id INTEGER NOT NULL,"
    " title TEXT NOT NULL, PRIMARY KEY (chat_id, id))",
    # trigram finds parts of words, as people expect of Persian text with its joined endings
    "CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5"
    " (folded, content='messages', content_rowid='pk', tokenize='trigram')",
    "CREATE TRIGGER IF NOT EXISTS search_added AFTER INSERT ON messages BEGIN"
    " INSERT INTO search (rowid, folded) VALUES (new.pk, new.folded); END",
    "CREATE TRIGGER IF NOT EXISTS search_removed AFTER DELETE ON messages BEGIN"
    " INSERT INTO search (search, rowid, folded) VALUES ('delete', old.pk, old.folded); END",
    "CREATE TRIGGER IF NOT EXISTS search_changed AFTER UPDATE ON messages BEGIN"
    " INSERT INTO search (search, rowid, folded) VALUES ('delete', old.pk, old.folded);"
    " INSERT INTO search (rowid, folded) VALUES (new.pk, new.folded); END",
)
UPSERT = (
    "INSERT INTO messages (chat_id, id, date, data, media_state, folded, kind, has_link)"
    " VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (chat_id, id) DO UPDATE SET date = excluded.date,"
    " data = excluded.data, media_state = excluded.media_state, folded = excluded.folded,"
    " kind = excluded.kind, has_link = excluded.has_link"
)
GROUPS = {
    "photo": "photo",
    "sticker": "photo",
    "video": "video",
    "gif": "video",
    "audio": "audio",
    "voice": "audio",
    "file": "file",
}


@dataclass(frozen=True)
class Query:
    """What to show. Dates are YYYY-MM-DD or full UTC times, both ends included."""

    chat: int | None = None
    text: str = ""
    kind: str = "all"
    since: str | None = None
    until: str | None = None
    marked: bool = False
    tag: str | None = None
    topic: int | None = None

    def where(self) -> tuple[list[str], list]:
        clauses, values = [], []

        def add(clause: str, *args) -> None:
            clauses.append(clause)
            values.extend(args)

        if self.chat is not None:
            add("m.chat_id = ?", self.chat)
        for word in dict.fromkeys(fold(self.text).split()):
            if len(word) >= 3:
                quoted = word.replace('"', '""')
                add("m.pk IN (SELECT rowid FROM search WHERE search MATCH ?)", f'"{quoted}"')
            else:  # too short for the trigram index
                escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                add("m.folded LIKE ? ESCAPE '\\'", f"%{escaped}%")
        if self.kind == "link":
            add("m.has_link")
        elif self.kind == "visual":
            add("m.kind IN ('photo', 'video')")
        elif self.kind != "all":
            add("m.kind = ?", self.kind)
        if self.since:
            add("m.date >= ?", self.since)
        if self.until:
            # "U" sorts after "T", so a bare day includes all of its times
            add("m.date <= ?", self.until if "T" in self.until else self.until + "U")
        mark = "EXISTS (SELECT 1 FROM marks k WHERE k.chat_id = m.chat_id AND k.message_id = m.id{})"
        if self.marked:
            add(mark.format(""))
        if self.tag:
            add(mark.format(" AND EXISTS (SELECT 1 FROM json_each(k.tags) WHERE value = ?)"), self.tag)
        if self.topic is not None:
            add("json_extract(m.data, '$.topic') = ?", self.topic)
        return clauses, values


def cursor_of(message: dict) -> str:
    return f"{message['date']}|{message['chat_id']}|{message['id']}"


def parse_cursor(cursor: str) -> tuple[str, int, int]:
    date, chat_id, message_id = cursor.split("|")
    return date, int(chat_id), int(message_id)


def row_values(chat_id: int, message: dict) -> tuple:
    media = message.get("media") or {}
    state = None
    if media:
        state = "saved" if media.get("path") else "skipped" if media.get("skipped") else "pending"
    poll, preview, extra = (message.get(k) or {} for k in ("poll", "preview", "extra"))
    words = (
        message.get("text"),
        media.get("name"),
        poll.get("question"),
        *poll.get("options", ()),
        preview.get("title"),
        preview.get("description"),
        extra.get("title"),
    )
    return (
        chat_id,
        message["id"],
        message["date"],
        json.dumps(message, ensure_ascii=False),
        state,
        fold("\n".join(w for w in words if w)),
        GROUPS.get(media.get("kind")),
        any(e[0] in ("url", "link") for e in message.get("entities", ())),
    )


class Store:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "archive.db", timeout=30, check_same_thread=False)
        if self.db.execute("PRAGMA user_version").fetchone()[0] < VERSION:
            self._upgrade()

    def _upgrade(self) -> None:
        columns = [row[1] for row in self.db.execute("PRAGMA table_info(messages)")]
        old = bool(columns) and "pk" not in columns
        if old:
            backup = sqlite3.connect(self.folder / "archive.db.v1.bak")
            with backup:
                self.db.backup(backup)
            backup.close()
        self.db.execute("PRAGMA journal_mode = WAL")  # lets the page be read while a sync writes
        self.db.isolation_level = None
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if old:
                self.db.execute("ALTER TABLE messages RENAME TO messages_v1")
                self.db.execute("ALTER TABLE chats ADD COLUMN media INTEGER NOT NULL DEFAULT 1")
                self.db.execute("ALTER TABLE chats ADD COLUMN max_size INTEGER")
                self.db.execute("ALTER TABLE chats ADD COLUMN every_hours INTEGER")
            for statement in TABLES:
                self.db.execute(statement)
            if old:
                for chat_id, data in self.db.execute("SELECT chat_id, data FROM messages_v1"):
                    self.db.execute(UPSERT, row_values(chat_id, json.loads(data)))
                self.db.execute("DROP TABLE messages_v1")
            self.db.execute(f"PRAGMA user_version = {VERSION}")
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        finally:
            self.db.isolation_level = ""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self) -> None:
        self.db.close()

    # ---- chats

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
            "SELECT c.id, c.title, c.username, c.synced_at, COUNT(m.pk), MAX(m.date), c.media, c.max_size,"
            " c.every_hours FROM chats c LEFT JOIN messages m ON m.chat_id = c.id"
            " GROUP BY c.id ORDER BY c.title"
        )
        keys = ("id", "title", "username", "synced_at", "messages", "last_date")
        keys += ("media", "max_size", "every_hours")
        return [dict(zip(keys, row, strict=True)) | {"media": bool(row[6])} for row in rows]

    def chat_settings(self, chat_id: int, *, media: bool, max_size: int | None, every_hours: int | None):
        with self.db:
            self.db.execute(
                "UPDATE chats SET media = ?, max_size = ?, every_hours = ? WHERE id = ?",
                (media, max_size, every_hours, chat_id),
            )

    def delete_chat(self, chat_id: int) -> None:
        with self.db:
            for table in ("messages", "marks", "topics"):
                self.db.execute(f"DELETE FROM {table} WHERE chat_id = ?", (chat_id,))
            self.db.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        shutil.rmtree(self.folder / "media" / str(int(chat_id)), ignore_errors=True)

    def save_topic(self, chat_id: int, topic_id: int, title: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO topics VALUES (?, ?, ?)", (chat_id, topic_id, title))

    def topics(self, chat_id: int) -> list[dict]:
        rows = self.db.execute("SELECT id, title FROM topics WHERE chat_id = ? ORDER BY title", (chat_id,))
        return [{"id": i, "title": title} for i, title in rows]

    # ---- messages, as the sync sees them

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
        with self.db:
            self.db.execute(UPSERT, row_values(chat_id, message))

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

    # ---- reading

    def _select(self, clauses: list[str], values: list, order: str, limit: int) -> list[dict]:
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.execute(
            "SELECT m.data, m.chat_id, k.note, k.tags FROM messages m LEFT JOIN marks k"
            f" ON k.chat_id = m.chat_id AND k.message_id = m.id {where}"
            f" ORDER BY m.date {order}, m.chat_id {order}, m.id {order} LIMIT ?",
            (*values, limit),
        )
        return [
            json.loads(data)
            | {"chat_id": chat_id, "mark": None if tags is None else {"note": note, "tags": json.loads(tags)}}
            for data, chat_id, note, tags in rows
        ]

    def page(
        self,
        query: Query,
        *,
        before: str | None = None,
        after: str | None = None,
        around: str | None = None,
        limit: int = 50,
    ) -> dict:
        """A run of messages, oldest first: the newest ones, or those next to a cursor."""
        clauses, values = query.where()

        def select(sign: str, cursor: str, count: int) -> list[dict]:
            order = "DESC" if sign.startswith("<") else "ASC"
            return self._select(
                [*clauses, f"(m.date, m.chat_id, m.id) {sign} (?, ?, ?)"],
                [*values, *parse_cursor(cursor)],
                order,
                count,
            )

        if around:
            earlier = select("<", around, limit // 2)
            items = earlier[::-1] + select(">=", around, limit - len(earlier))
        elif after:
            items = select(">", after, limit)
        elif before:
            items = select("<", before, limit)[::-1]
        else:
            items = self._select(clauses, values, "DESC", limit)[::-1]
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        total = self.db.execute(f"SELECT COUNT(*) FROM messages m {where}", values).fetchone()[0]
        older = newer = None
        if items:
            if select("<", cursor_of(items[0]), 1):
                older = cursor_of(items[0])
            if select(">", cursor_of(items[-1]), 1):
                newer = cursor_of(items[-1])
        return {"items": items, "older": older, "newer": newer, "total": total}

    def days(self, query: Query, tz_minutes: int) -> list[dict]:
        """How many messages each day has, in the reader's time zone."""
        clauses, values = query.where()
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.execute(
            f"SELECT date(m.date, ?) AS day, COUNT(*) FROM messages m {where} GROUP BY day ORDER BY day",
            (f"{int(tz_minutes):+d} minutes", *values),
        )
        return [{"day": day, "count": count} for day, count in rows]

    def stats(self, chat_id: int | None = None) -> dict:
        clauses, values = Query(chat=chat_id).where()
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        count, size = self.db.execute(
            f"SELECT COUNT(*), TOTAL(json_extract(m.data, '$.media.size')) FROM messages m {where}", values
        ).fetchone()
        kinds = self.db.execute(
            f"SELECT kind, COUNT(*) FROM messages m {where} GROUP BY kind", values
        ).fetchall()
        top = self.db.execute(
            f"SELECT m.chat_id, m.data FROM messages m {where}"
            " ORDER BY json_extract(m.data, '$.views') DESC LIMIT 5",
            values,
        )
        return {
            "messages": count,
            "bytes": int(size),
            "kinds": {kind: n for kind, n in kinds if kind},
            "top": [json.loads(d) | {"chat_id": c} for c, d in top if json.loads(d).get("views")],
        }

    # ---- marks

    def set_mark(self, chat_id: int, message_id: int, note: str, tags: list[str]) -> None:
        tags = list(dict.fromkeys(t.strip() for t in tags if t.strip()))
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.db:
            self.db.execute(
                "INSERT INTO marks VALUES (?, ?, ?, ?, ?) ON CONFLICT (chat_id, message_id)"
                " DO UPDATE SET note = excluded.note, tags = excluded.tags",
                (chat_id, message_id, note, json.dumps(tags, ensure_ascii=False), now),
            )

    def remove_mark(self, chat_id: int, message_id: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM marks WHERE chat_id = ? AND message_id = ?", (chat_id, message_id))

    def tags(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT value, COUNT(*) FROM marks, json_each(marks.tags) GROUP BY value ORDER BY value"
        )
        return [{"tag": tag, "count": count} for tag, count in rows]
