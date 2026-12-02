"""Run or reread one verified company gateway task."""

from __future__ import annotations

import time

from _shared.errors import UsageError
from ..agent_gateway import AgentGateway
from ..gateway_auth import GatewayError, expected_account
from ..models import RunSummary
from ..delivery import deliver
from ..query_receipt import acknowledge, reject, reserve
from ..query_trace_bridge import append_trace_stage, write_query_trace


def read_gateway_task(client, summary, timeout_ms, result_timeout_ms):
    summary.status, summary.engine_query_id = client.wait(summary.query_id, timeout_ms)
    if summary.status != "Success":
        summary.error_category = {"Failed": "query_log_error", "Cancelled": "cancelled", "Timeout": "poll_timeout"}.get(summary.status)
        summary.message = f"Gateway task status: {summary.status}."
        return
    summary.result_state = "result_unresolved"
    summary.result_state, summary.result_preview, summary.result_evidence = client.preview(summary.query_id, result_timeout_ms)
    summary.ok = True
    summary.message = "Exact-task gateway preview verified."


def gateway_summary(args, sql, directory, trace, trace_path, policy_hash, contract):
    start = time.monotonic()
    summary = RunSummary(False, "Error", "", str(directory), transport="agent-gateway",
                         requested_engine=args.engine, query_plan_contract=contract.to_summary() if contract else None)
    try:
        client = AgentGateway.connect(expected_account(args))
        append_trace_stage(trace, name="identity", status="success", details={"verified": True, "actor_sha256": client.actor, "transport": "agent-gateway"})
        write_query_trace(trace_path, trace)
        try:
            label, driver = client.select_engine(args.engine)
        except GatewayError as exc:
            if exc.code == "network_unavailable":
                raise GatewayError("gateway_network_unavailable") from None
            if exc.code == "http_error" and exc.status in {502, 503, 504}:
                raise GatewayError("gateway_http_unavailable", exc.status) from None
            raise
        summary.selected_engine_key, summary.selected_engine_label = args.engine, label
        receipt = reserve(directory, trace, trace_path, client.actor, "agent-gateway", args.engine, label, policy_hash, contract)
        summary.receipt_path = str(receipt)
        summary.submission_evidence = {"mechanism": "gateway_post", "attempt_count": 1, "request_path": "/sql/execute",
                                       "submitted_sql_sha256": trace["references"]["sql_sha256"], "submitted_engine": str(driver)}
        summary.status = "SubmissionUnknown"
        try:
            task_id = client.submit_once(sql, driver, args.submission_ack_timeout_ms / 1000)
        except GatewayError as exc:
            if exc.code in {"permission_denied", "auth_required", "rate_limited"}:
                reject(trace["trace_id"])
                summary.status = "Rejected"
            raise
        acknowledge(trace["trace_id"], task_id)
        summary.query_id = task_id
        summary.submission_evidence.update({"query_id_source": "gateway_response", "http_status": 200})
        append_trace_stage(trace, name="submission", status="success", details={"query_id": task_id, **summary.submission_evidence})
        write_query_trace(trace_path, trace)
        summary.status = "TaskStatusUnknown"
        read_gateway_task(client, summary, args.timeout_ms, args.result_api_timeout_ms)
        if contract:
            deliver(summary, client.page, contract.output, contract.execution_policy["max_direct_download_rows"],
                    contract.allow_download, args.download)
    except UsageError as exc:
        summary.message = str(exc)
        summary.error_category = exc.code if isinstance(exc, GatewayError) else "preflight_failed"
        if isinstance(exc, GatewayError):
            summary.error_details = {"source":"agent_gateway","code":exc.code,"http_status":exc.status,
                                     "platform_code":exc.platform_code,"phase":summary.status}
    summary.elapsed_seconds = round(time.monotonic() - start, 3)
    return summary
