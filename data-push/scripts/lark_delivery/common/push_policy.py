"""Finite retry credits shared by a slot, its paginated reads and serial senders."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta
from functools import wraps
import json
import time
import os
from pathlib import Path
import tempfile

from .retry import is_transport


class SourcePending(ValueError):
    """The writer may still be replacing this period."""


class RevisionDrift(RuntimeError):
    """Discard all pages before restarting."""


_current = ContextVar("push_budget", default=None)
_counts = ContextVar("push_counts", default=(0, 0))


def counts():
    return _counts.get()


def count_tiangong():
    reads, waits = counts()
    _counts.set((reads + 1, waits))


def current():
    return _current.get()


class RetryBudget:
    def __init__(self, deadline=None, *, clock=None, sleeper=None):
        self.deadline = deadline
        self.clock = clock or (lambda: datetime.now(self.deadline.tzinfo if self.deadline else None))
        self.sleep = sleeper or time.sleep
        self.used = dict(network=0, drift=0, source=0)
        self.cache = {}
        self.snapshots = {}
        self.file = None
        self.slot = None
        self.failed = {}
        self.members_dir = None
        self.source_deadline = None

    def bind(self, slot, deadline, folder=None):
        self.slot = slot
        self.deadline = deadline
        if self.source_deadline is None:
            self.source_deadline = min(deadline, self.clock() + timedelta(minutes=15))
        if folder is not None:
            self.file = folder / "retry_budget.json"
            if self.file.exists():
                state = json.loads(self.file.read_text(encoding="utf-8"))
                if state["slot"] == slot.isoformat():
                    self.used.update(state["used"])
                    self.failed.update(state["failed"])

    def child_environment(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        if self.file:
            env["PUSH_SLOT_STATE"] = json.dumps([str(self.file.parent), self.slot.isoformat(),
                                                 self.deadline.isoformat(), self.members_dir])
        return env

    def persist(self):
        if self.file:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.file.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(slot=self.slot.isoformat(), used=self.used, failed=self.failed)),
                           encoding="utf-8")
            tmp.replace(self.file)

    def wait(self, exc):
        if isinstance(exc, RevisionDrift):
            kind, delays = "drift", (0, 0)
        elif isinstance(exc, SourcePending):
            kind, delays = "source", (60, 180, 300)
        elif is_transport(exc):
            kind, delays = "network", (3, 10)
        else:
            return False
        index = self.used[kind]
        if type(index) is not int or index < 0:
            raise ValueError("Invalid saved retry count")
        if index >= len(delays):
            return False
        delay = delays[index]
        cutoff = self.source_deadline if kind in ("drift", "source") and self.source_deadline else self.deadline
        if cutoff and self.clock() + timedelta(seconds=delay) >= cutoff:
            return False
        self.used[kind] += 1
        if kind == "source":
            reads, waits = counts()
            _counts.set((reads, waits + 1))
        self.persist()
        if delay:
            self.sleep(delay)
        return not cutoff or self.clock() < cutoff

    def run(self, fn, *, key=None):
        if key in self.failed:
            raise ValueError("Terminal operation failure in this slot: " + self.failed[key])
        while True:
            try:
                return fn()
            except Exception as exc:
                if self.wait(exc):
                    continue
                if key:
                    self.failed[key] = type(exc).__name__
                    self.persist()
                raise


@contextmanager
def batch(budget=None):
    token = _current.set(budget or RetryBudget())
    try:
        with tempfile.TemporaryDirectory(prefix="push-members-") as folder:
            current().members_dir = folder
            yield current()
    finally:
        _current.reset(token)


def sender_scope(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        state = os.environ.get("PUSH_SLOT_STATE")
        if not state:
            return fn(*args, **kwargs)
        root, slot, deadline, members_dir = json.loads(state)
        with batch() as budget:
            budget.members_dir = members_dir
            budget.bind(datetime.fromisoformat(slot), datetime.fromisoformat(deadline), Path(root))
            return fn(*args, **kwargs)
    return wrapper


def run_sender(runner, command, **options):
    """A serial sender child spends the parent's credits, including on failure."""
    budget = current()
    if not budget or not budget.file:
        return runner(command, **options)
    try:
        return runner(command, env=budget.child_environment(), **options)
    finally:
        budget.bind(budget.slot, budget.deadline, budget.file.parent)


def scoped(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current():
            return fn(*args, **kwargs)
        with batch():
            return fn(*args, **kwargs)
    return wrapper
