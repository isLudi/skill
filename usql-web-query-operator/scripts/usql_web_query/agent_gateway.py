"""Small allowlisted transport for the company CAS-authenticated SQL gateway."""

from __future__ import annotations

import json
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .engine import engine_label_matches, recognize_engine_value
from .gateway_auth import GatewayError, TrustedRedirect, credential, request_json, verify_account
from .status_poller_api import _non_negative_int, _result_headers, _result_total_rows

BASE = "https://agent-gw.baijia.com/uanalysis-sql/cas_cli"
PREVIEW_SIZE = 10


class AgentGateway:
    def __init__(self, token, actor):
        self._token = token
        self.actor = actor
        self._opener = build_opener(TrustedRedirect())

    @classmethod
    def connect(cls, expected):
        token = credential()
        return cls(token, verify_account(token, expected))

    def _request(self, path, *, body=None, query=None, timeout=15):
        url = BASE + path
        if query:
            url += "?" + urlencode(query)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = Request(url, data=data, headers={"Accept": "application/json", "Content-Type": "application/json",
                      "X-Invoke-Host": "bdg-da-gateway.baijia.com", "Agent-Auth-Type": "2",
                      "Agent-Auth-Token": self._token})
        from _shared.push_request_pacing import before_request, signal_cooldown
        before_request("gateway " + path)
        try:
            payload = request_json(self._opener, req, timeout=max(timeout, 0.001))
        except GatewayError as exc:
            signal_cooldown(exc.status)
            raise
        if payload.get("status") != "success" or payload.get("errorCode") not in (0, None):
            code = str(payload.get("errorCode", ""))
            msg = str(payload.get("msg") or payload.get("message") or "")
            if code in {"401", "700"}:
                raise GatewayError("auth_required")
            if code == "403" or "无权限" in msg or "没有权限" in msg:
                raise GatewayError("permission_denied")
            raise GatewayError("platform_request_failed", platform_code=code)
        return payload.get("data")

    def select_engine(self, engine):
        def leaves(nodes):
            if not isinstance(nodes, list):
                raise GatewayError("invalid_driver_tree")
            for node in nodes:
                if not isinstance(node, dict):
                    raise GatewayError("invalid_driver_tree")
                children = node.get("children") or node.get("instanceKey")
                if isinstance(children, list) and children:
                    yield from leaves(children)
                else:
                    yield node

        matches = []
        for leaf in leaves(self._request("/driverSelect")):
            label = leaf.get("name") or leaf.get("label")
            value = leaf.get("value")
            if isinstance(label, str) and engine_label_matches(engine, label):
                if type(value) not in {int, str} or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(value)):
                    raise GatewayError("invalid_driver_id")
                known = recognize_engine_value(str(value))
                if known and known != engine:
                    raise GatewayError("driver_identity_conflict")
                matches.append((label, value))
        if len(matches) != 1:
            raise GatewayError("engine_missing_or_ambiguous")
        return matches[0]

    def submit_once(self, sql, driver, timeout):
        data = self._request("/sql/execute", body={"sql": sql, "params": [], "type": driver,
                             "contextSql": sql, "beginLine": 1}, timeout=timeout)
        if not isinstance(data, list) or len(data) != 1 or not re.fullmatch(r"[1-9]\d{0,19}", str(data[0])):
            raise GatewayError("submission_unknown")
        return str(data[0])

    def wait(self, task, timeout_ms):
        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "Timeout", None
            data = self._request("/log/get", query={"id": task, "beginPos": 0}, timeout=min(15, remaining))
            if not isinstance(data, dict):
                raise GatewayError("invalid_task_status")
            verify_task(data, task)
            status = str(data.get("taskStatus"))
            if status in {"3", "4", "5"}:
                engine_id = data.get("queryId")
                if not engine_id and isinstance(data.get("data"), str):
                    match = re.search(r"\bqueryId\s*[:=]\s*([A-Za-z0-9_-]{1,128})\b", data["data"], re.I)
                    engine_id = match[1] if match else None
                if not isinstance(engine_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", engine_id):
                    engine_id = None
                return {"3": "Success", "4": "Failed", "5": "Cancelled"}[status], engine_id
            if status not in {"1", "2"}:
                raise GatewayError("invalid_task_status")
            time.sleep(min(1.0, max(0, deadline - time.monotonic())))

    def page(self, task, offset, size):
        return self._request("/result/list", body={"id": task, "beginPos": offset, "pageSize": size}, timeout=30)

    def preview(self, task, timeout_ms):
        deadline = time.monotonic() + timeout_ms / 1000
        while (remaining := deadline - time.monotonic()) > 0:
            data = self._request("/result/list", body={"id": task, "beginPos": 0, "pageSize": PREVIEW_SIZE},
                                 timeout=min(15, remaining))
            if isinstance(data, dict):
                verify_task(data, task)
                if data.get("runStatus") not in (1, 2, "1", "2") and "meta" in data and "data" in data:
                    return gateway_result(data)
            time.sleep(min(0.5, max(0, deadline - time.monotonic())))
        raise GatewayError("result_unresolved")


def verify_task(data, expected):
    for key in ("taskId", "task_id"):
        if data.get(key) is not None and str(data[key]) != expected:
            raise GatewayError("task_identity_conflict")


def gateway_result(data):
    rows, meta = data.get("data"), data.get("meta")
    if data.get("runStatus") not in (None, 3, "3") or not isinstance(rows, list) or not isinstance(meta, list):
        raise GatewayError("result_unresolved")
    headers = _result_headers(meta, [])
    if ((not headers and (rows or _result_total_rows(data) != 0)) or len(headers) != len(meta)
            or len(set(headers)) != len(headers) or len(rows) > PREVIEW_SIZE):
        raise GatewayError("result_schema_unverified")
    visible = []
    for row in rows:
        if isinstance(row, dict) and set(row) == set(headers):
            row = [row[name] for name in headers]
        if not isinstance(row, list) or len(row) != len(headers):
            raise GatewayError("result_schema_unverified")
        visible.append(row)
    count = len(visible)
    total = _result_total_rows(data)
    more = data.get("hasMore")
    counts = [_non_negative_int(data[k]) for k in ("records", "total", "totalCount", "rowCount", "count", "totalNum")
              if data.get(k) is not None]
    if (None in counts or len(set(counts)) > 1 or (more is not None and type(more) is not bool)
            or (total is not None and (count > total or (more is not None and more != (total > count))))):
        raise GatewayError("result_count_conflict")
    complete = count == total if total is not None else more is False
    if not count and not complete:
        raise GatewayError("result_unresolved")
    preview = {"headers": headers, "rows": visible, "row_count_visible": count, "no_more": complete}
    evidence = {"source": "gateway_api", "http_status": 200, "meta_count": len(headers),
                "row_count_page": count, "total_rows": total, "completion_source": "gateway_log"}
    return ("success_with_rows" if count else "success_empty_verified"), preview, evidence
