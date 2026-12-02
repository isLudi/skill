"""Read the exact task recorded at submission, without executing SQL."""

from __future__ import annotations

import time
from pathlib import Path

from _shared.browser import import_playwright, launch_context
from _shared.errors import UsageError
from _shared.fs_utils import safe_artifact_dir
from ..agent_gateway import AgentGateway
from ..gateway_auth import account_digest, expected_account
from ..models import RunSummary
from ..delivery import deliver, web_reader
from ..query_auth import verify_query_identity
from ..query_receipt import read_receipt, runtime_output
from ..query_trace_bridge import append_trace_stage, bind_execution, bind_result_artifact, write_query_trace
from ..result_artifact import build_result_artifact, write_result_artifact
from ..result_resolution import resolve_result_state
from ..status_poller_api import _query_status_from_api, wait_for_query_result_evidence
from .gateway_run import read_gateway_task
from text2sql_core.trace import load_query_trace


def _read_web_task(args, summary, actor, expected, bound):
    playwright_api, _ = import_playwright(include_timeout_error=True)
    with playwright_api() as playwright:
        browser, context = launch_context(playwright, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            identity = verify_query_identity(page, expected)
            if account_digest(identity["account"]) != actor:
                raise UsageError("Receipt owner mismatch.")
            deadline = time.monotonic() + args.timeout_ms / 1000
            while time.monotonic() < deadline:
                status = _query_status_from_api(page, summary.query_id)
                if status:
                    summary.status = status[0]
                    if summary.status == "Success":
                        evidence = wait_for_query_result_evidence(page, summary.query_id, timeout_ms=args.result_api_timeout_ms,
                                                                  completion_source=status[3])
                        state, preview, evidence = resolve_result_state(evidence, None, completion_source=status[3], ui_requested=False)
                        summary.result_state, summary.result_preview, summary.result_evidence = state, preview, evidence
                        summary.ok = state != "result_unresolved"
                        if args.command == "read-result":
                            deliver(summary, web_reader(page), bound["output"], bound["row_cap"], bound["allow_download"],
                                    args.download)
                    if summary.status in {"Success", "Failed", "Cancelled"}:
                        return
                time.sleep(min(1, max(0, deadline - time.monotonic())))
            summary.status = "Timeout"
        finally:
            browser.close()


def cmd_resume(args):
    bound, task = read_receipt(args.receipt)
    if args.command == "read-result":
        out = bound.get("output")
        if not out or out["purpose"] not in {"rows", "file"}:
            raise UsageError("Original receipt does not declare full rows or file output.")
        if (out["purpose"] == "file") != args.download or (args.download and not bound.get("allow_download")):
            raise UsageError("Original file permission and --download must match.")
    expected = expected_account(args)
    if bound["actor"] != account_digest(expected):
        raise UsageError("Expected account differs from the original submission.")
    trace = load_query_trace_path(bound, task)
    directory = safe_artifact_dir(runtime_output(args.artifacts_dir))
    summary = RunSummary(False, "TaskStatusUnknown", "", str(directory), query_id=task, transport=bound["transport"],
                         requested_engine=bound["engine"], selected_engine_key=bound["engine"], selected_engine_label=bound["label"],
                         receipt_path=str(args.receipt))
    start = time.monotonic()
    try:
        if summary.transport == "agent-gateway":
            client = AgentGateway.connect(expected)
            if client.actor != bound["actor"]:
                raise UsageError("Gateway receipt owner mismatch.")
            read_gateway_task(client, summary, args.timeout_ms, args.result_api_timeout_ms)
            if args.command == "read-result":
                deliver(summary, client.page, bound["output"], bound["row_cap"], bound["allow_download"], args.download)
        elif summary.transport == "web":
            _read_web_task(args, summary, bound["actor"], expected, bound)
        else:
            raise UsageError("Unsupported receipt transport.")
    except UsageError as exc:
        summary.message = str(exc)
    if args.command == "read-result" and summary.delivery is None:
        summary.delivery = {"purpose": bound["output"]["purpose"], "status": "blocked", "complete": False,
                            "reason": summary.error_category or summary.result_state or summary.status}
    summary.elapsed_seconds = round(time.monotonic() - start, 3)
    artifact = build_result_artifact(trace_id=trace["trace_id"], domain=bound["domain"], plan_id=bound["plan_id"],
        sql_sha256=bound["sql_sha256"], policy_report_sha256=bound["policy_sha256"], ok=summary.ok, status=summary.status,
        query_id=task, transport=summary.transport, engine_query_id=summary.engine_query_id, requested_engine=bound["engine"],
        selected_engine_key=bound["engine"], selected_engine_label=bound["label"], history_engine=None, query_duration_seconds=None,
        elapsed_seconds=summary.elapsed_seconds, result_preview=summary.result_preview, result_state=summary.result_state,
        result_evidence=summary.result_evidence, delivery=summary.delivery, download_path=summary.download_path, expected_columns=bound["columns"])
    write_result_artifact(directory / "result_artifact.json", artifact)
    bind_execution(trace, status=summary.status, query_id=task, engine=bound["engine"],
                   elapsed_seconds=summary.elapsed_seconds, policy_report_sha256=bound["policy_sha256"])
    append_trace_stage(trace, name="resume", status="success" if summary.ok else "error", details={"query_id": task, "submitted": False})
    bind_result_artifact(trace, artifact_id=artifact["artifact_id"], artifact_sha256=artifact["artifact_sha256"])
    write_query_trace(directory / "query_trace.json", trace)
    summary.provenance = {"result_artifact": {"path": str(directory / "result_artifact.json")},
                          "query_trace": {"path": str(directory / "query_trace.json")}}
    print(summary.to_json())
    return 0 if summary.ok else 1


def load_query_trace_path(bound, task):
    try:
        trace = load_query_trace(Path(bound["trace_path"]))
    except (OSError, ValueError):
        raise UsageError("The original verified QueryTrace is unavailable.") from None
    refs = trace["references"]
    if (trace["trace_id"], trace["domain"], refs.get("sql_sha256"), refs.get("plan_sha256")) != (
            bound["trace"], bound["domain"], bound["sql_sha256"], bound["plan_sha256"]):
        raise UsageError("Original QueryTrace differs from the receipt binding.")
    execution_task = (trace.get("execution") or {}).get("query_id")
    policy_matches = any(stage.get("name") == "sql_policy" and stage.get("status") == "success"
                         and stage.get("details", {}).get("report_sha256") == bound["policy_sha256"]
                         for stage in trace["stages"])
    if not policy_matches or refs.get("plan_id") != bound["plan_id"] or (execution_task and execution_task != task):
        raise UsageError("Original policy, plan or task differs from the receipt binding.")
    return trace
