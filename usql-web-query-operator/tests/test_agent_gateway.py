"""Transport, ledger and backwards-compatible ResultArtifact regressions."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from usql_web_query import gateway_auth
from usql_web_query.agent_gateway import AgentGateway, gateway_result
from usql_web_query.cli import main
from usql_web_query.gateway_auth import GatewayError, TrustedRedirect, account_digest
from usql_web_query.query_contract import exact_sql_sha256
from usql_web_query.query_receipt import operation_lock, read_receipt
from usql_web_query.result_artifact import result_artifact_sha256, validate_result_artifact
from urllib.request import Request


class CasCliRenewalTests(unittest.TestCase):
    def test_credential_refreshes_only_below_thirty_minutes_on_either_status_stream(self):
        cases = [
            ("", "Token: 有效 (29分钟后过期)", True),
            ("CLI notice", "Token: 有效 (29分钟后过期)", True),
            ("", "Token: 有效 (30分钟后过期)", False),
            ("Token: 29 minutes remaining", "CLI notice", True),
            ("Token: 31 minutes left", "", False),
        ]
        for stdout, stderr, should_refresh in cases:
            with self.subTest(stdout=stdout, stderr=stderr):
                actions = []

                def run(argv, **kwargs):
                    action = argv[-1]
                    actions.append(action)
                    if action == "status":
                        return Mock(returncode=0, stdout=stdout, stderr=stderr)
                    return Mock(returncode=0, stdout="fixture-token\n", stderr="diagnostic")

                with patch.object(gateway_auth, "cas_command", return_value=["fixture-cli"]), \
                        patch.object(gateway_auth.subprocess, "run", side_effect=run):
                    self.assertEqual(gateway_auth.credential(), "fixture-token")
                expected = ["status", "refresh", "access_token"] if should_refresh else ["status", "access_token"]
                self.assertEqual(actions, expected)

    def test_credential_rejects_token_shaped_stderr_when_token_stdout_is_empty(self):
        responses = [
            Mock(returncode=0, stdout="", stderr="Token: 45 minutes left"),
            Mock(returncode=0, stdout="", stderr="fixture-diagnostic"),
        ]
        with patch.object(gateway_auth, "cas_command", return_value=["fixture-cli"]), \
                patch.object(gateway_auth.subprocess, "run", side_effect=responses), \
                self.assertRaisesRegex(GatewayError, "cas_auth_required"):
            gateway_auth.credential()


class GatewayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sql = "SELECT 1 AS n LIMIT 10"
        (self.root / "query.sql").write_text(self.sql, encoding="utf-8")
        self.plan = {"schema_version": "2.0.0", "domain": "qingcheng", "status": "executable",
                     "unresolved_slots": [], "diagnostics": [], "sql_sha256": exact_sql_sha256(self.sql),
                     "execution_policy": {"execution_mode": "exploratory", "allow_download": False,
                                          "requires_preview": True, "max_direct_download_rows": 10}}
        self.plan_file = self.root / "plan.json"
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        self.client = AgentGateway("fixture-value", account_digest("fixture-account"))
        self.events = []
        self.failure = None
        self.results = {"meta": [{"name": "n"}], "data": [["example-sensitive-row"]], "records": 1, "hasMore": False}
        self.patch("usql_web_query.query_receipt.LEDGER_PATH", self.root / "ledger.db")
        self.connect = self.patch("usql_web_query.agent_gateway.AgentGateway.connect", return_value=self.client)
        self.patch_object = patch.object(self.client, "_request", side_effect=self.reply)
        self.patch_object.start()
        self.addCleanup(self.patch_object.stop)
        self.common = ["--username", "fixture-account", "--env-file", str(self.root / "no.env"),
                       "--artifacts-dir", str(self.root / "runs")]
        self.run_args = ["run", "--transport", "agent-gateway", "--sql-file", str(self.root / "query.sql"),
                         "--query-plan", str(self.plan_file), *self.common]

    def patch(self, name, *args, **kwargs):
        p = patch(name, *args, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def reply(self, path, **kwargs):
        self.events.append((path, kwargs))
        if path == self.failure:
            raise GatewayError("network_or_tls_error")
        if path == "/driverSelect":
            return [{"name": "Presto", "value": 3}, {"children": [{"name": "Presto_lakehouse", "value": 10}]}]
        if path == "/sql/execute":
            return [79]
        if path == "/log/get":
            return {"taskStatus": 3, "taskId": 79, "queryId": "engine_abc"}
        if path == "/result/list":
            return self.results
        self.fail(f"Unexpected route: {path}")

    def cli(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(args)
        return code, json.loads(out.getvalue()) if out.getvalue().strip().startswith("{") else None

    def test_run_resume_one_submission_same_task_and_no_rows_in_receipts(self):
        code, result = self.cli(self.run_args)
        self.assertEqual(code, 0)
        self.assertEqual(result["engine_query_id"], "engine_abc")
        self.assertEqual(result["query_id"], "79")
        artifact = json.loads(Path(result["provenance"]["result_artifact"]["path"]).read_text())
        validate_result_artifact(artifact)
        self.assertEqual(artifact["result"]["source"], "gateway_api")
        self.assertIsNone(artifact["editor"])
        self.assertIsNone(artifact["result"]["ui_state"])
        self.assertNotIn("example-sensitive-row", json.dumps(artifact))
        receipt = Path(result["receipt_path"])
        bound, task = read_receipt(receipt)
        self.assertEqual((task, bound["sql_sha256"]), ("79", exact_sql_sha256(self.sql)))
        self.assertNotIn("fixture-value", repr(bound))
        code, resumed = self.cli(["resume", "--receipt", str(receipt), *self.common])
        self.assertEqual((code, resumed["query_id"]), (0, "79"))
        self.assertEqual(resumed["result_preview"], result["result_preview"])
        self.assertEqual([p for p, _ in self.events].count("/sql/execute"), 1)
        self.assertEqual([kw["body"]["sql"] for p, kw in self.events if p == "/sql/execute"], [self.sql])

    def test_lost_ack_tampered_or_wrong_owner_never_resubmits(self):
        self.failure = "/sql/execute"
        trace = self.root / "trace.json"
        args = self.run_args + ["--trace-file", str(trace)]
        code, result = self.cli(args)
        self.assertEqual((code, result["status"]), (1, "SubmissionUnknown"))
        self.assertEqual(self.cli(args)[0], 2)
        self.assertEqual(self.cli(["resume", "--receipt", result["receipt_path"], *self.common])[0], 2)
        self.assertEqual([p for p, _ in self.events].count("/sql/execute"), 1)
        self.failure = None
        code, second = self.cli(self.run_args)
        path = Path(second["receipt_path"])
        self.assertEqual(self.cli(["resume", "--receipt", str(path), *self.common, "--username", "other"])[0], 2)
        edited = json.loads(path.read_text())
        edited["task_id"] = "123"
        path.write_text(json.dumps(edited))
        self.assertEqual(self.cli(["resume", "--receipt", str(path), *self.common])[0], 2)
        with operation_lock("same-trace"), self.assertRaises(UsageError):
            with operation_lock("same-trace"):
                self.fail("Concurrent reservation")

    def test_missing_plan_sql_policy_and_download_stop_before_auth(self):
        args = self.run_args
        self.assertEqual(self.cli(args + ["--download"])[0], 2)
        self.assertEqual(self.cli(args[:5] + self.common)[0], 2)
        (self.root / "query.sql").write_text("DELETE FROM sample.tbl", encoding="utf-8")
        self.assertEqual(self.cli(args)[0], 2)
        self.plan["sql_sha256"] = exact_sql_sha256("DELETE FROM sample.tbl")
        self.plan_file.write_text(json.dumps(self.plan))
        self.assertEqual(self.cli(args)[0], 2)
        self.connect.assert_not_called()

    def test_result_failure_after_success_resumes_without_repeating_sql(self):
        self.failure = "/result/list"
        code, result = self.cli(self.run_args)
        self.assertEqual((code, result["status"], result["result_state"]), (1, "Success", "result_unresolved"))
        self.failure = None
        self.assertEqual(self.cli(["resume", "--receipt", result["receipt_path"], *self.common])[0], 0)
        self.assertEqual([p for p, _ in self.events].count("/sql/execute"), 1)

    def test_zero_truncation_and_conflicting_metadata(self):
        self.assertEqual(gateway_result({"meta": [], "data": [], "records": 0})[0], "success_empty_verified")
        def result(rows, **kw):
            return gateway_result({"meta": ["n"], "data": [[n] for n in rows], **kw})
        self.assertEqual(result([], records=0, hasMore=False)[0], "success_empty_verified")
        for count in (11, 1000, 1001):
            state, preview, evidence = result(range(10), records=count, hasMore=True)
            self.assertEqual(state, "success_with_rows")
            self.assertFalse(preview["no_more"])
            self.assertEqual((evidence["total_rows"], evidence["row_count_page"]), (count, 10))
        for rows, kw in [([], {"hasMore": True}), ([1], {"records": 0}), ([1], {"records": 10, "hasMore": False}),
                         ([], {}), ([1], {"records": 1.5}), ([1], {"records": 1, "total": 2})]:
            with self.subTest(rows=rows, kw=kw), self.assertRaises(GatewayError):
                result(rows, **kw)

    def test_ambiguous_driver_or_cross_origin_redirect_fails(self):
        tree = [{"name": "Presto_lakehouse", "value": 10}] * 2
        with patch.object(self.client, "_request", return_value=tree), self.assertRaises(GatewayError):
            self.client.select_engine("presto-lakehouse")
        with self.assertRaises(UsageError):
            TrustedRedirect("https://data-manage.baijia.com").redirect_request(
                Request("https://data-manage.baijia.com/x"), None, 302, "", {}, "https://example.org/x")

    def test_explicit_rejection_is_distinct_from_lost_ack(self):
        with patch.object(self.client, "submit_once", side_effect=GatewayError("permission_denied", 403)):
            code, result = self.cli(self.run_args)
        self.assertEqual((code, result["status"], result["error_category"]), (1, "Rejected", "permission_denied"))
        with self.assertRaisesRegex(UsageError, "rejected"):
            read_receipt(Path(result["receipt_path"]))
        self.assertEqual([p for p, _ in self.events], ["/driverSelect"])

    def test_resume_rejects_drifted_trace_before_network(self):
        code, result = self.cli(self.run_args)
        self.assertEqual(code, 0)
        path = Path(result["provenance"]["query_trace"]["path"])
        trace = json.loads(path.read_text())
        trace["stages"][0]["details"]["report_sha256"] = "0" * 64
        path.write_text(json.dumps(trace))
        self.connect.reset_mock()
        self.assertEqual(self.cli(["resume", "--receipt", result["receipt_path"], *self.common])[0], 2)
        self.connect.assert_not_called()

    def test_legacy_web_artifact_is_still_readable(self):
        _, result = self.cli(self.run_args)
        artifact = json.loads(Path(result["provenance"]["result_artifact"]["path"]).read_text())
        artifact["schema_version"] = "1.1.0"
        artifact.pop("transport")
        artifact.pop("engine_query_id")
        artifact["result"].update(source="result_api", completion_source="log_api")
        artifact["artifact_sha256"] = result_artifact_sha256(artifact)
        validate_result_artifact(artifact)

    def test_web_resume_only_reads_exact_task_without_an_editor(self):
        from usql_web_query.query_receipt import acknowledge, reserve
        from usql_web_query.query_trace_bridge import append_trace_stage, prepare_query_trace, write_query_trace

        sql_hash = exact_sql_sha256(self.sql)
        trace, trace_path = prepare_query_trace(requested_path=None, artifacts_dir=self.root,
                                               sql_sha256=sql_hash, query_plan_contract=None)
        append_trace_stage(trace, name="sql_policy", status="success", details={"report_sha256": sql_hash})
        write_query_trace(trace_path, trace)
        locator = reserve(self.root, trace, trace_path, self.client.actor, "web", "presto", "Presto", sql_hash, None)
        acknowledge(trace["trace_id"], "901")
        browser, ctx = Mock(), Mock()
        page = ctx.new_page.return_value
        page.context = ctx
        auth = Mock(ok=True, status=200)
        auth.json.return_value = {"status": "success", "data": {"name": "fixture-account"}}
        ctx.request.get.return_value = auth
        page_reply = Mock(ok=True, status=200)
        page_reply.json.return_value = {"errorCode": 0, "data": {"meta": ["n"], "data": [[1]], "total": 1}}
        ctx.request.post.return_value = page_reply
        with patch("usql_web_query.commands.resume.import_playwright", return_value=(MagicMock(), None)), \
                patch("usql_web_query.commands.resume.launch_context", return_value=(browser, ctx)), \
                patch("usql_web_query.commands.resume._query_status_from_api", side_effect=[
                    ("Running", "", None, "log_api"), ("Success", "", None, "result_api")]) as status, \
                patch("usql_web_query.commands.resume.time.sleep"):
            code, result = self.cli(["resume", "--receipt", str(locator), *self.common])
        self.assertEqual(status.call_count, 2)
        self.assertEqual((code, result["query_id"], result["transport"], result["result_state"]),
                         (0, "901", "web", "success_with_rows"))
        for call in ctx.request.post.call_args_list:
            self.assertTrue(call.args[0].endswith("/result/list"))
            self.assertEqual(call.kwargs["data"]["id"], "901")
        page.goto.assert_not_called()
