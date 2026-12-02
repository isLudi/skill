"""Bounded probe templates, exact metadata selection and download row limits."""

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
from usql_web_query.artifact_validation import DownloadArtifactError, validate_download_bytes
from usql_web_query.cli import build_parser
from usql_web_query.commands import probe
from usql_web_query.data_map import _select_table_row
from usql_web_query.download import download_allowed
from usql_web_query.query_contract import exact_sql_sha256
from usql_web_query.result_resolution import resolve_result_state
from usql_web_query.sql_utils import enforce_download_policy_before_run, visible_download_limit


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()
        self.args = self.parser.parse_args(["probe", "--kind", "enum", "--domain", "qingcheng", "--table",
            "demo.sample", "--field", "channel", "--partition-field", "dt", "--start", "20261101",
            "--end", "20261102", "--scope-filter", "team=a'b", "--username", "test-user"])
        self.fact = {"table_id": "123", "fields": [{"name": "dt", "type": "string", "isPartition": True},
            {"name": "channel", "type": "string", "isPartition": False}, {"name": "team", "type": "string", "isPartition": False}]}

    def test_preparation_exact_scope_and_real_partition_type(self):
        sql = probe.probe_sql(self.args)
        self.assertIn("= 'a''b'", sql)
        self.assertIn('"dt" BETWEEN', sql)
        self.assertTrue(sql.endswith("LIMIT 10\n"))
        probe.verify_fields(self.args, self.fact)
        self.args.partition_type = "integer"
        with self.assertRaises(UsageError):
            probe.verify_fields(self.args, self.fact)
        self.args.partition_type = "yyyymmdd"
        self.args.kind = "partitions"
        self.assertIn('DISTINCT "dt"', probe.probe_sql(self.args))
        self.args.end = "20261202"
        with self.assertRaises(UsageError):
            probe.probe_sql(self.args)

    def test_exact_metadata_without_fuzzy_substitution(self):
        rows = [{"db": "other", "name": "sample", "id": 4}, {"db": "demo", "name": "sample", "id": 5}]
        self.assertEqual(_select_table_row("demo.sample", rows, exact=True)["id"], 5)
        self.assertIsNone(_select_table_row("not_here.sample", rows, exact=True))
        with self.assertRaises(UsageError):
            _select_table_row("demo.sample", rows + [rows[-1]], exact=True)

    def test_probe_permissions_cache_and_plan_bound_normal_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.args.save_sql = root / "probe.sql"
            self.args.prepare_only = True
            with patch.object(probe, "schema") as schema, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(probe.cmd_probe(self.args), 0)
                schema.assert_not_called()
            sql = self.args.save_sql.read_text()
            self.args.save_sql = None
            self.args.prepare_only = False
            self.args.query_plan = root / "plan.json"
            plan = {"schema_version": "2.0.0", "domain": "market_consultant", "status": "executable",
                    "unresolved_slots": [], "diagnostics": [], "sql_sha256": exact_sql_sha256(sql),
                    "execution_policy": {"execution_mode": "exploratory", "allow_download": False,
                                         "requires_preview": True, "max_direct_download_rows": 10}}
            self.args.query_plan.write_text(json.dumps(plan))
            with patch.object(probe, "schema") as schema, self.assertRaises(UsageError):
                probe.cmd_probe(self.args)
            schema.assert_not_called()
            plan["domain"] = "qingcheng"
            self.args.query_plan.write_text(json.dumps(plan))
            outcome = Mock(exit_code=0)
            outcome.summary.receipt_path = str(root / "receipt.json")
            with patch.object(probe, "FACTS", root / "facts"), patch("usql_web_query.query_receipt.LEDGER_PATH", root / "ledger.db"), \
                    patch.object(probe, "schema", return_value=({"fact": self.fact, "sha256": "fixture"}, False)), \
                    patch.object(probe, "execute_run", return_value=outcome) as execute, \
                    patch.object(probe, "read_receipt") as receipt, \
                    patch.object(probe, "cmd_resume", return_value=0) as resume:
                receipt.return_value = ({"domain": "qingcheng", "actor": probe.account_digest("test-user"),
                    "sql_sha256": exact_sql_sha256(sql), "plan_sha256": probe.load_query_plan_contract(self.args.query_plan, sql).source_sha256,
                    "transport": "web", "engine": self.args.engine}, "123")
                self.assertEqual(probe.cmd_probe(self.args), 0)
                self.assertEqual(probe.cmd_probe(self.args), 0)
                execute.assert_called_once()
                self.assertEqual(execute.call_args.kwargs["supplied_sql"], sql)
                resume.assert_called_once()
                files = list((root / "facts").glob("*.json"))
                self.assertEqual(len(files), 1)
                fact = json.loads(files[0].read_text())["fact"]
                self.assertEqual(set(fact), {"receipt"})
                receipt.return_value = ({"domain": "other"}, "999")
                with self.assertRaisesRegex(UsageError, "different probe scope"):
                    probe.cmd_probe(self.args)
                self.args.fresh = True
                self.assertEqual(probe.cmd_probe(self.args), 0)
                self.assertEqual(execute.call_count, 2)

    def test_facts_isolate_identity_and_expire(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(probe, "FACTS", Path(tmp)):
            key = {"actor": "a", "domain": "qingcheng", "table": "demo.sample"}
            probe.remember(key, {"fields": ["dt"]})
            self.assertIsNotNone(probe.cached(key))
            self.assertIsNone(probe.cached({**key, "actor": "b"}))
            self.assertIsNone(probe.cached({**key, "domain": "market_consultant"}))
            with patch.object(probe.time, "time", return_value=probe.time.time() + probe.FACT_TTL + 1):
                self.assertIsNone(probe.cached(key))

    def test_schema_cache_still_checks_online_actor_on_every_read(self):
        args = self.args
        client = Mock()
        client.verify_actor.return_value = True
        client.fetch_table.return_value = {"found": True, "tableId": 123,
            "normalColumns": self.fact["fields"][1:], "partitionColumns": self.fact["fields"][:1], "ddl": "create example"}
        with tempfile.TemporaryDirectory() as tmp, patch.object(probe, "FACTS", Path(tmp)), \
                patch.object(probe, "import_playwright", return_value=(MagicMock(), None)), \
                patch.object(probe, "launch_context", return_value=(Mock(), Mock())), \
                patch.object(probe, "DataMapClient", return_value=client):
            key = {"actor": "fixture", "table": args.table}
            first, reused = probe.schema(args, "fixture", key)
            self.assertFalse(reused)
            self.assertTrue(first["fact"]["ddl_sha256"])
            self.assertTrue(probe.schema(args, "fixture", key)[1])
            self.assertEqual(client.verify_actor.call_count, 2)
            client.fetch_table.assert_called_once_with("demo.sample", exact=True)
            client.verify_actor.side_effect = UsageError("Data Map account mismatch")
            with self.assertRaises(UsageError):
                probe.schema(args, "other", key)

    def test_outer_limit_preview_and_actual_file_all_enforce_smaller_cap(self):
        sql = "SELECT * FROM (SELECT 1 LIMIT 1) q"
        self.assertIsNone(visible_download_limit(sql))
        self.assertIsNone(visible_download_limit("SELECT 'LIMIT 1'"))
        self.assertFalse(download_allowed(sql, None, max_rows=10)[0])
        self.assertTrue(download_allowed(sql, None, max_rows=10, total_rows=10)[0])
        self.assertFalse(download_allowed(sql + " LIMIT 10", None, max_rows=10, total_rows=11)[0])
        with self.assertRaises(UsageError):
            enforce_download_policy_before_run(sql + " LIMIT 11", True, max_rows=10)
        for n, allowed in [(10, True), (11, False), (1000, True), (1001, False)]:
            cap = 10 if n < 100 else 1000
            data = b"n\n" + b'""\n' * n
            if allowed:
                self.assertEqual(validate_download_bytes(data, expected_format="csv", max_rows=cap).data_rows, n)
            else:
                with self.assertRaises(DownloadArtifactError):
                    validate_download_bytes(data, expected_format="csv", max_rows=cap)

    def test_conflicting_page_never_counts_as_zero(self):
        state, preview, evidence = resolve_result_state({"state": "result_api_conflict"}, {"rows": [[1]]},
                                                       completion_source="log_api")
        self.assertEqual((state, preview, evidence["evidence_conflict"]),
                         ("result_unresolved", None, "api_pagination_conflict"))
