import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from telethon import errors, types

from tel_extraction import cli, demo, telegram
from tel_extraction.demo import build_demo
from tel_extraction.export import export, script_json
from tel_extraction.store import Store

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
CHAT = types.Channel(id=77, title="Sky / کانال", photo=types.ChatPhotoEmpty(), date=START, username="sky")
CHAT_ID = -1000000000077


def message(id, text="hello", file=None, **extra):
    base = dict.fromkeys(
        (
            "edit_date",
            "edit_hide",
            "entities",
            "post_author",
            "sender",
            "reply_to_msg_id",
            "fwd_from",
            "views",
            "grouped_id",
            "poll",
            "action",
            "noforwards",
            "photo",
            "document",
        )
    )
    base.update(id=id, date=START + timedelta(days=id), raw_text=text, message=text, file=file, media=file)
    if file:
        base["document"] = SimpleNamespace(id=id * 100)
    return SimpleNamespace(**{**base, **extra})


def file(data=b"data", ext=".pdf", name="notes.pdf"):
    return SimpleNamespace(
        data=data,
        ext=ext,
        name=name,
        size=len(data),
        mime_type="application/pdf",
        width=None,
        height=None,
        duration=None,
    )


class FakeClient:
    """Behaves like the parts of TelegramClient that sync uses."""

    def __init__(self, *messages):
        self.messages = {m.id: m for m in messages}
        self.stop_at = None
        self.broken = set()
        self.downloads = []

    async def iter_messages(self, _chat, *, min_id, reverse, limit):
        assert reverse
        for count, id in enumerate(sorted(i for i in self.messages if i > min_id)):
            if limit is not None and count >= limit:
                return
            if id == self.stop_at:
                raise errors.FloodWaitError(None, capture=900)
            yield self.messages[id]

    async def get_messages(self, _chat, ids):
        return [self.messages.get(i) for i in ids]

    async def download_media(self, message, file):
        self.downloads.append(message.id)
        file.write(message.file.data[:1] if message.id in self.broken else message.file.data)


@pytest.fixture
def store(tmp_path):
    with Store(tmp_path / "archive") as store:
        yield store


def run_sync(client, store, **options):
    return asyncio.run(telegram.sync(client, store, CHAT, log=lambda _: None, **options))


def ids(store):
    return [m["id"] for m in store.messages(CHAT_ID)]


def test_only_new_messages_are_read_again(store):
    client = FakeClient(message(1), message(2))
    assert run_sync(client, store) == 2
    client.messages[3] = message(3)
    assert run_sync(client, store) == 1
    assert ids(store) == [1, 2, 3]


def test_a_stopped_run_continues_where_it_ended(store):
    client = FakeClient(*(message(i) for i in range(1, 6)))
    client.stop_at = 4
    with pytest.raises(errors.FloodWaitError):
        run_sync(client, store)
    assert ids(store) == [1, 2, 3]
    client.stop_at = None
    assert run_sync(client, store) == 2
    assert ids(store) == [1, 2, 3, 4, 5]


def test_refresh_updates_edits_and_keeps_files(store):
    client = FakeClient(*(message(i, file=file()) for i in range(1, 5)))
    run_sync(client, store)
    client.messages[4] = message(4, "edited", file=file(), edit_date=START + timedelta(days=9))
    client.messages[1] = message(1, "too old to be read again", file=file())
    assert run_sync(client, store, refresh=2) == 0
    assert store.message(CHAT_ID, 4)["text"] == "edited"
    assert store.message(CHAT_ID, 4)["media"]["path"].endswith("/4.pdf")
    assert store.message(CHAT_ID, 1)["text"] == "hello"
    assert client.downloads == [1, 2, 3, 4]


def test_limit_counts_new_messages(store):
    client = FakeClient(*(message(i) for i in range(1, 8)))
    assert run_sync(client, store, limit=3) == 3
    assert run_sync(client, store, limit=2, refresh=2) == 2
    assert ids(store) == [1, 2, 3, 4, 5]


def test_service_messages_are_left_out(store):
    run_sync(FakeClient(message(1), message(2, action=object())), store)
    assert ids(store) == [1]


def test_incomplete_files_stay_in_the_queue(store):
    client = FakeClient(message(1, file=file()), message(2, file=file()))
    client.broken = {1}
    run_sync(client, store)
    assert store.media_waiting(CHAT_ID) == [1]
    folder = store.folder / "media" / str(CHAT_ID)
    assert [p.name for p in folder.iterdir()] == ["2.pdf"]
    client.broken = set()
    run_sync(client, store)
    assert store.media_waiting(CHAT_ID) == []
    assert (folder / "1.pdf").read_bytes() == b"data"


def test_large_protected_and_deleted_files_are_skipped(store):
    client = FakeClient(
        message(1, file=file(b"x" * 50)), message(2, file=file(), noforwards=True), message(3, file=file())
    )
    run_sync(client, store, media=False)
    del client.messages[3]
    run_sync(client, store, max_size=10)
    assert [store.message(CHAT_ID, i)["media"]["skipped"] for i in (1, 2, 3)] == [
        "size",
        "protected",
        "deleted",
    ]
    assert client.downloads == []
    run_sync(client, store, retry=True)
    assert client.downloads == [1]


@pytest.mark.parametrize("ext", ["/../../evil.exe", ".p/df", "", ".averyverylongone"])
def test_file_names_never_come_from_the_sender(store, ext):
    odd = SimpleNamespace(**{**vars(file(ext=ext, name="../../evil.exe")), "mime_type": ""})
    run_sync(FakeClient(message(1, file=odd)), store)
    assert store.message(CHAT_ID, 1)["media"]["path"] == f"media/{CHAT_ID}/1.bin"


def test_message_details_are_kept():
    entities = [
        types.MessageEntityBold(0, 2),
        types.MessageEntityTextUrl(3, 4, "https://a.test"),
        types.MessageEntityCashtag(0, 1),
    ]
    poll = SimpleNamespace(
        poll=SimpleNamespace(
            question=types.TextWithEntities("Q", []),
            answers=[SimpleNamespace(text=types.TextWithEntities("A", []))],
        )
    )
    data = telegram.message_data(
        message(5, "سلام دنیا", entities=entities, views=9, reply_to_msg_id=2, poll=poll)
    )
    assert data == {
        "id": 5,
        "date": "2026-01-06T00:00:00Z",
        "text": "سلام دنیا",
        "views": 9,
        "reply_to": 2,
        "entities": [["bold", 0, 2], ["link", 3, 4, "https://a.test"]],
        "poll": {"question": "Q", "options": ["A"]},
    }


class Entities:
    def __init__(self, entity):
        self.entity = entity

    async def get_dialogs(self):
        self.asked = True

    async def get_entity(self, name):
        if isinstance(self.entity, Exception):
            raise self.entity
        return self.entity


def find(entity, name="@sky"):
    return asyncio.run(telegram.find_chat(Entities(entity), name))


def test_chats_that_cannot_be_saved_are_refused():
    assert find(CHAT) is CHAT
    protected = types.Channel(id=1, title="p", photo=types.ChatPhotoEmpty(), date=START, noforwards=True)
    for entity in (protected, types.User(id=1), ValueError("nobody"), errors.ChannelPrivateError(None)):
        with pytest.raises(telegram.ArchiveError):
            find(entity)
    with pytest.raises(errors.FloodWaitError):
        find(errors.FloodWaitError(None, capture=900))


def test_proxy_addresses():
    assert telegram.parse_proxy(None) is None
    assert telegram.parse_proxy("socks5://me:p%40ss@localhost:1080") == {
        "proxy_type": "socks5",
        "addr": "localhost",
        "port": 1080,
        "rdns": True,
        "username": "me",
        "password": "p@ss",
    }
    for bad in ("localhost:1080", "ftp://a:1", "socks5://a", "socks5://a:port"):
        with pytest.raises(telegram.ArchiveError):
            telegram.parse_proxy(bad)


def test_exports(store, tmp_path):
    run_sync(FakeClient(message(1, "</script><b>", file=file()), message(2, "دوم")), store)
    chat = store.chats()[0]
    lines = export(store, chat, "jsonl", tmp_path / "out").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["id"] for line in lines] == [1, 2]
    assert "دوم" in export(store, chat, "txt", tmp_path / "out").read_text(encoding="utf-8")
    page = export(store, chat, "html", tmp_path / "site")
    assert "</script" not in (page.parent / "data" / "0.js").read_text(encoding="utf-8")
    messages = exported(page.parent)
    assert messages[0]["text"] == "</script><b>"
    assert (page.parent / messages[0]["media"]["path"]).read_bytes() == b"data"


def exported(site) -> list[dict]:
    """The messages in an exported page's data files, in order."""
    found = []
    for i in range(len(list((site / "data").glob("[0-9]*.js")))):
        text = (site / "data" / f"{i}.js").read_text(encoding="utf-8")
        found += json.loads(text.removeprefix("window.ARCHIVE.messages.push(...").removesuffix(");\n"))
    return found


def test_large_exports_are_split_and_leave_private_notes_out(store, tmp_path, monkeypatch):
    monkeypatch.setattr("tel_extraction.export.CHUNK", 2)
    run_sync(FakeClient(*(message(i) for i in range(1, 6))), store)
    store.set_mark(CHAT_ID, 1, "private-note", ["private-tag"])
    store.save_chat(-5, "دوم", None)
    store.save_message(-5, {"id": 1, "date": "2026-01-01T00:00:00Z", "text": "other"})
    page = export(store, None, "html", tmp_path / "site")
    assert len(exported(page.parent)) == 6 and {m["chat_id"] for m in exported(page.parent)} == {CHAT_ID, -5}
    assert len(list((page.parent / "data").glob("[0-9]*.js"))) == 3
    everything = "".join(p.read_text(encoding="utf-8") for p in (page.parent / "data").iterdir())
    assert "private" not in everything
    html = page.read_text(encoding="utf-8")
    assert html.index("data/index.js") < html.index("data/2.js") < html.index('src="app.js"')
    small = next(c for c in store.chats() if c["id"] == -5)
    export(store, small, "html", tmp_path / "site")  # a smaller export leaves no old pieces
    assert len(list((page.parent / "data").glob("[0-9]*.js"))) == 1


def test_script_json_is_safe():
    assert script_json("<!--\u2028") == '"\\u003c!--\\u2028"'


def test_command_line(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("TEL_EXTRACTION_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("TG_API_ID", raising=False)
    assert cli.main(["sync", "@sky", "--dir", str(tmp_path / "a")]) == 1
    assert "my.telegram.org" in capsys.readouterr().err
    assert cli.main(["list", "--dir", str(tmp_path / "none")]) == 1
    assert cli.size("1.5m") == 1_500_000 and cli.size("800KB") == 800_000
    for bad in ("0", "abc", "-5M", "", "nan", "inf"):
        with pytest.raises(cli.argparse.ArgumentTypeError):
            cli.size(bad)


def test_demo_page(tmp_path):
    page = build_demo(tmp_path / "site")
    assert page.exists() and len(list((tmp_path / "site" / "media").rglob("*.png"))) == 46


def test_reactions_votes_preview_source_and_topic_are_kept():
    media = SimpleNamespace(
        poll=types.Poll(
            id=1,
            hash=0,
            question=types.TextWithEntities("Q", []),
            answers=[
                types.PollAnswer(types.TextWithEntities("a", []), b"0"),
                types.PollAnswer(types.TextWithEntities("b", []), b"1"),
            ],
        ),
        results=types.PollResults(results=[types.PollAnswerVoters(b"1", voters=3)]),
    )
    data = telegram.message_data(
        message(
            5,
            poll=media,
            reactions=types.MessageReactions(
                results=[
                    types.ReactionCount(types.ReactionEmoji("👍"), 4),
                    types.ReactionCount(types.ReactionCustomEmoji(1), 2),
                ]
            ),
            web_preview=SimpleNamespace(
                url="https://a.test", site_name="A", title="T", description="D" * 500
            ),
            forward=SimpleNamespace(from_name=None, chat=CHAT, sender=None),
            fwd_from=object(),
            reply_to=types.MessageReplyHeader(forum_topic=True, reply_to_msg_id=9),
            reply_to_msg_id=9,
        )
    )
    assert data["reactions"] == [["👍", 4], ["✨", 2]]
    assert data["poll"]["votes"] == [0, 3]
    assert data["preview"] == {"url": "https://a.test", "site": "A", "title": "T", "description": "D" * 300}
    assert data["forwarded_from"] == "Sky / کانال"
    assert data["topic"] == 9 and "reply_to" not in data


@pytest.mark.parametrize(
    ("media", "extra"),
    [
        (
            types.MessageMediaGeo(types.GeoPoint(long=51.4, lat=35.7, access_hash=0)),
            {"kind": "location", "lat": 35.7, "long": 51.4},
        ),
        (
            types.MessageMediaContact("+98", "Sara", "", "", 0),
            {"kind": "contact", "title": "Sara", "phone": "+98"},
        ),
        (types.MessageMediaDice(4, "🎲"), {"kind": "dice", "title": "🎲", "value": 4}),
        (types.MessageMediaUnsupported(), {"kind": "other"}),
    ],
)
def test_messages_without_a_file_are_not_empty(media, extra):
    assert telegram.message_data(message(1, "", media=media))["extra"] == extra


def test_progress_is_reported(store):
    seen = []
    client = FakeClient(message(1, file=file()), message(2))
    run_sync(client, store, progress=lambda *step: seen.append(step))
    assert seen == [("messages", 1, None), ("messages", 2, None), ("files", 0, 1), ("files", 1, 1)]


def test_topic_titles_are_saved(store):
    class Forum(FakeClient):
        async def __call__(self, request):
            return SimpleNamespace(topics=[SimpleNamespace(id=9, title="اخبار"), types.ForumTopicDeleted(3)])

    forum = types.Channel(
        id=77, title="f", photo=types.ChatPhotoEmpty(), date=START, forum=True, megagroup=True
    )
    asyncio.run(telegram.sync(Forum(message(1)), store, forum, log=lambda _: None))
    assert store.topics(CHAT_ID) == [{"id": 9, "title": "اخبار"}]


def test_demo_data_shows_every_feature(store):
    demo.fill(store)
    assert len(store.chats()) == 3
    items = [m for chat in store.chats() for m in store.messages(chat["id"])]
    for key in ("reactions", "album", "preview", "forwarded_from", "extra", "poll", "reply_to", "edited"):
        assert any(key in m for m in items), key
    assert store.tags()
