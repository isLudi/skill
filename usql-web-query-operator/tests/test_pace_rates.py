import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import pace_rates as rates
from read_dashboard.pivot_ratio_fields import formula_definition


def source():
    fmt = dict(orgParamType=4, changeParamType=4, dataType=1, numberType=2, isAggregation=False,
               measureType="main", filterType=["aggregationFilter"], decimalPlaces=1)
    names = ["退前线索", "退后线索", "24h外呼", "48h外呼", "5min", "好友", "异常流量", "APP", "深沟",
             "课1", "课1有效", "当期单效", "截面单效"]
    fields = [dict(fieldId={1:rates.DEN, 2:rates.H24, 8:rates.DEEP}.get(i, str(i)),
                   showName=n, fieldType=1, frontRender=0, format=deepcopy(fmt)) for i,n in enumerate(names)]
    fields[2]["format"]["columnVisualStyle"] = {"header":{"bgColor":"#abcdef"}}
    return dict(unitDimensionList=[dict(fieldId=rates.DAY)], unitMeasureList=fields,
                format=dict(fieldMeasureNameSortList=names))


def reference():
    columns = "slice_key day_key lead_cnt denom six_cnt double_cnt calls_24 calls_48 deep_cnt groups_n".split()
    return dict(status="success", data=dict(result=dict(taskId=125, hasMore=False,
                meta=[dict(name=n) for n in columns], data=[
                    [rates.CHANNEL[2], "2026-12-04", 20, 10, 4, 1, 5, 7, 1, 3],
                    [rates.CHANNEL[2], "2026-12-05", 60, 30, 6, 4, 9, 29, 5, 3],
                    ["OTHER", "2026-12-04", 20, 10, 4, 1, 5, 7, 1, 3]])))


class PaceRatesTest(unittest.TestCase):
    def test_exact_positions_style_and_formulas(self):
        old = source()
        new = rates.compose(old, ["customized_1", "customized_2"])
        fields = new["unitMeasureList"]
        self.assertEqual(len(fields), 15)
        self.assertEqual(fields[2]["showName"], "6小时外呼")
        self.assertEqual(fields[10]["showName"], "双沟率")
        self.assertEqual(fields[2]["format"], fields[3]["format"])
        self.assertEqual(fields[10]["format"], fields[9]["format"])
        self.assertEqual(old, source())
        s = rates.selection()
        for r,n in zip(s["ratios"], ("first_call_6h", "shuanggou_lead")):
            f = formula_definition(r, s["denominator"], s["subject_id"])
            self.assertEqual(f["formula"], "ifnull(sum(${"+n+"})/sum(${can_renew_ds_count_a}),0)")

    def test_drift_and_duplicate_rejection(self):
        for i in [1, 2, 8]:
            old = source()
            old["unitMeasureList"][i]["fieldId"] = "other"
            with self.assertRaises(UsageError):
                rates.compose(old, ["customized_1", "customized_2"])
        with self.assertRaises(UsageError):
            rates.compose(source(), ["customized_1", "customized_1"])

    def test_counts_and_totals(self):
        results = rates.controls(reference())
        self.assertEqual(results[2]["numerators"], [10,5])
        self.assertEqual(results[2]["denominator"], 40)
        self.assertEqual(results[-1]["numerators"], [14,6])
        self.assertEqual(results[-1]["denominator"], 50)
        r = reference()
        r["data"]["result"]["data"][0][4] = 9
        with self.assertRaises(UsageError):
            rates.controls(r)
        r = reference()
        r["data"]["result"]["hasMore"] = True
        with self.assertRaises(UsageError):
            rates.controls(r)

    def test_controls_must_be_complete_and_integral(self):
        for invalid in (4.9, False, None, "NaN"):
            r = reference()
            r["data"]["result"]["data"][0][4] = invalid
            with self.subTest(value=invalid), self.assertRaises(UsageError):
                rates.controls(r)
        r = reference()
        r["data"]["result"]["hasMore"] = None
        with self.assertRaises(UsageError):
            rates.controls(r)

    def test_confirmation_hash_subject_and_cross_domain(self):
        args = SimpleNamespace(mode="apply", confirm_production_write=True)
        plan = dict(operation=rates.OP,artifact_type=rates.PLAN,registry_sha256="test",selection=rates.selection(),
                    publish=False,version="draft",sandbox=False)
        args.plan_sha256 = plan["plan_sha256"] = rates.sha(plan)
        rates.validate_apply(args, plan, "test")
        args.confirm_production_write = False
        with self.assertRaises(UsageError):
            rates.validate_apply(args, plan, "test")
        args.confirm_production_write = True
        for key, bad in (("domain","qingcheng"),("subject_id",9),("unit_id","unit_42")):
            wrong = deepcopy(plan)
            wrong["selection"][key] = bad
            wrong.pop("plan_sha256")
            args.plan_sha256 = wrong["plan_sha256"] = rates.sha(wrong)
            with self.assertRaises(UsageError):
                rates.validate_apply(args, wrong, "test")

    def test_no_write_on_unverified_refresh(self):
        with self.assertRaises(UsageError):
            rates.verify_dataset(dict(workflow={},operation="apply_data_center_dataset_sql_replacement",
                                      ok=True,fully_verified=False))

    def test_recovery_after_readback_failure(self):
        restore = Mock()
        writer = Mock()
        live = SimpleNamespace(unit=source(), plan=dict(selection=rates.selection(),line_sha256="chart",published="v1"))
        receipt = dict(writes=[],formulas=[],ok=False)
        with patch.multiple(rates, line_sha=lambda p:"chart", _published_hashes=lambda *a:"v1",
                            _resolve_formulas=lambda *a:["customized_1","customized_2"],
                            _expect_before=Mock(), _write_unit_detail=writer, _unit_read=lambda *a:source(),
                            _restore=restore):
            rates.apply_pair(None,live,None,receipt)
        writer.assert_called_once()
        restore.assert_called_once()
        self.assertFalse(receipt["ok"])
        self.assertEqual(receipt["recovery"],"baseline_verified")
