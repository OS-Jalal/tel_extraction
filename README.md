# tel_extraction

Archive the Telegram channels you follow: messages and files go to your own disk, and you read them in
an offline page with search and a month index.

**[See a sample archive](https://os-jalal.github.io/tel_extraction/)** · [فارسی](README.fa.md)

![The archive page of a sample channel](docs/page.png)

- **Continues where it stopped.** Each run only fetches what is new, even after a crash or a limit set by
  Telegram.
- **Files too.** Photos, videos, voice messages and documents, with an optional size limit.
- **An offline page** with Persian dates and digits and a search that treats ی/ي, ک/ك and half-spaces
  alike. JSON Lines and plain text are available as well.
- **Yours only.** Nothing is sent anywhere except to Telegram.

## Try it without Telegram

You need Python 3.10 or newer.

```
git clone https://github.com/OS-Jalal/tel_extraction
cd tel_extraction
pip install .
tel-extraction demo
```

Open `site/index.html`.

## Archive a channel

1. Create an app at [my.telegram.org/apps](https://my.telegram.org/apps) and put its values in the
   environment variables `TG_API_ID` and `TG_API_HASH`.
2. Sign in once: `tel-extraction login`
3. Save the channel: `tel-extraction sync @channel`
4. Build the page: `tel-extraction export` and open `site/index.html`.

Run steps 3 and 4 again whenever you want the new messages.

| Option of `sync` | Meaning |
| --- | --- |
| `--no-media` | messages only |
| `--max-size 50M` | skip larger files; `--retry-skipped` tries them again |
| `--refresh 200` | read the last 200 messages again, to pick up edits |
| `--limit 1000` | stop after 1000 new messages |
| `--proxy socks5://127.0.0.1:1080` | connect through a proxy (or set `TG_PROXY`) |
| `--dir PATH` | archive folder, `archive` by default |

`export --format jsonl` and `export --format txt` write other formats, and `list` shows what is saved.
In Google Colab, mount Drive and pass `--dir /content/drive/MyDrive/telegram`.

## Good to know

- `login` creates a session file in `~/.tel_extraction`. Whoever has it can use your account, so never
  share it. `tel-extraction logout` ends the session and deletes it.
- Channels whose owner has turned off saving content are refused.
- Messages deleted in Telegram stay in your archive. Respect the authors' rights before you share one.

## Development

```
pip install -e ".[dev]"
ruff check .
pytest
```

The tests use a fake Telegram client, so they need no account.

## Licence

[Apache 2.0](LICENSE). The page includes the Vazirmatn font under the
[SIL Open Font License](tel_extraction/viewer/VAZIRMATN-LICENSE.txt).
