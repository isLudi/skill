from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import logging
import logging.handlers
import os
import queue
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import count
from pathlib import Path
from typing import Any

import governed_temp_table_sync as workflow
from event_inbox import HistoryAudit, Inbox
from failure_messages import classify_failure, format_failure_notice
from progress_state import STAGE_LABELS, read_progress, progress_label, write_progress


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = (
    workflow.DEFAULT_RUNTIME_ROOT / "event-service" / "config.json"
)
EXAMPLE_CONFIG = SKILL_ROOT / "references" / "event_service_config.example.json"
READY_MARKER = "[event] ready event_key=im.message.receive_v1"
JOB_FIELDS = {
    "action",
    "status",
    "stage",
    "plan_path",
    "plan_sha256",
    "local_receipt_path",
    "local_receipt_sha256",
    "upload_receipt_path",
    "upload_receipt_sha256",
    "error",
    "authorized_by",
}
REPLY_CATEGORIES = {"command", "unknown_command", "source_attachment"}
REPLY_PHASES = {"direct", "progress", "final"}


class ServiceError(RuntimeError):
    pass


class ConsumerStoppedError(ServiceError):
    """The event stream closed while the service was expected to run."""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ServiceError(f"Cannot read JSON file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ServiceError(f"JSON root must be an object: {path}")
    return value


def resolve_path(value: str | Path, base: Path) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def load_config(path: Path) -> dict[str, Any]:
    config_path = path.resolve()
    config = read_json(config_path)
    defaults = {
        "schema_version": "1.0.0",
        "mode": "shadow",
        "chat_ids": [],
        "mention_required": True,
        "bot_names": ["管家"],
        "bot_open_id": None,
        "auto_plan_source_attachments": True,
        "attachment_quiet_seconds": 20,
        "send_replies": False,
        "reply_on_commands": True,
        "reply_on_unknown_commands": False,
        "reply_on_source_attachments": False,
        "reply_progress_updates": False,
        "allow_local_apply": False,
        "allow_production_upload": False,
        "approver_ids_by_chat": {},
        "production_source_policy": "explicit",
        "production_source_message_ids": {},
        "reply_identity": "bot",
        "command_timeout_seconds": 1800,
        "event_ready_timeout_seconds": 30,
        "event_key": "im.message.receive_v1",
        "python_executable": r"D:\anaconda3\python.exe",
        "sync_script": str(
            SKILL_ROOT / "scripts" / "governed_temp_table_sync.py"
        ),
        "workflow_registry": str(workflow.DEFAULT_REGISTRY),
        "runtime_root": str(workflow.DEFAULT_RUNTIME_ROOT / "event-service"),
        "sync_runtime_root": str(workflow.DEFAULT_RUNTIME_ROOT),
    }
    merged = {**defaults, **config}
    configured_chat_ids = merged.get("chat_ids")
    if not configured_chat_ids and merged.get("chat_id"):
        configured_chat_ids = [merged["chat_id"]]
    merged["chat_ids"] = configured_chat_ids
    merged["chat_id"] = (
        configured_chat_ids[0]
        if isinstance(configured_chat_ids, list) and configured_chat_ids
        else None
    )
    base = config_path.parent
    for key in ("python_executable", "sync_script", "workflow_registry", "runtime_root", "sync_runtime_root"):
        merged[key] = str(resolve_path(merged[key], base))
    required_lists = ("source_sender_ids", "approver_ids", "bot_names")
    for key in required_lists:
        values = merged.get(key)
        if not isinstance(values, list) or not values or not all(isinstance(item, str) and item for item in values):
            raise ServiceError(f"Config field {key} must be a non-empty string list.")
    for key in ("source_sender_ids", "approver_ids"):
        invalid_ids = [value for value in merged[key] if not re.fullmatch(r"ou_[A-Za-z0-9]+", value)]
        if invalid_ids:
            raise ServiceError(f"Config field {key} contains invalid open_id values: {invalid_ids}")
    if merged.get("bot_open_id") is not None and not re.fullmatch(
        r"ou_[A-Za-z0-9]+", str(merged["bot_open_id"])
    ):
        raise ServiceError("Config field bot_open_id must be null or an ou_ id.")
    for key in (
        "mention_required",
        "auto_plan_source_attachments",
        "send_replies",
        "reply_on_commands",
        "reply_on_unknown_commands",
        "reply_on_source_attachments",
        "reply_progress_updates",
        "allow_local_apply",
        "allow_production_upload",
    ):
        if not isinstance(merged[key], bool):
            raise ServiceError(f"Config field {key} must be a JSON boolean.")
    if (
        not isinstance(merged.get("chat_ids"), list)
        or not merged["chat_ids"]
        or not all(
            isinstance(value, str)
            and re.fullmatch(r"oc_[A-Za-z0-9]+", value)
            for value in merged["chat_ids"]
        )
    ):
        raise ServiceError(
            "Config field chat_ids must be a non-empty list of oc_ ids."
        )
    if len(merged["chat_ids"]) != len(set(merged["chat_ids"])):
        raise ServiceError("Config field chat_ids contains duplicates.")
    scoped_approvers = merged["approver_ids_by_chat"]
    if not isinstance(scoped_approvers, dict) or any(
        chat_id not in merged["chat_ids"]
        or not isinstance(approvers, list)
        or not approvers
        or any(
            not isinstance(approver, str)
            or not re.fullmatch(r"ou_[A-Za-z0-9]+", approver)
            for approver in approvers
        )
        or len(approvers) != len(set(approvers))
        for chat_id, approvers in scoped_approvers.items()
    ):
        raise ServiceError(
            "Config approver_ids_by_chat must map registered chat ids to non-empty, unique open_id lists."
        )
    if merged["mode"] not in {"shadow", "production"}:
        raise ServiceError("Config mode must be shadow or production.")
    if merged["reply_identity"] != "bot":
        raise ServiceError("The persistent service only supports reply_identity=bot.")
    if merged["event_key"] != "im.message.receive_v1":
        raise ServiceError("The persistent service only supports event_key=im.message.receive_v1.")
    for key in ("attachment_quiet_seconds", "command_timeout_seconds", "event_ready_timeout_seconds"):
        if not isinstance(merged[key], int) or merged[key] <= 0:
            raise ServiceError(f"Config field {key} must be a positive integer.")
    if merged["mode"] == "shadow" and (merged["allow_local_apply"] or merged["allow_production_upload"]):
        raise ServiceError("Shadow mode cannot enable local apply or production upload.")
    if merged["allow_production_upload"] and not merged["allow_local_apply"]:
        raise ServiceError("Production upload requires allow_local_apply=true.")
    if merged["production_source_policy"] not in {"explicit", "registered_sources"}:
        raise ServiceError(
            "Config production_source_policy must be explicit or registered_sources."
        )
    production_sources = merged["production_source_message_ids"]
    if not isinstance(production_sources, dict) or any(
        not isinstance(family_id, str)
        or not re.fullmatch(r"[a-z][a-z0-9_]*", family_id)
        or not isinstance(message_id, str)
        or not re.fullmatch(r"om_[A-Za-z0-9]+", message_id)
        for family_id, message_id in production_sources.items()
    ):
        raise ServiceError(
            "Config production_source_message_ids must map family ids to exact om_ message ids."
        )
    if (
        merged["allow_production_upload"]
        and merged["production_source_policy"] == "explicit"
        and not production_sources
    ):
        raise ServiceError("Production upload requires an explicit source-message allowlist.")
    for key in ("python_executable", "sync_script", "workflow_registry"):
        if not Path(merged[key]).exists():
            raise ServiceError(f"Configured path does not exist: {key}={merged[key]}")
    merged["config_path"] = str(config_path)
    return merged


def is_chat_approver(config: dict[str, Any], sender_id: str | None, chat_id: str | None) -> bool:
    if not sender_id or chat_id not in config["chat_ids"]:
        return False
    return sender_id in config["approver_ids"] or sender_id in config.get(
        "approver_ids_by_chat", {}
    ).get(chat_id, [])


def validate_registered_sources(
    config: dict[str, Any],
    registry: dict[str, Any],
) -> None:
    registered_source_ids: set[str] = set()
    for family in registry["families"]:
        if workflow.source_sender_policy(registry, family) == "any_group_member":
            continue
        registered_source_ids.update(workflow.source_sender_ids(registry, family))
    registered_source_ids.discard("")
    missing_source_ids = sorted(
        registered_source_ids.difference(config["source_sender_ids"])
    )
    if missing_source_ids:
        raise ServiceError(
            "Config source_sender_ids is missing registered workflow senders: "
            + ", ".join(missing_source_ids)
        )
    registered_chat_ids = {
        workflow.source_chat_id(registry, family)
        for family in registry["families"]
    }
    registered_chat_ids.discard("")
    missing_chat_ids = sorted(
        registered_chat_ids.difference(config["chat_ids"])
    )
    if missing_chat_ids:
        raise ServiceError(
            "Config chat_ids is missing registered workflow chats: "
            + ", ".join(missing_chat_ids)
        )
    production_sources = config.get("production_source_message_ids") or {}
    families_by_id = workflow.family_map(registry)
    unknown = sorted(set(production_sources) - set(families_by_id))
    if unknown:
        raise ServiceError(f"Production source allowlist contains unknown families: {unknown}")
    if len(set(production_sources.values())) != len(production_sources):
        raise ServiceError("Production source allowlist contains duplicate message ids.")
    if (
        config["allow_production_upload"]
        and config.get("production_source_policy", "explicit") == "explicit"
    ):
        allowed_chats = {
            workflow.source_chat_id(registry, families_by_id[family_id])
            for family_id in production_sources
        }
        if allowed_chats != registered_chat_ids:
            raise ServiceError(
                "Production source allowlist must include at least one family in each registered chat."
            )
    for family in registry["families"]:
        if not family.get("source_filename_patterns"):
            raise ServiceError(
                f"Registered file source has no filename patterns: {family['id']}."
            )


def assert_production_job_scope(config: dict[str, Any], job: dict[str, Any]) -> None:
    """Bind an upload job to the exact reviewed families and source messages."""
    allowed = config["production_source_message_ids"]
    policy = config.get("production_source_policy", "explicit")
    family_ids = job["family_ids"]
    if not family_ids or len(set(family_ids)) != len(family_ids):
        raise ServiceError("Production job has an invalid family selection.")
    registry = workflow.load_registry(Path(config["workflow_registry"]))
    chat_id = str(job.get("chat_id") or "")
    if chat_id not in config["chat_ids"] or not set(family_ids).issubset(
        families_for_chat(registry, chat_id)
    ):
        raise ServiceError("Production job contains a family outside its registered chat.")
    if policy == "explicit" and not set(family_ids).issubset(allowed):
        raise ServiceError("Production job contains a family outside the source allowlist.")
    if not job.get("plan_path") or not job.get("plan_sha256"):
        raise ServiceError("Production job has no verified Plan binding.")
    plan = workflow.load_artifact(
        Path(job["plan_path"]), "plan_sha256", job["plan_sha256"]
    )
    if plan.get("status") != "ready":
        raise ServiceError("Production job Plan is not ready.")
    selected = plan.get("selected_message_ids") or {}
    if set(selected) != set(family_ids):
        raise ServiceError("Production job source messages do not match the selected families.")
    if policy == "explicit" and any(
        selected[family_id] != allowed[family_id] for family_id in family_ids
    ):
        raise ServiceError("Production job source messages differ from the allowlist.")
    bindings = job.get("message_bindings") or {}
    if any(bindings.get(family_id) != selected[family_id] for family_id in bindings):
        raise ServiceError("Production job source messages differ from the reviewed Plan.")
    if {table.get("family_id") for table in plan.get("tables", [])} != set(family_ids):
        raise ServiceError("Production job Plan tables differ from the selected families.")


def configure_logging(runtime_root: Path) -> logging.Logger:
    runtime_root.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("governed_temp_table_event_service")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.handlers.RotatingFileHandler(
        runtime_root / "service.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


class ServiceLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.stream: Any = None

    def __enter__(self) -> "ServiceLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.path.open("a+b")
        self.stream.seek(0, os.SEEK_END)
        if self.stream.tell() == 0:
            self.stream.write(b"0")
            self.stream.flush()
        self.stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.stream.close()
            self.stream = None
            raise ServiceError(
                "Another governed temp-table event service instance is already running."
            ) from exc
        return self

    def __exit__(self, *_: Any) -> None:
        if self.stream is None:
            return
        self.stream.seek(0)
        with contextlib.suppress(OSError):
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.stream.fileno(), fcntl.LOCK_UN)
        self.stream.close()


class Ledger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS events (
                    message_id TEXT PRIMARY KEY,
                    chat_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    message_type TEXT,
                    content TEXT,
                    received_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    request_message_id TEXT NOT NULL,
                    chat_id TEXT NOT NULL DEFAULT '',
                    requester_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    family_ids TEXT NOT NULL,
                    message_bindings TEXT NOT NULL,
                    plan_path TEXT,
                    plan_sha256 TEXT,
                    local_receipt_path TEXT,
                    local_receipt_sha256 TEXT,
                    upload_receipt_path TEXT,
                    upload_receipt_sha256 TEXT,
                    error TEXT,
                    authorized_by TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pending_attachments (
                    message_id TEXT PRIMARY KEY,
                    family_id TEXT NOT NULL,
                    chat_id TEXT NOT NULL DEFAULT '',
                    sender_id TEXT NOT NULL,
                    create_time TEXT,
                    queued_epoch REAL NOT NULL,
                    status TEXT NOT NULL,
                    batch_job_id TEXT
                );
                CREATE TABLE IF NOT EXISTS outbound_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reply_to_message_id TEXT NOT NULL,
                    job_id TEXT,
                    content TEXT NOT NULL,
                    delivery_status TEXT NOT NULL,
                    lark_message_id TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            pending_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(pending_attachments)"
                ).fetchall()
            }
            if "chat_id" not in pending_columns:
                connection.execute(
                    "ALTER TABLE pending_attachments "
                    "ADD COLUMN chat_id TEXT NOT NULL DEFAULT ''"
                )
            job_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(jobs)"
                ).fetchall()
            }
            if "chat_id" not in job_columns:
                connection.execute(
                    "ALTER TABLE jobs "
                    "ADD COLUMN chat_id TEXT NOT NULL DEFAULT ''"
                )

    def claim_event(self, event: dict[str, Any]) -> bool:
        try:
            with self.connect() as connection:
                connection.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        event["message_id"],
                        event.get("chat_id") or "",
                        event.get("sender_id") or "",
                        event.get("message_type"),
                        str(event.get("content") or ""),
                        event.get("_received_at") or now_iso(),
                    ),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def create_job(
        self,
        *,
        request_message_id: str,
        chat_id: str = "",
        requester_id: str,
        source: str,
        action: str,
        family_ids: list[str],
        message_bindings: dict[str, str] | None = None,
        authorized_by: str | None = None,
    ) -> str:
        job_id = (
            "tt_"
            + datetime.now().strftime("%Y%m%d%H%M%S")
            + "_"
            + uuid.uuid4().hex[:8]
        )
        timestamp = now_iso()
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO jobs (
                    job_id, request_message_id, chat_id, requester_id,
                    source, action, status, stage,
                    family_ids, message_bindings, authorized_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'queued', 'queued', ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    request_message_id,
                    chat_id,
                    requester_id,
                    source,
                    action,
                    json.dumps(family_ids, ensure_ascii=False),
                    json.dumps(message_bindings or {}, ensure_ascii=False),
                    authorized_by,
                    timestamp,
                    timestamp,
                ),
            )
        return job_id

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        value = dict(row)
        value["family_ids"] = json.loads(value["family_ids"])
        value["message_bindings"] = json.loads(value["message_bindings"])
        return value

    def update_job(self, job_id: str, **values: Any) -> None:
        unknown = set(values) - JOB_FIELDS
        if unknown:
            raise ServiceError(f"Unsupported job update fields: {sorted(unknown)}")
        values["updated_at"] = now_iso()
        assignments = ", ".join(f"{key} = ?" for key in values)
        parameters = [values[key] for key in values]
        with self.connect() as connection:
            cursor = connection.execute(
                f"UPDATE jobs SET {assignments} WHERE job_id = ?",
                [*parameters, job_id],
            )
            if cursor.rowcount != 1:
                raise ServiceError(f"Unknown job id: {job_id}")

    def recent_jobs(
        self,
        limit: int = 10,
        *,
        chat_id: str | None = None,
    ) -> list[dict[str, Any]]:
        with self.connect() as connection:
            if chat_id is None:
                rows = connection.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM jobs WHERE chat_id = ? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (chat_id, limit),
                ).fetchall()
        values = []
        for row in rows:
            value = dict(row)
            value["family_ids"] = json.loads(value["family_ids"])
            value["message_bindings"] = json.loads(value["message_bindings"])
            values.append(value)
        return values

    def add_pending_attachment(self, event: dict[str, Any], family_id: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO pending_attachments
                (
                    message_id, family_id, chat_id, sender_id,
                    create_time, queued_epoch, status
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
                """,
                (
                    event["message_id"],
                    family_id,
                    event.get("chat_id") or "",
                    event.get("sender_id") or "",
                    event.get("create_time"),
                    time.time(),
                ),
            )

    def due_pending_attachments(self, quiet_seconds: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM pending_attachments WHERE status = 'pending' ORDER BY queued_epoch, message_id"
            ).fetchall()
        grouped: dict[str, list[sqlite3.Row]] = {}
        for row in rows:
            grouped.setdefault(str(row["chat_id"] or ""), []).append(row)
        current = time.time()
        due = []
        for group_rows in grouped.values():
            latest = max(float(row["queued_epoch"]) for row in group_rows)
            if current - latest >= quiet_seconds:
                due.extend(dict(row) for row in group_rows)
        return due

    def mark_pending_batched(self, message_ids: list[str], job_id: str) -> None:
        if not message_ids:
            return
        placeholders = ",".join("?" for _ in message_ids)
        with self.connect() as connection:
            connection.execute(
                f"UPDATE pending_attachments SET status='batched', batch_job_id=? WHERE message_id IN ({placeholders})",
                [job_id, *message_ids],
            )

    def command_job_for_source(self, chat_id: str, family_id: str, message_id: str) -> str | None:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT job_id, message_bindings FROM jobs WHERE chat_id=? AND source='chat_command' "
                "AND status IN ('queued','planning','planned','applying_local','uploading','success') "
                "ORDER BY created_at DESC", (chat_id,),
            ).fetchall()
        return next((row["job_id"] for row in rows
                     if json.loads(row["message_bindings"]).get(family_id) == message_id), None)

    def reuse_active_precheck(self, chat_id: str, family_ids: list[str], bindings: dict[str, str],
                             request_message_id: str, requester_id: str) -> str | None:
        if not bindings or set(family_ids) != set(bindings):
            return None
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                "SELECT * FROM jobs WHERE chat_id=? AND action='plan' "
                "AND status IN ('queued','planning') ORDER BY created_at", (chat_id,),
            ).fetchall()
            for row in rows:
                if set(json.loads(row["family_ids"])) != set(family_ids) or json.loads(row["message_bindings"]) != bindings:
                    continue
                if row["source"] == "source_message_batch":
                    connection.execute(
                        "UPDATE jobs SET request_message_id=?, requester_id=?, source='chat_command', updated_at=? WHERE job_id=?",
                        (request_message_id, requester_id, now_iso(), row["job_id"]),
                    )
                elif row["source"] != "chat_command":
                    continue
                for message_id in bindings.values():
                    connection.execute(
                        "UPDATE pending_attachments SET status='batched', batch_job_id=? WHERE chat_id=? AND message_id=?",
                        (row["job_id"], chat_id, message_id),
                    )
                return row["job_id"]
        return None

    def record_outbound(
        self,
        *,
        reply_to: str,
        job_id: str | None,
        content: str,
        status: str,
        lark_message_id: str | None = None,
        error: str | None = None,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO outbound_messages
                (reply_to_message_id, job_id, content, delivery_status, lark_message_id, error, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (reply_to, job_id, content, status, lark_message_id, error, now_iso()),
            )

    def summary(self) -> dict[str, Any]:
        with self.connect() as connection:
            job_counts = {
                row["status"]: row["count"]
                for row in connection.execute(
                    "SELECT status, COUNT(*) AS count FROM jobs GROUP BY status"
                ).fetchall()
            }
            pending = connection.execute(
                "SELECT COUNT(*) AS count FROM pending_attachments WHERE status='pending'"
            ).fetchone()["count"]
            outbound_counts = {
                row["delivery_status"]: row["count"]
                for row in connection.execute(
                    "SELECT delivery_status, COUNT(*) AS count "
                    "FROM outbound_messages GROUP BY delivery_status"
                ).fetchall()
            }
        return {
            "job_counts": job_counts,
            "pending_attachment_count": pending,
            "outbound_counts": outbound_counts,
        }

    def recover_startup(self) -> list[str]:
        timestamp = now_iso()
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET status='failed', stage='interrupted',
                    error='Service stopped while this job was running; inspect artifacts before retrying.',
                    updated_at=?
                WHERE status IN ('planning', 'applying_local', 'uploading')
                """,
                (timestamp,),
            )
            rows = connection.execute(
                "SELECT job_id FROM jobs WHERE status='queued' ORDER BY created_at"
            ).fetchall()
        return [row["job_id"] for row in rows]


@dataclass(frozen=True)
class Intent:
    action: str
    family_ids: list[str] | None = None
    job_id: str | None = None
    use_replied_file: bool = False


def extract_xlsx_filename(content: str) -> str | None:
    patterns = (
        r'<file\s+key="[^"]+"\s+name="([^"]+\.xlsx)"\s*/>',
        r'([^\\/:*?"<>|\r\n]+\.xlsx)\b',
    )
    for pattern in patterns:
        match = re.search(pattern, content, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def classify_filename(registry: dict[str, Any], filename: str) -> str | None:
    matches = [
        family["id"]
        for family in registry["families"]
        if workflow.source_kind(family) == "file_attachment"
        and any(
            re.fullmatch(pattern, filename)
            for pattern in family.get("source_filename_patterns", [])
        )
    ]
    if len(matches) > 1:
        raise ServiceError(f"Filename matches multiple workbook families: {filename} -> {matches}")
    return matches[0] if matches else None


def event_mentions_bot(event: dict[str, Any], config: dict[str, Any]) -> bool:
    bot_open_id = config.get("bot_open_id")
    mentions = event.get("mentions") or []
    if bot_open_id:
        for mention in mentions:
            if isinstance(mention, dict) and bot_open_id in {
                str(mention.get("id") or ""),
                str(mention.get("open_id") or ""),
                str(mention.get("user_id") or ""),
            }:
                return True
    content = str(event.get("content") or "")
    return any(re.search(rf"@?{re.escape(name)}(?:\s|[,:：，]|$)", content) for name in config["bot_names"])


def strip_bot_mentions(content: str, bot_names: list[str]) -> str:
    value = content.strip()
    for name in bot_names:
        value = re.sub(
            rf"^\s*@?{re.escape(name)}\s*[,:：，]?\s*",
            "",
            value,
            count=1,
        )
    return value.strip()


def families_for_chat(
    registry: dict[str, Any], chat_id: str
) -> list[str]:
    return [
        family_id
        for family_id in registry["upload_order"]
        if workflow.source_chat_id(
            registry, workflow.family_map(registry)[family_id]
        )
        == chat_id
    ]


def parse_family_phrase(
    phrase: str,
    registry: dict[str, Any],
    allowed_family_ids: list[str] | None = None,
) -> list[str] | None:
    normalized = re.sub(r"[\s,，、]+", "", phrase)
    allowed = list(allowed_family_ids or registry["upload_order"])
    families = workflow.family_map(registry)
    allowed_domains = {families[family_id]["domain"] for family_id in allowed}
    excluded = registry.get("excluded_command_aliases") or {}
    if any(
        alias.casefold() in normalized.casefold()
        for domain in allowed_domains
        for alias in excluded.get(domain, [])
        if alias
    ):
        return None
    if not normalized or normalized in {"最新", "最新临时表", "临时表", "全部", "全部临时表"}:
        return allowed
    if normalized in {"最新目标表", "目标表", "三个目标表", "三张目标表"}:
        found = [
            family_id
            for family_id in allowed
            if "goal" in families[family_id].get("command_groups", [])
        ]
        return found or None
    found = []
    for family_id in allowed:
        family = families[family_id]
        aliases = [
            family_id,
            str(family.get("business_name") or ""),
            *family.get("command_aliases", []),
        ]
        if any(alias and alias in normalized for alias in aliases):
            found.append(family_id)
    if not found and normalized in {"架构", "两个架构", "两张架构"}:
        found = [
            family_id
            for family_id in allowed
            if "architecture" in families[family_id].get(
                "command_groups", []
            )
        ]
    return found or None


def parse_command(
    content: str,
    config: dict[str, Any],
    registry: dict[str, Any],
    allowed_family_ids: list[str] | None = None,
) -> Intent:
    command = strip_bot_mentions(content, config["bot_names"])
    if command in {"帮助", "help", "?", "？"}:
        return Intent("help")
    match = re.fullmatch(
        r"状态(?:\s+((?:qc|tt)_[A-Za-z0-9_]+))?", command
    )
    if match:
        return Intent("status", job_id=match.group(1))
    match = re.fullmatch(r"取消\s+((?:qc|tt)_[A-Za-z0-9_]+)", command)
    if match:
        return Intent("cancel", job_id=match.group(1))
    match = re.fullmatch(
        r"确认上传\s+((?:qc|tt)_[A-Za-z0-9_]+)", command
    )
    if match:
        return Intent("approve", job_id=match.group(1))
    if command in {"预检此文件", "检查此文件", "预检此表", "检查此表"}:
        return Intent("plan", use_replied_file=True)
    if command in {"上传此文件", "上传此表"}:
        return Intent("upload", use_replied_file=True)
    match = re.fullmatch(r"(?:预检|检查|生成计划)(.*)", command)
    if match:
        families = parse_family_phrase(
            match.group(1), registry, allowed_family_ids
        )
        return Intent("plan", family_ids=families) if families else Intent("unknown")
    match = re.fullmatch(r"上传(.*)", command)
    if match:
        families = parse_family_phrase(
            match.group(1), registry, allowed_family_ids
        )
        return Intent("upload", family_ids=families) if families else Intent("unknown")
    return Intent("unknown")


def public_error_code(job_id: str, error: BaseException | str) -> str:
    if isinstance(error, BaseException):
        detail = f"{type(error).__name__}:{error}"
    else:
        detail = str(error)
    digest = hashlib.sha256(f"{job_id}:{detail}".encode("utf-8")).hexdigest()[:10]
    return "TT-" + digest.upper()


def stored_public_error_code(job: dict[str, Any]) -> str:
    raw_error = str(job.get("error") or "")
    with contextlib.suppress(json.JSONDecodeError, TypeError):
        value = json.loads(raw_error)
        if isinstance(value, dict) and isinstance(value.get("public_code"), str):
            return value["public_code"]
    return public_error_code(str(job["job_id"]), raw_error)


def failure_family_names(config: dict[str, Any]) -> dict[str, str]:
    with contextlib.suppress(Exception):
        registry = workflow.load_registry(Path(config["workflow_registry"]))
        return {family["id"]: family["business_name"] for family in registry["families"]}
    return {}


def stored_failure_notice(job: dict[str, Any], config: dict[str, Any]) -> str:
    stored: dict[str, Any] = {}
    with contextlib.suppress(json.JSONDecodeError, TypeError):
        value = json.loads(str(job.get("error") or ""))
        if isinstance(value, dict):
            stored = value
    stage = stored.get("failed_stage") if isinstance(stored.get("failed_stage"), str) else "execute"
    issues = stored.get("public_issues")
    if not isinstance(issues, list) or not all(isinstance(item, dict) for item in issues):
        issues = classify_failure(str(stored.get("message") or job.get("error") or ""), stage)
    text = format_failure_notice(str(job["job_id"]), stage, issues, stored_public_error_code(job),
                                 failure_family_names(config), succeeded_count=stored.get("succeeded_count", 0))
    if stored.get("processing_stage") in STAGE_LABELS:
        text += f"\n处理环节：{STAGE_LABELS[stored['processing_stage']]}"
    return text


def job_reply_category(job: dict[str, Any]) -> str:
    return (
        "source_attachment"
        if job.get("source") in {"source_attachment_batch", "source_message_batch"}
        else "command"
    )


def help_text(
    config: dict[str, Any],
    registry: dict[str, Any],
    chat_id: str,
) -> str:
    mode = config["mode"]
    families = workflow.family_map(registry)
    available = families_for_chat(registry, chat_id)
    family_lines = "\n".join(
        f"  - {family_id}: {families[family_id]['business_name']}"
        for family_id in available
    )
    if mode == "production":
        if config.get("production_source_policy", "explicit") == "registered_sources":
            upload_scope = (
                "当前可生产上传：本群全部已登记表；每次按最新来源预检并通过质量、哈希和审批校验。\n"
            )
        else:
            allowed_for_upload = [
                family_id
                for family_id in available
                if family_id in config["production_source_message_ids"]
            ]
            upload_scope = (
                "当前可生产上传：" + ", ".join(allowed_for_upload) + "。\n"
                "上传时请指定表名；包含未开放表的全量上传指令会被拒绝。\n"
            )
    else:
        upload_scope = ""
    footer = (
        "shadow 模式只生成计划，不修改本地表、不上传平台。"
        if mode == "shadow"
        else "生产上传仍需审批人操作，并逐项通过来源、质量、哈希和目标漂移校验。"
    )
    return (
        f"青橙/市场顾问部临时表管家（当前模式：{mode}）\n"
        "本群登记表：\n"
        f"{family_lines}\n"
        f"{upload_scope}"
        "可用指令：\n"
        "- @管家 预检最新临时表\n"
        "- @管家 预检 <表名或别名>\n"
        "- 回复一个已登记源附件并 @管家 预检此表\n"
        "- @管家 状态 [job_id]\n"
        "- @管家 取消 <job_id>\n"
        "- 审批人：@管家 确认上传 <job_id>\n"
        "- 审批人：@管家 上传 <表名或别名>\n"
        "- 审批人：@管家 上传最新临时表（仅全量开放时）\n"
        f"{footer}"
    )


class LarkGateway:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.cli = workflow.resolve_lark_cli()

    def history_page(self, chat_id, start, end, page_token):
        if chat_id not in self.config["chat_ids"]:
            raise ServiceError("Unregistered history scope")
        args = ["im", "+chat-messages-list", "--as", "bot", "--chat-id", chat_id,
                "--start", start, "--end", end, "--order", "asc", "--page-size", "50",
                "--no-reactions", "--format", "json"]
        if page_token:
            args += ["--page-token", page_token]
        return workflow.run_json_command(self.cli, args, timeout=15)

    def get_message(self, message_id: str) -> dict[str, Any]:
        payload = workflow.run_lark_read_command(
            self.cli,
            [
                "im",
                "+messages-mget",
                "--message-ids",
                message_id,
                "--no-reactions",
                "--as",
                "bot",
                "--format",
                "json",
            ],
            timeout=60,
        )
        messages = payload.get("data", {}).get("messages", [])
        if len(messages) != 1:
            raise ServiceError(f"Expected one replied-to message, found {len(messages)}.")
        return messages[0]

    def reply(self, message_id: str, content: str, idempotency_key: str, *, timeout: int = 60) -> dict[str, Any]:
        reply_content = json.dumps(
            {"text": content},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return workflow.run_json_command(
            self.cli,
            [
                "im",
                "+messages-reply",
                "--message-id",
                message_id,
                "--as",
                "bot",
                "--idempotency-key",
                idempotency_key[:50],
                "--format",
                "json",
                "--msg-type",
                "text",
                "--content",
                reply_content,
            ],
            timeout=timeout,
        )


class ReplyDispatcher:
    def __init__(
        self,
        config: dict[str, Any],
        ledger: Ledger,
        gateway: LarkGateway | None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.config = config
        self.ledger = ledger
        self.gateway = gateway
        self.logger = logger or logging.getLogger(
            "governed_temp_table_event_service"
        )

    def _suppression_reason(self, category: str, phase: str) -> str | None:
        if category not in REPLY_CATEGORIES:
            raise ServiceError(f"Unsupported reply category: {category}")
        if phase not in REPLY_PHASES:
            raise ServiceError(f"Unsupported reply phase: {phase}")
        if not self.config["send_replies"]:
            return "send_replies_disabled"
        if category == "command" and not self.config["reply_on_commands"]:
            return "command_replies_disabled"
        if category == "unknown_command" and (
            not self.config["reply_on_commands"]
            or not self.config["reply_on_unknown_commands"]
        ):
            return "unknown_command_replies_disabled"
        if category == "source_attachment" and not self.config["reply_on_source_attachments"]:
            return "source_attachment_replies_disabled"
        if phase == "progress" and not self.config["reply_progress_updates"]:
            return "progress_replies_disabled"
        if self.gateway is None:
            return "reply_gateway_unavailable"
        return None

    def send(
        self,
        reply_to: str,
        content: str,
        *,
        job_id: str | None = None,
        suffix: str = "reply",
        category: str = "command",
        phase: str = "direct",
    ) -> str:
        suppression_reason = self._suppression_reason(category, phase)
        if suppression_reason is not None:
            self.ledger.record_outbound(
                reply_to=reply_to,
                job_id=job_id,
                content=content,
                status="suppressed",
                error=suppression_reason,
            )
            return "suppressed"
        key_source = f"{reply_to}:{job_id or ''}:{suffix}"
        key = "qc-" + hashlib.sha256(key_source.encode("utf-8")).hexdigest()[:32]
        try:
            assert self.gateway is not None
            if phase == "progress":
                payload = self.gateway.reply(reply_to, content, key, timeout=15)
            else:
                payload = self.gateway.reply(reply_to, content, key)
            data = payload.get("data") or {}
            self.ledger.record_outbound(
                reply_to=reply_to,
                job_id=job_id,
                content=content,
                status="sent",
                lark_message_id=data.get("message_id"),
            )
            return "sent"
        except Exception as exc:  # noqa: BLE001
            self.ledger.record_outbound(
                reply_to=reply_to,
                job_id=job_id,
                content=content,
                status="failed",
                error=str(exc),
            )
            self.logger.warning(
                "Bot reply delivery failed reply_to=%s job_id=%s category=%s phase=%s: %s",
                reply_to,
                job_id,
                category,
                phase,
                exc,
            )
            return "failed"


class LarkEventConsumer:
    def __init__(
        self,
        config: dict[str, Any],
        logger: logging.Logger,
        cli: str,
    ) -> None:
        self.config = config
        self.logger = logger
        self.cli = cli
        self.process: subprocess.Popen[str] | None = None
        self.stdout_queue: queue.Queue[str | None] = queue.Queue()
        self.stderr_queue: queue.Queue[str | None] = queue.Queue()
        self.stream_down = False
        self.stream_restored = False
        self.pump_threads: list[threading.Thread] = []

    @staticmethod
    def _pump(stream: Any, destination: queue.Queue[str | None]) -> None:
        try:
            for line in iter(stream.readline, ""):
                destination.put(line.rstrip("\r\n"))
        finally:
            destination.put(None)

    def start(self) -> None:
        argv = workflow._command_argv(
            self.cli,
            ["event", "consume", self.config["event_key"], "--as", "bot"],
        )
        environment = os.environ.copy()
        environment.update(
            {
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUTF8": "1",
                "LARKSUITE_CLI_NO_UPDATE_NOTIFIER": "1",
                "LARKSUITE_CLI_NO_SKILLS_NOTIFIER": "1",
            }
        )
        self.process = subprocess.Popen(
            argv,
            cwd=str(SKILL_ROOT),
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert self.process.stdout is not None and self.process.stderr is not None
        self.pump_threads = [
            threading.Thread(target=self._pump, args=(self.process.stdout, self.stdout_queue), daemon=True),
            threading.Thread(target=self._pump, args=(self.process.stderr, self.stderr_queue), daemon=True),
        ]
        for thread in self.pump_threads:
            thread.start()
        deadline = time.monotonic() + self.config["event_ready_timeout_seconds"]
        diagnostics = []
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                break
            try:
                line = self.stderr_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                break
            diagnostics.append(line)
            self.logger.info("lark-event: %s", line)
            if READY_MARKER in line:
                return
        self.close()
        raise ServiceError("lark-event did not become ready: " + " | ".join(diagnostics[-10:]))

    def get(self, timeout: float = 1.0) -> dict[str, Any] | None:
        if self.process is None:
            raise ServiceError("Event consumer has not been started.")
        while True:
            with contextlib.suppress(queue.Empty):
                diagnostic = self.stderr_queue.get_nowait()
                if diagnostic:
                    self.logger.info("lark-event: %s", diagnostic)
                    if "feishu-websocket: disconnected" in diagnostic:
                        self.stream_down = True
                    elif "feishu-websocket: connected" in diagnostic:
                        self.stream_restored = self.stream_down
                        self.stream_down = False
            try:
                line = self.stdout_queue.get(timeout=timeout)
            except queue.Empty:
                if self.process.poll() is not None:
                    self._drain_stderr()
                    raise ConsumerStoppedError(f"lark-event exited unexpectedly with code {self.process.returncode}.")
                return None
            if line is None:
                self._drain_stderr()
                raise ConsumerStoppedError(f"lark-event stdout closed with code {self.process.poll()}.")
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                self.logger.warning("Ignoring non-JSON event output: %s", line[:500])
                continue
            if not isinstance(value, dict):
                self.logger.warning("Ignoring event whose JSON root is not an object.")
                continue
            return value

    def _drain_stderr(self) -> None:
        while True:
            try:
                diagnostic = self.stderr_queue.get_nowait()
            except queue.Empty:
                return
            if diagnostic:
                self.logger.info("lark-event: %s", diagnostic)

    def close(self) -> None:
        if self.process is None:
            return
        if self.process.poll() is None and self.process.stdin is not None:
            with contextlib.suppress(OSError, ValueError):
                self.process.stdin.close()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.logger.warning("lark-event ignored stdin EOF; sending terminate.")
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired as exc:
                raise ServiceError("lark-event did not exit after termination; refusing a second consumer.") from exc
        for thread in self.pump_threads:
            thread.join(timeout=2)
        self._drain_stderr()
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None:
                with contextlib.suppress(OSError, ValueError):
                    stream.close()
        self.pump_threads = []
        self.process = None


def job_progress_path(config: dict[str, Any], job_id: str) -> Path:
    return Path(config["runtime_root"]) / "progress" / f"{job_id}.json"


def active_progress_text(config: dict[str, Any], job: dict[str, Any]) -> str:
    if job.get("status") not in {"planning", "applying_local", "uploading"}:
        return ""
    value = read_progress(job_progress_path(config, job["job_id"]))
    return f"\n处理环节：{progress_label(value)}" if value else ""


class SyncExecutor:
    def __init__(
        self,
        config: dict[str, Any],
        ledger: Ledger,
        replies: ReplyDispatcher,
        logger: logging.Logger,
    ) -> None:
        self.config = config
        self.ledger = ledger
        self.replies = replies
        self.logger = logger

    def _watch_progress(self, job_id: str, path: Path, stop: threading.Event) -> None:
        started = time.monotonic()
        previous = None
        last_sent = None
        sequence = 0
        names = failure_family_names(self.config)
        while not stop.is_set():
            try:
                job = self.ledger.get_job(job_id)
                value = read_progress(path)
                now = time.monotonic()
                if job and value and job["status"] in {"planning", "applying_local", "uploading"}:
                    category = job_reply_category(job)
                    visible = category == "command" or self.config["reply_on_source_attachments"]
                    current = (job["request_message_id"], value["stage"], value.get("family_id"))
                    elapsed = now - last_sent if last_sent is not None else None
                    due = elapsed is None or elapsed >= 60 or (current != previous and elapsed >= 15)
                    if visible and due and not stop.is_set():
                        family_id = value.get("family_id")
                        families = [family_id] if family_id in job["family_ids"] else job["family_ids"]
                        scope = "、".join(names.get(item, item) for item in families)
                        sequence += 1
                        self.replies.send(
                            job["request_message_id"],
                            f"处理中：{job_id}\n表格：{scope}\n当前环节：{progress_label(value)}\n当前流程已耗时：{int(now - started)}秒",
                            job_id=job_id, suffix=f"processing-{job['stage']}-{sequence}",
                            category=category, phase="progress",
                        )
                        previous, last_sent = current, time.monotonic()
            except Exception:
                self.logger.warning("Progress notification failed for %s", job_id, exc_info=True)
            stop.wait(1)

    def _run(self, arguments: list[str], *, job_id: str) -> dict[str, Any]:
        path = job_progress_path(self.config, job_id)
        first_stage = {"plan": "discover", "apply-local": "apply_check", "upload": "upload_check"}[arguments[0]]
        write_progress(path, first_stage)
        stop = threading.Event()
        watcher = None
        if self.config["send_replies"] and self.config["reply_progress_updates"]:
            watcher = threading.Thread(target=self._watch_progress, args=(job_id, path, stop),
                                       name=f"temp-table-progress-{job_id}", daemon=True)
            watcher.start()
        try:
            return workflow.run_json_command(
                self.config["python_executable"],
                [self.config["sync_script"], *arguments, "--progress-file", str(path)],
                cwd=SKILL_ROOT,
                timeout=self.config["command_timeout_seconds"],
            )
        finally:
            stop.set()
            if watcher is not None:
                watcher.join()

    def _plan(self, job: dict[str, Any]) -> dict[str, Any]:
        command = [
            "plan",
            "--registry",
            self.config["workflow_registry"],
            "--runtime-root",
            self.config["sync_runtime_root"],
        ]
        for family_id in job["family_ids"]:
            command.extend(["--family", family_id])
        for family_id, message_id in job["message_bindings"].items():
            command.extend(["--message-id", f"{family_id}={message_id}"])
        summary = self._run(command, job_id=job["job_id"])
        self.ledger.update_job(
            job["job_id"],
            plan_path=summary["plan_path"],
            plan_sha256=summary["plan_sha256"],
        )
        return summary

    def _apply_local(self, job: dict[str, Any]) -> dict[str, Any]:
        summary = self._run(
            [
                "apply-local",
                "--plan",
                job["plan_path"],
                "--expected-plan-sha256",
                job["plan_sha256"],
                "--confirm-local-write",
            ], job_id=job["job_id"]
        )
        self.ledger.update_job(
            job["job_id"],
            local_receipt_path=summary["receipt_path"],
            local_receipt_sha256=summary["receipt_sha256"],
        )
        return summary

    def _upload(self, job: dict[str, Any]) -> dict[str, Any]:
        summary = self._run(
            [
                "upload",
                "--local-receipt",
                job["local_receipt_path"],
                "--expected-receipt-sha256",
                job["local_receipt_sha256"],
                "--confirm-production-upload",
                "--timeout-seconds",
                str(self.config["command_timeout_seconds"]),
            ], job_id=job["job_id"]
        )
        self.ledger.update_job(
            job["job_id"],
            upload_receipt_path=summary["receipt_path"],
            upload_receipt_sha256=summary["receipt_sha256"],
        )
        return summary

    def execute(self, job_id: str) -> None:
        job = self.ledger.get_job(job_id)
        if job is None or job["status"] == "cancelled":
            return
        try:
            plan_summary = {}
            if not job.get("plan_path"):
                self.ledger.update_job(job_id, status="planning", stage="plan")
                plan_summary = self._plan(job)
                self.logger.info("Job %s plan ready: %s", job_id, plan_summary["plan_path"])
                job = self.ledger.get_job(job_id)
                assert job is not None
            if job["action"] == "plan":
                self.ledger.update_job(job_id, status="planned", stage="awaiting_approval")
                scope = failure_family_names(self.config)
                table_lines = []
                for item in plan_summary.get("tables", []):
                    family_id = item.get("family_id")
                    if family_id not in job["family_ids"]:
                        continue
                    diff = item.get("diff") or {}
                    count_rows = diff.get("target_rows_after")
                    if isinstance(count_rows, int):
                        table_lines.append(f"{scope.get(family_id, family_id)}：合并后 {count_rows:,} 行")
                detail_text = "\n" + "\n".join(table_lines) if table_lines else ""
                self.replies.send(
                    job["request_message_id"],
                    (
                        f"预检完成：{job_id}\n"
                        f"范围：{', '.join(job['family_ids'])}\n"
                        "状态：planned" + detail_text + "\n"
                        "如需上传，由审批人发送：@管家 确认上传 " + job_id
                    ),
                    job_id=job_id,
                    suffix="planned",
                    category=job_reply_category(job),
                    phase="final",
                )
                return
            if job["action"] != "upload":
                raise ServiceError(f"Unsupported queued job action: {job['action']}")
            if (
                self.config["mode"] != "production"
                or not self.config["allow_local_apply"]
                or not self.config["allow_production_upload"]
            ):
                raise ServiceError("Production gates are not enabled in the event-service config.")
            if not is_chat_approver(self.config, job.get("authorized_by"), job.get("chat_id")):
                raise ServiceError("The production job is not bound to an approver for this chat.")
            assert_production_job_scope(self.config, job)
            self.ledger.update_job(job_id, status="applying_local", stage="apply_local")
            job = self.ledger.get_job(job_id)
            assert job is not None
            local_summary = self._apply_local(job)
            self.logger.info("Job %s local apply completed: %s", job_id, local_summary["status"])
            self.ledger.update_job(job_id, status="uploading", stage="upload")
            job = self.ledger.get_job(job_id)
            assert job is not None
            upload_summary = self._upload(job)
            self.ledger.update_job(job_id, status="success", stage="complete")
            uploaded = upload_summary.get("uploads", [])
            actual_count = sum(item.get("status") != "accepted_no_upload" for item in uploaded)
            unchanged_count = len(uploaded) - actual_count
            result_text = f"已上传：{actual_count} 张临时表。"
            if unchanged_count:
                result_text += f"\n无数据变更：{unchanged_count} 张，无需重复导入。"
            for item in uploaded:
                history = item.get("import_history_row") or {}
                target_name = history.get("临时表名") or ""
                row_count = str(history.get("数据量") or "").replace(",", "")
                if re.fullmatch(r"lvshuai01_[a-zA-Z0-9_]+", target_name) and row_count.isdigit():
                    result_text += f"\n{target_name}：{int(row_count):,} 行，导入成功"
            self.replies.send(
                job["request_message_id"],
                (
                    f"上传完成：{job_id}\n"
                    "状态：success\n"
                    + result_text
                ),
                job_id=job_id,
                suffix="success",
                category=job_reply_category(job),
                phase="final",
            )
        except Exception as exc:  # noqa: BLE001
            self.logger.exception("Job %s failed", job_id)
            error_code = public_error_code(job_id, exc)
            failed_job = self.ledger.get_job(job_id) or job
            failed_stage = str(failed_job.get("stage") or "execute")
            progress = read_progress(job_progress_path(self.config, job_id)) or {}
            processing_stage = progress.get("stage")
            public_issues = classify_failure(exc, failed_stage)
            if len(failed_job.get("family_ids") or []) == 1:
                for issue in public_issues:
                    issue.setdefault("family_id", failed_job["family_ids"][0])
            payload = getattr(exc, "payload", {})
            uploads = payload.get("uploads") if isinstance(payload, dict) else None
            succeeded_count = sum(1 for item in uploads if isinstance(item, dict) and item.get("ok") is True) if isinstance(uploads, list) else 0
            self.ledger.update_job(
                job_id,
                status="failed",
                stage="failed",
                error=json.dumps(
                    {
                        "type": type(exc).__name__,
                        "message": str(exc),
                        "public_code": error_code,
                        "failed_stage": failed_stage,
                        "processing_stage": processing_stage,
                        "public_issues": public_issues,
                        "succeeded_count": succeeded_count,
                    },
                    ensure_ascii=False,
                ),
            )
            job = self.ledger.get_job(job_id)
            if job:
                with contextlib.suppress(Exception):
                    self.replies.send(
                        job["request_message_id"],
                        stored_failure_notice(job, self.config),
                        job_id=job_id,
                        suffix="failed",
                        category=job_reply_category(job),
                        phase="final",
                    )


class JobWorker:
    def __init__(self, executor: SyncExecutor, logger: logging.Logger) -> None:
        self.executor = executor
        self.logger = logger
        self.queue: queue.PriorityQueue[tuple[int, int, str | None]] = queue.PriorityQueue()
        self.sequence = count()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(
            target=self._run,
            name="governed-temp-table-job-worker",
            daemon=False,
        )

    def start(self) -> None:
        self.thread.start()

    def submit(self, job_id: str) -> None:
        job = self.executor.ledger.get_job(job_id) or {}
        priority = 0 if job.get("action") == "upload" and job.get("authorized_by") else 1 if job.get("source") == "chat_command" else 2
        self.queue.put((priority, next(self.sequence), job_id))

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                _, _, job_id = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                if job_id is None:
                    return
                self.executor.execute(job_id)
            finally:
                self.queue.task_done()

    def close(self) -> None:
        self.stop_event.set()
        self.queue.put((-1, next(self.sequence), None))
        self.thread.join()


class EventProcessor:
    def __init__(
        self,
        config: dict[str, Any],
        registry: dict[str, Any],
        ledger: Ledger,
        replies: ReplyDispatcher,
        worker: JobWorker | None,
        gateway: LarkGateway | None,
        logger: logging.Logger,
    ) -> None:
        self.config = config
        self.registry = registry
        self.ledger = ledger
        self.replies = replies
        self.worker = worker
        self.gateway = gateway
        self.logger = logger
        validate_registered_sources(config, registry)

    def _submit(self, job_id: str) -> None:
        if self.worker is not None:
            self.worker.submit(job_id)

    def _reply_job_status(self, event: dict[str, Any], job_id: str | None) -> None:
        chat_id = str(event.get("chat_id") or "")
        if job_id:
            job = self.ledger.get_job(job_id)
            if job is None or job.get("chat_id") != chat_id:
                text = f"未找到任务：{job_id}"
            else:
                text = (
                    f"任务：{job_id}\n状态：{job['status']}\n阶段：{job['stage']}\n"
                    f"范围：{', '.join(job['family_ids'])}" + active_progress_text(self.config, job)
                )
                if job.get("error"):
                    text = stored_failure_notice(job, self.config) + f"\n当前状态：{job['status']}"
        else:
            jobs = self.ledger.recent_jobs(5, chat_id=chat_id)
            text = "最近任务：\n" + "\n".join(
                f"- {job['job_id']} | {job['status']} | {','.join(job['family_ids'])}"
                for job in jobs
            ) if jobs else "当前没有任务记录。"
        self.replies.send(
            event["message_id"],
            text,
            suffix="status",
            category="command",
            phase="direct",
        )

    def _resolve_replied_file(self, event: dict[str, Any]) -> tuple[list[str], dict[str, str]]:
        replied_id = event.get("reply_to")
        if not replied_id:
            raise ServiceError("“此表”指令必须回复一条已登记的 Excel 附件消息。")
        if self.gateway is None:
            raise ServiceError("Offline processor cannot resolve the replied-to message.")
        message = self.gateway.get_message(str(replied_id))
        if (
            message.get("chat_id")
            and message.get("chat_id") != event.get("chat_id")
        ):
            raise ServiceError("Replied-to source message is outside the configured chat.")
        family_id = workflow.classify_source_message(self.registry, message)
        if family_id is None:
            raise ServiceError(
                "Replied-to message is not a recognized registered source table."
            )
        return [family_id], {family_id: str(replied_id)}

    def _deny(self, event: dict[str, Any], text: str, *, failure_kind: str | None = None) -> None:
        if failure_kind is not None:
            code = public_error_code(str(event["message_id"]), text)
            text = format_failure_notice(str(event["message_id"]), "upload", [{"kind": failure_kind}], code, accepted=False)
        self.replies.send(
            event["message_id"],
            text,
            suffix="denied",
            category="command",
            phase="direct",
        )

    def process(self, event: dict[str, Any]) -> str:
        chat_id = str(event.get("chat_id") or "")
        if chat_id not in self.config["chat_ids"]:
            return "ignored_chat"
        allowed_family_ids = families_for_chat(self.registry, chat_id)
        if not allowed_family_ids:
            return "ignored_unregistered_chat"
        message_id = str(event.get("message_id") or "")
        sender_id = str(event.get("sender_id") or "")
        if not re.fullmatch(r"om_[A-Za-z0-9]+", message_id) or not sender_id:
            return "ignored_invalid"
        if event.get("sender_type") in {"app", "bot"}:
            return "ignored_bot"
        if not self.ledger.claim_event(event):
            return "duplicate"
        content = str(event.get("content") or "")
        if self.config["auto_plan_source_attachments"]:
            try:
                family_id = workflow.classify_source_message(self.registry, event)
            except workflow.WorkflowError as exc:
                self.logger.warning(
                    "Rejected ambiguous source message %s: %s",
                    message_id,
                    exc,
                )
                return "source_message_rejected"
            if family_id:
                self.ledger.add_pending_attachment(event, family_id)
                self.logger.info("Queued source message %s as %s", message_id, family_id)
                return "source_message_queued"
        if event.get("message_type") not in {"text", "post"}:
            return "ignored_type"
        if self.config["mention_required"] and not event_mentions_bot(event, self.config):
            return "ignored_no_mention"
        intent = parse_command(
            content,
            self.config,
            self.registry,
            allowed_family_ids,
        )
        if intent.action == "help":
            self.replies.send(
                message_id,
                help_text(
                    self.config,
                    self.registry,
                    chat_id,
                ),
                suffix="help",
                category="command",
                phase="direct",
            )
            return "help"
        if intent.action == "unknown":
            self.replies.send(
                message_id,
                "无法识别该指令。发送“@管家 帮助”查看固定指令。",
                suffix="unknown",
                category="unknown_command",
                phase="direct",
            )
            return "unknown"
        if intent.action == "status":
            self._reply_job_status(event, intent.job_id)
            return "status"
        if intent.action == "cancel":
            job = self.ledger.get_job(intent.job_id or "")
            if job is None or job.get("chat_id") != chat_id:
                self._deny(event, f"未找到任务：{intent.job_id}")
                return "cancel_missing"
            if sender_id != job["requester_id"] and not is_chat_approver(self.config, sender_id, chat_id):
                self._deny(event, "只有任务发起人或审批人可以取消任务。")
                return "cancel_denied"
            if job["status"] not in {"queued", "planned"}:
                self._deny(event, f"任务处于 {job['status']}，不能取消。")
                return "cancel_conflict"
            self.ledger.update_job(intent.job_id or "", status="cancelled", stage="cancelled")
            self.replies.send(
                message_id,
                f"已取消：{intent.job_id}",
                job_id=intent.job_id,
                suffix="cancel",
                category="command",
                phase="final",
            )
            return "cancelled"
        if intent.action == "approve":
            if not is_chat_approver(self.config, sender_id, chat_id):
                self._deny(event, "只有配置中的审批人可以确认生产上传。", failure_kind="authorization")
                return "approve_denied"
            if (
                self.config["mode"] != "production"
                or not self.config["allow_local_apply"]
                or not self.config["allow_production_upload"]
            ):
                self._deny(event, "当前服务未启用生产写入门禁；该指令不会修改本地表或平台。", failure_kind="production_disabled")
                return "approve_gated"
            job = self.ledger.get_job(intent.job_id or "")
            if (
                job is None
                or job.get("chat_id") != chat_id
                or job["status"] != "planned"
            ):
                self._deny(event, f"任务不存在或不处于 planned：{intent.job_id}", failure_kind="task_state")
                return "approve_conflict"
            try:
                assert_production_job_scope(self.config, job)
            except (ServiceError, workflow.WorkflowError, OSError, ValueError):
                self._deny(event, "该计划不在当前有限生产来源范围内，请重新预检已开放的表。", failure_kind="source_scope")
                return "approve_scope_denied"
            self.ledger.update_job(
                intent.job_id or "",
                action="upload",
                status="queued",
                stage="queued_apply",
                authorized_by=sender_id,
            )
            self._submit(intent.job_id or "")
            return "approved"
        if intent.action not in {"plan", "upload"}:
            self._deny(event, "无法识别该指令。")
            return "unknown"
        try:
            if intent.use_replied_file:
                family_ids, bindings = self._resolve_replied_file(event)
            else:
                family_ids = intent.family_ids or allowed_family_ids
                bindings = {}
        except Exception as exc:  # noqa: BLE001
            error_code = public_error_code(message_id, exc)
            self.logger.exception(
                "Reply-bound source resolution failed message_id=%s public_code=%s",
                message_id,
                error_code,
            )
            self._deny(
                event,
                format_failure_notice(message_id, "resolve_source", classify_failure(exc, "resolve_source"),
                                      error_code, failure_family_names(self.config), accepted=False),
            )
            return "reply_file_error"
        action = intent.action
        authorized_by = None
        if action == "upload":
            if not is_chat_approver(self.config, sender_id, chat_id):
                self._deny(event, "只有配置中的审批人可以发起生产上传；你可以使用“预检”生成计划。", failure_kind="authorization")
                return "upload_denied"
            if (
                self.config["mode"] != "production"
                or not self.config["allow_local_apply"]
                or not self.config["allow_production_upload"]
            ):
                action = "plan"
            else:
                if self.config.get("production_source_policy", "explicit") == "explicit":
                    allowed = self.config["production_source_message_ids"]
                    if not set(family_ids).issubset(allowed) or any(
                        allowed.get(family_id) != message_id
                        for family_id, message_id in bindings.items()
                    ):
                        self._deny(
                            event,
                            "当前仅开放部分已预检来源生产上传，请指定已开放的表名。",
                            failure_kind="source_scope",
                        )
                        return "upload_scope_denied"
                authorized_by = sender_id
        if action == "plan" and bindings:
            reused = self.ledger.reuse_active_precheck(chat_id, family_ids, bindings, message_id, sender_id)
            if reused:
                active_job = self.ledger.get_job(reused) or {}
                self.replies.send(
                    message_id, f"该附件已有预检任务：{reused}" + active_progress_text(self.config, active_job)
                    + f"\n完成后会在群内回复；可发送：@管家 状态 {reused}",
                    job_id=reused, suffix="precheck_reused", category="command", phase="direct",
                )
                return "job_reused"
        job_id = self.ledger.create_job(
            request_message_id=message_id,
            chat_id=chat_id,
            requester_id=sender_id,
            source="chat_command",
            action=action,
            family_ids=family_ids,
            message_bindings=bindings,
            authorized_by=authorized_by,
        )
        if bindings:
            self.ledger.mark_pending_batched(list(bindings.values()), job_id)
        self._submit(job_id)
        return "job_queued"

    def flush_pending(self, *, only_chat: str | None = None) -> str | None:
        pending = self.ledger.due_pending_attachments(self.config["attachment_quiet_seconds"])
        if not pending:
            return None
        pending_by_chat: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in pending:
            pending_by_chat[str(item.get("chat_id") or "")].append(item)
        created_job_ids = []
        for chat_id, chat_items in sorted(pending_by_chat.items()):
            if only_chat is not None and chat_id != only_chat:
                continue
            allowed = set(families_for_chat(self.registry, chat_id))
            latest_by_family: dict[str, dict[str, Any]] = {}
            batch_items = []
            for item in chat_items:
                if item["family_id"] not in allowed:
                    continue
                covered = self.ledger.command_job_for_source(chat_id, item["family_id"], item["message_id"])
                if covered:
                    self.ledger.mark_pending_batched([item["message_id"]], covered)
                    continue
                batch_items.append(item)
                existing = latest_by_family.get(item["family_id"])
                if existing is None or (
                    str(item.get("create_time") or ""),
                    item["message_id"],
                ) > (
                    str(existing.get("create_time") or ""),
                    existing["message_id"],
                ):
                    latest_by_family[item["family_id"]] = item
            family_ids = [
                family_id
                for family_id in self.registry["upload_order"]
                if family_id in latest_by_family
            ]
            if not family_ids:
                continue
            bindings = {
                family_id: latest_by_family[family_id]["message_id"]
                for family_id in family_ids
            }
            reply_item = max(
                batch_items,
                key=lambda item: (
                    item["queued_epoch"],
                    item["message_id"],
                ),
            )
            job_id = self.ledger.create_job(
                request_message_id=reply_item["message_id"],
                chat_id=chat_id,
                requester_id=reply_item["sender_id"],
                source="source_message_batch",
                action="plan",
                family_ids=family_ids,
                message_bindings=bindings,
            )
            self.ledger.mark_pending_batched(
                [item["message_id"] for item in batch_items],
                job_id,
            )
            self._submit(job_id)
            created_job_ids.append(job_id)
        return created_job_ids[-1] if created_job_ids else None


class GovernedTempTableEventService:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.runtime_root = Path(config["runtime_root"])
        self.logger = configure_logging(self.runtime_root)
        self.ledger = Ledger(self.runtime_root / "jobs.sqlite3")
        self.status_path = self.runtime_root / "status.json"
        self.stop_path = self.runtime_root / "stop.request"
        self.lock_path = self.runtime_root / "service.lock"
        self.stop_event = threading.Event()
        self.consumer: LarkEventConsumer | None = None
        self.worker: JobWorker | None = None
        self.lark_cli_path: str | None = None
        self.consumer_reconnect_count = 0
        self.inbox = None
        self.audit = None

    def write_status(self, status: str, *, periodic: bool = False, **extra: Any) -> None:
        value = {
            "schema_version": "1.0.0",
            "status": status,
            "pid": os.getpid(),
            "mode": self.config["mode"],
            "send_replies": self.config["send_replies"],
            "reply_on_commands": self.config["reply_on_commands"],
            "reply_on_unknown_commands": self.config["reply_on_unknown_commands"],
            "reply_on_source_attachments": self.config["reply_on_source_attachments"],
            "reply_progress_updates": self.config["reply_progress_updates"],
            "allow_local_apply": self.config["allow_local_apply"],
            "allow_production_upload": self.config["allow_production_upload"],
            "production_source_policy": self.config.get("production_source_policy", "explicit"),
            "lark_cli_path": self.lark_cli_path,
            "consumer_reconnect_count": self.consumer_reconnect_count,
            "config_path": self.config["config_path"],
            "updated_at": now_iso(),
            "ledger": self.ledger.summary(),
            "inbox": self.inbox.summary() if self.inbox else {},
            "history_failures": self.audit.failures if self.audit else 0,
            "stream_down": getattr(self.consumer, "stream_down", False) is True,
            **extra,
        }
        if not periodic or status != "running":
            atomic_write_json(self.status_path, value)
            return
        # Only a periodic status snapshot can be deferred. The ledger, state
        # transitions, and business writes keep their original failure semantics.
        for attempt, delay in enumerate((0.0, 0.05, 0.15)):
            if delay and self.stop_event.wait(delay):
                return
            try:
                atomic_write_json(self.status_path, value)
            except OSError as exc:
                if getattr(exc, "winerror", None) not in (5, 32, 33):
                    raise
                if attempt == 2:
                    self.logger.warning(
                        "Heartbeat write deferred to next cycle (WinError %s)",
                        exc.winerror,
                    )
                    return
            else:
                return

    def request_stop(self, *_: Any) -> None:
        self.stop_event.set()

    def _stop_requested(self) -> bool:
        if self.stop_path.exists():
            self.stop_event.set()
        return self.stop_event.is_set()

    def _wait_for_reconnect(self, delay: float) -> bool:
        deadline = time.monotonic() + delay
        while not self._stop_requested():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            self.stop_event.wait(min(1.0, remaining))
        return False

    def _reconnect_consumer(self, reason: ConsumerStoppedError, failures: int) -> bool:
        """Reconnect only the event stream; keep the existing worker and ledger."""
        self.write_status(
            "reconnecting", event_ready=False,
            error={"type": type(reason).__name__, "message": str(reason)},
        )
        delay = min(2.0 ** min(max(failures - 1, 0), 5), 30.0)
        attempt = 0
        while self._wait_for_reconnect(delay):
            attempt += 1
            try:
                if self.consumer is not None:
                    self.consumer.close()
                    self.consumer = None
                cli = workflow.resolve_lark_cli()
                if cli != self.lark_cli_path:
                    raise ServiceError("Resolved lark-cli path changed; service restart is required.")
                self.consumer = LarkEventConsumer(self.config, self.logger, cli)
                self.consumer.start()
                self.consumer_reconnect_count += 1
                if self.audit:
                    self.audit.wake.set()
                self.write_status("running", event_ready=True)
                self.logger.info("Event consumer reconnected after %s attempt(s)", attempt)
                return True
            except Exception as exc:
                self.logger.warning("Event consumer reconnect attempt %s failed: %s", attempt, exc)
                self.write_status(
                    "reconnecting", event_ready=False,
                    error={"type": type(exc).__name__, "message": str(exc)},
                    reconnect_attempt=attempt,
                )
                delay = min(delay * 2, 30.0)
        return False

    def run(self) -> int:
        with ServiceLock(self.lock_path):
            self.stop_path.unlink(missing_ok=True)
            self.write_status("starting")
            gateway = LarkGateway(self.config)
            self.lark_cli_path = gateway.cli
            self.logger.info("Resolved lark-cli executable: %s", self.lark_cli_path)
            replies = ReplyDispatcher(self.config, self.ledger, gateway, self.logger)
            executor = SyncExecutor(self.config, self.ledger, replies, self.logger)
            self.worker = JobWorker(executor, self.logger)
            registry = workflow.load_registry(Path(self.config["workflow_registry"]))
            processor = EventProcessor(
                self.config,
                registry,
                self.ledger,
                replies,
                self.worker,
                gateway,
                self.logger,
            )
            self.consumer = LarkEventConsumer(
                self.config,
                self.logger,
                self.lark_cli_path,
            )
            signal.signal(signal.SIGINT, self.request_stop)
            signal.signal(signal.SIGTERM, self.request_stop)
            try:
                self.consumer.start()
                self.worker.start()
                for job_id in self.ledger.recover_startup():
                    self.worker.submit(job_id)
                self.inbox = Inbox(self.ledger, self.config["chat_ids"], processor, self.logger)
                self.inbox.start()
                if self.config["mode"] == "production":
                    self.audit = HistoryAudit(self.inbox, gateway.history_page, self.logger)
                    self.audit.start()
                self.write_status("running", event_ready=True)
                self.logger.info(
                    "Governed temp-table event service is running in %s "
                    "mode for chats %s",
                    self.config["mode"],
                    ",".join(self.config["chat_ids"]),
                )
                last_status = 0.0
                consumer_started_at = time.monotonic()
                consecutive_failures = 0
                while not self._stop_requested():
                    try:
                        event = self.consumer.get(timeout=1.0)
                    except ConsumerStoppedError as exc:
                        consecutive_failures += 1
                        self.logger.warning("Event consumer stopped unexpectedly: %s", exc)
                        if not self._reconnect_consumer(exc, consecutive_failures):
                            break
                        consumer_started_at = time.monotonic()
                        last_status = consumer_started_at
                        continue
                    if time.monotonic() - consumer_started_at >= 60:
                        consecutive_failures = 0
                    if event is not None:
                        self.inbox.enqueue(event)
                    if self.audit and self.consumer.stream_restored is True:
                        self.consumer.stream_restored = False
                        self.audit.wake.set()
                    if time.monotonic() - last_status >= 5:
                        self.write_status("running", event_ready=self.consumer.stream_down is not True,
                                          periodic=True)
                        last_status = time.monotonic()
                self.write_status("stopping", event_ready=True)
                return 0
            except Exception as exc:
                self.logger.exception("Event service failed")
                self.write_status(
                    "failed",
                    event_ready=False,
                    error={"type": type(exc).__name__, "message": str(exc)},
                )
                raise
            finally:
                try:
                    if self.consumer is not None:
                        self.consumer.close()
                finally:
                    if self.audit is not None:
                        self.audit.close()
                    if self.inbox is not None:
                        self.inbox.close()
                if self.worker is not None:
                    self.worker.close()
                self.stop_path.unlink(missing_ok=True)
                current = read_json(self.status_path) if self.status_path.exists() else {}
                if current.get("status") != "failed":
                    self.write_status("stopped", event_ready=False)
                self.logger.info("Governed temp-table event service stopped.")


def initialize_config(output: Path, force: bool) -> dict[str, Any]:
    target = output.resolve()
    if target.exists() and not force:
        raise ServiceError(f"Config already exists: {target}; use --force to replace it.")
    config = read_json(EXAMPLE_CONFIG)
    atomic_write_json(target, config)
    return {"ok": True, "config_path": str(target), "mode": config.get("mode")}


def status_summary(config: dict[str, Any]) -> dict[str, Any]:
    runtime_root = Path(config["runtime_root"])
    ledger = Ledger(runtime_root / "jobs.sqlite3")
    status_path = runtime_root / "status.json"
    return {
        "ok": True,
        "config_path": config["config_path"],
        "mode": config["mode"],
        "status": read_json(status_path) if status_path.exists() else {"status": "not_started"},
        "ledger": ledger.summary(),
        "recent_jobs": ledger.recent_jobs(10),
        "paths": {
            "runtime_root": str(runtime_root),
            "status": str(status_path),
            "ledger": str(ledger.path),
            "log": str(runtime_root / "service.log"),
        },
    }


def process_event_offline(config: dict[str, Any], event_file: Path) -> dict[str, Any]:
    offline_root = (
        Path(config["runtime_root"])
        / "offline-events"
        / (datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}")
    )
    safe_config = {
        **config,
        "mode": "shadow",
        "send_replies": False,
        "allow_local_apply": False,
        "allow_production_upload": False,
        "runtime_root": str(offline_root),
    }
    runtime_root = Path(safe_config["runtime_root"])
    logger = configure_logging(runtime_root)
    ledger = Ledger(runtime_root / "jobs.sqlite3")
    replies = ReplyDispatcher(safe_config, ledger, None, logger)
    registry = workflow.load_registry(Path(safe_config["workflow_registry"]))
    processor = EventProcessor(safe_config, registry, ledger, replies, None, None, logger)
    event = read_json(event_file.resolve())
    result = processor.process(event)
    return {
        "ok": True,
        "result": result,
        "ledger": ledger.summary(),
        "recent_jobs": ledger.recent_jobs(5),
        "external_messages_sent": False,
        "local_apply_performed": False,
        "production_upload_performed": False,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Persistent Feishu event service for the governed Qingcheng and "
            "market-consultant temp-table workflow."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="Run the persistent lark-event consumer in the foreground.")
    run.add_argument("--config", type=Path, default=DEFAULT_CONFIG)

    validate = subparsers.add_parser("validate-config", help="Validate configuration without starting lark-event.")
    validate.add_argument("--config", type=Path, default=DEFAULT_CONFIG)

    status = subparsers.add_parser("status", help="Read service status and the recent job ledger.")
    status.add_argument("--config", type=Path, default=DEFAULT_CONFIG)

    initialize = subparsers.add_parser("init-config", help="Create a runtime config from the safe example.")
    initialize.add_argument("--output", type=Path, default=DEFAULT_CONFIG)
    initialize.add_argument("--force", action="store_true")

    offline = subparsers.add_parser(
        "process-event",
        help="Process one saved event in forced shadow mode without Lark replies or job execution.",
    )
    offline.add_argument("--config", type=Path, required=True)
    offline.add_argument("--event-file", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init-config":
            result = initialize_config(args.output, args.force)
        else:
            config = load_config(args.config)
            if args.command == "validate-config":
                registry = workflow.load_registry(Path(config["workflow_registry"]))
                validate_registered_sources(config, registry)
                result = {
                    "ok": True,
                    "config_path": config["config_path"],
                    "mode": config["mode"],
                    "chat_ids": config["chat_ids"],
                    "send_replies": config["send_replies"],
                    "reply_on_commands": config["reply_on_commands"],
                    "reply_on_unknown_commands": config["reply_on_unknown_commands"],
                    "reply_on_source_attachments": config["reply_on_source_attachments"],
                    "reply_progress_updates": config["reply_progress_updates"],
                    "allow_local_apply": config["allow_local_apply"],
                    "allow_production_upload": config["allow_production_upload"],
                    "registered_source_count": len(
                        {
                            sender_id
                            for family in registry["families"]
                            for sender_id in workflow.source_sender_ids(registry, family)
                            if sender_id
                        }
                    ),
                }
            elif args.command == "status":
                result = status_summary(config)
            elif args.command == "process-event":
                result = process_event_offline(config, args.event_file)
            elif args.command == "run":
                return GovernedTempTableEventService(config).run()
            else:
                raise ServiceError(f"Unsupported command: {args.command}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ServiceError, workflow.WorkflowError) as exc:
        print(
            json.dumps(
                {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
