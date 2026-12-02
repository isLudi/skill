from __future__ import annotations

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "usql-web-query-operator/scripts"), str(ROOT / "_shared/text2sql_core")]
from _shared.errors import UsageError
from text2sql_core.reviewed_query import registered_query
from usql_web_query.cli import main
from usql_web_query.delivery import check_rows, complete_rows, deliver
from usql_web_query.gateway_auth import GatewayError
from usql_web_query.models import RunSummary
from usql_web_query.query_contract import load_query_plan_contract
from usql_web_query.transport_route import route


class RoutedDeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sql, self.plan = registered_query(ROOT, "qingcheng", "period_leads",
            {"snapshot": "20261128", "hour": "14", "period": "2026年-1120期-高中-体验课"})
        self.sql_file = self.root / "query.sql"
        self.plan_file = self.root / "plan.json"
        self.sql_file.write_text(self.sql, encoding="utf-8")
        self.plan_file.write_text(json.dumps(self.plan))
        self.bound = load_query_plan_contract(self.plan_file, self.sql)
        self.req = {"purpose": "rows", "columns": {"n": "integer", "s": "text"},
                    "grain_keys": ["n"], "single_row": False, "max_rows": 1000, "caller": "unit.rows"}
        self.args = ["run", "--transport", "auto", "--query-plan", str(self.plan_file), "--sql-file", str(self.sql_file),
                     "--username", "fixture", "--artifacts-dir", str(self.root/"runs")]
        reg = self.root/"pilot.json"
        reg.write_text(json.dumps({"eligible": [{"domain": "qingcheng", "engine": "presto-lakehouse", "purpose": "rows",
                                                  "caller": self.bound.output["caller"], "plan_sha256": self.bound.source_sha256}]}))
        from usql_web_query.gateway_auth import account_digest
        evidence = self.root/"verified.json"
        evidence.write_text(json.dumps({"verified":[{"actor_sha256":account_digest("fixture"),"engine":"presto-lakehouse",
                                                     "plan_sha256":self.bound.source_sha256}]}))
        private = patch("usql_web_query.transport_route.LOCAL_PROOF", evidence)
        private.start()
        self.addCleanup(private.stop)
        swap = patch("usql_web_query.transport_route.POLICY", reg)
        swap.start()
        self.addCleanup(swap.stop)

    @staticmethod
    def pages(n, fail=None):
        def read(task, offset, size):
            if offset == fail:
                raise GatewayError("page_failed")
            assert task == "71"
            rows = [[str(i), "=SUM(1,1)"] for i in range(offset, min(offset+size, n))]
            return {"meta": ["n","s"], "data": rows, "records": n, "beginPos": offset,
                    "taskId": 71, "hasMore": offset+len(rows)<n}
        return read

    def summary(self):
        return RunSummary(True, "Success", "verified", str(self.root), query_id="71")

    def test_boundary_complete_or_blocked(self):
        for n in (0, 10, 11, 101, 1000, 1001):
            with self.subTest(n=n):
                s = self.summary()
                deliver(s, self.pages(n), self.req, 1000, False, False)
                self.assertEqual(s.ok, n<=1000)
                if n<=1000:
                    self.assertEqual(len(s.result_rows["rows"]), n)
                    self.assertEqual(s.delivery["status"], "ready")
                else:
                    self.assertIsNone(s.result_rows)

    def test_bad_pages_or_types_never_become_delivery(self):
        for read in (self.pages(150, fail=100),
                     lambda *_: {"meta":["n","s"],"data":[["1","a"],["1","b"]],"hasMore":False},
                     lambda *_: {"meta":["s"],"data":[["x"]],"hasMore":False},
                     lambda *_: {"meta":["n","s"],"data":[["NaN","a"]],"hasMore":False},
                     lambda *_: {"meta":["n","s"],"data":[],"hasMore":True},
                     lambda *_: {"meta":["n","s"],"data":[["1","a"]],"taskId":72,"hasMore":False}):
            s=self.summary()
            deliver(s,read,self.req,1000,False,False)
            self.assertFalse(s.ok)
            self.assertIsNone(s.result_rows)
        with self.assertRaises(GatewayError):
            complete_rows(lambda _,pos,size: {"meta": ["n"],"data":[[1]],"beginPos":0,"hasMore":True},"71",2)
        self.assertEqual(check_rows(["n","s"],[["2","b"],["1.00","a"]],self.req),
                         check_rows(["n","s"],[[1,"a"],[2,"b"]],self.req))

    def test_file_requires_both_grants_and_reads_back(self):
        for fmt in ("xlsx","csv"):
            for allow, download in ((False,True),(True,False),(True,True)):
                s=self.summary()
                deliver(s,self.pages(11),{**self.req,"purpose":"file","format":fmt},1000,allow,download)
                self.assertEqual(s.ok, allow and download)
                if not s.ok:
                    self.assertIsNone(s.download_path)
                    continue
                self.assertEqual(s.delivery["row_count"],11)
                if fmt=="xlsx":
                    from openpyxl import load_workbook
                    wb=load_workbook(s.download_path,read_only=True)
                    self.assertEqual(wb.active["B2"].data_type,"s")
                    wb.close()
                else:
                    with open(s.download_path,encoding="utf-8-sig",newline="") as src:
                        self.assertEqual(len(list(csv.reader(src))),12)

    def test_dry_run_and_tampered_scope(self):
        out=io.StringIO()
        with patch("usql_web_query.agent_gateway.AgentGateway.connect") as net, contextlib.redirect_stdout(out):
            self.assertEqual(main(self.args+["--explain-route"]),0)
        self.assertFalse(json.loads(out.getvalue())["submitted"])
        self.assertEqual(json.loads(out.getvalue())["selected"],"agent-gateway")
        net.assert_not_called()
        self.assertFalse((self.root/"runs").exists())
        self.plan["filters"]=[]
        self.plan_file.write_text(json.dumps(self.plan))
        with self.assertRaises(UsageError):
            load_query_plan_contract(self.plan_file,self.sql)
        self.assertEqual(route("auto",None,"presto-lakehouse")["selected"],None)

    def test_auto_only_falls_back_before_reservation(self):
        import usql_web_query.commands.run as command
        from usql_web_query.agent_gateway import AgentGateway
        client=Mock(spec=AgentGateway)
        client.actor="f"*64
        for stage,code,expect_web in (("driver","network_unavailable",True),("driver","tls_verification_error",False),
                                     ("driver","permission_denied",False),("driver","rate_limited",False),
                                     ("submit","network_unavailable",False),("submit","permission_denied",False)):
            client.select_engine.side_effect=GatewayError(code) if stage=="driver" else None
            client.select_engine.return_value=("Presto_lakehouse",10)
            client.submit_once.side_effect=GatewayError(code)
            with patch("usql_web_query.agent_gateway.AgentGateway.connect",return_value=client), \
                    patch("usql_web_query.query_receipt.LEDGER_PATH",self.root/"test.db"), \
                    patch.object(command,"_web_summary",return_value=RunSummary(False,"Error","fixture",str(self.root))) as web, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertNotEqual(main(self.args),0)
                self.assertEqual(web.called,expect_web)

    def test_registered_file_run_and_reread_need_one_submission_and_two_grants(self):
        from text2sql_core.models import QuerySpec
        from text2sql_core.planner import build_query_plan
        from text2sql_core.compiler import compile_query_plan
        from text2sql_core.contracts import ContractRegistry
        from usql_web_query.agent_gateway import AgentGateway
        from usql_web_query.gateway_auth import account_digest
        spec=QuerySpec.from_dict(self.plan["execution_policy"]["binding"]["spec"])
        spec.filters=[]
        spec.output_requirement.update(purpose="file",format="csv")
        folder=ROOT/"qingcheng-dashboard-sql"
        compiled=compile_query_plan(build_query_plan(spec,skill_root=folder,core_root=ROOT/"_shared/text2sql_core"),
                                    ContractRegistry.load(folder,spec.domain))
        self.sql_file.write_text(compiled.sql,encoding="utf-8")
        self.plan_file.write_text(json.dumps(compiled.plan.to_dict()))
        client=Mock(spec=AgentGateway)
        client.actor=account_digest("fixture")
        client.select_engine.return_value=("Presto_lakehouse",10)
        client.submit_once.return_value="71"
        client.wait.return_value=("Success",None)
        headers=["period_name","v_lead"]
        rows=[[f"p{i}",i] for i in range(11)]
        client.preview.return_value=("success_with_rows",{"headers":headers,"rows":rows[:10],"row_count_visible":10,"no_more":False},
                                     {"source":"gateway_api","completion_source":"gateway_log","total_rows":11})
        client.page.return_value={"meta":headers,"data":rows,"hasMore":False,"records":11,"taskId":71}
        with patch("usql_web_query.agent_gateway.AgentGateway.connect",return_value=client), \
                patch("usql_web_query.query_receipt.LEDGER_PATH",self.root/"ledger"), \
                contextlib.redirect_stderr(io.StringIO()):
            args=[("agent-gateway" if a=="auto" else a) for a in self.args]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(args),2)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([*args,"--download"]),0)
                ran=json.loads(out.getvalue())
            resume=["read-result","--receipt",ran["receipt_path"],"--username","fixture","--artifacts-dir",str(self.root/"reread")]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(resume),2)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([*resume,"--download"]),0)
                reread=json.loads(out.getvalue())
            self.assertEqual(reread["query_id"],ran["query_id"])
            self.assertEqual(reread["delivery"],ran["delivery"])
            self.assertEqual(reread["delivery"]["rows_read"],11)
            self.assertEqual(Path(ran["download_path"]).read_bytes(),Path(reread["download_path"]).read_bytes())
            client.submit_once.assert_called_once()
