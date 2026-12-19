from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import sec_process_period as p


class PeriodTests(unittest.TestCase):
    def test_promotion_retains_approved_formula_id(self):
        self.assertFalse(p.expected_key(p.KEY, False, p.OLD))
        self.assertTrue(p.expected_key("previous", False, p.OLD))
        self.assertTrue(p.expected_key(p.KEY, True, p.OLD))
        self.assertTrue(p.expected_key(p.KEY, True, p.NEW))
        self.assertTrue(p.expected_key(p.KEY, False, p.NEW))
        self.assertFalse(p.expected_key("unknown", False, p.NEW))

    def test_denominator_and_order(self):
        formula = p.definition(p.NEW)
        self.assertEqual(formula["formula"], "ifnull(sum(${call_status})/sum(${zong_call_ci}),0)")
        self.assertEqual([v["paramId"] for v in formula["dependencyIndicators"]],
                         [p.IDS["call_status"], p.IDS["zong_call_ci"]])
        with self.assertRaises(UsageError):
            p.definition("sum(1)")

    def test_weighted_totals_and_zero(self):
        def row(leads, connected, dialed, new):
            vals = ["0"] * 13
            vals[0] = str(leads)
            vals[9] = str((connected / dialed if dialed else 0) if new else connected / leads)
            vals[10] = str(dialed / leads)
            return vals

        def fixture(new):
            return {i: {uid: dict(a=row(10, 6, 20, new), b=row(3, 0, 0, new), total=row(13, 6, 20, new))
                        for uid in p.PROCESS} for i in ("a", "b")}
        before, after = fixture(False), fixture(True)
        self.assertEqual(p.reconcile(before, after)["a"][p.PROCESS[0]]["zero_calls"], 1)
        for index in [7, 8, 9, 10, 11, 12]:
            changed = deepcopy(after)
            changed["a"][p.PROCESS[0]]["a"][index] = "0.2"
            with self.assertRaises(UsageError):
                p.reconcile(before, changed)

    def test_exact_target_set(self):
        r = p.create_request()
        rid = "public_filter_relation_52"
        r["unitId"] = rid
        leaf = r["unitList"][0]["unitList"][0]
        leaf["unitId"] = "public_filter_54"
        body = leaf["relationUnit"]
        body["dashboardUnitList"] = list(p.PROCESS)
        body["unitConfig"]["unitDimensionList"][0]["filterUnitId"] = leaf["unitId"]
        leaf["format"].update(deepcopy(body))
        self.assertEqual(p.check_relation(r, rid, p.SUBJECT), leaf["unitId"])
        for binding in ("format", "relationUnit"):
            bad = deepcopy(r)
            bad["unitList"][0]["unitList"][0][binding]["dashboardUnitList"].append(p.d.FULL[0])
            with self.assertRaises(UsageError):
                p.check_relation(bad, rid, p.SUBJECT)
        with self.assertRaises(UsageError):
            p.check_relation(r, rid, p.SUBJECT + 1)

    def test_identity_and_confirmation(self):
        a = SimpleNamespace(domain="market_consultant", dashboard_id=p.BOARD, expected_dashboard_name=p.NAME,
                            mode="apply", plan_sha256="other", plan=None, confirm_production_write=False)
        with self.assertRaises(UsageError):
            p.preflight(a, "reg")
        a.domain = "qingcheng"
        body = dict(artifact_type=p.PLAN, domain=a.domain, board=p.BOARD, name=p.NAME, registry="reg",
                    publish=False, version="draft", before=p.definition(p.OLD), after=p.definition(p.NEW),
                    relation=p.create_request())
        core = SimpleNamespace(validate_dashboard_domain_registration=lambda *x: (dict(status="registered"), []))
        with patch.object(p, "_core_api", return_value=core), patch.object(p, "read", return_value=body):
            with self.assertRaises(UsageError):
                p.preflight(a, "reg")
            a.plan_sha256 = p.sha(body)
            with self.assertRaises(UsageError):
                p.preflight(a, "reg")
            a.confirm_production_write = True
            self.assertEqual(p.preflight(a, "reg")[0], body)
            body["after"]["formula"] = p.OLD
            a.plan_sha256 = p.sha(body)
            with self.assertRaises(UsageError):
                p.preflight(a, "reg")

    def test_reject_third_state_on_restore(self):
        plan = {"public": {}, "state": {"fingerprints": {}}}
        receipt = {"writes": []}
        with patch.object(p, "guard", side_effect=UsageError("drift")), patch.object(p, "write_json"), \
             patch.object(p.d, "public_state", return_value={}), patch.object(p.d, "current_schema", return_value={"other": 1}), \
             patch.object(p, "_write_dashboard_schema") as save, patch.object(p, "_write_formula") as write:
            p.apply(None, None, (plan, {}, {}, {}), receipt, None)
            self.assertEqual(receipt["recovery"], "manual_review_required")
            save.assert_not_called()
            write.assert_not_called()
