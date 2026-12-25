"""Reading the archive, and what the reader adds to it."""

import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..store import Query, Store, parse_cursor

# only these are shown in the browser; everything else is saved, never opened
INLINE = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mov": "video/quicktime",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "oga": "audio/ogg",
    "opus": "audio/ogg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
}
router = APIRouter()


def open_store(request: Request):
    with Store(request.app.state.folder) as store:
        yield store


Archive = Annotated[Store, Depends(open_store)]


def filters(
    chat: int | None = None,
    q: str = "",
    kind: Literal["all", "photo", "video", "visual", "audio", "file", "link"] = "all",
    since: str | None = None,
    until: str | None = None,
    marked: bool = False,
    tag: str | None = None,
    topic: int | None = None,
) -> Query:
    return Query(chat, q[:200], kind, since, until, marked, tag, topic)


Filters = Annotated[Query, Depends(filters)]


def known_chat(store: Store, chat_id: int) -> dict:
    for chat in store.chats():
        if chat["id"] == chat_id:
            return chat
    raise HTTPException(404, "این کانال در آرشیو نیست.")


@router.get("/api/chats")
def chats(store: Archive):
    return [chat | {"topics": store.topics(chat["id"])} for chat in store.chats()]


class Settings(BaseModel):
    media: bool = True
    max_size: int | None = Field(None, gt=0)
    every_hours: int | None = Field(None, ge=1, le=24 * 30)


@router.patch("/api/chats/{chat_id}", status_code=204)
def change_chat(chat_id: int, settings: Settings, store: Archive):
    known_chat(store, chat_id)
    store.chat_settings(chat_id, **settings.model_dump())


@router.delete("/api/chats/{chat_id}", status_code=204)
def delete_chat(chat_id: int, request: Request, store: Archive):
    known_chat(store, chat_id)
    jobs = request.app.state.jobs
    if jobs and jobs.busy(chat_id):
        raise HTTPException(409, "این کانال در حال ذخیره است. اول آن را متوقف کن.")
    store.delete_chat(chat_id)


@router.get("/api/messages")
def messages(
    query: Filters,
    store: Archive,
    before: str | None = None,
    after: str | None = None,
    around: str | None = None,
    limit: int = 50,
):
    for cursor in filter(None, (before, after, around)):
        try:
            parse_cursor(cursor)
        except ValueError as error:
            raise HTTPException(400, "نشانگر صفحه درست نیست.") from error
    page = store.page(query, before=before, after=after, around=around, limit=min(max(limit, 1), 200))
    # what a message replies to may be far from it
    for item in page["items"]:
        if item.get("reply_to"):
            parent = store.message(item["chat_id"], item["reply_to"])
            if parent:
                words = parent.get("text", "")[:80]
                media = (parent.get("media") or {}).get("kind")
                item["reply"] = {"text": words, "media": media, "date": parent["date"]}
    return page


@router.get("/api/days")
def days(query: Filters, store: Archive, tz: int = 0):
    return store.days(query, max(-900, min(tz, 900)))


@router.get("/api/stats")
def stats(store: Archive, chat: int | None = None):
    return store.stats(chat)


@router.get("/api/tags")
def tags(store: Archive):
    return store.tags()


class Mark(BaseModel):
    note: str = Field("", max_length=4000)
    tags: list[str] = Field(default_factory=list, max_length=20)


@router.put("/api/marks/{chat_id}/{message_id}", status_code=204)
def set_mark(chat_id: int, message_id: int, mark: Mark, store: Archive):
    if store.message(chat_id, message_id) is None:
        raise HTTPException(404, "این پیام در آرشیو نیست.")
    store.set_mark(chat_id, message_id, mark.note, [t[:40] for t in mark.tags])


@router.delete("/api/marks/{chat_id}/{message_id}", status_code=204)
def remove_mark(chat_id: int, message_id: int, store: Archive):
    store.remove_mark(chat_id, message_id)


@router.get("/media/{chat_id}/{name}")
def media(chat_id: int, name: str, request: Request, download: str | None = None) -> Response:
    path = request.app.state.folder / "media" / str(chat_id) / name
    if not re.fullmatch(r"\d+\.[a-z0-9]{1,8}", name) or not path.is_file():
        raise HTTPException(404)
    kind = INLINE.get(name.rsplit(".", 1)[1])
    if kind and download is None:
        return FileResponse(path, media_type=kind)
    safe = re.sub(r'[\x00-\x1f"\\/]+', "_", download or name)[:150] or name
    return FileResponse(path, media_type="application/octet-stream", filename=safe)
