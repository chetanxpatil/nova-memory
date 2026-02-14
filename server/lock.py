from __future__ import annotations

import os
import time
from contextlib import contextmanager

try:
    import fcntl  # macOS/Linux
except ImportError:  # pragma: no cover
    fcntl = None


class FileLockError(RuntimeError):
    pass


@contextmanager
def file_lock(lock_path: str, timeout_s: float = 5.0, poll_s: float = 0.05):
    """Exclusive lock using fcntl.flock on a lock file.

    Ensures only one request can mutate state at a time.
    """

    os.makedirs(os.path.dirname(lock_path), exist_ok=True)
    start = time.time()

    if fcntl is None:
        # Non-POSIX fallback: no lock (keeps service usable).
        yield
        return

    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.time() - start > timeout_s:
                    raise FileLockError(f"Timed out acquiring lock: {lock_path}")
                time.sleep(poll_s)

        yield
    finally:
        try:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
