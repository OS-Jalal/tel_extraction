# tel_extraction

Archive the Telegram channels you follow: messages and files go to your own disk, and you read and search
them in a Persian web app that runs on your computer.

**[See a sample archive](https://os-jalal.github.io/tel_extraction/)** · [فارسی](README.fa.md)

![The app showing a sample channel](docs/page.png)

- **Everything from the browser.** Sign in, add channels, watch the progress, read and search.
- **Every screen.** Laptop, tablet and phone, light and dark.
- **Search that knows Persian.** ی/ي, ک/ك, digits and half-spaces are alike; filter by type and month.
- **A library, not a dump.** All channels in one place, albums, reactions, polls, replies, a photo gallery,
  bookmarks with notes and tags, and statistics.
- **Continues where it stopped.** Each run only fetches what is new, even after a crash or a limit set by
  Telegram, and can repeat on a schedule while the app is open.
- **Yours only.** Nothing is sent anywhere except to Telegram.

## Try it without Telegram

You need Python 3.10 or newer.

```
git clone https://github.com/OS-Jalal/tel_extraction
cd tel_extraction
pip install .
tel-extraction serve --demo
```

## Archive your channels

```
tel-extraction serve
```

The browser opens the app. Create an app at [my.telegram.org/apps](https://my.telegram.org/apps), enter its
`api_id` and `api_hash`, sign in, and add a channel.

| Option of `serve` | Meaning |
| --- | --- |
| `--dir PATH` | archive folder, `archive` by default |
| `--port 8765` | port to listen on |
| `--lan` | let phones and tablets on your network in, with a password |
| `--demo` | sample data, without Telegram |
| `--no-browser` | only print the address |

### From a phone

`tel-extraction serve --lan` asks for a password (or reads `TEL_PASSWORD`) and prints the address to open.
The connection is plain HTTP, so use it only on a network you trust. Signing in to Telegram works only on
the computer itself.

## Command line

The commands still work without the app: `login`, `sync @channel`, `list`, `export` and `logout`.

| Option of `sync` | Meaning |
| --- | --- |
| `--no-media` | messages only |
| `--max-size 50M` | skip larger files; `--retry-skipped` tries them again |
| `--refresh 200` | read the last 200 messages again, to pick up edits |
| `--limit 1000` | stop after 1000 new messages |
| `--proxy socks5://127.0.0.1:1080` | connect through a proxy (or set `TG_PROXY`) |

`export` writes `site/index.html`, the same page for reading offline, with every channel or the one you
name. Your bookmarks and notes are not in it. `export @channel --format jsonl` or `txt` write other formats.

## Good to know

- The session file in `~/.tel_extraction` signs in as you. Never share it. Signing out deletes it.
- Channels whose owner has turned off saving content are refused.
- Messages deleted in Telegram stay in your archive. Respect the authors' rights before you share one.
- An archive made by version 1 is upgraded on first use; a copy is kept as `archive.db.v1.bak`.

## Development

```
pip install -e ".[dev]"
ruff check .
pytest
```

The page is in `frontend/` (Svelte and TypeScript). Its build is committed to `tel_extraction/web/`, so
installing needs no Node. After a change:

```
cd frontend
npm ci
npm test
npm run build
npm run e2e
```

The tests use a fake Telegram client, so they need no account.

## Licence

[Apache 2.0](LICENSE). The page includes the Vazirmatn font under the
[SIL Open Font License](tel_extraction/web/VAZIRMATN-LICENSE.txt).
