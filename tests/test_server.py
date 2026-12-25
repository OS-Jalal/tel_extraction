import pytest
from fastapi.testclient import TestClient

from tel_extraction.server.app import create_app
from tel_extraction.store import Store

A = -1001
TOKEN = "t" * 32


@pytest.fixture
def folder(tmp_path):
    with Store(tmp_path / "a") as store:
        store.save_chat(A, "A", "a")
        for i in range(1, 4):
            store.save_message(A, {"id": i, "date": f"2026-01-0{i}T10:00:00Z", "text": f"پیام {i}"})
    media = tmp_path / "a" / "media" / str(A)
    media.mkdir(parents=True)
    for name in ("1.png", "2.svg", "3.html"):
        (media / name).write_bytes(b"0123456789")
    (tmp_path / "secret").write_text("no")
    return tmp_path / "a"


def client(folder, address="127.0.0.1", host="127.0.0.1:8765", **options):
    app = create_app(folder, token=TOKEN, **options)
    return TestClient(app, base_url=f"http://{host}", client=(address, 5000))


@pytest.fixture
def web(folder):
    with client(folder) as web:
        assert web.get(f"/?token={TOKEN}", follow_redirects=False).status_code == 303
        yield web


def test_nothing_is_served_without_the_token(folder):
    with client(folder) as web:
        for path in ("/api/chats", "/api/messages", f"/media/{A}/1.png"):
            assert web.get(path).status_code == 401
        assert web.get("/?token=wrong", follow_redirects=False).status_code != 303
        assert web.get("/api/chats").status_code == 401


def test_cookie_is_locked_down(folder):
    with client(folder) as web:
        cookie = web.get(f"/?token={TOKEN}", follow_redirects=False).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_other_sites_are_refused(web):
    assert web.get("/api/chats", headers={"host": "evil.example"}).status_code == 403
    assert web.put(f"/api/marks/{A}/1", json={}, headers={"origin": "http://evil.example"}).status_code == 403
    assert web.put(f"/api/marks/{A}/1", json={}, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    own = {"origin": "http://127.0.0.1:8765"}
    assert web.put(f"/api/marks/{A}/1", json={}, headers=own).status_code == 204
    headers = web.get("/api/chats").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert "script-src 'self'" in headers["content-security-policy"]


def test_library(web):
    assert web.get("/api/chats").json()[0]["messages"] == 3
    page = web.get("/api/messages", params={"chat": A, "limit": 2}).json()
    assert [m["id"] for m in page["items"]] == [2, 3] and page["total"] == 3
    older = web.get("/api/messages", params={"before": page["older"]}).json()
    assert [m["id"] for m in older["items"]] == [1]
    assert web.get("/api/messages", params={"q": "پیام 2"}).json()["total"] == 1
    assert web.get("/api/messages", params={"before": "nonsense"}).status_code == 400
    assert web.get("/api/days", params={"tz": 210}).json()[0] == {"day": "2026-01-01", "count": 1}
    assert web.get("/api/stats").json()["messages"] == 3
    assert web.put(f"/api/marks/{A}/2", json={"note": "n", "tags": ["x"]}).status_code == 204
    assert web.get("/api/tags").json() == [{"tag": "x", "count": 1}]
    assert web.get("/api/messages", params={"marked": True}).json()["total"] == 1
    assert web.delete(f"/api/marks/{A}/2").status_code == 204
    assert web.put(f"/api/marks/{A}/99", json={}).status_code == 404
    settings = {"media": False, "max_size": 1000, "every_hours": 6}
    assert web.patch(f"/api/chats/{A}", json=settings).status_code == 204
    assert web.get("/api/chats").json()[0]["every_hours"] == 6
    assert web.patch("/api/chats/5", json=settings).status_code == 404
    assert web.delete(f"/api/chats/{A}").status_code == 204
    assert web.get("/api/chats").json() == []


def test_media_files(web):
    photo = web.get(f"/media/{A}/1.png", headers={"range": "bytes=2-4"})
    assert photo.status_code == 206 and photo.content == b"234"
    assert photo.headers["content-type"] == "image/png"
    for name in ("2.svg", "3.html"):
        response = web.get(f"/media/{A}/{name}")
        assert response.headers["content-type"] == "application/octet-stream"
        assert response.headers["content-disposition"].startswith("attachment")
    for path in (f"/media/{A}/..%2F..%2F..%2Fsecret", f"/media/{A}/%2e%2e", f"/media/{A}/9.png"):
        assert web.get(path).status_code == 404
    named = web.get(f"/media/{A}/1.png", params={"download": 'گزارش"\r\n.png'})
    assert named.headers["content-disposition"].startswith("attachment")


def test_password_for_other_devices(folder):
    with client(folder, address="192.168.1.9", host="192.168.1.2:8765", password="correct horse") as web:
        assert web.get("/api/chats").status_code == 401
        assert web.post("/api/login", json={"password": "wrong"}).status_code == 401
        assert web.post("/api/login", json={"password": "correct horse"}).status_code == 204
        assert web.get("/api/chats").status_code == 200
        state = web.get("/api/state").json()
        assert state["local"] is False and state["lan"] is True


def test_guessing_the_password_is_slowed(folder):
    with client(folder, address="192.168.1.9", host="192.168.1.2:8765", password="correct horse") as web:
        codes = [web.post("/api/login", json={"password": "x"}).status_code for _ in range(6)]
        assert codes == [401] * 5 + [429]
        assert web.post("/api/login", json={"password": "correct horse"}).status_code == 429


def test_without_a_password_login_is_closed(folder):
    with client(folder) as web:
        assert web.post("/api/login", json={"password": ""}).status_code == 401


def test_serve_command(tmp_path, monkeypatch, capsys):
    import uvicorn

    from tel_extraction import cli

    ran = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: ran.update(options, app=app))
    assert cli.main(["serve", "--demo", "--no-browser", "--port", "9000"]) == 0
    assert (ran["host"], ran["port"], ran["access_log"]) == ("127.0.0.1", 9000, False)
    assert "http://127.0.0.1:9000/?token=" in capsys.readouterr().out
    monkeypatch.setenv("TEL_PASSWORD", "short")
    assert cli.main(["serve", "--lan", "--no-browser", "--dir", str(tmp_path / "a")]) == 1
    monkeypatch.setenv("TEL_PASSWORD", "long enough")
    assert cli.main(["serve", "--lan", "--no-browser", "--dir", str(tmp_path / "a")]) == 0
    assert ran["host"] == "0.0.0.0"


def test_a_reply_carries_what_it_answers(web, folder):
    with Store(folder) as store:
        store.save_message(A, {"id": 4, "date": "2026-01-04T10:00:00Z", "text": "answer", "reply_to": 2})
    reply = web.get("/api/messages").json()["items"][-1]["reply"]
    assert reply == {"text": "پیام 2", "media": None, "date": "2026-01-02T10:00:00Z"}
