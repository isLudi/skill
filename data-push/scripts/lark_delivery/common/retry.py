"""Compatibility helper for transport-only reads outside scheduled batches.

A scheduled batch uses the shared RetryBudget even if a legacy consumer
also wraps a read in retry_transport.
"""
from __future__ import annotations

import subprocess
import time
from typing import Callable, TypeVar

from .runtime import LarkTransportError

T = TypeVar("T")

ATTEMPTS = 3
DELAY_SECONDS = 2.0


def is_transport(exc: BaseException) -> bool:
    """Whether ``exc`` means "the call did not happen", not "the call said no"."""
    if isinstance(exc, (LarkTransportError, subprocess.TimeoutExpired, TimeoutError)):
        return True
    # Belt and braces for an error raised by an intermediate layer that re-worded the
    # CLI failure without keeping the type.
    return any(marker in str(exc) for marker in (
        '"subtype": "transport"', '"type": "network"', "wsarecv", "forcibly closed",
        "Connection reset", "Connection aborted", "i/o timeout"))


def retry_transport(fn: Callable[[], T], *, attempts: int = ATTEMPTS,
                    delay: float = DELAY_SECONDS, sleep: Callable[[float], None] | None = None,
                    on_retry: Callable[[int, BaseException], None] | None = None) -> T:
    """Call ``fn``, retrying only transport failures; re-raise everything else at once."""
    # Resolved per call rather than bound as a default, so a caller (or a test) can
    # neutralise the backoff without the module freezing ``time.sleep`` at import.
    from .push_policy import current
    if current() is not None:
        return current().run(fn)
    sleeper = time.sleep if sleep is None else sleep
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except BaseException as exc:  # noqa: BLE001 - re-raised below, never swallowed
            if attempt >= attempts or not is_transport(exc):
                raise
            if on_retry is not None:
                on_retry(attempt, exc)
            sleeper(delay)
    raise AssertionError("unreachable: the loop either returns or raises")
