"""Signing in and syncing, from the page."""

import logging
from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field
from telethon import errors

from .. import config, telegram
from .account import explain

router = APIRouter(prefix="/api")
log = logging.getLogger(__name__)


def enabled(request: Request) -> None:
    if request.app.state.demo:
        raise HTTPException(409, "در حالت نمایشی به تلگرام وصل نمی‌شویم.")


def this_computer(request: Request) -> None:
    """Sign-in secrets must not cross the network, where the password-protected page is plain HTTP."""
    enabled(request)
    if request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "این کار فقط از روی خود کامپیوتر ممکن است.")


Local = [Depends(this_computer)]


async def attempt(action):
    try:
        return await action
    except Exception as error:  # the network and Telegram fail in many ways; each gets a message
        if not isinstance(error, telegram.ArchiveError | errors.RPCError):
            log.warning("Telegram request failed", exc_info=error)
        raise HTTPException(400, explain(error)) from error


@router.get("/telegram")
async def status(request: Request):
    if request.app.state.demo:
        return {"configured": False, "signed_in": False, "name": None}
    return await attempt(request.app.state.account.status())


class Setup(BaseModel):
    api_id: str = Field(pattern=r"^\d{1,12}$")
    api_hash: str = Field(pattern=r"^[0-9a-zA-Z]{1,64}$")
    proxy: str = Field("", max_length=300)


@router.post("/telegram/config", status_code=204, dependencies=Local)
async def configure(setup: Setup, request: Request):
    try:
        telegram.parse_proxy(setup.proxy)
    except telegram.ArchiveError as error:
        raise HTTPException(400, error.fa) from error
    if request.app.state.jobs.active():
        raise HTTPException(409, "اول ذخیره‌ی در حال اجرا را متوقف کن.")
    config.save(setup.model_dump())
    await request.app.state.account.close()


class Phone(BaseModel):
    phone: str = Field(max_length=30)


class Code(BaseModel):
    code: str = Field(max_length=20)


class Password(BaseModel):
    password: str = Field(max_length=300)


@router.post("/telegram/code", status_code=204, dependencies=Local)
async def send_code(body: Phone, request: Request):
    await attempt(request.app.state.account.send_code(body.phone))


@router.post("/telegram/signin", dependencies=Local)
async def sign_in(body: Code, request: Request):
    return {"password_needed": await attempt(request.app.state.account.sign_in(body.code))}


@router.post("/telegram/password", status_code=204, dependencies=Local)
async def password(body: Password, request: Request):
    await attempt(request.app.state.account.password(body.password))


@router.post("/telegram/logout", status_code=204, dependencies=Local)
async def logout(request: Request):
    if request.app.state.jobs.active():
        raise HTTPException(409, "اول ذخیره‌ی در حال اجرا را متوقف کن.")
    await attempt(request.app.state.account.logout())


@router.get("/telegram/dialogs", dependencies=[Depends(enabled)])
async def dialogs(request: Request):
    return await attempt(request.app.state.account.dialogs())


@router.get("/jobs")
async def jobs(request: Request):
    return request.app.state.jobs.list()


class NewJob(BaseModel):
    chat: str = Field(min_length=1, max_length=200)
    refresh: int = Field(0, ge=0, le=100_000)
    retry: bool = False


@router.post("/jobs", dependencies=[Depends(enabled)])
async def add_job(body: NewJob, request: Request):
    return request.app.state.jobs.add(body.chat.strip(), refresh=body.refresh, retry=body.retry)


@router.delete("/jobs/{job_id}", status_code=204)
async def cancel_job(job_id: int, request: Request):
    if not request.app.state.jobs.cancel(job_id):
        raise HTTPException(404, "این کار در حال اجرا نیست.")


@router.get("/events", response_class=EventSourceResponse)
async def events(request: Request) -> AsyncIterable[ServerSentEvent]:
    listeners = request.app.state.jobs
    queue = listeners.subscribe()
    try:
        yield ServerSentEvent(data=listeners.list(), event="jobs")
        while True:
            yield ServerSentEvent(data=await queue.get(), event="jobs")
    finally:
        listeners.unsubscribe(queue)
