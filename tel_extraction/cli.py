"""Command line: serve, login, sync, list, export and demo."""

import argparse
import asyncio
import getpass
import os
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

from telethon import errors

from . import config, lock, telegram
from .demo import build_demo, fill
from .export import FORMATS, export
from .store import Store

UNITS = {"k": 10**3, "m": 10**6, "g": 10**9}


def size(value: str) -> int:
    """Reads 800k, 50M or 1.5g."""
    text = value.strip().lower().removesuffix("b")
    try:
        number = float(text[:-1]) * UNITS[text[-1]] if text[-1:] in UNITS else float(text)
    except ValueError:
        number = 0
    if not 0 < number < float("inf"):
        raise argparse.ArgumentTypeError(f"{value!r} is not a size such as 50M")
    return int(number)


def positive(value: str) -> int:
    if not value.isdecimal() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a positive whole number")
    return int(value)


def parser() -> argparse.ArgumentParser:
    main = argparse.ArgumentParser(prog="tel-extraction", description="Archive Telegram channels you follow.")
    commands = main.add_subparsers(dest="command", required=True)
    folder = argparse.ArgumentParser(add_help=False)
    folder.add_argument("--dir", type=Path, default=Path("archive"), help="archive folder (default: archive)")
    network = argparse.ArgumentParser(add_help=False)
    network.add_argument("--proxy", help="for example socks5://127.0.0.1:1080 (default: TG_PROXY)")

    web = commands.add_parser("serve", parents=[folder], help="open the app in your browser")
    web.add_argument("--port", type=positive, default=8765)
    web.add_argument("--lan", action="store_true", help="let devices on your network in, with a password")
    web.add_argument("--demo", action="store_true", help="show sample data, without Telegram")
    web.add_argument("--no-browser", action="store_true", help="only print the address")
    commands.add_parser("login", parents=[network], help="sign in to Telegram once")
    commands.add_parser("logout", parents=[network], help="end the session and delete its file")
    sync = commands.add_parser("sync", parents=[folder, network], help="save new messages and files")
    sync.add_argument("chat", nargs="+", help="@name, t.me link or id")
    sync.add_argument("--no-media", action="store_true", help="save messages only")
    sync.add_argument(
        "--max-size", type=size, metavar="SIZE", help="skip files larger than this, such as 50M"
    )
    sync.add_argument("--retry-skipped", action="store_true", help="try skipped files again")
    sync.add_argument(
        "--refresh", type=positive, default=0, metavar="N", help="also re-read the last N messages"
    )
    sync.add_argument("--limit", type=positive, metavar="N", help="stop after N new messages")
    commands.add_parser("list", parents=[folder], help="show what is in the archive")
    out = commands.add_parser("export", parents=[folder], help="write the archive as a page or a file")
    out.add_argument("chat", nargs="?", help="@name, title or id (the page holds every chat without it)")
    out.add_argument("--format", choices=FORMATS, default="html")
    out.add_argument("--out", type=Path, default=Path("site"), help="output folder (default: site)")
    demo = commands.add_parser("demo", help="build a sample page, without Telegram")
    demo.add_argument("--out", type=Path, default=Path("site"))
    return main


def pick_chat(store: Store, name: str | None) -> dict:
    chats = store.chats()
    if not chats:
        raise telegram.ArchiveError("The archive is empty. Run sync first.")
    if name is None:
        if len(chats) > 1:
            raise telegram.ArchiveError(
                "Name one chat: " + ", ".join(str(c["username"] or c["id"]) for c in chats)
            )
        return chats[0]
    wanted = name.removeprefix("https://t.me/").removeprefix("@").lower()
    for chat in chats:
        if wanted in (str(chat["id"]), chat["title"].lower(), (chat["username"] or "").lower()):
            return chat
    raise telegram.ArchiveError(f"{name} is not in the archive")


async def online(args) -> None:
    held = lock.acquire()
    client = telegram.make_client(args.proxy, config.load())
    await client.connect()
    try:
        if args.command == "login":
            await client.start()  # asks for the phone number, the code and the password if there is one
            print("Signed in.")
            return
        if not await client.is_user_authorized():
            raise telegram.ArchiveError("Run tel-extraction login first")
        if args.command == "logout":
            await client.log_out()
            print("Signed out.")
            return
        with Store(args.dir) as store:
            for name in args.chat:
                chat = await telegram.find_chat(client, name)
                print(f"== {chat.title}")
                await telegram.sync(
                    client,
                    store,
                    chat,
                    media=not args.no_media,
                    max_size=args.max_size,
                    refresh=args.refresh,
                    limit=args.limit,
                    retry=args.retry_skipped,
                )
    finally:
        await client.disconnect()
        held.close()


def lan_address() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))  # sends nothing; only picks the outgoing interface
            return probe.getsockname()[0]
        except OSError:
            return "this-computer"


def serve(args) -> None:
    import uvicorn

    from .server.app import create_app

    password = None
    if args.lan:
        password = os.environ.get("TEL_PASSWORD") or getpass.getpass("Password for other devices: ")
        if len(password) < 8:
            raise telegram.ArchiveError("The password needs at least 8 characters")
    with tempfile.TemporaryDirectory() as sample:
        folder = args.dir
        if args.demo:
            folder = Path(sample)
            with Store(folder) as store:
                fill(store)
        token = secrets.token_urlsafe(24)
        app = create_app(folder, token=token, password=password, demo=args.demo)
        url = f"http://127.0.0.1:{args.port}/?token={token}"
        print(f"Open {url}\nStop with Ctrl+C.", flush=True)
        if args.lan:
            print(f"Other devices on your network: http://{lan_address()}:{args.port}/")
            print("The connection is not encrypted. Use this only on a network you trust.", flush=True)
        if not args.no_browser:
            threading.Timer(1, webbrowser.open, [url]).start()
        # the access log would print the token
        host = "0.0.0.0" if args.lan else "127.0.0.1"
        uvicorn.run(app, host=host, port=args.port, access_log=False, log_level="warning")


def run(args) -> None:
    if args.command == "serve":
        serve(args)
    elif args.command in ("login", "logout", "sync"):
        asyncio.run(online(args))
    elif args.command == "demo":
        print(f"Open {build_demo(args.out)}")
    else:
        if not (args.dir / "archive.db").exists():
            raise telegram.ArchiveError(f"There is no archive in {args.dir}")
        with Store(args.dir) as store:
            if args.command == "list":
                for chat in store.chats():
                    name = f"@{chat['username']}" if chat["username"] else str(chat["id"])
                    print(
                        f"{chat['messages']:>8}  {name}  {chat['title']}  "
                        f"(synced {chat['synced_at'] or 'never'})"
                    )
            else:
                # the page can hold every chat; the other formats are one chat each
                everything = args.format == "html" and args.chat is None and store.chats()
                chat = None if everything else pick_chat(store, args.chat)
                print(f"Wrote {export(store, chat, args.format, args.out)}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles may default to a non-Unicode encoding
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        run(args)
    except telegram.ArchiveError as error:
        print(f"Error: {error}", file=sys.stderr)
    except errors.FloodWaitError as error:
        print(
            f"Telegram asks to wait {error.seconds} seconds. Run the same command later to continue.",
            file=sys.stderr,
        )
    except (errors.RPCError, OSError, sqlite3.Error) as error:
        print(f"Error: {error}. Run the same command again to continue.", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nStopped. Run the same command again to continue.", file=sys.stderr)
        return 130
    else:
        return 0
    return 1
