"""Bounded, same-task result paging, delivery checks and verified local exports."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import time
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .gateway_auth import GatewayError
from .status_poller_api import _non_negative_int, _result_headers

PAGE_SIZE = 100


def digest(value):
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def complete_rows(read, task, cap, progress=None):
    """Prove EOF at or before the cap, and never return a prefix as a whole result."""
    rows, headers, initial_meta, total = [], None, None, None
    seen_pages = set()
    deadline = time.monotonic() + 120
    while len(rows) < cap:
        if time.monotonic() >= deadline:
            raise GatewayError("result_paging_timeout")
        pos = len(rows)
        size = min(PAGE_SIZE, cap - pos)
        data = read(task, pos, size)
        if not isinstance(data, dict) or data.get("runStatus") not in (None, 3, "3"):
            raise GatewayError("result_page_not_complete")
        for key in ("taskId", "task_id"):
            if key in data and str(data[key]) != str(task):
                raise GatewayError("task_identity_conflict")
        if "beginPos" in data and _non_negative_int(data["beginPos"]) != pos:
            raise GatewayError("result_offset_conflict")
        meta, batch = data.get("meta"), data.get("data")
        if not isinstance(meta, list) or not isinstance(batch, list) or len(batch) > size:
            raise GatewayError("result_page_shape_invalid")
        if progress is not None:
            progress["pages_read"] += 1
            progress["rows_read"] += len(batch)
        names = _result_headers(meta, [])
        if not names or len(names) != len(meta) or len(set(names)) != len(names):
            raise GatewayError("result_columns_invalid")
        if headers is None:
            headers, initial_meta = names, meta
        elif meta != initial_meta:
            raise GatewayError("result_schema_changed")
        counts = [_non_negative_int(data[k]) for k in ("records", "total", "totalCount", "rowCount", "count", "totalNum")
                  if data.get(k) is not None]
        if None in counts or len(set(counts)) > 1 or (counts and total is not None and counts[0] != total):
            raise GatewayError("result_count_conflict")
        if counts:
            total = counts[0]
        if total is not None and total > cap:
            raise GatewayError("result_row_cap_exceeded")
        for row in batch:
            if isinstance(row, dict) and set(row) == set(names):
                row = [row[k] for k in names]
            if not isinstance(row, list) or len(row) != len(names):
                raise GatewayError("result_row_width_invalid")
            rows.append(row)
        page_hash = digest(batch)
        if batch and pos and page_hash in seen_pages and "beginPos" not in data:
            raise GatewayError("repeated_page_without_offset_evidence")
        seen_pages.add(page_hash)
        more = data.get("hasMore")
        if more is not None and type(more) is not bool:
            raise GatewayError("result_count_conflict")
        if total is not None:
            if len(rows) > total or (more is not None and more != (len(rows) < total)):
                raise GatewayError("result_count_conflict")
            if len(rows) == total:
                return headers, rows
        if more is False:
            return headers, rows
        if not batch or (more is None and total is None):
            raise GatewayError("result_end_unverified")
    raise GatewayError("result_row_cap_exceeded")


def normalized(value, kind):
    if value is None:
        return None
    if kind == "any":
        return value
    if kind == "text" and isinstance(value, str):
        return value
    if kind in {"number", "integer"} and type(value) in {int, float, str}:
        number = Decimal(str(value))
        if number.is_finite() and (kind != "integer" or number == number.to_integral_value()):
            text = format(number, "f")
            return ("0" if number == 0 else text.rstrip("0").rstrip(".") if "." in text else text)
    if kind == "boolean" and str(value).lower() in {"true", "false"}:
        return str(value).lower()
    if kind == "date" and isinstance(value, str):
        return date.fromisoformat(value).isoformat()
    if kind == "timestamp" and isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
    raise ValueError("unexpected result type")


def check_rows(headers, rows, requirement):
    declared = requirement["columns"]
    if any(name not in headers for name in declared) or len(headers) != len(set(headers)):
        raise GatewayError("required_result_columns_mismatch")
    if requirement["single_row"] and len(rows) != 1:
        raise GatewayError("result_scalar_grain_mismatch")
    keys = [headers.index(k) for k in requirement["grain_keys"]]
    types = [declared.get(name, "any") for name in headers]
    seen, canonical_rows = set(), []
    for row in rows:
        try:
            values = [normalized(v, kind) for v, kind in zip(row, types, strict=True)]
        except (TypeError, ValueError, InvalidOperation, OverflowError):
            raise GatewayError("result_type_mismatch") from None
        if keys:
            key = digest([values[k] for k in keys])
            if key in seen:
                raise GatewayError("result_grain_not_unique")
            seen.add(key)
        canonical_rows.append(digest(values))
    return digest([headers, sorted(canonical_rows)])


def export_rows(directory, fmt, headers, rows, columns):
    target = Path(directory) / ("result." + fmt)
    stage = target.with_name("." + uuid.uuid4().hex + "." + fmt)
    records = [headers, *rows]
    try:
        if fmt == "csv":
            with stage.open("x", newline="", encoding="utf-8-sig") as out:
                csv.writer(out).writerows(records)
            with stage.open(newline="", encoding="utf-8-sig") as src:
                actual = list(csv.reader(src))
            expected = [["" if cell is None else str(cell) for cell in row] for row in records]
        else:
            from openpyxl import Workbook, load_workbook
            book = Workbook()
            expected = []
            for i, row in enumerate(records, 1):
                saved = []
                for j, value in enumerate(row, 1):
                    if i > 1 and columns.get(headers[j-1]) in {"number", "integer"} and isinstance(value, str):
                        numeric = Decimal(value)
                        if len(numeric.as_tuple().digits) <= 15 and abs(numeric.adjusted()) < 300:
                            candidate = int(numeric) if numeric == numeric.to_integral_value() else float(numeric)
                            if Decimal(str(candidate)) == numeric:
                                value = candidate
                    if type(value) is int and abs(value) >= 10**15:
                        value = str(value)
                    if isinstance(value, float) and not math.isfinite(value):
                        raise GatewayError("invalid_numeric_file_value")
                    cell = book.active.cell(i, j, value)
                    if isinstance(value, str):
                        cell.data_type = "s"
                    saved.append(value if value != "" else None)
                expected.append(saved)
            book.save(stage)
            book.close()
            check = load_workbook(stage, read_only=True, data_only=False)
            try:
                actual = [list(row) for row in check.active.values]
            finally:
                check.close()
        if actual != expected:
            raise GatewayError("file_readback_mismatch")
        os.replace(stage, target)
        return str(target)
    finally:
        stage.unlink(missing_ok=True)


def deliver(summary, read, requirement, row_cap, allow_download, download):
    if not requirement:
        return
    purpose = requirement["purpose"]
    summary.delivery = {"purpose": purpose, "status": "preview_only" if purpose == "preview" else "blocked"}
    if not summary.ok:
        summary.delivery.update(status="blocked", reason=summary.error_category or summary.result_state or summary.status)
        return
    if purpose == "preview":
        visible = summary.result_preview or {}
        try:
            check_rows(visible.get("headers", []), visible.get("rows", []), requirement)
        except GatewayError as exc:
            summary.delivery["warning"] = exc.code
        return
    try:
        if purpose == "file" and not (allow_download and download):
            raise GatewayError("file_output_not_authorized")
        summary.delivery.update(pages_read=0, rows_read=0)
        headers, rows = complete_rows(read, summary.query_id, min(1000, row_cap, requirement["max_rows"]), summary.delivery)
        preview = summary.result_preview or {}
        if preview.get("headers") and preview["headers"] != headers:
            raise GatewayError("preview_and_full_schema_conflict")
        reported = (summary.result_evidence or {}).get("total_rows")
        if reported is not None and reported != len(rows):
            raise GatewayError("preview_and_full_total_conflict")
        comparison = check_rows(headers, rows, requirement)
        if purpose == "file":
            summary.download_path = export_rows(summary.artifacts_dir, requirement["format"], headers, rows, requirement["columns"])
        else:
            summary.result_rows = {"headers": headers, "rows": rows, "complete": True}
        summary.delivery.update(status="ready", row_count=len(rows), complete=True, columns=headers,
                                rows_sha256=digest([headers, rows]), comparison_sha256=comparison)
    except (GatewayError, OSError, ValueError, TypeError, OverflowError) as exc:
        code = exc.code if isinstance(exc, GatewayError) else "result_delivery_failed"
        summary.delivery.update(status="blocked", complete=False, reason=code,
                                truncated=True if code == "result_row_cap_exceeded" else None)
        summary.ok, summary.error_category, summary.message = False, code, "Query result delivery blocked: " + code


def web_reader(page):
    from .status_poller_api import RESULT_API

    def read(task, offset, size):
        try:
            from _shared.push_request_pacing import before_request, signal_cooldown
            before_request("POST result/list")
            response = page.context.request.post(RESULT_API, data={"id": task, "beginPos": offset, "pageSize": size},
                                                 max_redirects=0, timeout=30_000)
            signal_cooldown(response.status)
            payload = response.json() if response.ok else None
        except Exception:
            raise GatewayError("result_page_unavailable") from None
        if not isinstance(payload, dict) or payload.get("errorCode") not in (0, None) or payload.get("status") not in ("success", None) or payload.get("error"):
            raise GatewayError("result_page_unavailable")
        return payload.get("data")
    return read
