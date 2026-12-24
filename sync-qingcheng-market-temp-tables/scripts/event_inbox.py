"""Durable live ingress and read-only reconciliation for registered group events."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
import re
import threading
import time


def stamp(ts):
    return datetime.fromtimestamp(ts, timezone.utc).astimezone().isoformat(timespec="seconds")


class Inbox:
    """One serial consumer per registered chat. Business jobs use the original worker."""
    def __init__(self, ledger, chats, processor, logger):
        self.ledger = ledger
        self.processor = processor
        self.logger = logger
        self.wake = {chat: threading.Event() for chat in chats}
        self.stop = threading.Event()
        self.threads = []
        with closing(ledger.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS live_inbox(
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, message_id TEXT UNIQUE NOT NULL,
                    chat_id TEXT NOT NULL, received_at TEXT NOT NULL, payload TEXT,
                    state TEXT NOT NULL, result TEXT, updated_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS pending_live ON live_inbox(chat_id,state,seq);
                CREATE TABLE IF NOT EXISTS history_checkpoint(
                    chat_id TEXT PRIMARY KEY, through_epoch INTEGER NOT NULL,
                    checked_epoch INTEGER NOT NULL, visible INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS history_gap(
                    message_id TEXT PRIMARY KEY, chat_id TEXT NOT NULL,
                    found_at TEXT NOT NULL, resolved_at TEXT);
            """)
            # A crash during a business call may leave an unknown external outcome.
            # Never run an already-claimed command again.
            db.execute("""UPDATE live_inbox SET state='review',result='interrupted_after_claim'
                          WHERE state='processing' AND EXISTS
                          (SELECT 1 FROM events e WHERE e.message_id=live_inbox.message_id)""")
            db.execute("UPDATE live_inbox SET state='pending' WHERE state='processing'")

    def enqueue(self, event):
        chat = event.get("chat_id")
        mid = str(event.get("message_id") or "")
        if (not isinstance(chat, str) or chat not in self.wake or not event.get("sender_id")
                or event.get("sender_type") in ("app", "bot")
                or not re.fullmatch("om_[A-Za-z0-9]+", mid)):
            return False
        now = stamp(time.time())
        allowed = ("chat_id","message_id","sender_id","sender_type","message_type","content",
                   "mentions","create_time","reply_to","message_position","message_app_link")
        payload = json.dumps({k:event[k] for k in allowed if k in event}, ensure_ascii=False)
        with closing(self.ledger.connect()) as db, db:
            inserted = db.execute("""INSERT OR IGNORE INTO live_inbox
                (message_id,chat_id,received_at,payload,state,updated_at)
                SELECT ?,?,?,?,'pending',? WHERE NOT EXISTS
                (SELECT 1 FROM events WHERE message_id=?)""",
                (mid,chat,now,payload,now,mid)).rowcount
            db.execute("""UPDATE history_gap SET resolved_at=?
                       WHERE message_id=? AND chat_id=? AND resolved_at IS NULL""", (now,mid,chat))
        if inserted:
            self.wake[chat].set()
        return bool(inserted)

    def _one(self, chat):
        with closing(self.ledger.connect()) as db, db:
            row = db.execute("""SELECT seq, message_id, payload, received_at FROM live_inbox
                             WHERE chat_id=? AND state='pending' ORDER BY seq LIMIT 1""",
                             (chat,)).fetchone()
            if row is None:
                return False
            if db.execute("UPDATE live_inbox SET state='processing' WHERE seq=? AND state='pending'",
                          (row["seq"],)).rowcount != 1:
                return False
        try:
            event = json.loads(row["payload"])
            event["_received_at"] = row["received_at"]
            result = self.processor.process(event)
            state = "done"
        except Exception as exc:
            state, result = "review", type(exc).__name__
            self.logger.error("Event requires review, sequence=%s reason=%s",row["seq"],result)
        with closing(self.ledger.connect()) as db, db:
            db.execute("""UPDATE live_inbox SET state=?,result=?,updated_at=?,
                       payload=CASE WHEN ?='done' THEN NULL ELSE payload END WHERE seq=?""",
                       (state,result,stamp(time.time()),state,row["seq"]))
        self.logger.info("Processed event message_id=%s result=%s",row["message_id"],result)
        return True

    def _loop(self, chat):
        wake = self.wake[chat]
        while True:
            try:
                wake.clear()
                if self._one(chat):
                    continue
                self.processor.flush_pending(only_chat=chat)
                if self.stop.is_set() and not wake.is_set():
                    return
                wake.wait(1)
            except Exception as exc:
                self.logger.error("Inbox storage or attachment error: %s",type(exc).__name__)
                if self.stop.wait(2):
                    return

    def start(self):
        for i, chat in enumerate(self.wake):
            t = threading.Thread(target=self._loop, args=(chat,), name=f"event-chat-{i}")
            t.start()
            self.threads.append(t)

    def close(self):
        self.stop.set()
        for wake in self.wake.values():
            wake.set()
        for t in self.threads:
            t.join()

    def summary(self):
        with closing(self.ledger.connect()) as db:
            info = dict(db.execute("""SELECT state,count(*) FROM live_inbox
                                     WHERE state<>'done' GROUP BY state"""))
            info["history_gaps"] = db.execute(
                "SELECT count(*) FROM history_gap WHERE resolved_at IS NULL").fetchone()[0]
            info["last_checks"] = [r[0] for r in db.execute(
                "SELECT checked_epoch FROM history_checkpoint ORDER BY chat_id")]
            info["workers_alive"] = sum(t.is_alive() for t in self.threads)
            return info


class HistoryAudit:
    """Audit history with overlap and final-page checkpoints; never execute historical commands."""
    def __init__(self, inbox, fetch, logger):
        self.inbox, self.fetch, self.logger = inbox, fetch, logger
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.thread = None
        self.failures = 0

    def check(self, chat, now):
        if chat not in self.inbox.wake:
            raise ValueError("Chat is not registered")
        ledger = self.inbox.ledger
        with closing(ledger.connect()) as db, db:
            db.execute("""INSERT OR IGNORE INTO history_checkpoint VALUES(?,?,0,0)""",
                       (chat,now-600))
            cursor = db.execute("SELECT through_epoch FROM history_checkpoint WHERE chat_id=?",
                                (chat,)).fetchone()[0]
        end = min(now-30, cursor+1800)
        if end <= cursor:
            return False
        ids, tokens, token = set(), set(), None
        for _ in range(100):
            if self.stop.is_set():
                return False
            response = self.fetch(chat,stamp(cursor-90),stamp(end),token)
            if response.get("ok") is not True or response.get("identity") != "bot":
                raise ValueError("History access failed")
            data = response["data"]
            if not isinstance(data.get("messages"),list):
                raise ValueError("Invalid history response")
            for item in data["messages"]:
                if item.get("chat_id") != chat:
                    raise ValueError("Unexpected chat")
                if item.get("deleted") or item.get("msg_type") == "system":
                    continue
                if (item.get("sender") or {}).get("sender_type") in ("app","bot"):
                    continue
                if not re.fullmatch("om_[A-Za-z0-9]+", str(item.get("message_id") or "")):
                    raise ValueError("Invalid message ID")
                ids.add(item["message_id"])
            if data.get("has_more") is False:
                break
            token = data.get("page_token")
            if data.get("has_more") is not True or not token or token in tokens:
                raise ValueError("Incomplete history")
            tokens.add(token)
        else:
            raise ValueError("History page limit reached")
        missing = 0
        with closing(ledger.connect()) as db, db:
            for mid in ids:
                missing += db.execute("""INSERT OR IGNORE INTO history_gap(message_id,chat_id,found_at)
                    SELECT ?,?,? WHERE NOT EXISTS
                    (SELECT 1 FROM live_inbox WHERE message_id=? AND chat_id=?)
                    AND NOT EXISTS (SELECT 1 FROM events WHERE message_id=? AND chat_id=?)""",
                    (mid,chat,stamp(now),mid,chat,mid,chat)).rowcount
            db.execute("""UPDATE history_checkpoint SET through_epoch=?,checked_epoch=?,visible=?
                          WHERE chat_id=?""", (end,now,len(ids),chat))
        if missing:
            self.logger.warning("History audit found %s unmatched messages; review only",missing)
        self.logger.info("History checked through=%s visible=%s new_gaps=%s",stamp(end),len(ids),missing)
        return end < now-30

    def _run(self):
        while not self.stop.is_set():
            self.wake.clear()
            failed = backlog = False
            for chat in self.inbox.wake:
                try:
                    if self.check(chat,int(time.time())):
                        backlog = True
                except Exception as exc:
                    failed = True
                    self.failures += 1
                    self.logger.warning("History audit deferred, cursor retained: %s", type(exc).__name__)
            if not self.stop.is_set():
                self.wake.wait(10 if backlog else (60 if failed else 300))

    def start(self):
        self.thread = threading.Thread(target=self._run, name="event-history")
        self.thread.start()

    def close(self):
        self.stop.set()
        self.wake.set()
        if self.thread:
            self.thread.join()
