"""A made-up channel, so the page can be tried without a Telegram account."""

import random
import struct
import tempfile
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .export import export
from .store import Store

CHAT_ID = -1000000000001
POSTS = [
    "امشب ماه در تربیع اول است. از ساعت هشت روی پشت‌بام تلسکوپ را راه می‌اندازیم.",
    "هوا ابری شد و برنامه‌ی امشب افتاد برای فردا.",
    "اگر تازه شروع کرده‌اید، قبل از خرید تلسکوپ یک دوربین دوچشمی بگیرید.",
    "مشتری را بعد از غروب، بالای افق شرقی ببینید. چهار قمرش با دوربین دوچشمی هم پیداست.",
    "پرسش: چرا ستاره‌ها چشمک می‌زنند ولی سیاره‌ها نه؟",
    "چون ستاره برای ما یک نقطه است و تلاطم هوا نورش را جابه‌جا می‌کند. "
    "سیاره یک قرص کوچک است و این لرزش‌ها همدیگر را خنثی می‌کنند.",
    "آینه‌ی تلسکوپ را تمیز کردیم. فقط آب مقطر و پنبه، بدون فشار.",
    "کارگاه ساخت ساعت آفتابی، پنجشنبه ساعت ۴ عصر. خط‌کش و مقوا همراهتان باشد.",
    "خوشه‌ی پروین را با چشم غیرمسلح بشمارید. بیشتر آدم‌ها شش ستاره می‌بینند. شما چند تا دیدید؟",
    "نقشه‌ی آسمان این ماه آماده شد.",
]


def picture(rng: random.Random, width=640, height=400) -> bytes:
    """A small PNG of a night sky, made without any image library."""
    rows = [bytearray() for _ in range(height)]
    for y, row in enumerate(rows):
        t = y / height
        row.extend(bytes((int(14 + 40 * t), int(26 + 62 * t), int(52 + 62 * t))) * width)
    for _ in range(260):
        x, y, light = rng.randrange(width), rng.randrange(height), rng.randrange(120, 256)
        rows[y][x * 3 : x * 3 + 3] = bytes((light, light, min(255, light + 20)))
    cx, cy, r = rng.randrange(120, width - 120), rng.randrange(90, 220), rng.randrange(28, 52)
    shade = rng.uniform(-1.2, 1.2) * r
    for y in range(cy - r, cy + r):
        for x in range(cx - r, cx + r):
            if (x - cx) ** 2 + (y - cy) ** 2 < r * r and (x - cx - shade) ** 2 + (y - cy) ** 2 > r * r:
                rows[y][x * 3 : x * 3 + 3] = b"\xf4\xee\xd8"
    ridge = height * 0.8
    for x in range(width):
        ridge = min(height - 20, max(height * 0.68, ridge + rng.uniform(-2.2, 2.2)))
        for y in range(int(ridge), height):
            rows[y][x * 3 : x * 3 + 3] = b"\x0b\x16\x1e"

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    raw = b"".join(b"\0" + bytes(row) for row in rows)
    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", head)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def fill(store: Store) -> dict:
    rng = random.Random(7)
    store.save_chat(CHAT_ID, "رصدخانه‌ی محله", "sample_observatory")
    media = store.folder / "media" / str(CHAT_ID)
    media.mkdir(parents=True, exist_ok=True)
    pictures = [picture(rng) for _ in range(6)]
    date = datetime(2025, 9, 23, 15, 30, tzinfo=timezone.utc)
    question = None
    for i in range(320):
        date += timedelta(hours=rng.uniform(3, 58))
        post = i % len(POSTS)
        text = POSTS[post]
        message = {
            "id": i + 1,
            "date": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "text": text,
            "views": rng.randrange(180, 2400),
        }
        if post == 0:
            message["entities"] = [["bold", 0, len("امشب ماه در تربیع اول است.")]]
        elif post == 3:
            name = f"{i + 1}.png"
            data = pictures[(i // len(POSTS)) % len(pictures)]
            (media / name).write_bytes(data)
            message["media"] = {
                "kind": "photo",
                "path": f"media/{CHAT_ID}/{name}",
                "mime": "image/png",
                "size": len(data),
                "width": 640,
                "height": 400,
            }
        elif post == 4:
            question = message["id"]
        elif post == 5:
            message["reply_to"] = question
        elif post == 7:
            message["edited"] = message["date"]
        elif post == 8:
            message["poll"] = {
                "question": "چند ستاره دیدید؟",
                "options": ["کمتر از ۶", "۶ یا ۷", "بیشتر از ۷"],
            }
        elif post == 9:
            message["text"] += " فایل برای چاپ A4 است.\nhttps://example.com/sky-map"
            message["entities"] = [
                ["url", message["text"].index("https"), len("https://example.com/sky-map")]
            ]
            message["media"] = {
                "kind": "file",
                "name": f"sky-map-{i // len(POSTS) + 1}.pdf",
                "size": 84_000_000,
                "skipped": "size",
            }
        store.save_message(CHAT_ID, message)
    store.mark_synced(CHAT_ID, date.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return store.chats()[0]


def build_demo(out: Path) -> Path:
    with tempfile.TemporaryDirectory() as folder, Store(Path(folder)) as store:
        return export(store, fill(store), "html", out)
