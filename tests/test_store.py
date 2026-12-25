import json
import sqlite3

import pytest

from tel_extraction.store import Query, Store
from tel_extraction.text import fold

A, B = -1001, -1002


def msg(id, text="", date=None, **extra):
    return {"id": id, "date": date or f"2026-01-{id:02d}T10:00:00Z", "text": text, **extra}


@pytest.fixture
def store(tmp_path):
    with Store(tmp_path / "a") as store:
        store.save_chat(A, "A", "a")
        store.save_chat(B, "B", None)
        yield store


def texts(result):
    return [m["text"] for m in result["items"]]


def test_fold_treats_persian_variants_alike():
    assert fold("كتابي می\u200cروم ۱۲٣ Ab") == "کتابی میروم 123 ab"


def test_v1_archive_is_upgraded_with_a_backup(tmp_path):
    folder = tmp_path / "old"
    folder.mkdir()
    db = sqlite3.connect(folder / "archive.db")
    db.executescript(
        "CREATE TABLE chats (id INTEGER PRIMARY KEY, title TEXT NOT NULL, username TEXT, synced_at TEXT);"
        "CREATE TABLE messages (chat_id INTEGER NOT NULL REFERENCES chats(id), id INTEGER NOT NULL,"
        " date TEXT NOT NULL, data TEXT NOT NULL, media_state TEXT, PRIMARY KEY (chat_id, id)) WITHOUT ROWID;"
    )
    db.execute("INSERT INTO chats VALUES (?, 'قدیمی', NULL, '2026-01-01T00:00:00Z')", (A,))
    for i, state, media in (
        (1, "saved", {"kind": "file", "path": "media/x/1.pdf"}),
        (2, "skipped", {"kind": "file", "skipped": "size"}),
        (3, "pending", {"kind": "photo"}),
    ):
        data = msg(i, "سلام دنیا", media=media)
        row = (A, i, data["date"], json.dumps(data), state)
        db.execute("INSERT INTO messages VALUES (?, ?, ?, ?, ?)", row)
    db.commit()
    db.close()
    with Store(folder) as store:
        assert [m["id"] for m in store.messages(A)] == [1, 2, 3]
        assert store.media_waiting(A) == [3]
        assert store.media_waiting(A, retry_skipped=True) == [2, 3]
        assert store.page(Query(text="دنیا"))["total"] == 3
    assert (folder / "archive.db.v1.bak").exists()
    with Store(folder) as store:  # opening again upgrades nothing
        assert store.page(Query())["total"] == 3


def test_search_variants_short_words_and_symbols(store):
    store.save_message(A, msg(1, "كتاب‌خانه ۱۴۰۴"))
    store.save_message(A, msg(2, 'تخفیف 50% "ویژه" a_b *'))
    store.save_message(B, msg(3, "ماه"))
    assert texts(store.page(Query(text="کتابخانه 1404"))) == ["كتاب‌خانه ۱۴۰۴"]
    assert texts(store.page(Query(text="ما"))) == ["ماه"]
    for word in ("%", '"', "_", "*", "50%", '"ویژه"', "a_b"):
        assert store.page(Query(text=word))["total"] == 1, word
    assert store.page(Query(text="axb"))["total"] == 0


def test_search_covers_file_names_and_polls(store):
    store.save_message(A, msg(1, media={"kind": "file", "name": "sky-map.pdf"}))
    store.save_message(A, msg(2, poll={"question": "چند ستاره؟", "options": ["شش"]}))
    assert store.page(Query(text="sky-map"))["total"] == 1
    assert store.page(Query(text="ستاره شش"))["total"] == 1


def test_paging_both_ways_visits_each_message_once(store):
    for i in range(1, 8):
        store.save_message(A, msg(i, f"a{i}"))
        store.save_message(B, msg(i, f"b{i}"))
    seen, page = [], store.page(Query(), limit=3)
    assert page["older"] is not None and page["newer"] is None and page["total"] == 14
    while True:
        seen = texts(page) + seen
        if page["older"] is None:
            break
        page = store.page(Query(), before=page["older"], limit=3)
    assert len(seen) == len(set(seen)) == 14 and seen[-2:] == ["b7", "a7"]
    forward, cursor = texts(page), page["newer"]
    while cursor:
        page = store.page(Query(), after=cursor, limit=3)
        forward += texts(page)
        cursor = page["newer"]
    assert forward == seen
    middle = store.page(Query(chat=A), around=f"2026-01-04T00:00:00Z|{A}|0", limit=4)
    assert texts(middle) == ["a2", "a3", "a4", "a5"]


def test_filters(store):
    store.save_message(A, msg(1, "x", media={"kind": "photo"}))
    store.save_message(A, msg(2, "http://a.test", entities=[["url", 0, 13]]))
    store.save_message(A, msg(3, "y", media={"kind": "voice"}, topic=9))
    store.set_mark(A, 3, "note", ["مهم"])
    assert texts(store.page(Query(kind="photo"))) == ["x"]
    assert texts(store.page(Query(kind="audio"))) == ["y"]
    assert texts(store.page(Query(kind="visual"))) == ["x"]
    assert texts(store.page(Query(kind="link"))) == ["http://a.test"]
    assert texts(store.page(Query(since="2026-01-02", until="2026-01-02"))) == ["http://a.test"]
    assert texts(store.page(Query(marked=True))) == ["y"]
    assert texts(store.page(Query(tag="مهم"))) == ["y"]
    assert texts(store.page(Query(chat=A, topic=9))) == ["y"]
    assert store.page(Query(marked=True))["items"][0]["mark"] == {"note": "note", "tags": ["مهم"]}
    assert store.tags() == [{"tag": "مهم", "count": 1}]
    store.remove_mark(A, 3)
    assert store.page(Query(marked=True))["total"] == 0


def test_saving_again_keeps_the_mark_and_updates_search(store):
    store.save_message(A, msg(1, "قدیم"))
    store.set_mark(A, 1, "", [])
    store.save_message(A, msg(1, "جدید"))
    assert store.page(Query(text="قدیم"))["total"] == 0
    assert store.page(Query(text="جدید", marked=True))["total"] == 1


def test_days_and_stats(store):
    store.save_message(A, msg(1, date="2026-01-01T22:00:00Z", views=5))
    store.save_message(A, msg(2, date="2026-01-02T01:00:00Z", media={"kind": "photo", "size": 7}))
    assert store.days(Query(), 0) == [{"day": "2026-01-01", "count": 1}, {"day": "2026-01-02", "count": 1}]
    assert store.days(Query(), 210) == [{"day": "2026-01-02", "count": 2}]
    stats = store.stats(A)
    assert stats["messages"] == 2 and stats["bytes"] == 7 and stats["kinds"] == {"photo": 1}
    assert stats["top"][0]["id"] == 1


def test_deleting_a_chat_removes_rows_and_files(store):
    store.save_message(A, msg(1, "حذف"))
    store.set_mark(A, 1, "", [])
    folder = store.folder / "media" / str(A)
    folder.mkdir(parents=True)
    (folder / "1.pdf").write_bytes(b"x")
    store.delete_chat(A)
    assert not folder.exists()
    assert [c["id"] for c in store.chats()] == [B]
    assert store.page(Query(text="حذف"))["total"] == 0 and store.tags() == []


def test_the_database_is_one_file_that_works_on_shared_folders(store):
    assert store.db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
