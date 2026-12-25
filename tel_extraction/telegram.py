"""Everything that talks to Telegram: signing in, reading messages and downloading files."""

import asyncio
import mimetypes
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from telethon import TelegramClient, errors, functions, types, utils
from telethon.tl.tlobject import TLObject

from .store import Store

ENTITIES = {
    types.MessageEntityBold: "bold",
    types.MessageEntityItalic: "italic",
    types.MessageEntityUnderline: "underline",
    types.MessageEntityStrike: "strike",
    types.MessageEntityCode: "code",
    types.MessageEntityPre: "pre",
    types.MessageEntitySpoiler: "spoiler",
    types.MessageEntityBlockquote: "quote",
    types.MessageEntityUrl: "url",
    types.MessageEntityTextUrl: "link",
    types.MessageEntityHashtag: "hashtag",
}
KINDS = ("photo", "voice", "audio", "gif", "sticker", "video")  # order matters: a GIF is also a video
BATCH = 50


class ArchiveError(Exception):
    """A problem to show to the user as it is; `fa` is what the web app shows."""

    def __init__(self, message: str, fa: str | None = None):
        super().__init__(message)
        self.fa = fa or message


def parse_proxy(value: str | None) -> dict | None:
    """Reads socks5://user:password@host:port (or socks4, http)."""
    if not value:
        return None
    parts = urlsplit(value)
    try:
        port = parts.port
    except ValueError:
        port = None
    if parts.scheme not in ("socks5", "socks4", "http") or not parts.hostname or not port:
        raise ArchiveError(
            "The proxy must look like socks5://127.0.0.1:1080",
            "نشانی پراکسی باید مثل socks5://127.0.0.1:1080 باشد.",
        )
    proxy = {"proxy_type": parts.scheme, "addr": parts.hostname, "port": port, "rdns": True}
    if parts.username:
        proxy.update(username=unquote(parts.username), password=unquote(parts.password or ""))
    return proxy


def session_path() -> Path:
    """The session file signs in as you, so it lives in the user's folder, never beside the archive."""
    folder = Path(os.environ.get("TEL_EXTRACTION_HOME") or Path.home() / ".tel_extraction")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder / "account"


def make_client(proxy: str | None = None, saved: dict | None = None) -> TelegramClient:
    saved = saved or {}
    api_id = os.environ.get("TG_API_ID") or saved.get("api_id", "")
    api_hash = os.environ.get("TG_API_HASH") or saved.get("api_hash", "")
    if not api_id.isdecimal() or not api_hash:
        raise ArchiveError(
            "Set TG_API_ID and TG_API_HASH first. Get them from https://my.telegram.org/apps",
            "اول api_id و api_hash را از my.telegram.org/apps بگیر و وارد کن.",
        )
    # short waits asked by Telegram are slept through; longer ones stop the run, which can be resumed
    return TelegramClient(
        session_path(),
        int(api_id),
        api_hash,
        proxy=parse_proxy(proxy or os.environ.get("TG_PROXY") or saved.get("proxy")),
        flood_sleep_threshold=300,
        receive_updates=False,
    )


async def find_chat(client, name: str):
    """Accepts @name, a t.me link, an invite link of a chat you are in, or a numeric id."""
    try:
        if re.fullmatch(r"-?\d+", name):
            await client.get_dialogs()  # ids only work for chats the session has seen
            chat = await client.get_entity(int(name))
        else:
            chat = await client.get_entity(name)
    except (ValueError, errors.RPCError) as error:
        if isinstance(error, errors.FloodWaitError):
            raise
        raise ArchiveError(
            f"Cannot open {name}. Check the name and that your account is a member.",
            f"{name} باز نشد. نام را بررسی کن و ببین عضوش هستی.",
        ) from error
    if not isinstance(chat, types.Channel | types.Chat):
        raise ArchiveError(f"{name} is not a channel or a group", f"{name} کانال یا گروه نیست.")
    if getattr(chat, "noforwards", False):
        raise ArchiveError(
            f"The owner of {name} does not allow saving its content",
            f"صاحب {name} اجازه‌ی ذخیره‌ی محتوا را نمی‌دهد.",
        )
    return chat


def iso(date: datetime) -> str:
    return date.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def media_info(message) -> dict | None:
    file = message.file
    if not file or not (message.photo or message.document):
        return None
    kind = next((k for k in KINDS if getattr(message, k, None)), "file")
    info = {
        "key": str((message.photo or message.document).id),
        "kind": kind,
        "name": file.name,
        "size": file.size,
        "mime": file.mime_type,
        "width": file.width,
        "height": file.height,
        "duration": file.duration,
    }
    return {k: v for k, v in info.items() if v is not None}


def message_data(message) -> dict:
    """The parts of a message worth keeping, as plain JSON values."""
    reply_to, topic = message.reply_to_msg_id, None
    header = getattr(message, "reply_to", None)
    if getattr(header, "forum_topic", False):
        topic = header.reply_to_top_id or header.reply_to_msg_id
        if reply_to == topic:  # a plain message of the topic, not an answer to anything
            reply_to = None
    data = {
        "id": message.id,
        "date": iso(message.date),
        "edited": iso(message.edit_date) if message.edit_date and not message.edit_hide else None,
        "text": message.raw_text or "",
        "entities": [
            # offsets count UTF-16 units, as strings do in JavaScript
            [
                ENTITIES[type(e)],
                e.offset,
                e.length,
                *([e.url] if isinstance(e, types.MessageEntityTextUrl) else []),
            ]
            for e in message.entities or []
            if type(e) in ENTITIES
        ],
        "sender": message.post_author or (utils.get_display_name(message.sender) if message.sender else None),
        "reply_to": reply_to,
        "topic": topic,
        "forwarded": bool(message.fwd_from),
        "forwarded_from": forward_source(getattr(message, "forward", None)),
        "views": message.views,
        "album": str(message.grouped_id) if message.grouped_id else None,
        "reactions": reaction_counts(getattr(message, "reactions", None)),
        "poll": poll_info(message.poll),
        "preview": preview_info(getattr(message, "web_preview", None)),
        "extra": extra_info(message.media),
        "media": media_info(message),
    }
    return {k: v for k, v in data.items() if v not in (None, [], False) or k == "text"}


def forward_source(forward) -> str | None:
    if not forward:
        return None
    origin = forward.chat or forward.sender
    return forward.from_name or (utils.get_display_name(origin) if origin else None) or None


def reaction_counts(reactions) -> list | None:
    if not reactions:
        return None
    # custom emoji are images of their own; one sign stands for them
    return [[getattr(r.reaction, "emoticon", "✨"), r.count] for r in reactions.results]


def preview_info(page) -> dict | None:
    if not page or not getattr(page, "url", None):
        return None
    info = {"url": page.url, "site": page.site_name, "title": page.title, "description": page.description}
    if info["description"]:
        info["description"] = info["description"][:300]
    return {k: v for k, v in info.items() if v}


def extra_info(media) -> dict | None:
    """What a message holds besides text and files."""
    if isinstance(media, types.MessageMediaGeo | types.MessageMediaGeoLive | types.MessageMediaVenue):
        info = {"kind": "location"}
        if isinstance(media.geo, types.GeoPoint):
            info.update(lat=media.geo.lat, long=media.geo.long)
        if isinstance(media, types.MessageMediaVenue):
            info["title"] = media.title
        return info
    if isinstance(media, types.MessageMediaContact):
        name = f"{media.first_name} {media.last_name}".strip()
        return {"kind": "contact", "title": name, "phone": media.phone_number}
    if isinstance(media, types.MessageMediaDice):
        return {"kind": "dice", "title": media.emoticon, "value": media.value}
    known = types.MessageMediaEmpty | types.MessageMediaPhoto | types.MessageMediaDocument
    known |= types.MessageMediaWebPage | types.MessageMediaPoll
    if isinstance(media, TLObject) and not isinstance(media, known):
        return {"kind": "other"}
    return None


def poll_info(media) -> dict | None:
    if not media:
        return None
    text = lambda value: getattr(value, "text", value)  # noqa: E731 - newer layers wrap the text
    info = {"question": text(media.poll.question), "options": [text(a.text) for a in media.poll.answers]}
    results = getattr(media, "results", None)
    if results and results.results:
        voters = {r.option: r.voters or 0 for r in results.results}
        info["votes"] = [voters.get(a.option, 0) for a in media.poll.answers]
    return info


async def save_topics(client, store: Store, chat, chat_id: int, log) -> None:
    """Names of a forum group's topics. The archive works without them, so failing is not fatal."""
    request = functions.messages.GetForumTopicsRequest(
        peer=chat, offset_date=None, offset_id=0, offset_topic=0, limit=100
    )
    try:
        result = await client(request)
    except errors.FloodWaitError:
        raise
    except errors.RPCError as error:
        log(f"Topic names could not be read: {error}")
        return
    for topic in result.topics:
        if getattr(topic, "title", None):
            store.save_topic(chat_id, topic.id, topic.title)


def media_name(message) -> str:
    """A name made from the message id, so nothing sent by others can choose a path."""
    extension = (message.file.ext or mimetypes.guess_extension(message.file.mime_type or "") or "").lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", extension):
        extension = ".bin"
    return f"{message.id}{extension}"


async def sync(
    client,
    store: Store,
    chat,
    *,
    media=True,
    max_size=None,
    refresh=0,
    limit=None,
    retry=False,
    log=print,
    progress=None,
) -> int:
    """Saves messages newer than the last saved one, oldest first, then the files still missing.

    Each message is committed on its own, so a stopped run continues where it ended.
    """
    chat_id = utils.get_peer_id(chat)
    store.save_chat(chat_id, chat.title, getattr(chat, "username", None))
    progress = progress or (lambda stage, done, total: None)
    if getattr(chat, "forum", False):
        await save_topics(client, store, chat, chat_id, log)
    newest = store.last_id(chat_id)
    start = store.id_before_newest(chat_id, refresh) if refresh else newest
    if refresh and limit:
        limit += refresh
    added = 0
    async for message in client.iter_messages(chat, min_id=start, reverse=True, limit=limit):
        if message.action:  # joins, title changes and the like
            continue
        store.save_message(chat_id, message_data(message))
        added += message.id > newest
        progress("messages", added, None)
        if added and added % 500 == 0:
            log(f"{added} new messages, up to {iso(message.date)[:10]}")
    log(f"{added} new messages")
    if media:
        await sync_media(
            client, store, chat, chat_id, max_size=max_size, retry=retry, log=log, progress=progress
        )
    store.mark_synced(chat_id, iso(datetime.now(timezone.utc)))
    return added


async def sync_media(client, store, chat, chat_id, *, max_size, retry, log, progress) -> None:
    waiting = store.media_waiting(chat_id, retry_skipped=retry)
    folder = store.folder / "media" / str(chat_id)
    folder.mkdir(parents=True, exist_ok=True)
    saved = handled = 0
    if waiting:
        progress("files", 0, len(waiting))
    for i in range(0, len(waiting), BATCH):
        ids = waiting[i : i + BATCH]
        # file references expire, so messages are read again just before the download
        for message_id, message in zip(ids, await client.get_messages(chat, ids=ids), strict=True):
            if handled:
                progress("files", handled, len(waiting))
            handled += 1
            if not message or not message.file:
                store.set_media(chat_id, message_id, skipped="deleted")
                continue
            if message.noforwards:
                store.set_media(chat_id, message_id, skipped="protected")
                continue
            if max_size and (message.file.size or 0) > max_size:
                store.set_media(chat_id, message_id, skipped="size")
                continue
            target = folder / media_name(message)
            part = target.with_name(target.name + ".part")
            try:
                with part.open("wb") as file:  # an open file keeps the name exactly as chosen here
                    await client.download_media(message, file=file)
            except errors.FloodWaitError:
                raise
            except (OSError, asyncio.TimeoutError, errors.RPCError) as error:
                log(f"File of message {message_id} failed and stays in the queue: {error}")
                part.unlink(missing_ok=True)
                continue
            if message.file.size and part.stat().st_size != message.file.size and not message.photo:
                log(f"File of message {message_id} is incomplete and stays in the queue")
                part.unlink()
                continue
            part.replace(target)
            store.set_media(chat_id, message_id, path=target.relative_to(store.folder).as_posix())
            saved += 1
            if saved % 25 == 0:
                log(f"{saved} of {len(waiting)} files")
    if waiting:
        progress("files", len(waiting), len(waiting))
        log(f"{saved} files saved, {len(store.media_waiting(chat_id))} still waiting")
