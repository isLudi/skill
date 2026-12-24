"""Upstream and bot-identity checks that do not read the clock.

Split out of ``scheduler`` along the upstream-readiness boundary to keep that
module inside the layout size limit. The checks that do call the clock
(``upstream_ready``, ``operator``, ``operator_reply``, ``volume_upstream_ready``)
stay in ``scheduler``: the test suite patches the scheduler's clock and
operator seams, and moving those would silently bypass every such patch.
"""
from __future__ import annotations

import json
from pathlib import Path

from ...common import feishu as gp
from ...common.retry import retry_transport
from ...common.runtime import LarkTransportError
from ...integrations.push_executions import candidates, first_complete
from . import lead_upstream as lu
from . import volume_upstream as vu
from .window import TZ


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def execution_candidates(history, cfg, slot):
    u = cfg["upstream"]
    scope = history["scope"]
    for k in ("project_id", "folder", "menu_id", "task_name", "task_id", "nezha_task_id"):
        if scope.get(k) != u[k]:
            raise ValueError("upstream scope drift: " + k)
    schedule = history["task_schedule"]
    if (history["identity"].get("name") != u["owner"] or schedule.get("supervisor") != u["owner"]
            or schedule.get("scheduleId") != u["schedule_id"] or schedule.get("scheduleFrequency") != "4h"):
        raise ValueError("upstream identity or schedule drift")
    stamp = slot.strftime("%Y-%m-%d %H:%M:%S")
    return candidates(history["executions"], u, stamp, market_slot=True)


def validate_history(history, cfg, slot):
    return execution_candidates(history, cfg, slot)[0]


def verify_history(history, cfg, slot, fetch_log, parse_log):
    def verify(execution):
        directory = fetch_log(execution)
        return parse_log(read_json(directory / "execution.json"), directory, cfg, slot, execution)

    return first_complete(execution_candidates(history, cfg, slot), verify)


def parse_complete_log(doc, directory, cfg, slot, execution):
    return lu.parse_complete_log(doc, directory, cfg, slot, execution, validate_history, TZ)


def parse_volume_log(doc, directory, cfg, slot, execution):
    return vu.parse_volume_log(doc, directory, cfg, slot, execution, validate_history, TZ)


def require_shared_periods(lead_evidence, volume_evidence):
    if sorted(volume_evidence["periods"]) != sorted((lead_evidence.get("periods") or {}).keys()):
        raise ValueError("lead and volume upstream periods disagree")


def verify_bot(cfg):
    def _check_identity():
        status = json.loads(gp.run_lark(["auth", "status", "--json", "--verify"], timeout=60))
        bot = status.get("identities", {}).get("bot", {})
        open_id = bot.get("openId")
        app_name = bot.get("appName")
        if (open_id and open_id != cfg["bot_open_id"]) or (app_name and app_name != cfg["bot_name"]):
            raise ValueError("configured bot identity changed")
        if not bot.get("verified"):
            raise LarkTransportError("configured bot identity verification temporarily unavailable")
        if open_id != cfg["bot_open_id"] or app_name != cfg["bot_name"]:
            raise ValueError("configured bot identity changed")

    retry_transport(_check_identity)
    retry_transport(lambda: gp.verify_chat(cfg["chat_id"], cfg["chat_name"], "bot", 60))
