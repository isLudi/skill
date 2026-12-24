"""Slot-local evidence of a confirmed empty scope, separate from send receipts."""
from datetime import datetime
import json
from pathlib import Path

from functools import wraps
from lark_delivery.common import resend
from lark_delivery.common.push_errors import permanent_error
from lark_delivery.common.push_policy import current
from lark_delivery.common.retry import is_transport

EMPTY = frozenset({"skipped_no_source_rows", "skipped_no_eligible_rows"})
CLEAN = EMPTY | {"sent_verified", resend.UNVERIFIABLE, "skipped_schedule_disabled"}


def record_failures(run):
    """Persist only definitive per-report failures. A send receipt always wins."""
    @wraps(run)
    def wrapped(*args, **kwargs):
        result = run(*args, **kwargs)
        budget = current()
        if budget and budget.file:
            for channel, item in (result.get("reports") or result.get("channels", {})).items():
                for level, outcome in item.get("groups", {"": item}).items():
                    status = outcome.get("status", "")
                    error = str(outcome.get("error", ""))
                    if not status.startswith("blocked") or is_transport(RuntimeError(error)):
                        continue
                    category = permanent_error(error)
                    if category or status in {"blocked_config", "blocked_prepare", "blocked_source"}:
                        key = "report:" + (Path(channel) / level).as_posix()
                        budget.failed[key] = category or status
            if budget.failed:
                budget.persist()
        return result
    return wrapped


def settled_receipt(path: Path) -> dict | None:
    if not path.exists():
        return None
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved.get("status") in {"sent_verified", resend.UNVERIFIABLE} and saved.get("message_id"):
        return {"status": saved["status"], "message_id": saved["message_id"], "receipt": str(path)}
    return None


def read_skip(folder: Path, period: str, slot: datetime, key: str, receipt: Path | None = None) -> dict | None:
    # An uncertain send must keep its original resend/readback path.
    if (receipt or folder / "send_receipt.json").exists():
        return None
    budget = current()
    if budget and budget.file and budget.slot == slot and folder.is_relative_to(budget.file.parent):
        failure = budget.failed.get("report:" + folder.relative_to(budget.file.parent).as_posix())
        if failure:
            return {"status": "blocked_terminal", "error": failure}
    path = folder / "terminal_status.json"
    if not path.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    if (isinstance(record, dict) and isinstance(record.get("status"), str)
            and record["status"] in EMPTY
            and (record.get("period"), record.get("slot"), record.get("key")) == (period, slot.isoformat(), key)):
        return {"status": record["status"]}
    return None


def save_skip(folder: Path, period: str, slot: datetime | None, key: str, status: str,
              receipt: Path | None = None) -> dict:
    if status not in EMPTY:
        raise ValueError("Only a confirmed empty report can be cached")
    if slot is not None:
        if (receipt or folder / "send_receipt.json").exists():
            # Keep this round's audited result without suppressing the next receipt check.
            prior = json.loads((receipt or folder / "send_receipt.json").read_text(encoding="utf-8"))
            if prior.get("message_id") or (prior.get("response") or {}).get("message_id"):
                raise ValueError("Existing send attempt requires receipt reconciliation")
            return {"status": status}
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "terminal_status.json"
        temporary = path.with_suffix(".json.tmp")
        record = {"period": period, "slot": slot.isoformat(), "key": key, "status": status}
        temporary.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(path)
    return {"status": status}
