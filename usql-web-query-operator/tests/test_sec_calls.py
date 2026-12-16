import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import sec_calls as c


class CallTests(unittest.TestCase):
    def test_fixed_formula_order(self):
        a, b = c.definitions(c.NEW)
        self.assertEqual(a["formula"], "ifnull(sum(${call_status})/sum(${v_lead}),0)")
        self.assertEqual(b["formula"], "ifnull(sum(${call_duration})/sum(${call_status}),0)")
        for x, names in [(a, ["call_status", "v_lead"]), (b, ["call_duration", "call_status"])]:
            self.assertEqual([d["paramId"] for d in x["dependencyIndicators"]], [c.IDS[k] for k in names])

    def test_aggregate_and_minute_invariant(self):
        row = ["100"] + ["0"] * 8 + ["0.4", "2.5", "1.8", "0.1"]
        before = {"period": {k: {"a": list(row), "total": list(row)} for k in c.PROCESS}}
        after = copy.deepcopy(before)
        for view in after["period"].values():
            for r in view.values():
                r[9], r[11] = "0.6", "3"
        self.assertEqual(c.reconcile(before, after)["period"][c.PROCESS[0]]["connected"], 60)
        for index, wrong in [(0, "99"), (9, "0.601"), (11, "1.8"), (7, "0.5"), (12, "0.2")]:
            altered = copy.deepcopy(after)
            altered["period"][c.PROCESS[0]]["a"][index] = wrong
            with self.assertRaises(UsageError):
                c.reconcile(before, altered)

    def test_recovery_reverse_order_or_third_state(self):
        old, new = c.definitions(c.OLD), c.definitions(c.NEW)
        live = list(new)
        plan = dict(baseline=old, after=new)
        writes = []

        def write(page, item, log):
            live[c.KEYS.index(item["columnKey"])] = item
            log.append(item["columnKey"])
        with patch.object(c, "formula_state", side_effect=lambda p: copy.deepcopy(live)), \
             patch.object(c, "guard"), patch.object(c, "_write_formula", side_effect=write):
            c.restore(None, plan, [0, 1], writes)
            self.assertEqual(live, old)
            self.assertEqual(writes, list(reversed(c.KEYS)))
            live[:] = [dict(new[0], formula="external"), new[1]]
            with self.assertRaises(UsageError):
                c.restore(None, plan, [0, 1], writes)
            self.assertEqual(len(writes), 2)

    def test_preflight_fails_closed(self):
        args = SimpleNamespace(domain="other", dashboard_id=c.BOARD, expected_dashboard_name=c.NAME,
                               mode="apply", plan_sha256="wrong", plan=None, confirm_production_write=True)
        with self.assertRaises(UsageError):
            c.preflight(args, "registry")
        args.domain = "qingcheng"
        core = SimpleNamespace(validate_dashboard_domain_registration=lambda *a: ({"status": "registered"}, []))
        plan = dict(artifact_type=c.PLAN, registry="registry", board=c.BOARD, domain="qingcheng", name=c.NAME,
                    version="draft", publish=False, after=c.definitions(c.NEW), baseline=c.definitions(c.OLD))
        with patch.object(c, "_core_api", return_value=core), patch.object(c, "read", return_value=plan):
            with self.assertRaises(UsageError):
                c.preflight(args, "registry")
            args.plan_sha256 = c.sha(plan)
            args.confirm_production_write = False
            with self.assertRaises(UsageError):
                c.preflight(args, "registry")
            args.confirm_production_write = True
            plan["after"][0]["dependencyIndicators"].reverse()
            args.plan_sha256 = c.sha(plan)
            with self.assertRaises(UsageError):
                c.preflight(args, "registry")

    def test_draft_failure_does_not_publish(self):
        with self.assertRaises(UsageError):
            c.verify_online(None, {}, {}, None, dict(artifact_type=c.PUBLISH, plan_sha256=c.sha({}),
                                                    apply_sha256=c.sha({}), result={"publish_status": "failed"}))

    def test_drift_blocks_refresh(self):
        with patch.object(c, "guard", side_effect=UsageError("changed")), patch.object(c, "_write_unit_detail") as write:
            with self.assertRaises(UsageError):
                c.persist(None, {}, {}, {}, [], [])
            write.assert_not_called()
