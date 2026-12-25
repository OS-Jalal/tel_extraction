"""Turns an archive into an offline web page, JSON Lines or plain text."""

import json
import re
import shutil
from importlib.resources import files
from pathlib import Path

from .store import Store

FORMATS = ("html", "jsonl", "txt")
HIDDEN = ("key",)
CHUNK = 2000
PAGE_FILES = (
    "app.js",
    "app.css",
    "icon.svg",
    "vazirmatn-arabic.woff2",
    "vazirmatn-latin.woff2",
    "VAZIRMATN-LICENSE.txt",
)


def export(store: Store, chat: dict | None, form: str, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    return {"html": to_html, "jsonl": to_jsonl, "txt": to_txt}[form](store, chat, out)


def script_json(value) -> str:
    """JSON that is safe inside a <script>: no tag or comment can start in it."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def to_html(store: Store, chat: dict | None, out: Path) -> Path:
    """The app's page with the data inside it, for one chat or all. Marks and notes stay private."""
    web = files("tel_extraction") / "web"
    for name in PAGE_FILES:
        (out / name).write_bytes((web / name).read_bytes())
    data = out / "data"
    data.mkdir(exist_ok=True)
    for old in data.glob("*.js"):
        old.unlink()
    chats = [chat] if chat else store.chats()
    listed = []
    for c in chats:
        entry = {k: c[k] for k in ("id", "title", "username", "synced_at", "messages", "last_date")}
        listed.append(entry | {"topics": store.topics(c["id"])})
    names = ["index.js"]
    # script files, because pages opened from disk cannot fetch JSON
    head = script_json({"chats": listed, "messages": []})
    (data / "index.js").write_text(f"window.ARCHIVE={head};\n", encoding="utf-8")

    def write(piece: list[dict]) -> None:
        name = f"{len(names) - 1}.js"
        text = f"window.ARCHIVE.messages.push(...{script_json(piece)});\n"
        (data / name).write_text(text, encoding="utf-8")
        names.append(name)

    piece = []
    for c in chats:
        for message in store.messages(c["id"]):
            piece.append(with_media(store, message, out) | {"chat_id": c["id"]})
            if len(piece) == CHUNK:
                write(piece)
                piece = []
    if piece:
        write(piece)
    scripts = "".join(f'<script src="data/{name}" defer></script>\n' for name in names)
    html = (web / "index.html").read_text(encoding="utf-8")
    page = out / "index.html"
    page.write_text(html.replace('<script src="app.js"', scripts + '<script src="app.js"'), encoding="utf-8")
    return page


def with_media(store: Store, message: dict, out: Path) -> dict:
    """Copies the message's file beside the page."""
    media = message.get("media")
    if media:
        message["media"] = media = {k: v for k, v in media.items() if k not in HIDDEN}
        if media.get("path"):
            source, target = store.folder / media["path"], out / media["path"]
            if source.exists() and source.resolve() != target.resolve():
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists() or target.stat().st_size != source.stat().st_size:
                    shutil.copy2(source, target)
    return message


def file_stem(chat: dict) -> str:
    name = re.sub(r"[^\w-]+", "_", chat["username"] or chat["title"]).strip("_")[:60]
    return name or str(chat["id"])


def to_jsonl(store: Store, chat: dict, out: Path) -> Path:
    path = out / f"{file_stem(chat)}.jsonl"
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for message in store.messages(chat["id"]):
            file.write(json.dumps(message, ensure_ascii=False) + "\n")
    return path


def to_txt(store: Store, chat: dict, out: Path) -> Path:
    path = out / f"{file_stem(chat)}.txt"
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for m in store.messages(chat["id"]):
            head = f"[{m['date'][:16].replace('T', ' ')} UTC] {m.get('sender') or chat['title']}"
            media = m.get("media")
            note = f"\n[{media['kind']}: {media.get('path') or 'not saved'}]" if media else ""
            file.write(f"{head}\n{m['text']}{note}\n\n")
    return path
