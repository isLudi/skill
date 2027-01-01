"""Portable history for the Douyin dashboard job. No IM or BI calls."""
from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, timedelta
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

from ...paths import SKILL_ROOT, SKILLS_ROOT, WORKSPACE_ROOT
from . import douyin_after_refund as report, douyin_slots as slots
from .douyin_dashboard import TZ, require

ARCHIVE = SKILL_ROOT / "handoff" / "douyin_after_refund" / "history.json"
COLUMNS = ("key", "slot", "status", "digest", "message_id", "at")
SLOT = r"(?:\d{4}-\d{2}-\d{2}-window-[123]|immediate-[a-zA-Z0-9_-]{8,80})"
CLOSED = {"sent_verified", "sent_unverified", "uncertain", "failed"}
# Allow only structured fields used by this channel. Never copy raw exceptions,
# CLI responses, absolute host paths, browser captures, credentials or message text.
LABELS = {
    "slot": SLOT, "key": r"dy-[a-f0-9]{40}", "message_id": r"om_[A-Za-z0-9_-]+",
    "period": r"\d{8}期", "task_ids": r"\d+(?:,\d+)*",
    "operation": r"读取看板|飞书预检|飞书投递|单次播报|定时播报|保存预览|模拟运行",
    "status": r"[a-z_]{2,36}", "cause": r"[a-z_]{2,36}", "stage": r"[a-z_]{2,36}",
    "error_type": r"[a-zA-Z_.]{2,48}", "dashboard_step": r"[a-z_]{2,36}",
}
COUNTERS = {"attempt", "dispatches", "retries", "retries_used", "elapsed_s", "step_elapsed_s",
            "wait_s", "timeout_ms", "api_code", "http_status"}
REASONS = {"Error", "TimeoutError", "请使用 pythonw.exe", "发送结果不确定，保留记录并停止重发",
           "学部、退后单效的字段绑定或显示精度有变化", "读取看板失败，Error", "读取看板失败，TimeoutError",
           "读取看板失败，学部、退后单效的字段绑定或显示精度有变化", "飞书投递失败，发送结果不确定，保留记录并停止重发"}


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def checksum(payload):
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()


def timestamp(value):
    t = datetime.fromisoformat(value)
    require(t.utcoffset() == timedelta(hours=8), "历史时间必须为北京时间")
    return t


def safe_event(event):
    kept = {"at": timestamp(event["at"]).isoformat(), "status": event["status"]}
    for k, v in event.items():
        if k in LABELS and isinstance(v, str) and re.fullmatch(LABELS[k], v):
            kept[k] = v
        elif k in COUNTERS and type(v) in (int, float):
            kept[k] = v
        elif k in ("timings_s", "steps_s") and isinstance(v, dict):
            kept[k] = {n: s for n, s in v.items() if re.fullmatch(r"[a-z_]{2,36}", n)
                       and type(s) in (float, int)}
        elif k == "minute":
            kept[k] = timestamp(v).isoformat()
        elif k == "message_sent" and type(v) is bool:
            kept[k] = v
        elif k == "reason" and v in REASONS:
            kept[k] = v
    require(re.fullmatch(LABELS["status"], kept["status"]), "运行状态格式异常")
    return kept


def validate(config, payload):
    require(payload["schema"] == 1 and payload["channel"] == report.KEY
            and payload["binding"] == report.BINDING, "迁移快照与本渠道配置不符")
    timestamp(payload["exported_at"])
    days = payload["days"]
    require(days and payload["deliveries"] and payload["events"], "台账或日志为空，拒绝迁移")
    for day, times in days.items():
        windows = slots.bounds(config, date.fromisoformat(day))
        require(len(times) == len(windows) == 3 and all(
            lo <= timestamp(t) < hi and timestamp(t).second == timestamp(t).microsecond == 0
            for t, (lo, hi) in zip(times, windows)), "历史计划不在原时段")
    seen = set()
    for row in payload["deliveries"]:
        slot = row["slot"]
        require(set(row) == set(COLUMNS) and re.fullmatch(SLOT, slot) and slot not in seen
                and slots.delivery_key(config, slot) == row["key"], "投递记录归属或幂等键不符")
        seen.add(slot)
        timestamp(row["at"])
        require(row["status"] in CLOSED and re.fullmatch(r"(?:[a-f0-9]{64})?", row["digest"]),
                "存在未完成的发送或摘要格式异常，暂不迁移")
        mid = row["message_id"]
        require((mid is None or re.fullmatch(LABELS["message_id"], mid))
                and (row["status"] not in {"sent_verified", "sent_unverified"} or mid),
                "飞书消息 ID 异常")
        if not slot.startswith("immediate-"):
            require(slot[:10] in days and row["at"][:10] == slot[:10], "历史轮次与日期不符")
    require(all(safe_event(e) == e for e in payload["events"]), "日志含未核验字段")
    return payload


def read_archive(config, path=None):
    path = ARCHIVE if path is None else path
    data = json.loads(path.read_text(encoding="utf-8"))
    require(data["sha256"] == checksum(data["payload"]), "历史快照校验失败")
    return validate(config, data["payload"])


def snapshot(config, path=None):
    path = ARCHIVE if path is None else path
    source = Path(config["state_dir"]) / "delivery.sqlite3"
    previous = read_archive(config, path) if path.exists() else None
    events = {canonical(e): e for e in previous["events"]} if previous else {}
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "原台账完整性检查失败")
        days = {d: json.loads(times) for d, times in db.execute("SELECT day,times FROM days ORDER BY day")}
        rows = [dict(zip(COLUMNS, row)) for row in db.execute(
            "SELECT key,slot,status,digest,message_id,at FROM deliveries ORDER BY at,key")]
        for file in sorted(report.channel_log_dir(config).glob("*/operations.jsonl")):
            for line in file.read_text(encoding="utf-8-sig").splitlines():
                if line.strip():
                    e = safe_event(json.loads(line))
                    events[canonical(e)] = e
    require(rows and events and days, "台账或日志为空，未覆盖历史快照")
    if previous:
        require(all(days.get(k) == v for k, v in previous["days"].items())
                and all(row in rows for row in previous["deliveries"]), "本机历史不完整或有差异，保留原快照")
    ordered = sorted(events.values(), key=lambda e: timestamp(e["at"]))
    payload = validate(config, dict(schema=1, channel=report.KEY, binding=report.BINDING,
                           exported_at=datetime.now(TZ).isoformat(timespec="seconds"),
                           days=days, deliveries=rows, events=ordered))
    # The live ledger contains final verdicts. Intermediate 'sent_unverified'
    # log entries must not become additional deliveries on the new computer.
    verified = {(r["slot"], r["message_id"]) for r in rows if r["status"] == "sent_verified"}
    logged = {(e["slot"], e["message_id"]) for e in ordered if e["status"] == "sent_verified"}
    require(verified == logged, "台账与已核验回执不一致，保留原快照")
    report.save_json(path, {"sha256": checksum(payload), "payload": payload})
    return read_archive(config, path)


def merge(config, payload):
    """Restore only absent rows. Roll the entire import back on any conflict."""
    validate(config, payload)
    counts = {"added_days": 0, "added_deliveries": 0}
    with closing(slots.database(config)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for day, times in payload["days"].items():
            row = db.execute("SELECT times FROM days WHERE day=?", (day,)).fetchone()
            if row is None:
                db.execute("INSERT INTO days(day,times) VALUES(?,?)", (day, canonical(times)))
                counts["added_days"] += 1
            else:
                require(json.loads(row[0]) == times, "同一日期已有不同的随机计划，已取消导入")
        for item in payload["deliveries"]:
            values = tuple(item[k] for k in COLUMNS)
            found = db.execute("SELECT key,slot,status,digest,message_id,at FROM deliveries "
                               "WHERE key=? OR slot=?", values[:2]).fetchall()
            if not found:
                db.execute("INSERT INTO deliveries(key,slot,status,digest,message_id,at) VALUES(?,?,?,?,?,?)",
                           values)
                counts["added_deliveries"] += 1
            else:
                require(found == [values], "已有同一轮次的不同投递记录，已取消导入")
        check_rows(db, payload)
    return counts


def check_rows(db, payload):
    for day, times in payload["days"].items():
        row = db.execute("SELECT times FROM days WHERE day=?", (day,)).fetchone()
        require(row and json.loads(row[0]) == times, "未完整导入日期计划")
    for row in payload["deliveries"]:
        found = db.execute("SELECT key,slot,status,digest,message_id,at FROM deliveries WHERE slot=?",
                           (row["slot"],)).fetchall()
        require(found == [tuple(row[k] for k in COLUMNS)], "未完整导入投递记录")


def verify_local(config, payload):
    db_path = Path(config["state_dir"]) / "delivery.sqlite3"
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        check_rows(db, payload)


def execute(config, action):
    report.validate_definition(config)
    result = {}
    if action == "export-history":
        payload = snapshot(config)
    else:
        payload = read_archive(config)
        if action == "import-history":
            from win32com.client import Dispatch
            service = Dispatch("Schedule.Service")
            service.Connect()
            name = config["schedule"]["windows_task_name"]
            tasks = [t for t in service.GetFolder("\\").GetTasks(1) if t.Name == name]
            require(not any(t.Enabled or t.State in (2, 4) for t in tasks),
                    "目标电脑任务正在运行或已启用，停止导入")
            result.update(merge(config, payload))
            verify_local(config, payload)
        elif action == "verify-local":
            verify_local(config, payload)
        else:
            require(action == "verify-history", "未知历史操作")
    statuses = {}
    for row in payload["deliveries"]:
        statuses[row["status"]] = statuses.get(row["status"], 0) + 1
    result.update(action=action, exported_at=payload["exported_at"], days=len(payload["days"]),
                  deliveries=len(payload["deliveries"]), statuses=statuses, events=len(payload["events"]),
                  sha256=checksum(payload), message_sent=False)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def check_host(config):
    """Offline checks only. DryRun is the separate live identity and OCR check."""
    from ...common.runtime import resolve_lark_cli
    from .douyin_ocr import ocr_engine
    report.validate_definition(config)
    machine = json.loads((WORKSPACE_ROOT / "machine.local.json").read_text(encoding="utf-8-sig"))
    expected = Path(machine["executables"]["python"]).with_name("pythonw.exe")
    require(expected.resolve() == Path(sys.executable).resolve(), "当前解释器与配置不符")
    require(Path(machine["codex_home"]).resolve() == WORKSPACE_ROOT and
            Path(machine["skills_repo"]).resolve() == SKILLS_ROOT, "请确认新机 Codex 主目录和 skills 路径")
    require(sys.platform == "win32" and datetime.now().astimezone().utcoffset() == timedelta(hours=8),
            "请使用北京时间的 Windows 主机")
    operator = SKILLS_ROOT / "usql-web-query-operator" / "scripts"
    sys.path.insert(0, str(operator))
    for package in ("win32api", "win32com.client", "cv2", "rapidocr_onnxruntime", "onnxruntime",
                    "playwright.sync_api", "read_dashboard.cli", "usql_web_query.query_auth"):
        try:
            importlib.import_module(package)
        except ImportError as exc:
            raise report.ReportError("缺少依赖或组件无法加载 " + str(exc.name or package)) from None
    from _shared.config import DEFAULT_ENV_FILE
    from _shared.browser import import_playwright, launch_browser
    require(DEFAULT_ENV_FILE.is_file() or (os.getenv("BAIJIA_USERNAME") and os.getenv("BAIJIA_PASSWORD")),
            "请在目标电脑配置 USQL_ENV_FILE，勿将凭据放入仓库")
    require(Path(resolve_lark_cli()).is_file(), "请安装原生 lark-cli.exe")
    log = report.channel_log_dir(config).resolve()
    require(log.drive and log.drive.lower() != os.environ.get("SystemDrive", "C:").lower()
            and not log.is_relative_to(Path("D:/GAOTU")) and log.anchor and Path(log.anchor).exists(),
            "请将 paths.push_log_root 指向可用的非系统盘日志目录")
    with import_playwright()() as pw:
        from _shared.config import DEFAULT_BROWSER_CHANNEL
        br = launch_browser(pw, False, DEFAULT_BROWSER_CHANNEL, None)
        br.close()
    ocr_engine()
    print(json.dumps(dict(ready=True, pythonw=str(expected), state_dir=config["state_dir"],
                          log_dir=str(log), browser=DEFAULT_BROWSER_CHANNEL, message_sent=False,
                          remote_identity_checked=False), ensure_ascii=False, indent=2))
    return 0
