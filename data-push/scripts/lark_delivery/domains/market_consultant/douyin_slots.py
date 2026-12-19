"""Three Beijing-time slots per eligible day. Simulation has no production ledger."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, time, timedelta
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import time as clock

from .douyin_dashboard import TZ, require


def bounds(config, day):
    spec = config["schedule"]
    first = datetime.fromisoformat(spec["first_send_at"]).astimezone(TZ)
    if day < first.date() or day.isoweekday() not in spec["iso_weekdays"]:
        return []
    return [(datetime.combine(day, time.fromisoformat(a), TZ),
             datetime.combine(day, time.fromisoformat(b), TZ) + timedelta(minutes=1))
            for a, b in spec["windows"]]


def draw(config, day, randbelow=secrets.randbelow):
    return [a + timedelta(minutes=randbelow((b-a) // timedelta(minutes=1)))
            for a, b in bounds(config, day)]


def database(config):
    directory = Path(config["state_dir"])
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "delivery.sqlite3", timeout=8)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY, times TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS deliveries (
            key TEXT PRIMARY KEY, slot TEXT NOT NULL, status TEXT NOT NULL, digest TEXT NOT NULL,
            message_id TEXT, at TEXT NOT NULL)""")
    return db


def planned(config, day):
    windows = bounds(config, day)
    if not windows:
        return []
    with closing(database(config)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT times FROM days WHERE day=?", (day.isoformat(),)).fetchone()
        if row is None:
            result = draw(config, day)
            db.execute("INSERT INTO days VALUES (?,?)", (day.isoformat(), json.dumps([t.isoformat() for t in result])))
        else:
            result = [datetime.fromisoformat(s) for s in json.loads(row[0])]
    require(len(result) == len(windows) and all(
        a <= t < b and t.second == t.microsecond == 0 for t, (a, b) in zip(result, windows)),
        "随机计划与时间段不符")
    return result


def wait_for_slot(config, started, now=lambda: datetime.now(TZ), sleep=clock.sleep):
    day = started.date()
    times = planned(config, day)
    for index, (a, b) in enumerate(bounds(config, day)):
        if not a <= started < b:
            continue
        chosen = times[index]
        while True:
            current = now()
            require(a <= current < b, "运行时间已离开当前时段")
            remaining = (chosen - current).total_seconds()
            if remaining <= 0:
                require(remaining > -60, "已错过本段随机分钟，跳过本次")
                return chosen, b, f"{day.isoformat()}-window-{index+1}"
            sleep(min(remaining, 30))
    return None


def delivery_key(config, slot):
    scope = "|".join((config["channel_id"], config["targets"][0]["chat_id"], config["sender"]["open_id"], slot))
    return "dy-" + hashlib.sha256(scope.encode("utf-8")).hexdigest()[:40]


def claim(db, key, slot):
    """Consume the slot before opening the dashboard, even if the process dies."""
    with db:
        result = db.execute("INSERT OR IGNORE INTO deliveries VALUES (?,?,?,?,?,?)",
                            (key, slot, "reading", "", None, datetime.now(TZ).isoformat()))
        return result.rowcount == 1


def mark_sending(db, key, text):
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    with db:
        result = db.execute("UPDATE deliveries SET status='sending', digest=? WHERE key=? AND status='reading'",
                            (digest, key))
        require(result.rowcount == 1, "本段无有效取数记录")


def record(db, key, status, message_id=None):
    with db:
        result = db.execute("UPDATE deliveries SET status=?,message_id=?,at=? WHERE key=?",
                            (status, message_id, datetime.now(TZ).isoformat(), key))
        require(result.rowcount == 1, "找不到原始投递记录")
