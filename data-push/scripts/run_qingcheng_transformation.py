"""Prepare and deliver Qingcheng transformation group reports (five channels).

Scheduled runner for the conversion (transformation) push, mirroring
run_qingcheng_process.py: window-checked slots, per-period source exports,
per-group send isolation, idempotency keys and readback verification. Every
window pushes once (2026-10-02 always-send policy); groups with no conversion
output carry the fallback flag line instead, and the dept level never carries
reminder lines. From 2026-10-08, standard supervisor/consultant reports run
Fri..Mon at 13:52/17:52/21:52; the independent dept audience runs once at
13:50 on those days. Both audiences use this script with separate state.

Config: config/departments/qingcheng/transformation_batch.json (schedule base,
operator record IDs) + transformation_preview.json (delivery, channel matches,
profiles). The send step delegates to send_qingcheng_transformation.py.
"""

from __future__ import annotations

import argparse
from qingcheng_terminal import CLEAN, EMPTY, read_skip, save_skip
from contextlib import contextmanager
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fetch_qingcheng_process_source import fetch, probe_revision, prune_old_slot_dirs, shared_fetch
from export_conversion_refresh import FILTERS, BASE_TOKEN, TABLE_ID, export_conversion, shared_export_conversion
from preview_qingcheng_transformation import build
from qingcheng_schedule import delivery_deadline, resolve_slot
from lark_delivery.common import push_log, resend
from lark_delivery.common.retry import retry_transport
from lark_delivery.common.runtime import CREATE_NO_WINDOW, ensure_console_streams, run_lark
from lark_delivery.integrations.producer_bindings import load_binding
from lark_delivery.integrations.push_executions import candidates, first_complete
from lark_delivery.integrations.qingcheng_upstream import read_stage_log, qingcheng_evidence
from run_qingcheng_process import PROCESS_TASK_KEY, _operator_read, process_binding
import qingcheng_internal_books as internal_books


SKILL = Path(__file__).resolve().parents[1]
WORKSPACE = SKILL.parents[1]
CONFIG_DIR = SKILL / "config/departments/qingcheng"
BATCH_CONFIG = CONFIG_DIR / "transformation_batch.json"
CONVERSION_TASK_KEY = "qingcheng.transformation"
STATE = WORKSPACE / "runtime/qingcheng-transformation-batch"
# 2026-10-02 学部级并入调度：四渠道（公海/私域/抖音私信/图书）dept 维度发
# ⏰渠道专项讨论（同群）；本地化无 dept 申请，_channel_levels 按 profiles 自动跳过。
# 2026-10-08：学部独立 13:50 调度；普通主管/顾问保留两分钟错峰。
LEVELS = ("supervisor", "consultant", "dept")
CHANNEL_IDS = ["public_pool", "private", "douyin_dm", "partner_books", "partner_local", "partner_shandong_live", "partner_jiangsu_live", "internal_books"]
SEND_SCRIPT = SKILL / "scripts/send_qingcheng_transformation.py"

# 2026-11-26 图书渠道退出调度；其他渠道及两个 audience 的日历保持原样。
EXPECTED_SCHEDULED = {"public_pool": True, "private": True, "douyin_dm": True,
                      "partner_books": False, "partner_local": True, "partner_shandong_live": False, "partner_jiangsu_live": True}

# “无转化产出”判定字段：任一非 0 即视为有转化产出。2026-10-02 起仅用于
# 诊断记录（conversion_has_output），不再触发跳过——所有窗口恒推送。
ZERO_FIELDS = ("收款", "退费", "当期收款", "成交人头", "报科数")


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


@contextmanager
def _single_instance(audience: str = "standard"):
    if os.name != "nt":
        raise RuntimeError("The scheduled Qingcheng sender requires Windows")
    import msvcrt

    STATE.mkdir(parents=True, exist_ok=True)
    lock_name = "scheduled_dept.lock" if audience == "dept" else "scheduled.lock"
    with (STATE / lock_name).open("a+b") as handle:
        handle.seek(0)
        if not handle.read(1):
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another Qingcheng transformation batch is already running") from exc
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _batch() -> dict:
    batch = json.loads(BATCH_CONFIG.read_text(encoding="utf-8"))
    calendar = batch["business_calendar"]
    if (batch["schema_version"], batch["domain"], batch["report_type"]) != (1, "qingcheng", "transformation"):
        raise ValueError("Unexpected Qingcheng transformation batch scope")
    if [item["id"] for item in batch["channels"]] not in (CHANNEL_IDS,CHANNEL_IDS[:-1]):
        raise ValueError("All Qingcheng transformation channels must be explicit")
    for item in batch["channels"]:
        if item["id"] == "internal_books":
            if not isinstance(item.get("scheduled"),bool):
                raise ValueError("Internal-books scheduled state is missing")
            continue
        if item.get("scheduled") is not EXPECTED_SCHEDULED[item["id"]]:
            raise ValueError(f"Transformation schedule flag differs for {item['id']}")
    if (calendar["result_weekdays"], calendar["minute"], calendar["retry_window_minutes"],
            calendar["timezone"]) != ([4, 5, 6, 0], 52, 53, "Asia/Shanghai"):
        raise ValueError("Transformation batch calendar differs from the reviewed slots")
    hours = calendar["hours_by_weekday"]
    if (hours.get("4"), hours.get("5"), hours.get("6"), hours.get("0")) != (
            [13, 17, 21], [13, 17, 21], [13, 17, 21], [13, 17, 21]):
        raise ValueError("Transformation per-weekday hours differ from the reviewed slots")
    dept = batch["dept_schedule"]
    dept_cal = dept["business_calendar"]
    if (dept["status"], dept["schedule_enabled"], dept["windows_task_name"],
            dept_cal["result_weekdays"], dept_cal["hours_by_weekday"], dept_cal["minute"],
            dept_cal["retry_window_minutes"], dept_cal["timezone"]) != (
            "active", True, "Codex-Lark-Qingcheng-Special-Transformation-GroupPush",
            [4, 5, 6, 0], {str(day): [13] for day in (4, 5, 6, 0)}, 50, 53, "Asia/Shanghai"):
        raise ValueError("Transformation dept schedule differs from the reviewed slots")
    if (batch["retry_interval_minutes"], batch["windows_task_name"], batch["freshness_max_age_minutes"],
            batch["no_data_policy"]) != (2, "Codex-Lark-Qingcheng-Transformation-GroupPush", 1560,
                                         "always_send_with_fallback_flag"):
        raise ValueError("Transformation task pin or policy differs")
    references = batch["upstream"]
    if references != {"process_task_key": PROCESS_TASK_KEY, "conversion_task_key": CONVERSION_TASK_KEY}:
        raise ValueError("Transformation upstream producer references differ")
    process = process_binding({"task_key": references["process_task_key"]})
    conversion = load_binding(references["conversion_task_key"], expected_domain="qingcheng",
                              config_root=SKILL / "config")
    if (process["table_id"], conversion.get("table_id"), conversion.get("audit_mode")) != (
            batch["source"]["process_table_id"], TABLE_ID, "none") or TABLE_ID != batch["source"]["conversion_table_id"]:
        raise ValueError("Transformation producer Base tables or audit contract differ")
    batch["upstream_bindings"] = {"process": process, "conversion": conversion}
    return batch


def _period(day: date) -> str:
    """期次=自然周周五期次：周五推当天期次，周六/周日/次周周一回溯到本周五。"""
    offsets = {4: 0, 5: -1, 6: -2, 0: -3}
    if day.weekday() not in offsets:
        raise ValueError("Transformation slots run Fri..Sun and the next Monday only")
    return (day + timedelta(days=offsets[day.weekday()])).strftime("%Y%m%d") + "期"


def _conversion_upstream_ready(batch: dict) -> int:
    """Do not treat a producer's temporary empty replacement window as no data."""
    upstream = batch["upstream_bindings"]["conversion"]
    response = _operator_read(upstream, "list-execution-history", "--limit", "50")
    history = json.loads((Path(response["artifact_dir"]) / "history.json").read_text(encoding="utf-8"))
    begun = [row for row in history["executions"] if row.get("startTime") or row.get("dispatchTime")]

    def verify(row):
        response = _operator_read(upstream, "fetch-execution-log", "--exec-id", str(row["id"]))
        log = read_stage_log(Path(response["artifact_dir"]), upstream, row, (upstream["task_name"],))
        audit = qingcheng_evidence(log, "qingcheng.transformation", upstream["table_id"])
        if audit["field_count"] != upstream["audit_field_count"]:
            raise ValueError("Conversion stage field count differs from the published binding")
        return int(row["id"])

    return first_complete(candidates(begun, upstream), verify)


def _slot(now: datetime, batch: dict, audience: str = "standard") -> datetime:
    if audience not in ("standard", "dept"):
        raise ValueError("Production audience must be standard or dept")
    calendar = (batch["dept_schedule"] if audience == "dept" else batch)["business_calendar"]
    return resolve_slot(now, weekdays=calendar["result_weekdays"],
                        hours=calendar["hours_by_weekday"].get(str(now.weekday()), []),
                        minute=calendar["minute"], retry_minutes=batch["retry_interval_minutes"],
                        window_minutes=calendar["retry_window_minutes"],
                        error="Outside the authorized Qingcheng transformation window")


def _key(channel: str, level: str, chat_id: str, period: str, slot: datetime) -> str:
    parts = ["qingcheng", "local", channel, chat_id, period, "transformation", slot.isoformat()]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
    return f"qtr_{channel[:2]}_{level[:3]}_{slot:%Y%m%d%H%M}_{digest}"


def _fresh(review: dict, period: str, slot: datetime, batch: dict) -> None:
    if review["period"] != period:
        raise ValueError("Raw Base period differs from the business Friday")
    found = False
    for name in ("process_snapshot", "conversion_snapshot"):
        value = review.get(name)
        if value:
            parsed = datetime.strptime(value, "%Y%m%d %H:%M").replace(tzinfo=ZoneInfo("Asia/Shanghai"))
            found = True
            age = (slot - parsed).total_seconds() / 60
            if age < 0 or age > batch["freshness_max_age_minutes"]:
                raise ValueError(f"Raw Base {name} is outside the freshness window")
    if not found:
        raise ValueError("Review carries no source snapshot")


def _conversion_output(rows: list[dict]) -> bool:
    """2026-10-02 always-send policy: kept for diagnostics/receipts only.

    The batch no longer skips groups without conversion output; every window
    sends once and a no-data group carries the fallback flag line instead.
    """
    return any(any(float(row.get(field) or 0) != 0 for field in ZERO_FIELDS) for row in rows)


def _probe_conversion_rev(channel: str, probe_file: Path) -> int:
    spec = FILTERS[channel]
    filtered = json.dumps(spec, ensure_ascii=True)
    run_lark(["base", "+record-list", "--base-token", BASE_TOKEN, "--table-id", TABLE_ID,
              "--filter-json", filtered, "--offset", "0", "--limit", "1", "--format", "ndjson",
              "--output", str(probe_file), "--as", "user", "--overwrite"], cwd=WORKSPACE, timeout=240)
    manifest = json.loads(probe_file.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    rev = manifest.get("rev")
    if not isinstance(rev, int):
        raise ValueError("Conversion probe returned no revision")
    return rev


def _receipt_state(receipt: Path) -> tuple[str, str]:
    if not receipt.exists():
        return resend.RESEND, ""
    saved = json.loads(receipt.read_text(encoding="utf-8"))
    message_id = str((saved.get("response") or {}).get("message_id") or saved.get("message_id") or "")
    if saved.get("status"):
        saved_status = saved["status"]
    else:
        saved_status = "sent_verified" if (saved.get("readback") or {}).get("verified") is True else "sent_unverified"
    if saved_status == resend.UNVERIFIABLE and message_id:
        return resend.UNVERIFIABLE, message_id
    return resend.decide(saved_status, message_id), message_id


def _config_chat_id(channel: str, level: str) -> str:
    config = json.loads((CONFIG_DIR / "transformation_preview.json").read_text(encoding="utf-8"))
    entry = next(item for item in config["channels"] if item["id"] == channel)
    return entry["profiles"][level]["target_chat_id"]


def _channel_levels(channel: str, audience: str = "all") -> tuple[str, ...]:
    """Levels configured for one channel (图书 has no supervisor request)."""
    if channel == "internal_books":
        return () if audience == "dept" else ("consultant",)
    config = json.loads((CONFIG_DIR / "transformation_preview.json").read_text(encoding="utf-8"))
    entry = next(item for item in config["channels"] if item["id"] == channel)
    return tuple(slug for slug in LEVELS if slug in entry["profiles"]
                 and (audience == "all" or (slug == "dept") == (audience == "dept")))


def _send_group(channel: str, level: str, review_dir: Path, key: str,
                deadline: datetime | None = None, source_versions: dict | None = None) -> dict:
    receipt = review_dir / f"{level}_transformation_send_{key}.json"
    verdict, message_id = _receipt_state(receipt)
    if verdict in (resend.DONE, resend.UNVERIFIABLE):
        return {"status": "sent_verified" if verdict == resend.DONE else verdict,
                "message_id": message_id, "receipt": str(receipt)}
    mode = "--reverify-only" if verdict == resend.REVERIFY else "--send"
    # 2026-10-02 always-send policy: the scheduled path is pre-authorized to send
    # fallback-only messages (no-data groups carry the flag line instead of being
    # skipped). Manual sends still require the explicit --allow-fallback flag.
    command = [sys.executable, str(SEND_SCRIPT), "--channel", channel, "--level", level,
               "--review-dir", str(review_dir), "--idempotency-key", key,
               "--allow-fallback", mode]
    if mode == "--send" and deadline is not None:
        command.extend(["--delivery-deadline", deadline.isoformat()])
        if source_versions is not None:
            command.extend(["--expected-process-rev", str(source_versions["process_rev"]),
                            "--expected-conversion-rev", str(source_versions["conversion_rev"])])
    result = subprocess.run(command, cwd=WORKSPACE, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=1200, creationflags=CREATE_NO_WINDOW)
    if result.returncode:
        return {"status": "blocked_or_uncertain", "error": (result.stderr or result.stdout)[-1200:].strip(),
                "receipt": str(receipt) if receipt.exists() else None}
    response = json.loads(result.stdout)
    if response.get("readback", {}).get("verified") is not True:
        return {"status": "readback_failed", "receipt": str(receipt)}
    return {"status": "sent_verified", "message_id": response["readback"]["message_id"], "receipt": str(receipt)}


def _index(output: Path, batch_result: dict) -> None:
    cards = []
    for channel, item in batch_result["channels"].items():
        review = item.get("review") or {}
        for slug, level_result in (review.get("results", {}).get(channel, {}).get("levels") or {}).items():
            cards.append(
                f"<section><h2>{html.escape(channel)} · {html.escape(level_result['level'])}"
                f"<span style='font-size:14px;color:#5a6c85'> {html.escape(str(level_result['rows']))} 行</span></h2>"
                f"<img src='{channel}/{level_result['png']}' alt='转化图片'>"
                f"<pre>{html.escape(level_result['message'])}</pre></section>")
    page = ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>青橙转化数据批次预览</title>"
            "<style>body{font:16px 'Microsoft YaHei',sans-serif;background:#eef3fb;color:#20314c;padding:24px}"
            "main{max-width:1800px;margin:auto}section{background:white;margin:22px 0;padding:20px;border-radius:12px}"
            "img{max-width:100%;border:1px solid #c3cfe2}pre{white-space:pre-wrap;background:#f2f6fd;padding:14px}</style>"
            f"<main><h1>青橙渠道（公海/私域/抖音私信/图书/本地化/内部图书）· 转化数据批次</h1><p>{html.escape(batch_result['period'])}</p>"
            + "".join(cards) + "</main></html>")
    (output / "index.html").write_text(page, encoding="utf-8")


def _deliver_groups(batch: dict, batch_result: dict, output: Path, slot: datetime) -> None:
    period = batch_result["period"]
    result_path = output / "batch.json"
    for entry in batch["channels"]:
        channel = entry["id"]
        item = batch_result["channels"].get(channel)
        if item is None:
            continue
        review_dir = output / channel
        for level in item["groups"]:
            group = item["groups"][level]
            if group["status"] not in ("prepared", resend.REVERIFY, resend.RESEND):
                continue
            try:
                if channel == "internal_books":
                    outcome = internal_books.deliver(item["review"],review_dir,slot)
                    item["groups"][level] = outcome
                    _write_json(result_path,batch_result)
                    continue
                version = None
                if group["status"] != resend.REVERIFY:
                    probe_file = review_dir / f"probe_{level}_process.ndjson"
                    options = {"allow_empty": True} if channel in {"partner_books", "partner_shandong_live", "partner_jiangsu_live"} else {}
                    current_process_rev = retry_transport(lambda: probe_revision(channel, period, probe_file, **options))
                    current_conversion_rev = retry_transport(
                        lambda: _probe_conversion_rev(channel, review_dir / f"probe_{level}_conversion.ndjson"))
                    version = item.get("source_versions", {}).get(level, item)
                    if (current_process_rev, current_conversion_rev) != (version["process_rev"], version["conversion_rev"]):
                        raise ValueError("Raw Base revision changed before delivery")
                key = _key(channel, level, _config_chat_id(channel, level), period, slot)
                audience = batch_result.get("audience", "standard")
                calendar = batch.get("dept_schedule", {}).get("business_calendar", {}) if audience == "dept" else batch.get("business_calendar", {})
                deadline = delivery_deadline(slot, {"retry_window_minutes": calendar.get("retry_window_minutes", 53),
                                                    "retry_interval_minutes": batch.get("retry_interval_minutes", 2)})
                outcome = _send_group(channel, level, review_dir, key, deadline, version)
            except Exception as exc:
                outcome = {"status": "blocked", "error": str(exc)}
            item["groups"][level] = outcome
            _write_json(result_path, batch_result)


def run(*, period_date: str = "", confirm_send: bool = False, now: datetime | None = None,
        output: Path | None = None, audience: str | None = None) -> dict:
    batch = _batch()
    now = now or datetime.now(ZoneInfo("Asia/Shanghai"))
    audience = audience or ("standard" if confirm_send else "all")
    if audience not in ("standard", "dept", "all") or (confirm_send and audience == "all"):
        raise ValueError("Production requires a separate standard or dept audience")
    if confirm_send:
        schedule = batch["dept_schedule"] if audience == "dept" else batch
        if period_date or (schedule["status"], schedule["schedule_enabled"]) != ("active", True):
            raise ValueError("Batch sending is disabled or a diagnostic period was supplied")
        slot = _slot(now, batch, audience)
        period = _period(slot.date())
    else:
        if not re.fullmatch(r"20\d{6}", period_date) or date.fromisoformat(
                f"{period_date[:4]}-{period_date[4:6]}-{period_date[6:]}").weekday() != 4:
            raise ValueError("Preview period must be a business Friday in YYYYMMDD format")
        slot = None
        period = period_date + "期"
    audience_state = STATE / "dept" if audience == "dept" else STATE
    preview_name = period_date if audience == "all" else f"{period_date}-{audience}"
    output = output or (audience_state / "slots" / slot.strftime("%Y%m%d-%H%M")
                        if slot else audience_state / "previews" / preview_name)
    output.mkdir(parents=True, exist_ok=True)
    if slot and output.parent.name == "slots":
        prune_old_slot_dirs(output.parent, current_slot_dir=output, now=slot)
    result_path = output / "batch.json"
    previous = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else None
    if previous and (previous["period"], previous["slot"]) != (period, slot.isoformat() if slot else None):
        raise ValueError("Existing batch identity differs from this run")
    if previous and previous.get("audience", "standard") != audience:
        raise ValueError("Existing batch audience differs from this run")
    result = {"period": period, "slot": slot.isoformat() if slot else None,
              "audience": audience, "channels": {}}
    for entry in batch["channels"]:
        channel = entry["id"]
        try:
            levels = _channel_levels(channel, audience)
        except Exception as exc:
            result["channels"][channel] = {"process_rev":None,"conversion_rev":None,"review":None,
                "groups":{"configuration":{"status":"blocked_prepare","error":str(exc)}}}
            continue
        if not levels:
            continue
        channel_dir = output / channel
        channel_result = {"process_rev": None, "conversion_rev": None, "snapshots": {},
                          "review": None, "groups": {}}
        result["channels"][channel] = channel_result
        if confirm_send and entry.get("first_send_at") and slot < datetime.fromisoformat(entry["first_send_at"]):
            for level in levels:
                channel_result["groups"][level] = {"status": "skipped_schedule_disabled", "reason": "Before channel first_send_at"}
            continue
        if not entry.get("scheduled", True):
            # Disabled channels retain history but never fetch, prepare or send.
            for level in levels:
                channel_result["groups"][level] = {"status": "skipped_schedule_disabled"}
            continue
        try:
            if channel == "internal_books":
                review_file = channel_dir/"review.json"
                if confirm_send and (channel_dir/"send_receipt.json").exists():
                    review = json.loads(review_file.read_text(encoding="utf-8"))
                else:
                    review = internal_books.prepare("transformation",period,channel_dir)
                channel_result["review"] = review
                channel_result["snapshots"] = {"process":review["process_snapshot"],"conversion":review["conversion_snapshot"]}
                channel_result["groups"]["consultant"] = {"status":"prepared"}
                continue
            merged_review = None
            for level in levels:
                try:
                    if confirm_send and slot:
                        key = _key(channel, level, _config_chat_id(channel, level), period, slot)
                        receipt = channel_dir / f"{level}_transformation_send_{key}.json"
                        verdict, message_id = _receipt_state(receipt)
                        if verdict in (resend.DONE, resend.UNVERIFIABLE):
                            status = "sent_verified" if verdict == resend.DONE else verdict
                            channel_result["groups"][level] = {"status": status, "message_id": message_id,
                                                                "receipt": str(receipt)}
                            continue
                        if verdict == resend.REVERIFY:
                            channel_result["groups"][level] = {"status": resend.REVERIFY}
                            continue
                        skipped = read_skip(channel_dir / level, period, slot, receipt.name, receipt)
                        if skipped:
                            channel_result["groups"][level] = skipped
                            continue
                    process_source = channel_dir / level / "source_process.ndjson"
                    options = {"allow_empty": True} if channel in {"partner_books", "partner_shandong_live", "partner_jiangsu_live"} else {}
                    if channel == "public_pool":
                        options["allow_empty_pool"] = True
                    manifest = (shared_fetch(channel, period, process_source, fetcher=fetch, **options)
                                if confirm_send else fetch(channel, period, process_source, **options))
                    channel_result["process_rev"] = manifest["rev"]
                    channel_result["snapshots"]["process"] = " ".join(
                        (manifest["snapshot"][0], manifest["snapshot"][1] + ":00"))
                    if channel == "public_pool" and manifest.get("records_count") == 0:
                        if (manifest.get("empty_scope_verified") is not True or manifest.get("has_more") is not False
                                or manifest.get("status") != "skipped_no_source_rows"
                                or (manifest.get("period"), manifest.get("channel")) != (period, channel)):
                            raise ValueError("Unverified empty public pool")
                        if slot:
                            _fresh({"period": period, "process_snapshot": channel_result["snapshots"]["process"]},
                                   period, slot, batch)
                            channel_result["groups"][level] = save_skip(
                                channel_dir / level, period, slot, receipt.name, "skipped_no_source_rows", receipt)
                        else:
                            channel_result["groups"][level] = {"status": "skipped_no_source_rows"}
                        continue
                    conversion_source = channel_dir / level / "source_conversion.ndjson"
                    conversion_manifest = (
                        shared_export_conversion(channel, period, conversion_source,
                                                 cache_dir=channel_dir / level / "conversion_pages",
                                                 exporter=export_conversion)
                        if confirm_send else export_conversion(channel, period, conversion_source,
                                                               cache_dir=channel_dir / level / "conversion_pages"))
                    channel_result["conversion_rev"] = conversion_manifest["rev"]
                    conversion_rows = [json.loads(line) for line
                                       in conversion_source.read_text(encoding="utf-8").splitlines() if line]
                    # 2026-10-02 用户指令：无论有无收款/人头/报科产出，均按预设窗口推送一次；
                    # 无数据的群由消息中的 fallback 文案标识（build 渲染，deliver 照常发送）。
                    channel_result["conversion_has_output"] = _conversion_output(conversion_rows)
                    channel_result.setdefault("source_versions", {})[level] = {"process_rev": manifest["rev"], "conversion_rev": conversion_manifest["rev"]}
                    review = build(process_source, conversion_source, channel_dir,
                                   CONFIG_DIR / entry["config"], channels=(channel,),
                                   period=period, levels=(level,))
                    if review["period"] != period:
                        raise ValueError("Source period differs from requested period")
                    if slot:
                        _fresh(review, period, slot, batch)
                    if merged_review is None:
                        merged_review = review
                    else:
                        merged_review["results"][channel]["levels"].update(
                            review["results"][channel]["levels"])
                    channel_result["snapshots"]["conversion"] = review["conversion_snapshot"]
                    channel_result["groups"][level] = {"status": "prepared"}
                except Exception as exc:
                    channel_result["groups"][level] = {"status": "blocked_prepare", "error": str(exc)}
            channel_result["review"] = merged_review
            if merged_review is not None:
                _write_json(channel_dir / "review.json", merged_review)
        except internal_books.NoEligibleRows:
            for level in levels:
                channel_result["groups"][level] = {"status":"skipped_no_conversion_data"}
        except Exception as exc:
            for level in levels:
                channel_result["groups"][level] = {"status": "blocked_prepare", "error": str(exc)}
    # 2026-10-01 用户要求推送解耦：任一渠道的版本漂移/快照不一致只记录、只影响
    # 该渠道自身（发送前每个群仍独立 probe 自身双表 rev，见 _deliver_groups），
    # 不再整批拦停其他渠道的推送。
    process_revs = {item["process_rev"] for item in result["channels"].values() if item["process_rev"] is not None}
    conversion_revs = {item["conversion_rev"] for item in result["channels"].values() if item["conversion_rev"] is not None}
    result["rev_consistency"] = "uniform" if len(process_revs) <= 1 and len(conversion_revs) <= 1 else "mixed"
    drifted = []
    if previous:
        for ch, item in result["channels"].items():
            prev_item = previous["channels"].get(ch) or {}
            if (item["process_rev"] is not None and prev_item.get("process_rev") is not None
                    and (prev_item["process_rev"], prev_item.get("conversion_rev"))
                    != (item["process_rev"], item["conversion_rev"])):
                drifted.append(ch)
    result["source_version_drift"] = drifted
    if slot and all(group["status"] in CLEAN for item in result["channels"].values()
                    for group in item["groups"].values()):
        _write_json(result_path, result)
        return result
    try:
        _index(output, result)
    except Exception as exc:
        if not confirm_send:
            raise
        result["index_error"] = str(exc)
    _write_json(result_path, result)
    if confirm_send:
        _deliver_groups(batch, result, output, slot)
    return result


def run_scope(config_path: Path, channel_id: str, audience: str = "standard"):
    try:
        config = json.loads(Path(config_path).read_text(encoding="utf-8"))
        name = (config["dept_schedule"] if audience == "dept" else config).get("windows_task_name")
    except Exception:  # noqa: BLE001
        name = None
    return push_log.run_scope("qingcheng", channel_id, name or "unknown-task")


def main() -> None:
    ensure_console_streams()  # pythonw.exe has no console streams
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period-date", default="", help="Business Friday YYYYMMDD for local preview")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-send", action="store_true")
    parser.add_argument("--audience", choices=("standard", "dept", "all"))
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args()
    if args.check_config:
        checked = _batch()
        if any(e["id"] == "internal_books" for e in checked["channels"]):
            internal_books.config()
        print(json.dumps({"configuration": "valid", "batch": checked}, ensure_ascii=True))
        return
    audience = args.audience or ("standard" if args.confirm_send else "all")
    category = "transformation_dept_batch" if audience == "dept" else "transformation_batch"
    with run_scope(BATCH_CONFIG, category, audience) as scope:
        scope.event("run_started", confirmed=args.confirm_send, period_date=args.period_date)
        if args.confirm_send:
            with _single_instance(audience):
                result = run(period_date=args.period_date, confirm_send=True, output=args.output, audience=audience)
        else:
            result = run(period_date=args.period_date, output=args.output, audience=audience)
        print(json.dumps({"period": result["period"], "slot": result["slot"],
                          "channels": {channel: {"process_rev": item["process_rev"],
                                                 "conversion_rev": item["conversion_rev"],
                                                 "snapshots": item["snapshots"],
                                                 "groups": item["groups"]}
                                       for channel, item in result["channels"].items()}},
                         ensure_ascii=True, indent=2))
        scope.event("report_ready", period=result["period"], slot=result["slot"])
        scope.adopt(result)
        accepted = (CLEAN if args.confirm_send else EMPTY | {"prepared", "skipped_schedule_disabled"})
        accepted = accepted | {"skipped_no_conversion_data", "skipped_not_in_window"}
        failed = any(value.get("status") not in accepted
                     for item in result["channels"].values() for value in item["groups"].values())
        scope.exit_code = 1 if failed else 0
        if failed:
            scope.event("run_needs_attention")
            raise SystemExit(1)
        scope.event("run_finished")


if __name__ == "__main__":
    main()
