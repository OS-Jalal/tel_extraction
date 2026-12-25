"""The queue of syncs: one runs at a time, and every change is told to the listeners."""

import asyncio
import contextlib
import itertools
import time
from datetime import datetime, timedelta, timezone

from telethon import errors, utils

from .. import telegram
from ..store import Store
from .account import Account, explain

ACTIVE = ("queued", "running", "waiting")


def due(chats: list[dict], now: datetime) -> list[dict]:
    """Chats with a schedule whose last sync is older than it."""
    result = []
    for chat in chats:
        if not chat["every_hours"]:
            continue
        synced = chat["synced_at"] and chat["synced_at"].replace("Z", "+00:00")  # for Python 3.10
        if not synced or now - datetime.fromisoformat(synced) >= timedelta(hours=chat["every_hours"]):
            result.append(chat)
    return result


class Jobs:
    sleep = staticmethod(asyncio.sleep)

    def __init__(self, folder, account: Account):
        self.folder, self.account = folder, account
        self._jobs: list[dict] = []
        self._numbers = itertools.count(1)
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running: tuple[int, asyncio.Task] | None = None
        self._listeners: set[asyncio.Queue] = set()
        self._told = 0.0
        self._tasks: list[asyncio.Task] = []

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._work()), asyncio.create_task(self._schedule())]

    async def stop(self) -> None:
        for task in [*self._tasks, *([self._running[1]] if self._running else [])]:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def list(self) -> list[dict]:
        return [{k: v for k, v in job.items() if not k.startswith("_")} for job in self._jobs]

    def active(self) -> bool:
        return any(job["state"] in ACTIVE for job in self._jobs)

    def busy(self, chat_id: int) -> bool:
        return any(job["chat_id"] == chat_id and job["state"] in ACTIVE for job in self._jobs)

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._listeners.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._listeners.discard(queue)

    def _tell(self, *, often: bool = False) -> None:
        now = time.monotonic()
        if often and now - self._told < 0.3:
            return
        self._told = now
        for queue in self._listeners:
            queue.put_nowait(self.list())

    def add(self, name: str, *, refresh: int = 0, retry: bool = False) -> dict:
        with Store(self.folder) as store:
            chats = store.chats()
        wanted = name.removeprefix("https://t.me/").removeprefix("@").lower()
        known = next(
            (c for c in chats if str(c["id"]) == name or (c["username"] or "").lower() == wanted), None
        )
        chat_id = known["id"] if known else None
        if known and known["username"]:
            name = f"@{known['username']}"
        for job in self._jobs:
            if job["state"] in ACTIVE and (job["_name"] == name or chat_id and job["chat_id"] == chat_id):
                return self.list()[self._jobs.index(job)]
        job = {
            "id": next(self._numbers),
            "chat_id": chat_id,
            "title": known["title"] if known else name,
            "state": "queued",
            "stage": None,
            "done": 0,
            "total": None,
            "added": 0,
            "wait_until": None,
            "error": None,
            "_name": name,
            "_refresh": refresh,
            "_retry": retry,
            "_ended": None,
        }
        # finished jobs are only kept for a while
        self._jobs = [j for j in self._jobs if j["state"] in ACTIVE] + [
            j for j in self._jobs if j["state"] not in ACTIVE
        ][-20:]
        self._jobs.sort(key=lambda j: j["id"])
        self._jobs.append(job)
        self._queue.put_nowait(job)
        self._tell()
        return self.list()[-1]

    def cancel(self, job_id: int) -> bool:
        for job in self._jobs:
            if job["id"] == job_id and job["state"] in ACTIVE:
                if self._running and self._running[0] == job_id:
                    self._running[1].cancel()
                else:
                    self._set(job, state="cancelled")
                return True
        return False

    def _set(self, job: dict, **values) -> None:
        job.update(values)
        self._tell()

    async def _work(self) -> None:
        while True:
            job = await self._queue.get()
            if job["state"] != "queued":
                continue
            task = asyncio.create_task(self._run(job))
            self._running = (job["id"], task)
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                if not task.cancelled():
                    raise  # the app is closing
                self._set(job, state="cancelled", wait_until=None)
            finally:
                if task.done():
                    self._running = None

    async def _run(self, job: dict) -> None:
        before = 0  # messages added by attempts that a flood wait cut short

        def progress(stage: str, done: int, total: int | None) -> None:
            job.update(stage=stage, done=done, total=total)
            if stage == "messages":
                job["added"] = before + done
            self._tell(often=True)

        while True:
            try:
                self._set(job, state="running", wait_until=None, error=None)
                client = await self.account.client()
                chat = await telegram.find_chat(client, job["_name"])
                job.update(chat_id=utils.get_peer_id(chat), title=chat.title)
                with Store(self.folder) as store:
                    saved = next((c for c in store.chats() if c["id"] == job["chat_id"]), {})
                    added = await telegram.sync(
                        client,
                        store,
                        chat,
                        media=saved.get("media", True),
                        max_size=saved.get("max_size"),
                        refresh=job["_refresh"],
                        retry=job["_retry"],
                        log=lambda _: None,
                        progress=progress,
                    )
                self._set(job, state="done", added=before + added)
                return
            except errors.FloodWaitError as error:
                before = job["added"]
                until = datetime.now(timezone.utc) + timedelta(seconds=error.seconds)
                self._set(job, state="waiting", wait_until=telegram.iso(until))
                await self.sleep(error.seconds)
            except Exception as error:  # a failed job must not stop the queue
                self._set(job, state="failed", error=explain(error), _ended=time.monotonic())
                return

    async def _schedule(self) -> None:
        while True:
            await self.sleep_between_checks()
            with contextlib.suppress(Exception):
                await self.run_due()

    @staticmethod
    async def sleep_between_checks() -> None:
        await asyncio.sleep(60)

    async def run_due(self) -> None:
        with Store(self.folder) as store:
            chats = due(store.chats(), datetime.now(timezone.utc))
        if chats and (await self.account.status())["signed_in"]:
            for chat in chats:
                # a failed job is not tried again before an hour has passed
                failed = (
                    j
                    for j in self._jobs
                    if j["chat_id"] == chat["id"] and j["state"] == "failed"
                )
                if not any(time.monotonic() - j["_ended"] < 3600 for j in failed):
                    self.add(str(chat["id"]))
