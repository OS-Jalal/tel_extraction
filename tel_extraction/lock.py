"""One process at a time may use the Telegram session file."""

import os

from .telegram import ArchiveError, session_path

if os.name == "nt":
    import msvcrt

    def _lock(handle: int) -> None:
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)

else:
    import fcntl

    def _lock(handle: int) -> None:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def acquire():
    """Returns an open file that holds the lock until it is closed."""
    file = (session_path().parent / "lock").open("a+")
    try:
        _lock(file.fileno())
    except OSError as error:
        file.close()
        raise ArchiveError(
            "Another tel-extraction is using the account. Close it first.",
            "برنامه‌ی دیگری از tel-extraction دارد از حساب استفاده می‌کند. اول آن را ببند.",
        ) from error
    return file
