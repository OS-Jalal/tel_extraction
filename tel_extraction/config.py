"""Settings kept beside the session file: the API app's values and the proxy."""

import json
import os

from .telegram import session_path


def load() -> dict:
    try:
        return json.loads((session_path().parent / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(values: dict) -> None:
    path = session_path().parent / "config.json"
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        json.dump(values, file)
