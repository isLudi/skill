"""Scope-bound text delivery with independent scheduled and one-time request keys."""
from __future__ import annotations

from contextlib import closing, contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import sys
from time import perf_counter
import uuid

from ...common import im, resend
from ...common.push_log import log_root
from ...common.runtime import run_lark
from ...core import catalog
from . import douyin_slots as slots
from .douyin_dashboard import TZ, ReportError, TemporaryError, current_period, read_live, render, require
from .douyin_retry import Budget, diagnosis

KEY = "market_consultant/douyin_after_refund"
# Pin the destination, sender, dashboard, metric label, windows and local state.
# Windows activation and the separate enabled switch are both required to deliver.
BINDING = "41d52d316cec7cd6221506778281123b1fb24df448e059f6ba09317eea1db5c7"


def validate_definition(definition):
    frozen = {**definition, "schedule": dict(definition["schedule"])}
    # Bind the entire runtime suffix and require it under this checkout's home.
    state = Path(definition["state_dir"])
    require(state.is_absolute() and state.is_relative_to(catalog.WORKSPACE_ROOT), "推送状态目录不在当前 Codex 主目录")
    frozen["state_dir"] = "{codex_home}/" + state.relative_to(catalog.WORKSPACE_ROOT).as_posix()
    enabled = frozen["schedule"].pop("enabled")
    digest = hashlib.sha256(json.dumps(frozen, sort_keys=True).encode("ascii")).hexdigest()
    require(digest == BINDING and type(enabled) is bool, "看板、群或计划配置与核验版本不一致")


def channel_log_dir(config):
    try:
        root = log_root()
    except ValueError:
        root = Path("D:/CodexLogs/data-push")
    return root / config["domain"] / config["channel_id"]


def log(config, status, **fields):
    now = datetime.now(TZ)
    try:
        directory = channel_log_dir(config) / now.date().isoformat()
        directory.mkdir(parents=True, exist_ok=True)
        event = dict(at=now.isoformat(), status=status, **fields)
        with (directory / "operations.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        print("推送日志无法写入，请检查本机日志目录")


@contextmanager
def protected(config, operation):
    try:
        yield
    except Exception as exc:
        reason = str(exc) if isinstance(exc, ReportError) else type(exc).__name__
        log(config, "blocked", operation=operation, reason=reason)
        raise ReportError(f"{operation}失败，{reason}") from None


def new_budget(config, slot, end=None):
    return Budget(lambda event, **data: log(config, event, slot=slot, **data), end=end)


def verify_recipient(config, target, budget):
    sender = config["sender"]
    actor = budget.run("identity", lambda: json.loads(run_lark(["whoami", "--as", "bot"], timeout=15)))
    require(actor["identity"] == "bot" and actor["appId"] == sender["app_id"], "飞书机器人身份不符")
    chat = budget.run("chat", lambda: im.verify_chat(target["chat_id"], target["display_name"], "bot", 30))
    require(not chat["name_changed"], "飞书群名发生变化，需核实目标群")
    budget.run("membership", lambda: im.verify_sender_membership(target["chat_id"], sender["open_id"], 30))


def prepare(definition, target, *, channel=None, report_type="auto", state_dir=None, period=None,
            with_recipient=False, budget=None, **kwargs):
    with protected(definition, "读取看板"):
        require(Path(sys.executable).name.lower() == "pythonw.exe", "请使用 pythonw.exe")
        require(period is None and report_type == "auto" and channel in (None, definition["channel"]),
                "仅支持本周五期次的抖音私信退后单效")
        require(target == definition["targets"][0], "群配置不一致")
        budget = budget or new_budget(definition, "preview")
        # Create and use ONNX sessions on the same thread. Only IM reads run
        # concurrently; model construction is deferred until a frame is ready.
        with ThreadPoolExecutor(max_workers=1) as pool:
            member = pool.submit(verify_recipient, definition, target, budget) if with_recipient else None
            snapshot = budget.run("dashboard", lambda: read_live(definition, current_period()))
            if member:
                member.result()
        require(snapshot["period"] == current_period() and snapshot.get("ocr_verified") is True,
                "跨周或 OCR 未核验")
        text = render(definition, snapshot["period"], snapshot["values"])
        log(definition, "ocr_verified", period=snapshot["period"], task_ids=snapshot["task_ids"],
            timings_s=snapshot.get("timings_s"), steps_s=snapshot.get("steps_s"))
        return {**snapshot, "text": text, "definition": definition, "target": target, "recipient_verified": with_recipient,
                "_budget": budget, "directory": Path(state_dir or definition["state_dir"])}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(raw, encoding="utf-8")
    tmp.replace(path)
    require(json.loads(path.read_text(encoding="utf-8")) == data, "结果文件回读失败")


def write_preview(context):
    with protected(context["definition"], "保存预览"):
        folder = context["directory"] / datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")
        folder.mkdir(parents=True, exist_ok=False)
        path = folder / "preview.txt"
        path.write_text(context["text"], encoding="utf-8")
        require(path.read_text(encoding="utf-8") == context["text"], "预览文字回读失败")
        public = {k: v for k, v in context.items() if k not in ("definition", "directory", "_budget")}
        save_json(folder / "preview.json", dict(public, message_sent=False))
        print(context["text"])
        return [str(path), str(folder / "preview.json")]


def message_args(context, key):
    return ["im", "+messages-send", "--chat-id", context["target"]["chat_id"],
            "--text", context["text"], "--idempotency-key", key, "--as", "bot", "--format", "json"]


def dry_run(context, key=None):
    config, target = context["definition"], context["target"]
    with protected(config, "飞书预检"):
        budget = context["_budget"]
        if not context.get("recipient_verified"):
            verify_recipient(config, target, budget)
        key = key or slots.delivery_key(config, "preview")
        result = budget.run("dry_run", lambda: json.loads(run_lark(
            message_args(context, key) + ["--dry-run"], timeout=20)))
        require(result.get("ok") is True and result.get("dry_run") is True and result.get("identity") == "bot",
                "飞书未确认预演")
        api, = result["data"]["api"]
        body = api["body"]
        require(api["params"]["receive_id_type"] == "chat_id" and body["receive_id"] == target["chat_id"]
                and body["uuid"] == key and body["msg_type"] == "text"
                and json.loads(body["content"]) == {"text": context["text"]}, "飞书消息预演不一致")
        log(config, "dry_run_verified", key=key, message_sent=False)


def message_matches(context, msg):
    content = msg.get("content")
    if isinstance(content, str) and content.startswith("{"):
        content = json.loads(content)
    if isinstance(content, dict):
        content = content.get("text")
    return (msg.get("chat_id") == context["target"]["chat_id"]
            and msg.get("sender", {}).get("open_bot_id") == context["definition"]["sender"]["open_id"]
            and msg.get("msg_type") == "text" and msg.get("deleted") is False and content == context["text"])


def readback(context, message_id):
    result = json.loads(run_lark(["im", "+messages-mget", "--message-ids", message_id,
                                  "--no-reactions", "--as", "bot", "--format", "json"], timeout=30))
    require(result["ok"] is True and result["identity"] == "bot", "无法核对飞书回执")
    if not result["data"].get("messages"):
        raise TemporaryError("消息暂时不可见")
    msg, = result["data"]["messages"]
    require(msg["message_id"] == message_id and message_matches(context, msg),
            "消息、目标群、发送人或正文回读不符")
    return msg


def find_delivery(context, started):
    """Only after a lost send reply, check the exact group and short dispatch interval."""
    result = json.loads(run_lark(["im", "+chat-messages-list", "--chat-id", context["target"]["chat_id"],
                                  "--start", started.isoformat(timespec="seconds"), "--order", "desc",
                                  "--as", "bot", "--format", "json", "--no-reactions"], timeout=25))
    require(result["ok"] is True and result["identity"] == "bot" and result["data"]["has_more"] is False,
            "群消息回查不完整，停止再次发送")
    matches = [m["message_id"] for m in result["data"]["messages"] if message_matches(context, m)]
    require(len(matches) <= 1, "本次正文在群中有多条匹配，停止再次发送")
    return matches[0] if matches else None


def deliver(context, slot, chosen, end, db, key):
    require(context["definition"]["schedule"]["enabled"] is True, "定时投递尚未启用")
    return _deliver_verified(context, slot, chosen, end, db, key)


def _deliver_verified(context, slot, chosen, end, db, key):
    config = context["definition"]
    budget = context.setdefault("_budget", new_budget(config, slot, end))
    dry_run(context, key)
    with protected(config, "飞书投递"):
        read_at = datetime.fromisoformat(context["read_at"])
        started = datetime.now(TZ)
        require(chosen <= started < end and timedelta(0) <= started-read_at < timedelta(minutes=2)
                and context.get("ocr_verified") is True, "取数超时或不在本次时间段")
        deadline = min(end, read_at + timedelta(minutes=4))
        args = message_args(context, key)
        dispatches = 0

        def dispatch():
            nonlocal dispatches
            if dispatches:
                state, known = db.execute("SELECT status,message_id FROM deliveries WHERE key=?", (key,)).fetchone()
                if resend.decide(state, known) != resend.RESEND:
                    require(bool(known), "已确认投递，缺少回执，禁止重发")
                    return known
                recovered = find_delivery(context, started)
                if recovered:
                    log(config, "recovered", slot=slot, message_id=recovered)
                    return recovered
            require(catalog.load_channel(KEY) == config and current_period() == context["period"]
                    and datetime.now(TZ) < deadline, "配置、期次已变化或本次已超时")
            if not dispatches:
                slots.mark_sending(db, key, context["text"])
            dispatches += 1
            log(config, "dispatch", slot=slot, attempt=dispatches, key=key)
            reply = json.loads(run_lark(args, timeout=50))
            require(reply.get("ok") is True and reply.get("identity") == "bot" and not reply.get("dry_run"),
                    "飞书发送响应身份或状态有误")
            mid = im._message_id(reply.get("data"))
            if not re.fullmatch(r"om_[a-zA-Z0-9_-]+", mid or ""):
                raise TemporaryError("未收到可核验的消息 ID")
            return mid

        try:
            mid = budget.run("dispatch", dispatch, deadline=deadline)
        except Exception as exc:
            if not dispatches:
                raise
            info = diagnosis(exc)
            slots.record(db, key, "uncertain")
            log(config, "uncertain", slot=slot, **info)
            raise ReportError(f"未确认送达（{info['cause']}），已停止发送") from None
        slots.record(db, key, "sent_unverified", mid)
        log(config, "sent_unverified", slot=slot, message_id=mid)
        message = budget.run("readback", lambda: readback(context, mid))
        if isinstance(message, dict):
            context["sent_at"] = message.get("create_time")
            link = message.get("message_app_link", "")
            if link and re.fullmatch(r"https://applink\.feishu\.cn/client/chat/open\?openChatId=oc_\w+&messageId=om_\w+", link):
                context["message_app_link"] = link
        slots.record(db, key, "sent_verified", mid)
        log(config, "sent_verified", slot=slot, message_id=mid, retries=budget.used, dispatches=dispatches)
        return mid


def send_now(definition, target, request_id, *, preflight=False):
    """Bound CLI checks --confirm-send before dispatching a one-time request."""
    with protected(definition, "单次播报"):
        validate_definition(definition)
        require(re.fullmatch(r"[A-Za-z0-9_-]{8,80}", request_id or ""), "单次请求 ID 无效")
        require(target == definition["targets"][0], "群配置不一致")
        label = "immediate-" + request_id
        key = slots.delivery_key(definition, label)
        if preflight:
            context = prepare(definition, target, with_recipient=True)
            dry_run(context, key)
            print(context["text"])
            return 0
        started = datetime.now(TZ)
        end = started + timedelta(minutes=8)
        budget = new_budget(definition, label, end)
        with closing(slots.database(definition)) as db:
            require(slots.claim(db, key, label), "该请求已尝试，禁止重发")
            log(definition, "started", slot=label)
            try:
                context = prepare(definition, target, with_recipient=True, budget=budget)
                mid = _deliver_verified(context, label, started, end, db, key)
            except Exception:
                with db:
                    db.execute("UPDATE deliveries SET status='failed' WHERE key=? AND status='reading'", (key,))
                log(definition, "stopped", slot=label, retries=budget.used)
                raise
            receipt = dict(status="sent_verified", message_id=mid, chat_id=target["chat_id"],
                           retries=budget.used, sent_at=context.get("sent_at"), message_app_link=context.get("message_app_link"),
                           verified_at=datetime.now(TZ).isoformat(timespec="seconds"),
                           read_at=context["read_at"], task_ids=context["task_ids"], text=context["text"])
            print(json.dumps(receipt, ensure_ascii=False))
            save_json(Path(definition["state_dir"]) / "immediate" / request_id / "receipt.json", receipt)
        return 0


def attempt(definition, target, slot):
    chosen, end, label = slot
    key = slots.delivery_key(definition, label)
    with closing(slots.database(definition)) as db:
        if not slots.claim(db, key, label):
            log(definition, "already_attempted", slot=label)
            return 0
        log(definition, "started", slot=label, minute=chosen.isoformat())
        try:
            require(catalog.load_channel(KEY) == definition, "等待期间配置已变化")
            result = prepare(definition, target, with_recipient=True, budget=new_budget(definition, label, end))
            deliver(result, label, chosen, end, db, key)
        except Exception:
            with db:
                db.execute("UPDATE deliveries SET status='failed' WHERE key=? AND status='reading'", (key,))
            log(definition, "stopped", slot=label)
            raise
        return 0


def schedule(definition, target, *, preflight=False):
    with protected(definition, "定时播报"):
        require(Path(sys.executable).name.lower() == "pythonw.exe", "请使用 pythonw.exe")
        if preflight:
            dry_run(prepare(definition, target, with_recipient=True))
            return 0
        require(definition["schedule"]["enabled"] is True, "定时投递尚未启用")
        started = datetime.now(TZ)
        slot = slots.wait_for_slot(definition, started)
        if slot is None:
            log(definition, "outside_window")
            return 0
        return attempt(definition, target, slot)


def simulate(config):
    """Run three fresh read/OCR/dry-run cycles now. Never wait, claim or send."""
    with protected(config, "模拟运行"):
        validate_definition(config)
        day = datetime.now(TZ).date()
        while not slots.bounds(config, day):
            day += timedelta(days=1)
        plan = slots.draw(config, day)
        directory = Path(config["state_dir"]) / "simulations" / datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")
        path = directory / "simulation.json"
        report = {"mode": "simulation", "message_sent": False, "planned_day": day.isoformat(),
                  "simulated_times": [t.strftime("%H:%M") for t in plan], "checks": []}
        save_json(path, report)
        for idx, chosen in enumerate(plan, 1):
            started = perf_counter()
            result = prepare(config, config["targets"][0], with_recipient=True)
            key = slots.delivery_key(config, f"simulation-{chosen.date()}-{idx}")
            dry_run(result, key)
            check = {k: result[k] for k in ("period", "read_at", "text", "ocr_verified", "task_ids", "values", "timings_s")}
            check.update(simulated_time=chosen.strftime("%H:%M"), dry_run_verified=True,
                         elapsed_seconds=round(perf_counter()-started, 2))
            report["checks"].append(check)
            save_json(path, report)
            print("模拟 " + check["simulated_time"] + "\n" + check["text"], flush=True)
        print(path)
        return 0
