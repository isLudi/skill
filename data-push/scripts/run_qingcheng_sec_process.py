"""Deliver Qingcheng SEC process reports with an isolated internal-books branch."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import html
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fetch_qingcheng_process_source import SEC_POOL_EXCLUDED_CHANNELS, fetch, probe_revision, prune_old_slot_dirs, shared_fetch
from lark_delivery.integrations.push_platform import shared_base_snapshot
from qingcheng_sec_source import latest_verified_snapshot, prepare_source_rows
from qingcheng_schedule import require_delivery_window
from lark_delivery.common import resend
from lark_delivery.common.base import _fetch_view_records
from lark_delivery.common.im import upload_image, verify_sender_membership
from lark_delivery.common.reminders import resolve_contacts
from lark_delivery.common.readback import available as readback_available
from lark_delivery.common.retry import retry_transport
from lark_delivery.common.runtime import ensure_console_streams, run_lark
from preview_qingcheng_public_pool_process import _aggregate, _read_snapshot, _table_image
from preview_qingcheng_sec_process import SEC_BAR_FIELDS, _reminders, _sort_rows
from run_qingcheng_process import (
    _write_json, latest_completed_process_audit, process_binding,
    require_process_binding_unchanged, run_scope,
)
from send_qingcheng_process import _verify_message


SKILL = Path(__file__).resolve().parents[1]
WORKSPACE = SKILL.parents[1]
CONFIG_PATH = SKILL / "config/departments/qingcheng/sec_process_batch.json"
REQUEST_DIR = CONFIG_PATH.parent
STATE = WORKSPACE / "runtime/qingcheng-sec-process-batch"
REPORT_IDS = ("sec_no_friend_supervisor", "sec_first_period_drop_supervisor",
              "sec_public_consultant", "sec_order_reuse_consultant", "sec_public_supervisor",
              "sec_school_reuse_consultant", "sec_one_to_one_reuse_consultant")
GRADES = ["高一", "高二", "高三", "初三"]
COLUMNS = {"期次", "年级", "主管", "顾问", "带班人数", "退前线索", "有效线索",
           "好友率", "等待时长", "24h首call", "沟通率", "外呼时长", "外呼频次", "总通时"}


def _config(*, validate_reports: bool = True) -> dict:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    calendar = cfg["business_calendar"]
    if (cfg["schema_version"], cfg["domain"], cfg["execution_surface"], cfg["report_type"],
            cfg["status"], cfg["schedule_enabled"], cfg["windows_task_name"],
            calendar["period_rule"], calendar["process_weekdays"], calendar["hours"],
            calendar["minute"], calendar["deadline_minute"], calendar["retry_interval_minutes"],
            calendar["timezone"], cfg["source"]["lead_field"], cfg["sender"]["identity"],
            cfg["sender"]["open_id"], cfg["configuration_base_writeback"],
            cfg["source"]["base_token"], cfg["source"]["table_id"]) != (
            1, "qingcheng", "local", "process", "active", True,
            "Codex-Lark-Qingcheng-SEC-Process-GroupPush", "自然周周五期次",
             [1, 2, 3, 4, 5, 6], [12, 16, 20], 0, 50, 2, "Asia/Shanghai", "退前线索",
            "bot", "ou_f3907e865135732c15a1dfce27828411", "setup_only",
            "QOVib6QCXaUvJ2s2PsbcnMmsnGg", "tblXU4tla3bY36DE"):
        raise ValueError("SEC schedule, sender, or Base-write boundary differs")
    cfg["upstream_binding"] = process_binding(cfg["upstream"])
    if cfg["source"]["snapshot_policy"] != "latest_complete_current_period":
        raise ValueError("SEC snapshot policy differs")
    if [entry["id"] for entry in cfg["reports"]] != list(REPORT_IDS):
        raise ValueError("The SEC reports or their delivery order differ")
    if cfg["source"]["sources"] != {
            "sec_public": {"match": {"一级渠道": "公域", "渠道": "公域学霸", "部门": "SEC"}},
            "sec_order_reuse": {"match": {"一级渠道": "公海"}}}:
        raise ValueError("SEC source routing differs")
    bars = cfg["visual"]["metric_bars"]
    if (tuple(bars) != SEC_BAR_FIELDS or len({item["color"] for item in bars.values()}) != 4
            or any(item["min"] != 0 or item["max"] <= 0 for item in bars.values())):
        raise ValueError("SEC process color bars differ")
    if set(cfg["visual"]["integer_fields"]) != {"退前线索", "有效线索", "带班人数", "总通时"}:
        raise ValueError("SEC process integer display fields differ")
    if validate_reports:
        for entry in cfg["reports"]:
            _validate_entry(entry)
    return cfg


def _validate_entry(entry: dict) -> None:
    expected = {
        "sec_no_friend_supervisor": ("sec_order_reuse", "SEC未加好友", "SEC未加好友", "主管", 5, True, "invite_then_text", "oc_a9e3165a2509e9878fae04dc8394f6b0"),
        "sec_first_period_drop_supervisor": ("sec_order_reuse", "SEC首期掉海", "SEC首期掉海", "主管", 5, True, "invite_then_text", "oc_a9e3165a2509e9878fae04dc8394f6b0"),
        "sec_public_consultant": ("sec_public", None, "公域", "顾问", 3, True, "invite_then_text", "oc_a8e793c81080ebf5b14dd22bd83a05a1"),
        "sec_order_reuse_consultant": ("sec_order_reuse", None, "公海", "顾问", 3, True, "invite_then_text", "oc_a8e793c81080ebf5b14dd22bd83a05a1"),
        "sec_public_supervisor": ("sec_public", None, "公域", "主管", 5, False, "invite_then_text", "oc_a9e3165a2509e9878fae04dc8394f6b0"),
        "sec_school_reuse_consultant": ("sec_order_reuse", "SEC进校复用", "SEC进校复用", "顾问", 3, True, "invite_then_text", "oc_a8e793c81080ebf5b14dd22bd83a05a1"),
        "sec_one_to_one_reuse_consultant": ("sec_order_reuse", "SEC一对一复用", "SEC一对一复用", "顾问", 3, True, "invite_then_text", "oc_a8e793c81080ebf5b14dd22bd83a05a1"),
    }
    if tuple(entry[field] for field in ("source", "secondary_channel", "channel_name", "level",
                                        "minimum_leads", "split_grade", "unresolved_mention_action", "chat_id")) != expected[entry["id"]]:
        raise ValueError(f"SEC report routing differs: {entry['id']}")
    expected_department = "SEC" if entry["secondary_channel"] else None
    if entry.get("department") != expected_department:
        raise ValueError(f"SEC report department differs: {entry['id']}")
    expected_exclusions = list(SEC_POOL_EXCLUDED_CHANNELS) if entry["id"] == "sec_order_reuse_consultant" else []
    if entry.get("excluded_secondary_channels", []) != expected_exclusions:
        raise ValueError(f"SEC report secondary exclusions differ: {entry['id']}")
    if type(entry.get("scheduled", True)) is not bool:
        raise ValueError(f"SEC report scheduled state must be boolean: {entry['id']}")
    if type(entry.get("show_total", True)) is not bool:
        raise ValueError(f"SEC report total-row setting must be boolean: {entry['id']}")
    _request(entry)


def _request(entry: dict) -> dict:
    request = json.loads((REQUEST_DIR / entry["request_file"]).read_text(encoding="utf-8"))
    minimum = request["report"]["minimum"]
    columns = [part.strip() for part in request["report"]["process_display_order"].split("、")]
    if (request["routing"]["domain"], request["business"]["channel_name"],
            request["business"]["target_chat_id"], request["business"]["grades"],
            request["reminder"]["report_level"], request["reminder"]["target"],
            request["reminder"]["process_metric"], request["reminder"]["process_direction"],
            request["reminder"]["process_rank"], minimum["operator"], minimum["value"]) != (
            "qingcheng", entry["channel_name"], entry["chat_id"], GRADES,
            entry["level"], entry["level"], "好友率", "最低", "最后1名", ">=", entry["minimum_leads"]):
        raise ValueError(f"SEC Base application differs: {entry['id']}")
    if (not columns or len(columns) != len(set(columns)) or set(columns) - COLUMNS
            or "期次" not in columns or "好友率" not in columns
            or set(SEC_BAR_FIELDS) - set(columns)
            or (entry["split_grade"] and "年级" not in columns)
            or (entry["level"] == "主管" and "主管" not in columns)
            or (entry["level"] == "顾问" and "顾问" not in columns)):
        raise ValueError(f"SEC Base display columns differ: {entry['id']}")
    total_choice = request["report"].get("process_show_total")
    if total_choice is not None and total_choice is not entry.get("show_total", True):
        raise ValueError(f"SEC Base total-row choice differs: {entry['id']}")
    return request


def _report_config(entry: dict, cfg: dict) -> dict:
    """Own the exact source scope per message, including supervisor-only filters."""
    scoped = deepcopy(cfg)
    match = scoped["source"]["sources"][entry["source"]]["match"]
    if entry["secondary_channel"]:
        match["渠道"] = entry["secondary_channel"]
    if entry.get("department"):
        match["部门"] = entry["department"]
    if entry.get("excluded_secondary_channels"):
        scoped["source"]["sources"][entry["source"]]["excluded_secondary_channels"] = list(entry["excluded_secondary_channels"])
    return scoped


def _period(day: date) -> str:
    return (day + timedelta(days=4 - day.weekday())).strftime("%Y%m%d") + "期"


def _slot(now: datetime, cfg: dict) -> datetime:
    calendar = cfg["business_calendar"]
    if (now.tzinfo is None or now.utcoffset() != timedelta(hours=8)
            or now.weekday() not in calendar["process_weekdays"]
            or now.hour not in calendar["hours"]
            or not calendar["minute"] <= now.minute <= calendar["deadline_minute"]
            or (now.minute - calendar["minute"]) % calendar["retry_interval_minutes"]):
        raise ValueError("Outside the SEC process schedule")
    return now.replace(minute=calendar["minute"], second=0, microsecond=0)


@contextmanager
def _single_instance():
    if os.name != "nt":
        raise RuntimeError("The SEC scheduled sender requires Windows")
    import msvcrt

    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "scheduled.lock").open("a+b") as handle:
        handle.seek(0)
        if not handle.read(1):
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another SEC process batch is running") from exc
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _latest_verified_snapshot(period: str, cfg: dict) -> dict:
    return latest_verified_snapshot(period, cfg, latest_audit=latest_completed_process_audit,
                                    fetch_records=_fetch_view_records, retry_transport=retry_transport,
                                    shared_snapshot=shared_base_snapshot)


def _source_rows(source: str, period: str, slot_dir: Path, audit: dict, cfg: dict) -> tuple[list[dict], dict]:
    return prepare_source_rows(source, period, slot_dir, audit, cfg,
                               fetch=lambda *args, **kwargs: shared_fetch(*args, fetcher=fetch, **kwargs),
                               read_snapshot=_read_snapshot, write_json=_write_json)


def _pin_report_source(entry: dict, manifest: dict, period: str, slot: datetime, output: Path) -> None:
    path = output / entry["id"] / "source_version.json"
    pin = {"period": period, "slot": slot.isoformat(), "rev": manifest["rev"],
           "snapshot": list(manifest["snapshot"])}
    # Preserve an already-started slot's legacy pin when upgrading in place.
    prior_path = path if path.exists() else output / "source_version.json"
    if prior_path.exists():
        previous = json.loads(prior_path.read_text(encoding="utf-8"))
        if {key: previous.get(key) for key in pin} != pin:
            raise ValueError(f"SEC source version changed inside the delivery slot: {entry['id']}")
    _write_json(path, pin)


def _build_report(entry: dict, source_rows: list[dict], manifest: dict, cfg: dict, output: Path) -> dict | None:
    request = _request(entry)
    rows = ([row for row in source_rows if row["渠道"] == entry["secondary_channel"]]
            if entry["secondary_channel"] else source_rows)
    if entry.get("excluded_secondary_channels"):
        rows = [row for row in rows if row["渠道"] not in entry["excluded_secondary_channels"]]
    grouped = _aggregate(rows, entry["level"], request, split_grade=entry["split_grade"],
                         lead_field=cfg["source"]["lead_field"])
    if not grouped:
        return None
    grouped = _sort_rows(grouped, request["business"]["grades"], split_grade=entry["split_grade"])
    reminders = _reminders(grouped, request["business"]["grades"], entry["level"],
                           split_grade=entry["split_grade"])
    columns = [part.strip() for part in request["report"]["process_display_order"].split("、")]
    output.mkdir(parents=True, exist_ok=True)
    image = output / "process.png"
    bars = cfg["visual"]["metric_bars"]
    _table_image(grouped, columns, image, entry["level"], manifest["period"], entry["channel_name"],
                 split_grade=entry["split_grade"],
                 bar_specs={field: (spec["min"], spec["max"], spec["color"]) for field, spec in bars.items()},
                 integer_fields=frozenset(cfg["visual"]["integer_fields"]),
                 show_total=entry.get("show_total", True))
    lines = [f"## 🔥 **【{manifest['period']}】{entry['channel_name']}渠道{entry['level']}过程数据播报**", "",
             "![过程数据](process.png)", ""]
    lines.extend(f"- {item['grade'] + '年级' if item['grade'] else ''}好友率较低的{entry['level']}："
                 + "、".join(person["name"] for person in item["people"]) for item in reminders)
    message = "\n".join(lines)
    (output / "message.md").write_text(message + "\n", encoding="utf-8")
    review = {"report_id": entry["id"], "level": entry["level"], "chat_id": entry["chat_id"],
              "period": manifest["period"], "source_rev": manifest["rev"], "snapshot": manifest["snapshot"],
              "source_scope_audit": manifest.get("scope_audit"),
              "raw_rows": len(rows), "eligible_rows": len(grouped), "reminders": reminders,
              "image": image.name, "message": message,
              "unresolved_mention_action": entry["unresolved_mention_action"]}
    _write_json(output / "review.json", review)
    return review


def _data(args: list[str], timeout: int = 90) -> dict:
    envelope = json.loads(run_lark(args, timeout=timeout))
    if envelope.get("ok") is not True or not isinstance(envelope.get("data"), dict):
        raise RuntimeError("Feishu operation returned no successful data")
    return envelope["data"]


def _members(chat_id: str, sender_open_id: str) -> set[str]:
    # Sender verification is independent of optional human reminder membership.
    verify_sender_membership(chat_id, sender_open_id, 90)
    try:
        data = _data(["im", "+chat-members-list", "--chat-id", chat_id, "--member-types", "user",
                      "--member-id-type", "open_id", "--page-all", "--page-limit", "10",
                      "--as", "bot", "--format", "json"])
        users = data.get("users", [])
        ids = {item.get("member_id") for item in users}
        if (data.get("has_more") is not False or data.get("truncations")
                or data.get("user_total") != len(users) or len(ids) != len(users)
                or any(not re.fullmatch(r"ou_[A-Za-z0-9]+", str(oid)) for oid in ids)):
            raise ValueError("Human group membership is incomplete")
        return ids
    except Exception:
        # No unverified native @ is emitted when the optional user lookup fails.
        return set()


def _person_key(person: dict) -> str:
    return person.get("account") or person["name"]


def _resolve(entry: dict, review: dict, member_ids: set[str], chat_id: str = "",
             sender_open_id: str = "") -> tuple[dict[str, str], dict[str, str], set[str]]:
    """Every selected person is either a verified native @ or plain name."""
    people = [person for group in review["reminders"] for person in group["people"]]
    resolved, display, fallback = resolve_contacts(people, _data, account_keys=True, member_ids=member_ids)
    review["text_fallback_reasons"] = fallback
    return resolved, display, set(fallback)


def _render(review: dict, resolved: dict[str, str], display: dict[str, str], text_only: set[str], image_key: str) -> str:
    rendered = review["message"]
    for group in review["reminders"]:
        people = group["people"]
        names = [person["name"] for person in people]
        prefix = f"- {group['grade'] + '年级' if group['grade'] else ''}好友率较低的{review['level']}："
        original = prefix + "、".join(names)
        if rendered.count(original) != 1:
            raise ValueError("SEC reviewed reminder line differs from the person set")
        parts = []
        for person in people:
            key = _person_key(person)
            if key in resolved:
                parts.append(f'<at user_id="{resolved[key]}">{html.escape(display[key])}</at>')
            elif key in text_only:
                parts.append(html.escape(person["name"]))
            else:
                raise ValueError("SEC reminder person was neither mentioned nor explicitly text-only")
        rendered = rendered.replace(original, prefix + "、".join(parts))
    image_ref = f"]({review['image']})"
    if rendered.count(image_ref) != 1 or not image_key.startswith("img_"):
        raise ValueError("SEC message image reference differs")
    rendered = rendered.replace(image_ref, f"]({image_key})")
    actual_ids = set(re.findall(r'<at user_id="(ou_[A-Za-z0-9]+)">', rendered))
    if actual_ids != set(resolved.values()):
        raise ValueError("SEC native mentions differ from verified IDs")
    return rendered


def _receipt_status(path: Path) -> dict | None:
    """The settled verdict for one receipt, or None while the report may be re-driven.

    A receipt whose send was never confirmed, or whose readback failed, must come
    back as ``None`` so the round re-drives it. Only a verified send is settled.

    This used to return ``previous_attempt_requires_review`` for everything else,
    which made one transport reset unrecoverable: on 2026-09-29 12:20 the SEC
    公域主管 broadcast took a token-endpoint reset, and every later round read that
    verdict and refused, burning the whole window without re-trying.
    """
    if not path.exists():
        return None
    saved = json.loads(path.read_text(encoding="utf-8"))
    if resend.decide(saved.get("status"), saved.get("message_id")) == resend.DONE:
        return {"status": "sent_verified", "message_id": saved["message_id"], "receipt": str(path)}
    return None


def _key(entry: dict, period: str, slot: datetime) -> str:
    seed = "|".join(("qingcheng", "sec", entry["id"], entry["chat_id"], period, slot.isoformat()))
    return f"qcsec_{entry['id'][:12]}_{slot:%Y%m%d%H%M}_{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:12]}"


def _reverify(entry: dict, cfg: dict, prior: dict, receipt_path: Path) -> dict:
    """Read back a SEC message that is already in the group; never re-sends.

    This path has no send capability, so re-running it cannot duplicate a message.
    Everything the readback needs was recorded on the first attempt.
    """
    message_id, image_key = prior.get("message_id"), prior.get("image_key")
    if not message_id or not image_key:
        raise ValueError("SEC receipt lacks the message id or image key needed to re-verify")
    try:
        readback = _verify_message(entry["chat_id"], message_id, image_key, prior["period"],
                                   set(prior.get("mention_ids") or ()), cfg["sender"]["open_id"])
    except Exception as exc:
        if not readback_available(entry, entry["chat_id"]):
            # This group's content cannot be read back by anyone, so the failure says
            # nothing about delivery. Accept the acknowledged write and stop retrying.
            prior.update({"status": resend.UNVERIFIABLE, "readback_error": str(exc)})
            _write_json(receipt_path, prior)
            return {"status": resend.UNVERIFIABLE, "message_id": message_id, "receipt": str(receipt_path)}
        prior.update({"status": "sent_readback_unverified", "readback_error": str(exc)})
        _write_json(receipt_path, prior)
        raise
    prior.update({"status": "sent_verified", "readback": readback})
    prior.pop("readback_error", None)
    _write_json(receipt_path, prior)
    return {"status": "sent_verified", "message_id": message_id, "receipt": str(receipt_path)}


def _deliver(entry: dict, review: dict, manifest: dict, cfg: dict, output: Path, slot: datetime, *,
             require_native_mentions: bool = False) -> dict:
    receipt_path = output / "send_receipt.json"
    settled = _receipt_status(receipt_path)
    if settled:
        return settled
    prior = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.exists() else None
    # A recorded message id means the message is in the group: re-read, never re-send.
    if prior and resend.decide(prior.get("status"), prior.get("message_id")) == resend.REVERIFY:
        return _reverify(entry, cfg, prior, receipt_path)
    # The probe is a precondition read: a transport failure means nothing was learned, so
    # it is retried in-round, while a returned revision that differs still fails closed.
    options = ({"secondary_channel": entry["secondary_channel"]}
               if entry["source"] == "sec_order_reuse" and entry.get("secondary_channel") else {})
    if entry.get("excluded_secondary_channels"):
        options["excluded_secondary_channels"] = tuple(entry["excluded_secondary_channels"])
    current = retry_transport(lambda: probe_revision(
        entry["source"], review["period"], output / "source_revision_probe.ndjson", **options))
    if current != manifest["rev"]:
        raise ValueError("SEC Base revision changed before delivery")
    member_ids = _members(entry["chat_id"], cfg["sender"]["open_id"])
    resolved, display, text_only = _resolve(entry, review, member_ids,
                                            chat_id=entry["chat_id"],
                                            sender_open_id=cfg["sender"]["open_id"])
    if require_native_mentions and text_only:
        raise ValueError("This explicit group preview requires verified native mentions; retry the failed read before sending")
    image = output / review["image"]
    image_key = upload_image(image, "bot", 90)
    markdown = _render(review, resolved, display, text_only, image_key)
    key = _key(entry, review["period"], slot)
    dry_run = json.loads(run_lark(["im", "+messages-send", "--chat-id", entry["chat_id"],
                                   "--markdown", markdown, "--idempotency-key", key,
                                   "--as", "bot", "--format", "json", "--dry-run"], timeout=90))
    if dry_run.get("ok") is not True:
        raise ValueError("SEC message dry-run failed")
    require_process_binding_unchanged(cfg["upstream_binding"])
    require_delivery_window(slot, cfg["business_calendar"])
    receipt = {"status": "send_attempt_started", "report_id": entry["id"], "chat_id": entry["chat_id"],
               "period": review["period"], "slot": slot.isoformat(), "source_rev": manifest["rev"],
               "source_snapshot": manifest.get("snapshot"), "upstream_execution_id": manifest.get("upstream_execution_id"),
               "upstream_completed_at": manifest.get("upstream_completed_at"),
               "idempotency_key": key, "mention_ids": sorted(resolved.values()),
               "text_fallback_reasons": review.get("text_fallback_reasons", {}),
               "text_only_names": sorted(person["name"] for group in review["reminders"]
                                         for person in group["people"] if _person_key(person) in text_only),
               "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
               "message_sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
               # Re-issue evidence: the key is unchanged, so the platform dedupes if an
               # earlier attempt did land. Kept on the receipt because the retry loop
               # replaces it every round and the run log only records the final word.
               "resend_attempts": (prior or {}).get("resend_attempts", 0) + (1 if prior else 0),
               "prior_status": (prior or {}).get("status", "")}
    _write_json(receipt_path, receipt)
    try:
        sent = _data(["im", "+messages-send", "--chat-id", entry["chat_id"],
                      "--markdown", markdown, "--idempotency-key", key,
                      "--as", "bot", "--format", "json"])
    except Exception as exc:
        receipt.update({"status": "send_result_uncertain", "error": str(exc)})
        _write_json(receipt_path, receipt)
        raise
    message_id = sent.get("message_id")
    if not isinstance(message_id, str) or not message_id.startswith("om_"):
        receipt.update({"status": "send_result_uncertain", "response": sent})
        _write_json(receipt_path, receipt)
        raise ValueError("SEC send returned no message ID")
    receipt.update({"status": "sent_unverified", "message_id": message_id, "image_key": image_key})
    _write_json(receipt_path, receipt)
    try:
        readback = _verify_message(entry["chat_id"], message_id, image_key,
                                   review["period"], set(resolved.values()), cfg["sender"]["open_id"])
        receipt.update({"status": "sent_verified", "readback": readback})
    except Exception as exc:
        if readback_available(entry, entry["chat_id"]):
            receipt.update({"status": "sent_readback_unverified", "readback_error": str(exc)})
        else:
            # Unreadable group: the write was acknowledged, verification is impossible by
            # policy, and reporting a failure here would be a false alarm on every push.
            receipt.update({"status": resend.UNVERIFIABLE, "readback_error": str(exc)})
    _write_json(receipt_path, receipt)
    return {"status": receipt["status"], "message_id": message_id, "receipt": str(receipt_path)}


def _run_base(*, now: datetime | None = None, output: Path | None = None) -> dict:
    cfg = _config(validate_reports=False)
    slot = _slot(now or datetime.now(ZoneInfo("Asia/Shanghai")), cfg)
    period = _period(slot.date())
    output = output or STATE / "slots" / slot.strftime("%Y%m%d-%H%M")
    output.mkdir(parents=True, exist_ok=True)
    if output.parent.name == "slots":
        prune_old_slot_dirs(output.parent, current_slot_dir=output, now=slot)
    batch_path = output / "batch.json"
    if batch_path.exists():
        previous = json.loads(batch_path.read_text(encoding="utf-8"))
        if (previous["period"], previous["slot"]) != (period, slot.isoformat()):
            raise ValueError("SEC batch output path belongs to another business slot")
    results = {}
    for entry in cfg["reports"]:
        try:
            if type(entry.get("scheduled", True)) is not bool:
                raise ValueError("SEC report scheduled state must be boolean")
            if not entry.get("scheduled", True):
                results[entry["id"]] = {"status": "skipped_schedule_disabled", "reason": "Awaiting preview review"}
                continue
            _validate_entry(entry)
            results[entry["id"]] = _receipt_status(output / entry["id"] / "send_receipt.json")
        except Exception as exc:
            results[entry["id"]] = {"status": "blocked", "error": str(exc)}
    pending = [entry for entry in cfg["reports"] if results[entry["id"]] is None]
    batch = {"period": period, "slot": slot.isoformat(), "reports": results}
    if not pending:
        _write_json(batch_path, batch)
        return batch
    try:
        audit = _latest_verified_snapshot(period, cfg)
        if not isinstance(audit.get("raw_channel_counts"), dict):
            raise ValueError("Qingcheng upstream audit lacks SEC channel counts")
    except Exception as exc:
        for entry in pending:
            results[entry["id"]] = {"status": "blocked_upstream", "error": str(exc)}
        _write_json(batch_path, batch)
        return batch
    batch["upstream_audit"] = audit

    for entry in pending:
        report_id = entry["id"]
        report_dir = output / report_id
        try:
            scoped = _report_config(entry, cfg)
            match = scoped["source"]["sources"][entry["source"]]["match"]
            secondary = match.get("渠道")
            excluded = scoped["source"]["sources"][entry["source"]].get("excluded_secondary_channels", [])
            primary_counts = (audit["primary_secondary_counts"].get(match["一级渠道"], {})
                              if "primary_secondary_counts" in audit else None)
            empty_filtered_scope = (bool(excluded) and primary_counts is not None
                                    and not any(count for name, count in primary_counts.items() if name not in excluded))
            if (secondary and audit["raw_channel_counts"].get(secondary, 0) == 0) or empty_filtered_scope:
                results[report_id] = {"status": "skipped_no_source_rows"}
            else:
                rows, manifest = _source_rows(entry["source"], period, report_dir, audit, scoped)
                _pin_report_source(entry, manifest, period, slot, output)
                if "scope_audit" in manifest:
                    batch.setdefault("source_scope_audits", {})[report_id] = manifest["scope_audit"]
                review = _build_report(entry, rows, manifest, scoped, report_dir)
                if review is None:
                    results[report_id] = {"status": "skipped_no_eligible_rows"}
                else:
                    results[report_id] = _deliver(entry, review, manifest, scoped, report_dir, slot)
        except Exception as exc:
            try:
                receipt = _receipt_status(report_dir / "send_receipt.json")
            except Exception:
                receipt = None
            results[report_id] = receipt or {"status": "blocked", "error": str(exc)}
        _write_json(batch_path, batch)
    return batch


def internal_books_definition(cfg: dict) -> tuple[dict, dict]:
    """Validate the separately owned channel without changing the five SEC reports."""
    books = json.loads((REQUEST_DIR / "internal_books.json").read_text(encoding="utf-8"))
    if (books["domain"], books["channel_id"], books["channel"], books["report_type"],
            books["status"], books["schedule_enabled"], books["source"]["kind"],
            books["target"]["chat_id"], books["report"]["level"],
            books["report"]["minimum_metric"], books["report"]["minimum_effective_leads"],
            books["report"]["split_grade"], books["report"]["grades"],
            books["integration"]["process"], books["integration"]["transformation"]) != (
            "qingcheng", "internal_books", "内部图书", "process", "active", True, "base",
            "oc_a8e793c81080ebf5b14dd22bd83a05a1", "顾问", "退前线索", 5, True, GRADES,
            "sec_process_batch.json", None):
        raise ValueError("Internal-books SEC channel identity or scope differs")
    if (books["business_calendar"] != cfg["business_calendar"]
            or books["sender"]["identity"] != cfg["sender"]["identity"]
            or books["sender"]["open_id"] != cfg["sender"]["open_id"]
            or any(books["source"][key] != cfg["source"][key] for key in ("base_token", "table_id", "view_id"))
            or books["source"]["match"] != {"一级渠道": "图书", "渠道": "内部图书"}
            or books["source"]["lead_field"] != "退前线索"
            or books["report"]["transformation_columns"]
            or books["report"]["process_sort"] != {"metric": "好友率", "direction": "desc", "value": "unrounded"}
            or books["visual"]["process_bars"] != {
                f: [spec["min"], spec["max"], spec["color"]] for f, spec in cfg["visual"]["metric_bars"].items()}):
        raise ValueError("Internal-books source, calendar, or visual configuration differs")
    entry = {"id": "internal_books_consultant", "source": "internal_books", "secondary_channel": None,
             "channel_name": "内部图书", "level": "顾问", "minimum_leads": 5, "split_grade": True,
             "request_file": "internal_books_consultant_request.json", "chat_id": books["target"]["chat_id"],
             "unresolved_mention_action": "invite_then_text"}
    request = _request(entry)
    if (request["report"]["minimum"]["metric"] != "退前线索"
            or request["report"]["process_display_order"].split("、") != books["report"]["process_columns"]
            or request["business"]["result_weekdays"] or request["report"]["result_metrics"]):
        raise ValueError("Internal-books reviewed Base request differs")
    scoped = deepcopy(cfg)
    scoped["source"]["sources"]["internal_books"] = {"match": books["source"]["match"]}
    return entry, scoped


def _run_internal_books(cfg: dict, period: str, slot: datetime, output: Path, audit: dict | None = None) -> dict:
    entry, scoped = internal_books_definition(cfg)
    report_dir = output / entry["id"]
    receipt = _receipt_status(report_dir / "send_receipt.json")
    if receipt:
        return receipt
    audit = audit or _latest_verified_snapshot(period, cfg)
    if "内部图书" not in audit["raw_channel_counts"]:
        # Producer counts omit empty channels. A complete, reconciled period
        # proves zero; a partial or unqualified channel map still blocks.
        total = audit.get("period_row_count")
        if type(total) is int and total > 0 and total == sum(audit["raw_channel_counts"].values()):
            return {"status": "skipped_no_source_rows"}
        raise ValueError("Qingcheng audit has no internal-books channel evidence")
    if audit["raw_channel_counts"]["内部图书"] == 0:
        return {"status": "skipped_no_source_rows"}
    rows, manifest = _source_rows("internal_books", period, output, audit, scoped)
    pin_path = report_dir / "source_version.json"
    pin = {"period": period, "slot": slot.isoformat(), "rev": manifest["rev"], "snapshot": manifest["snapshot"]}
    if pin_path.exists() and json.loads(pin_path.read_text(encoding="utf-8")) != pin:
        raise ValueError("Internal-books source version changed inside the delivery slot")
    _write_json(pin_path, pin)
    review = _build_report(entry, rows, manifest, scoped, report_dir)
    if review is None:
        return {"status": "skipped_no_eligible_rows"}
    return _deliver(entry, review, manifest, scoped, report_dir, slot)


def run(*, now: datetime | None = None, output: Path | None = None) -> dict:
    cfg = _config(validate_reports=False)
    slot = _slot(now or datetime.now(ZoneInfo("Asia/Shanghai")), cfg)
    period = _period(slot.date())
    output = output or STATE / "slots" / slot.strftime("%Y%m%d-%H%M")
    try:
        batch = _run_base(now=slot, output=output)
    except Exception as exc:
        batch = {"period": period, "slot": slot.isoformat(), "reports": {
            entry["id"]: {"status": "blocked", "error": str(exc)} for entry in cfg["reports"]}}
    if "internal_books" in cfg.get("additional_reports", []):
        try:
            outcome = _run_internal_books(cfg, period, slot, output, batch.get("upstream_audit"))
        except Exception as exc:
            outcome = {"status": "blocked", "error": str(exc)}
        batch["reports"]["internal_books_consultant"] = outcome
    _write_json(output / "batch.json", batch)
    return batch


def main() -> None:
    ensure_console_streams()  # pythonw.exe has no console streams
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-config", action="store_true")
    parser.add_argument("--confirm-send", action="store_true")
    args = parser.parse_args()
    if args.check_config == args.confirm_send:
        parser.error("Choose exactly one of --check-config or --confirm-send")
    if args.check_config:
        cfg = _config()
        additional = []
        if "internal_books" in cfg.get("additional_reports", []):
            additional.append(internal_books_definition(cfg)[0]["id"])
        print(json.dumps({"status": "valid", "task": cfg["windows_task_name"],
                          "reports": [entry["id"] for entry in cfg["reports"]] + additional,
                          "active_reports": [entry["id"] for entry in cfg["reports"] if entry.get("scheduled", True)] + additional,
                          "pending_reports": [entry["id"] for entry in cfg["reports"] if not entry.get("scheduled", True)]}, ensure_ascii=True))
        return
    with run_scope(CONFIG_PATH, "sec_process_batch") as scope:
        scope.event("run_started", confirmed=True)
        with _single_instance():
            result = run()
        print(json.dumps({"period": result["period"], "slot": result["slot"],
                          "reports": result["reports"]}, ensure_ascii=True, indent=2))
        scope.adopt(result)
        failed = any(value["status"] not in {"sent_verified", resend.UNVERIFIABLE,
                                             "skipped_no_source_rows", "skipped_no_eligible_rows", "skipped_schedule_disabled"}
                     for value in result["reports"].values())
        scope.exit_code = 1 if failed else 0
        if failed:
            scope.event("run_needs_attention")
            raise SystemExit(1)
        scope.event("run_finished")


if __name__ == "__main__":
    main()
