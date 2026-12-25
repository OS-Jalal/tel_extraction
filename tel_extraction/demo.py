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


OTHERS = (
    (
        -1000000000002,
        "کتاب‌خوانی",
        "sample_books",
        [
            "این هفته فصل سوم را می‌خوانیم. حاشیه‌نویسی یادتان نرود.",
            "یک جمله از کتاب: آدم با پرسیدن راه، نیمی از آن را رفته است.",
            "فهرست پیشنهادی تابستان آماده شد.",
            "جلسه‌ی پرسش و پاسخ امروز ساعت ۶ عصر است.",
        ],
    ),
    (
        -1000000000003,
        "آشپزی خانه",
        "sample_kitchen",
        [
            "دستور آش رشته: حبوبات را از شب قبل خیس کنید.",
            "برای ته‌دیگ سیب‌زمینی، ورقه‌ها را نازک و یک‌اندازه ببرید.",
            "زعفران دم‌کرده را در یخچال تا سه روز نگه دارید.",
            "امروز کوکو سبزی با گردو و زرشک.",
        ],
    ),
)


def fill_others(store: Store, rng: random.Random) -> None:
    for chat_id, title, username, posts in OTHERS:
        store.save_chat(chat_id, title, username)
        date = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
        for i in range(60):
            date += timedelta(hours=rng.uniform(5, 90))
            message = {
                "id": i + 1,
                "date": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "text": posts[i % len(posts)],
                "views": rng.randrange(40, 900),
            }
            if i % 7 == 3:
                message["forwarded"] = True
                message["forwarded_from"] = "رصدخانه‌ی محله"
            if i % 5 == 1:
                message["reactions"] = [["❤", rng.randrange(2, 60)], ["👏", rng.randrange(1, 30)]]
            store.save_message(chat_id, message)
        store.mark_synced(chat_id, date.strftime("%Y-%m-%dT%H:%M:%SZ"))


def photo(store: Store, message_id: int, data: bytes) -> dict:
    (store.folder / "media" / str(CHAT_ID) / f"{message_id}.png").write_bytes(data)
    return {
        "kind": "photo",
        "path": f"media/{CHAT_ID}/{message_id}.png",
        "mime": "image/png",
        "size": len(data),
        "width": 640,
        "height": 400,
    }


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
            data = pictures[(i // len(POSTS)) % len(pictures)]
            message["media"] = photo(store, i + 1, data)
            if i // len(POSTS) % 5 == 0:
                message["album"] = f"a{i}"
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
                "votes": [rng.randrange(5, 40), rng.randrange(20, 90), rng.randrange(3, 25)],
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
        if post in (0, 3, 6):
            message["reactions"] = [["🔭", rng.randrange(3, 90)], ["❤", rng.randrange(1, 40)]]
        if post == 1 and i % 30 == 1:
            message["extra"] = {"kind": "location", "title": "بام کتابخانه", "lat": 35.7, "long": 51.4}
        if post == 2 and i % 20 == 2:
            message["preview"] = {
                "url": "https://example.com/binoculars",
                "site": "example.com",
                "title": "راهنمای خرید دوربین دوچشمی",
                "description": "عدد بزرگنمایی و قطر عدسی چه می‌گویند و کدام به کار آسمان می‌آید.",
            }
        store.save_message(CHAT_ID, message)
        if message.get("album"):  # an album is several messages that share a group
            for n in (1, 2):
                extra = {"id": 1000 + i * 2 + n, "date": message["date"], "text": ""}
                extra["album"] = message["album"]
                extra["media"] = photo(store, extra["id"], pictures[(i // len(POSTS) + n) % len(pictures)])
                store.save_message(CHAT_ID, extra)
    store.set_mark(CHAT_ID, 3, "پیش از خرید دوباره بخوانم", ["خرید"])
    store.set_mark(CHAT_ID, 6, "", ["پرسش"])
    fill_others(store, rng)
    store.mark_synced(CHAT_ID, date.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return next(c for c in store.chats() if c["id"] == CHAT_ID)


def build_demo(out: Path) -> Path:
    with tempfile.TemporaryDirectory() as folder, Store(Path(folder)) as store:
        fill(store)
        return export(store, None, "html", out)
