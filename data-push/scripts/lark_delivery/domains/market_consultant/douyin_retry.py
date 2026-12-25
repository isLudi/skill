"""One retry allowance for the entire OCR broadcast, including confirmation."""
from __future__ import annotations

from datetime import datetime, timedelta
import json
import re
import subprocess
import threading
import time

from ...common.retry import is_transport
from .douyin_dashboard import ReportError, TemporaryError, TZ

DELAYS = (15, 30, 60)


def diagnosis(exc):
    """Keep machine-readable facts only. CLI exceptions can include raw arguments."""
    raw = str(exc)
    code = re.search(r'"code"\s*:\s*(\d+)', raw)
    http = re.search(r'\bHTTP(?: status)?[ :]+([45]\d\d)\b', raw, re.I)
    info = {"error_type": type(exc).__name__}
    if hasattr(exc, "dashboard_step"):
        info.update(dashboard_step=exc.dashboard_step, step_elapsed_s=exc.step_elapsed_s,
                    steps_s=exc.steps_s)
        limit = re.search(r"\bTimeout (\d+)ms\b", raw, re.I)
        if limit:
            info["timeout_ms"] = int(limit.group(1))
    if code:
        info["api_code"] = int(code.group(1))
    if http:
        info["http_status"] = int(http.group(1))
    if isinstance(exc, subprocess.TimeoutExpired):
        info["cause"] = "process_timeout"
    elif "confirmation_required" in raw or "high-risk-write" in raw:
        info["cause"] = "requires_confirmation"
    elif "missing_scope" in raw or info.get("http_status") in (401, 403):
        info["cause"] = "authorization"
    elif (info.get("http_status") == 429 or info.get("api_code") in (99991400, 99991401, 230020)
          or re.search(r'rate.limit|too many requests|\b429\b|限流', raw, re.I)):
        info["cause"] = "rate_limit"
    elif info.get("http_status") in (408, 500, 502, 503, 504):
        info["cause"] = "service"
    elif isinstance(exc, (TimeoutError, ConnectionError)) or type(exc).__name__ == "TimeoutError":
        info["cause"] = "timeout" if not isinstance(exc, ConnectionError) else "connection"
    elif re.search(r'context deadline exceeded|timed? out|timeout|deadline exceeded', raw, re.I):
        info["cause"] = "timeout"
    elif re.search(r'wsarecv|connection reset|forcibly closed|unexpected EOF', raw, re.I):
        info["cause"] = "connection_reset"
    elif re.search(r'no such host|name resolution|ERR_NAME_NOT_RESOLVED', raw, re.I):
        info["cause"] = "dns"
    elif is_transport(exc) or "net::ERR_" in raw:
        info["cause"] = "transport"
    elif isinstance(exc, (TemporaryError, json.JSONDecodeError)):
        info["cause"] = "incomplete_response"
    else:
        info["cause"] = "rejected_or_invalid"
    return info


class Budget:
    def __init__(self, emit, end=None):
        self.emit = emit
        self.end = end
        self.used = 0
        self.lock = threading.Lock()

    def run(self, stage, operation, *, deadline=None):
        while True:
            now = datetime.now(TZ)
            if (self.end and now >= self.end) or (deadline and now >= deadline):
                raise ReportError("已过本次允许时间，停止重试")
            start = time.monotonic()
            try:
                return operation()
            except Exception as exc:
                info = diagnosis(exc)
                elapsed = round(time.monotonic()-start, 2)
                with self.lock:
                    retry = (info["cause"] not in {"authorization", "requires_confirmation", "rejected_or_invalid"}
                             and self.used < len(DELAYS))
                    delay = DELAYS[self.used] if retry else 0
                    if info["cause"] == "rate_limit" or info.get("http_status") == 503:
                        delay = max(delay, 120)
                    after = datetime.now(TZ) + timedelta(seconds=delay)
                    retry = retry and (not self.end or after < self.end) and (not deadline or after < deadline)
                    if retry:
                        self.used += 1
                    self.emit("retry_wait" if retry else "step_failed", stage=stage, elapsed_s=elapsed,
                              retries_used=self.used, wait_s=delay if retry else 0, **info)
                if not retry:
                    raise
                time.sleep(delay)
