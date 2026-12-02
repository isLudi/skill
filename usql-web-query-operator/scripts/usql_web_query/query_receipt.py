"""Durable single-submission ledger. A portable receipt never supplies a remote task ID."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError

LEDGER_PATH = RUNTIME_DIR / "query-receipts" / "attempts.sqlite3"


def runtime_output(path):
    resolved = Path(path).resolve()
    if resolved.is_relative_to(Path(__file__).resolve().parents[3]):
        raise UsageError("Query artifacts and prepared SQL belong outside the Skills repository.")
    return resolved


@contextmanager
def ledger():
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(LEDGER_PATH, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS attempts
                   (trace TEXT PRIMARY KEY, binding TEXT NOT NULL, phase TEXT NOT NULL, task TEXT)""")
        yield db


@contextmanager
def operation_lock(key):
    """The OS releases the SQLite lock when a process dies."""
    directory = LEDGER_PATH.parent / "locks"
    directory.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha256(key.encode("utf-8")).hexdigest()
    with closing(sqlite3.connect(directory / (name + ".sqlite3"), timeout=0)) as db:
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise UsageError("This query operation is already active.") from None
        yield


@contextmanager
def trace_guard(path):
    if path is None:
        yield
        return
    with operation_lock("trace:" + os.path.normcase(str(path.resolve()))):
        if path.is_file():
            try:
                trace_id = json.loads(path.read_text(encoding="utf-8"))["trace_id"]
            except (ValueError, KeyError, TypeError):
                raise UsageError("Invalid original QueryTrace.") from None
            with ledger() as db:
                if db.execute("SELECT 1 FROM attempts WHERE trace=?", (trace_id,)).fetchone():
                    raise UsageError("Trace already used for a submission. Resume its original receipt.")
        yield


def reserve(artifacts_dir, trace, trace_path, actor, transport, engine, label, policy_hash, contract):
    binding = {
        "trace": trace["trace_id"], "trace_path": str(trace_path.resolve()), "domain": trace["domain"],
        "sql_sha256": trace["references"]["sql_sha256"], "policy_sha256": policy_hash,
        "plan_sha256": contract.source_sha256 if contract else None,
        "plan_id": contract.plan_id if contract else None, "columns": list(contract.expected_columns) if contract else [],
        "output": contract.output if contract else None,
        "row_cap": contract.execution_policy["max_direct_download_rows"] if contract else 1000,
        "allow_download": contract.allow_download if contract else False,
        "actor": actor, "transport": transport, "engine": engine, "label": label,
    }
    raw = json.dumps(binding, ensure_ascii=True, sort_keys=True)
    try:
        with ledger() as db:
            db.execute("INSERT INTO attempts VALUES (?, ?, 'submission_unknown', NULL)", (binding["trace"], raw))
    except sqlite3.IntegrityError:
        raise UsageError("This trace already reserved a submission. Use its original receipt.") from None
    locator = {"artifact_type": "query_receipt", "version": 1, "trace_id": binding["trace"],
               "binding_sha256": hashlib.sha256(raw.encode()).hexdigest()}
    path = artifacts_dir / "query_receipt.json"
    with path.open("x", encoding="utf-8") as out:
        json.dump(locator, out, indent=2)
    return path


def acknowledge(trace_id, task_id):
    if not task_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", str(task_id)):
        raise UsageError("Task identity could not be bound to the receipt.")
    with ledger() as db:
        changed = db.execute("UPDATE attempts SET phase='accepted', task=? WHERE trace=? AND phase='submission_unknown'",
                             (str(task_id), trace_id)).rowcount
        if changed != 1:
            raise UsageError("Query receipt transition refused.")


def reject(trace_id):
    with ledger() as db:
        db.execute("UPDATE attempts SET phase='rejected' WHERE trace=? AND phase='submission_unknown'", (trace_id,))


def read_receipt(path: Path):
    try:
        locator = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(locator, dict) or locator.get("artifact_type") != "query_receipt" or locator.get("version") != 1:
            raise ValueError
        if set(locator) != {"artifact_type", "version", "trace_id", "binding_sha256"}:
            raise ValueError
        if not isinstance(locator["trace_id"], str) or not re.fullmatch("trace_[0-9a-f]{32}", locator["trace_id"]):
            raise ValueError
        with ledger() as db:
            row = db.execute("SELECT binding, phase, task FROM attempts WHERE trace=?", (locator["trace_id"],)).fetchone()
        if not row or hashlib.sha256(row[0].encode()).hexdigest() != locator["binding_sha256"]:
            raise ValueError
    except (KeyError, OSError, TypeError, ValueError, sqlite3.InterfaceError):
        raise UsageError("Unrecognized receipt or local ledger binding mismatch.") from None
    if row[1] == "rejected":
        raise UsageError("The platform rejected this submission; no task was accepted.")
    if row[1] != "accepted" or not row[2]:
        raise UsageError("submission_unknown: no verified task to resume. No SQL was resubmitted.")
    return json.loads(row[0]), row[2]
