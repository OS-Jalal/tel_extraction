"""The one Telegram account the app uses."""

import asyncio
import os

from telethon import errors, types, utils

from .. import config, lock, telegram

MESSAGES = (
    (errors.PhoneNumberInvalidError, "شماره‌ی تلفن درست نیست."),
    (errors.PhoneCodeInvalidError, "کد درست نیست."),
    (errors.PhoneCodeExpiredError, "کد منقضی شده. دوباره کد بگیر."),
    (errors.PasswordHashInvalidError, "رمز دو مرحله‌ای درست نیست."),
    (errors.ApiIdInvalidError, "api_id یا api_hash درست نیست."),
    (errors.ChannelPrivateError, "به این کانال دسترسی نداری."),
)


def explain(error: BaseException) -> str:
    if isinstance(error, telegram.ArchiveError):
        return error.fa
    if isinstance(error, errors.FloodWaitError):
        return f"تلگرام می‌گوید {error.seconds} ثانیه صبر کن."
    for kind, text in MESSAGES:
        if isinstance(error, kind):
            return text
    if isinstance(error, ConnectionError | TimeoutError | OSError | EOFError):
        return "ارتباط برقرار نشد. اینترنت یا پراکسی را بررسی کن."
    return f"خطا: {error}"


def signed_out() -> telegram.ArchiveError:
    return telegram.ArchiveError("Not signed in", "هنوز وارد تلگرام نشده‌ای.")


class Account:
    def __init__(self, factory=None):
        self.factory = factory or (lambda: telegram.make_client(saved=config.load()))
        self._client = self._lock = self._login = None
        self._connecting = asyncio.Lock()

    async def connect(self):
        async with self._connecting:
            if self._client is None:
                held = lock.acquire()
                try:
                    client = self.factory()
                    await client.connect()
                except BaseException:
                    held.close()
                    raise
                self._client, self._lock = client, held
            return self._client

    async def client(self):
        """A signed-in client."""
        client = await self.connect()
        if not await client.is_user_authorized():
            raise signed_out()
        return client

    async def close(self) -> None:
        client, held = self._client, self._lock
        self._client = self._lock = None
        try:
            if client:
                await client.disconnect()
        finally:
            if held:
                held.close()

    @staticmethod
    def configured() -> bool:
        saved = config.load()
        return bool(
            (os.environ.get("TG_API_ID") or saved.get("api_id"))
            and (os.environ.get("TG_API_HASH") or saved.get("api_hash"))
        )

    async def status(self) -> dict:
        status = {"configured": self.configured(), "signed_in": False, "name": None}
        never_signed_in = not telegram.session_path().with_suffix(".session").exists()
        if self._client is None and (never_signed_in or not status["configured"]):
            return status  # nothing to ask Telegram about
        client = await self.connect()
        if await client.is_user_authorized():
            status.update(signed_in=True, name=utils.get_display_name(await client.get_me()))
        return status

    async def send_code(self, phone: str) -> None:
        client = await self.connect()
        sent = await client.send_code_request(phone)
        self._login = (phone, sent.phone_code_hash)

    async def sign_in(self, code: str) -> bool:
        """True when the account also has a two-step password."""
        if not self._login:
            raise telegram.ArchiveError("Ask for a code first", "اول کد بگیر.")
        client = await self.connect()
        phone, code_hash = self._login
        try:
            await client.sign_in(phone, code, phone_code_hash=code_hash)
        except errors.SessionPasswordNeededError:
            return True
        self._login = None
        return False

    async def password(self, password: str) -> None:
        client = await self.connect()
        await client.sign_in(password=password)
        self._login = None

    async def logout(self) -> None:
        client = await self.client()
        await client.log_out()
        await self.close()

    async def dialogs(self) -> list[dict]:
        client = await self.client()
        found = []
        async for dialog in client.iter_dialogs():
            chat = dialog.entity
            if isinstance(chat, types.Channel | types.Chat) and not getattr(chat, "noforwards", False):
                username = getattr(chat, "username", None)
                found.append({"id": utils.get_peer_id(chat), "title": chat.title, "username": username})
        return found
