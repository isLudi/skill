"""Process-owned lock; never steals or deletes a lock based on file age."""
from contextlib import contextmanager
import os
from pathlib import Path


@contextmanager
def runner_lock(state_dir):
    state = Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    with (state / "runner.lock").open("a+b") as handle:
        acquired = False
        if os.name == "nt":
            import msvcrt
            # Reading the locked byte itself fails on Windows before LK_NBLCK.
            if not os.fstat(handle.fileno()).st_size:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                acquired = True
            except OSError:
                pass
        else:
            import fcntl
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except BlockingIOError:
                pass
        try:
            yield acquired
        finally:
            if acquired:
                if os.name == "nt":
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
