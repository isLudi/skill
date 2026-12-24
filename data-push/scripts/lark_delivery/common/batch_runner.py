"""One local wake-up, serial child scopes and no scheduler-level retry loop."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import time
from typing import Callable
from zoneinfo import ZoneInfo

from ..core.locks import runner_lock
from ..paths import WORKSPACE_ROOT
from . import push_log, push_policy
from .runtime import ensure_console_streams

ZONE = ZoneInfo("Asia/Shanghai")
LOCK_ROOT = WORKSPACE_ROOT / "runtime" / "data-push-batches"


@dataclass(frozen=True)
class Job:
    name: str
    slot: datetime
    deadline: datetime


@dataclass(frozen=True)
class Batch:
    task: str
    domain: str
    weekdays: tuple
    triggers: dict
    dispatch: Callable[[Job], int]

    def plan(self, at):
        at = at.astimezone(ZONE).replace(second=0, microsecond=0)
        if at.weekday() not in self.weekdays:
            return []
        jobs = []
        for name, delay, minutes in self.triggers.get(at.strftime("%H:%M"), ()):
            slot = at + timedelta(minutes=delay)
            jobs.append(Job(name, slot, slot + timedelta(minutes=minutes)))
        return jobs


def execute(batch, *, clock=None, sleeper=time.sleep):
    """Bind each child to its original slot even after another child waits."""
    clock = clock or (lambda: datetime.now(ZONE))
    started = clock()
    jobs = batch.plan(started)
    code = 0
    with push_log.run_scope(batch.domain, batch.task, batch.task, started) as log:
        log.event("batch_started", slot=started.replace(second=0, microsecond=0).isoformat())
        if not jobs:
            log.event("outside_authorized_window")
            log.exit_code = 0
            return 0
        with runner_lock(LOCK_ROOT / batch.task) as acquired:
            if not acquired:
                log.event("another_instance_active")
                log.exit_code = 1
                return 1
            snapshots = {}
            for job in jobs:
                try:
                    delay = (job.slot - clock()).total_seconds()
                    if delay > 0:
                        sleeper(delay)
                    if not job.slot <= clock() < job.deadline:
                        raise ValueError("Outside child window")
                    budget = push_policy.RetryBudget(job.deadline, clock=clock, sleeper=sleeper)
                    budget.source_deadline = min(job.deadline, job.slot + timedelta(minutes=15))
                    budget.snapshots = snapshots
                    with push_policy.batch(budget):
                        result = batch.dispatch(job)
                    if result != 0:
                        code = 1
                        log.outcome(job.name, "blocked", "Child exit code " + str(result))
                    log.event("child_finished", child=job.name, child_slot=job.slot.isoformat(),
                              exit_code=result)
                except (Exception, SystemExit) as exc:
                    code = 1
                    log.outcome(job.name, "blocked", type(exc).__name__, child_slot=job.slot.isoformat())
            log.event("batch_finished", exit_code=code)
            log.exit_code = code
    return code


def main(batch, argv=None):
    ensure_console_streams()
    parser = argparse.ArgumentParser(description=batch.task)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Print the offline dispatch plan only")
    mode.add_argument("--confirm-send", action="store_true")
    parser.add_argument("--now", type=datetime.fromisoformat, help="Offline only, defaults to Shanghai time")
    args = parser.parse_args(argv)
    if args.confirm_send:
        if args.now is not None:
            parser.error("--now is restricted to offline replay")
        return execute(batch)
    at = args.now or datetime.now(ZONE)
    if at.tzinfo is None:
        at = at.replace(tzinfo=ZONE)
    print(json.dumps({"task": batch.task, "dry_run": True, "jobs": [
        dict(name=j.name, slot=j.slot.isoformat(), deadline=j.deadline.isoformat()) for j in batch.plan(at)
    ]}))
    return 0
