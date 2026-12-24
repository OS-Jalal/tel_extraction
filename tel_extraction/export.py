"""Turns an archive into an offline web page, JSON Lines or plain text."""

import json
import re
import shutil
from importlib.resources import files
from pathlib import Path

from .store import Store

FORMATS = ("html", "jsonl", "txt")
HIDDEN = ("key",)


def export(store: Store, chat: dict, form: str, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    return {"html": to_html, "jsonl": to_jsonl, "txt": to_txt}[form](store, chat, out)


def script_json(value) -> str:
    """JSON that is safe inside a <script>: no tag or comment can start in it."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def to_html(store: Store, chat: dict, out: Path) -> Path:
    viewer = files("tel_extraction") / "viewer"
    messages = []
    for message in store.messages(chat["id"]):
        media = message.get("media")
        if media:
            media = {k: v for k, v in media.items() if k not in HIDDEN}
            message["media"] = media
            if media.get("path"):
                source, target = store.folder / media["path"], out / media["path"]
                if source.exists() and source.resolve() != target.resolve():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if not target.exists() or target.stat().st_size != source.stat().st_size:
                        shutil.copy2(source, target)
        messages.append(message)
    for name in (
        "viewer.css",
        "viewer.js",
        "vazirmatn-arabic.woff2",
        "vazirmatn-latin.woff2",
        "VAZIRMATN-LICENSE.txt",
    ):
        (out / name).write_bytes((viewer / name).read_bytes())
    # a script file, because pages opened from disk cannot fetch JSON
    data = {"chat": {k: chat[k] for k in ("title", "username", "synced_at")}, "messages": messages}
    (out / "data.js").write_text(f"window.ARCHIVE={script_json(data)};\n", encoding="utf-8")
    page = out / "index.html"
    page.write_bytes((viewer / "index.html").read_bytes())
    return page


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
