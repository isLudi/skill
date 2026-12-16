"""Slot-local evidence of a confirmed empty scope, separate from send receipts."""
from datetime import datetime
import json
from pathlib import Path

from lark_delivery.common import resend

EMPTY = frozenset({"skipped_no_source_rows", "skipped_no_eligible_rows"})
CLEAN = EMPTY | {"sent_verified", resend.UNVERIFIABLE, "skipped_schedule_disabled"}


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
