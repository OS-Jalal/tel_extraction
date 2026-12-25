import asyncio
import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from telethon import errors, types
from test_archive import CHAT, CHAT_ID, FakeClient, file, message

from tel_extraction import config, lock, telegram
from tel_extraction.server.app import create_app
from tel_extraction.server.jobs import due
from tel_extraction.store import Store

TOKEN = "t" * 32


class Account(FakeClient):
    """A FakeClient that can also be signed in to."""

    def __init__(self, *messages, signed_in=True, two_step=False):
        super().__init__(*messages)
        self.signed_in, self.two_step = signed_in, two_step
        self.floods = 0
        self.gate = None

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def is_user_authorized(self):
        return self.signed_in

    async def get_me(self):
        return types.User(id=1, first_name="Sara")

    async def send_code_request(self, phone):
        if phone == "+0":
            raise errors.PhoneNumberInvalidError(None)
        return types.auth.SentCode(types.auth.SentCodeTypeApp(5), "hash")

    async def sign_in(self, phone=None, code=None, *, password=None, phone_code_hash=None):
        if password is not None:
            if password != "secret":
                raise errors.PasswordHashInvalidError(None)
        elif code != "11111":
            raise errors.PhoneCodeInvalidError(None)
        elif self.two_step:
            raise errors.SessionPasswordNeededError(None)
        self.signed_in = True

    async def log_out(self):
        self.signed_in = False

    async def iter_dialogs(self):
        protected = types.Channel(id=8, title="p", photo=types.ChatPhotoEmpty(), date=None, noforwards=True)
        for entity in (CHAT, protected, types.User(id=2)):
            yield type("Dialog", (), {"entity": entity})()

    async def get_entity(self, name):
        if name == "@nobody":
            raise ValueError(name)
        return CHAT

    async def get_dialogs(self):
        pass

    async def iter_messages(self, chat, **options):
        if self.gate:
            await self.gate.wait()
        if self.floods:
            self.floods -= 1
            raise errors.FloodWaitError(None, capture=900)
        async for item in super().iter_messages(chat, **options):
            yield item


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("TEL_EXTRACTION_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("TG_API_ID", raising=False)
    monkeypatch.delenv("TG_API_HASH", raising=False)
    monkeypatch.delenv("TG_PROXY", raising=False)


def serve(tmp_path, account, address="127.0.0.1", **options):
    app = create_app(tmp_path / "a", token=TOKEN, telegram_factory=lambda: account, **options)
    host = "127.0.0.1" if address == "127.0.0.1" else "192.168.1.2"
    web = TestClient(app, base_url=f"http://{host}:8765", client=(address, 5000))
    return app, web


@pytest.fixture
def signed(tmp_path):
    account = Account(message(1, file=file()), message(2))
    app, web = serve(tmp_path, account)
    with web:
        web.get(f"/?token={TOKEN}", follow_redirects=False)
        yield web, account, app


def wait(web, *states, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        jobs = web.get("/api/jobs").json()
        if jobs and jobs[-1]["state"] in states:
            return jobs[-1]
        time.sleep(0.01)
    raise AssertionError(web.get("/api/jobs").json())


def test_signing_in_with_a_two_step_password(tmp_path):
    account = Account(signed_in=False, two_step=True)
    _, web = serve(tmp_path, account)
    with web:
        web.get(f"/?token={TOKEN}", follow_redirects=False)
        assert web.get("/api/telegram").json() == {"configured": False, "signed_in": False, "name": None}
        setup = {"api_id": "123", "api_hash": "abc", "proxy": ""}
        assert web.post("/api/telegram/config", json=setup).status_code == 204
        assert config.load()["api_id"] == "123"
        bad = web.post("/api/telegram/code", json={"phone": "+0"})
        assert bad.status_code == 400 and "شماره" in bad.json()["detail"]
        assert web.post("/api/telegram/code", json={"phone": "+98912"}).status_code == 204
        wrong = web.post("/api/telegram/signin", json={"code": "00000"})
        assert wrong.status_code == 400 and "کد" in wrong.json()["detail"]
        assert web.post("/api/telegram/signin", json={"code": "11111"}).json() == {"password_needed": True}
        assert web.post("/api/telegram/password", json={"password": "no"}).status_code == 400
        assert web.post("/api/telegram/password", json={"password": "secret"}).status_code == 204
        assert web.get("/api/telegram").json() == {"configured": True, "signed_in": True, "name": "Sara"}
        assert web.post("/api/telegram/logout").status_code == 204
        assert web.get("/api/telegram").json()["signed_in"] is False


def test_other_devices_cannot_sign_in(tmp_path):
    _, web = serve(tmp_path, Account(), address="192.168.1.9", password="correct horse")
    with web:
        web.post("/api/login", json={"password": "correct horse"})
        for path, body in (
            ("config", {"api_id": "1", "api_hash": "a"}),
            ("code", {"phone": "+98"}),
            ("signin", {"code": "1"}),
            ("password", {"password": "x"}),
            ("logout", {}),
        ):
            assert web.post(f"/api/telegram/{path}", json=body).status_code == 403, path


def test_only_chats_that_allow_saving_are_offered(signed):
    web, _, _ = signed
    offered = [{"id": CHAT_ID, "title": CHAT.title, "username": "sky"}]
    assert web.get("/api/telegram/dialogs").json() == offered


def test_a_job_saves_messages_and_files(signed):
    web, account, _ = signed
    assert web.post("/api/jobs", json={"chat": "@sky"}).status_code == 200
    job = wait(web, "done", "failed")
    assert job["state"] == "done" and job["chat_id"] == CHAT_ID and job["added"] == 2
    assert web.get("/api/chats").json()[0]["messages"] == 2
    assert account.downloads == [1]


def test_a_job_that_cannot_start_explains_itself(signed):
    web, account, _ = signed
    web.post("/api/jobs", json={"chat": "@nobody"})
    assert "عضو" in wait(web, "failed")["error"]
    account.signed_in = False
    web.post("/api/jobs", json={"chat": "@sky"})
    assert "وارد" in wait(web, "failed")["error"]


def test_a_flood_wait_is_waited_out(signed):
    web, account, app = signed
    seen = []

    async def sleep(seconds):
        seen.append((seconds, app.state.jobs.list()[-1]["state"]))

    app.state.jobs.sleep = sleep
    account.floods = 1
    web.post("/api/jobs", json={"chat": "@sky"})
    assert wait(web, "done")["state"] == "done"
    assert seen == [(900, "waiting")]


def test_cancel_and_no_delete_while_running(signed):
    web, account, _ = signed
    with Store(signed[2].state.folder) as store:
        store.save_chat(CHAT_ID, CHAT.title, "sky")
    account.gate = asyncio.Event()  # never set: the job stays running
    first = web.post("/api/jobs", json={"chat": str(CHAT_ID)}).json()
    assert web.post("/api/jobs", json={"chat": str(CHAT_ID)}).json()["id"] == first["id"]
    wait(web, "running")
    assert web.delete(f"/api/chats/{CHAT_ID}").status_code == 409
    assert web.post("/api/telegram/logout").status_code == 409
    assert web.delete(f"/api/jobs/{first['id']}").status_code == 204
    wait(web, "cancelled")
    assert web.delete(f"/api/chats/{CHAT_ID}").status_code == 204


def test_events_reach_subscribers(signed):
    web, _, app = signed
    queue = app.state.jobs.subscribe()
    web.post("/api/jobs", json={"chat": "@sky"})
    wait(web, "done")
    states = []
    while not queue.empty():
        states.append(queue.get_nowait()[-1]["state"])
    assert states[0] == "queued" and states[-1] == "done"


def test_due_chats():
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    chats = [
        {"id": 1, "every_hours": 6, "synced_at": "2026-01-01T17:00:00Z"},
        {"id": 2, "every_hours": 6, "synced_at": "2026-01-01T19:00:00Z"},
        {"id": 3, "every_hours": None, "synced_at": None},
        {"id": 4, "every_hours": 1, "synced_at": None},
    ]
    assert [c["id"] for c in due(chats, now)] == [1, 4]


def test_only_one_process_uses_the_account(tmp_path):
    held = lock.acquire()
    with pytest.raises(telegram.ArchiveError):
        lock.acquire()
    held.close()
    lock.acquire().close()


def test_demo_has_no_telegram(tmp_path):
    _, web = serve(tmp_path, Account(), demo=True)
    with web:
        web.get(f"/?token={TOKEN}", follow_redirects=False)
        assert web.get("/api/telegram").json()["signed_in"] is False
        assert web.post("/api/jobs", json={"chat": "@sky"}).status_code == 409
        assert web.post("/api/telegram/code", json={"phone": "+98"}).status_code == 409


@pytest.mark.parametrize("error", [asyncio.IncompleteReadError(b"", 8), RuntimeError("odd")])
def test_a_broken_connection_is_explained_not_crashed(tmp_path, error):
    class Broken(Account):
        async def connect(self):
            raise error

    _, web = serve(tmp_path, Broken())
    with web:
        web.get(f"/?token={TOKEN}", follow_redirects=False)
        web.post("/api/telegram/config", json={"api_id": "1", "api_hash": "a"})
        response = web.post("/api/telegram/code", json={"phone": "+98"})
        assert response.status_code == 400 and response.json()["detail"]


def test_a_failed_scheduled_job_is_tried_again_after_an_hour(signed):
    web, account, app = signed
    with Store(app.state.folder) as store:
        store.save_chat(CHAT_ID, CHAT.title, "sky")
        store.chat_settings(CHAT_ID, media=True, max_size=None, every_hours=1)
    jobs = app.state.jobs
    web.portal.call(jobs.account.connect)
    account.iter_messages = broken
    web.portal.call(jobs.run_due)
    wait(web, "failed")
    web.portal.call(jobs.run_due)
    assert len(jobs.list()) == 1
    jobs._jobs[-1]["_ended"] -= 3601
    web.portal.call(jobs.run_due)
    wait(web, "failed")
    assert len(jobs.list()) == 2


async def broken(*_, **__):
    raise OSError("no network")
    yield


def test_a_known_chat_added_by_name_is_busy_at_once(signed):
    web, account, app = signed
    with Store(app.state.folder) as store:
        store.save_chat(CHAT_ID, CHAT.title, "sky")
    account.gate = asyncio.Event()
    for name in ("@Sky", "https://t.me/sky"):
        assert web.post("/api/jobs", json={"chat": name}).json()["chat_id"] == CHAT_ID
    assert len(web.get("/api/jobs").json()) == 1
