"""Qingcheng local consumer. Slice only the registered scope from an intact period."""
from collections import Counter
from datetime import timedelta
import json

import fetch_qingcheng_process_source as process
import export_conversion_refresh as conversion
from lark_delivery.common.base_snapshot import completion_marker, snapshot, require_fields
from lark_delivery.common.push_policy import current
from qingcheng_schedule import delivery_deadline


def begin(slot, output, cfg):
    calendar = cfg.get("business_calendar", {})
    if "deadline_minute" not in calendar and "retry_window_minutes" not in calendar:
        calendar = dict(calendar, retry_window_minutes=50)
    budget = current()
    budget.bind(slot, delivery_deadline(slot, calendar), output)
    budget.cache["config"] = cfg


def _period_rows(period, source):
    budget = current()
    cfg = budget.cache["config"]
    markers = cfg.get("source", {}).get("completion_marker", cfg.get("completion_marker"))
    if isinstance(markers, dict) and "source_key" not in markers and markers.get("enabled") is not False:
        if not markers or set(markers) - {"process", "conversion"}:
            raise ValueError("Unknown completion marker role")
        markers = markers.get("process" if source is process else "conversion")
    key = "qingcheng.process" if source is process else "qingcheng.transformation"
    markers = completion_marker(key, markers)
    if isinstance(markers, dict) and markers.get("enabled") is False:
        markers = None
    cached = ("period", source.TABLE_ID, period, json.dumps(markers, sort_keys=True))
    if cached in budget.cache:
        return budget.cache[cached]
    coords = dict(base_token=source.BASE_TOKEN, table_id=source.TABLE_ID)
    rows, audit = snapshot("qingcheng", coords, "user", period, at=budget.slot,
                           max_age=timedelta(minutes=cfg.get("freshness_max_age_minutes", 240)),
                           marker=markers, key_field="记录键")
    require_fields(rows, ("一级渠道", "渠道"))
    if any(not isinstance(row[name], str) or not row[name].strip()
           for row in rows for name in ("一级渠道", "渠道")):
        raise ValueError("Invalid Qingcheng channel")
    budget.cache[cached] = (rows, audit)
    return rows, audit


def process_audit(period):
    rows, audit = _period_rows(period, process)
    counts = Counter(row["渠道"] for row in rows)
    primary = {}
    for row in rows:
        primary.setdefault(row["一级渠道"], Counter())[row["渠道"]] += 1
    return dict(mode="base_first", snapshot=audit["snapshot"], base_revision=audit["rev"],
                base_pages=audit["pages"], raw_channel_counts=dict(counts),
                period_row_count=len(rows), primary_secondary_counts=primary,
                expected_counts={key: sum(primary.get(process.PRIMARY[key], {}).get(name, 0) for name in names)
                                 for key, names in (("public_pool", process.PUBLIC_POOL_CHANNELS),
                                                    ("private", process.PRIVATE_CHANNELS),
                                                    ("douyin_dm", ("抖音私信",)))})


def _write(source, channel, period, output, rows, audit, **extra):
    manifest = dict(manifest_version="v1", format="ndjson", base_token=source.BASE_TOKEN,
                    table_id=source.TABLE_ID, rev=audit["rev"], records_count=len(rows),
                    page_count=audit["pages"], has_more=False, channel=channel, period=period,
                    snapshot=audit["snapshot"], **extra)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    output.with_suffix(".manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return manifest


def _pool(rows):
    if any(row["渠道"] not in process.MERGED_POOL_CHANNELS for row in rows):
        raise ValueError("Unreviewed public pool secondary channel")
    return [row for row in rows if row["渠道"] in process.PUBLIC_POOL_CHANNELS]


def process_slice(channel, period, output, *, secondary_channel=None, excluded_secondary_channels=(),
                  allow_empty_pool=False, allow_empty=False):
    rows, audit = _period_rows(period, process)
    primary = process.LOCAL_PRIMARY_CHANNELS if channel == "partner_local" else (process.PRIMARY[channel],)
    rows = [row for row in rows if row["一级渠道"] in primary]
    if channel in ("public_pool", "special_public_pool"):
        rows = _pool(rows)
    elif channel == "private":
        rows = [row for row in rows if row["渠道"] in process.PRIVATE_CHANNELS]
    elif channel == "sec_order_reuse":
        if secondary_channel is not None and secondary_channel not in process.SEC_REPORT_SECONDARY_CHANNELS:
            raise ValueError("Invalid SEC secondary channel")
        if excluded_secondary_channels and (secondary_channel or
                                           tuple(excluded_secondary_channels) != process.SEC_POOL_EXCLUDED_CHANNELS):
            raise ValueError("Invalid SEC exclusions")
        rows = [row for row in rows if row["渠道"] not in excluded_secondary_channels
                and (not secondary_channel or row["渠道"] == secondary_channel)]
    else:
        name = {"douyin_dm": "抖音私信", "sec_public": "公域学霸", "internal_books": "内部图书",
                **process.LIVE_CHANNELS}.get(channel)
        if name:
            rows = [row for row in rows if row["渠道"] == name]
    extra = {}
    if not rows:
        if channel == "public_pool" and allow_empty_pool:
            extra.update(empty_scope_verified=True, status="skipped_no_source_rows")
        elif allow_empty and channel in {"partner_books", *process.LIVE_CHANNELS}:
            extra.update(empty_scope_verified=True)
        else:
            raise ValueError("Unexpected empty process slice")
    return _write(process, channel, period, output, rows, audit, **extra)


def conversion_slice(channel, period, output):
    rows, audit = _period_rows(period, conversion)
    spec = conversion.FILTERS[channel]
    match = any if spec["logic"] == "or" else all
    selected = [row for row in rows if match(row[field] == value for field, op, value in spec["conditions"])]
    if channel == "public_pool":
        selected = _pool(selected)
    return _write(conversion, channel, period, output, selected, audit)
