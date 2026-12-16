"""New-resource only SQL model append tests. All platform calls are simulated."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import dataset_pivots as dp


class DatasetPivotTests(unittest.TestCase):
    def test_selection_uses_new_dataset_subject_and_rejects_shared_identity(self):
        choice = dict(key="12", dashboardId="d", modelType=2)
        plan = dict(choice=choice, dataset=dict(subject=12, model=30), selection=dict(target_id="d"))
        old = {"old": {"dashboardModel": {"subjectId": 45}}}
        parts = [{"unit": {"dashboardModel": {"subjectId": 46}}}]
        with patch.object(dp, "_recorded_post") as post:
            post.return_value = dict(data=dict(subjectId=47, modelId=30))
            self.assertEqual(dp.allocate_subject(None, plan, old, parts, []), 47)
            self.assertEqual(post.call_args.args[2], choice)
            for subject, model in [(45, 30), (46, 30), (12, 30), (47, 40)]:
                post.return_value = dict(data=dict(subjectId=subject, modelId=model))
                with self.assertRaises(UsageError):
                    dp.allocate_subject(None, plan, old, parts, [])
            post.reset_mock()
            choice["key"] = "30"
            with self.assertRaises(UsageError):
                dp.allocate_subject(None, plan, old, parts, [])
            post.assert_not_called()

    def test_unknown_or_saved_attempt_cannot_reuse_units(self):
        prior = {"selection": {"target_id": "dashboard_1"}}
        key = dp.sha(prior)
        receipt = dict(plan_sha256=key, dashboard_id="dashboard_1", ok=False, recovery="baseline_verified",
                       error="New subject identity mismatch.", resources=[dict(kind="unit", status="outcome_unknown")])
        for changes in [{}, {"recovery": "manual_review_required"}, {"expected_schema": "saved"}]:
            with patch.object(dp, "read", side_effect=[dict(plan=prior), {**receipt, **changes}]), \
                    patch.object(dp, "fetch_edit_unit_detail") as fetch:
                with self.assertRaises(UsageError):
                    dp.staged_bootstrap(None, prior, {"controls": []}, key)
                fetch.assert_not_called()

    def test_ratio_preserves_order_and_denominator(self):
        formula = dict(columnKey="customized_1", subjectId=1, indicatorType="CUSTOMIZED_MEASURE",
                       columnName="rate", dataType=1, formula="ifnull(sum(${hit})/sum(${count}),0)",
                       dependencyIndicators=[dict(paramId=x, orgParamType=1) for x in ["2", "1"]])
        catalog = {"2": {"title": "hit"}, "1": {"title": "count"}}
        result = dp.formula_spec(formula, 1, catalog, {"2": "12", "1": "11"})
        self.assertEqual([d["paramId"] for d in result["dependencyIndicators"]], ["12", "11"])
        self.assertIsNone(result["columnKey"])
        self.assertEqual(formula["dependencyIndicators"][0]["paramId"], "2")
        formula["dependencyIndicators"].reverse()
        with self.assertRaises(UsageError):
            dp.formula_spec(formula, 1, catalog, {"2": "12", "1": "11"})

    def test_mapping_is_exact_and_typed(self):
        src = dict(fieldType="NUM", orgParamType=1, paramId="1", fieldName="count")
        catalog = {"1": dict(title="count", org_param_type=1)}
        dst = dict(src, paramId="2")
        self.assertEqual(dp.physical_map([src], [dst], catalog), {"1": "2"})
        for invalid in ([src], [dst, dst], [dict(dst, fieldName="counts")], [dict(dst, fieldType="TEXT")]):
            with self.assertRaises(UsageError):
                dp.physical_map([src], invalid, catalog)

    def test_nested_physical_reference_is_remapped(self):
        field = dict(fieldId="1", format=dict(definition=[dict(label="sum", functionParams=[dict(label="1")])]))
        new = dp.mapped_field(field, {"1": "2"})
        self.assertEqual(new["format"]["definition"][0]["functionParams"][0]["label"], "2")
        self.assertEqual(field["fieldId"], "1")
        field["format"]["definition"][0]["functionParams"][0]["label"] = "3"
        with self.assertRaises(UsageError):
            dp.mapped_field(field, {"1": "2"})

    def test_no_write_with_bad_hash_or_publish(self):
        args = SimpleNamespace(command="apply-dataset-pivots", confirm_production_write=True, plan_sha256="bad")
        d = dict(artifact_type=dp.PLAN, publish=True)
        for key in ["bad", dp.sha(d)]:
            args.plan_sha256 = key
            with self.assertRaises(UsageError):
                dp.preflight(args, d, "wrong")

    def test_grid_insertion_is_append_only(self):
        grid = dict(componentName="RootContentNew", id="node_grid", props=dict(layoutMode="magnetic",
                    layout=[dict(i=".$old", x=0, y=0, w=20, h=7)]), children=[{"id": "old"}])
        schema = dict(componentsTree=[dict(componentName="Page", children=[grid])])
        part = dict(node={"props": {"settings": {}}, "id": "old"}, title="Added",
                    slot=dict(i=".$new", x=0, y=7, w=20, h=9))
        detail = dict(unitId="unit_10", unitFilterList=[])
        result = dp.append_schema(schema, "node_grid", [(part, detail)])
        self.assertEqual(len(result["componentsTree"][0]["children"][0]["children"]), 2)
        self.assertEqual(len(grid["children"]), 1)
        part["slot"]["y"] = 6
        with self.assertRaises(UsageError):
            dp.append_schema(schema, "node_grid", [(part, detail)])

    def test_latest_control_is_isolated(self):
        control = dict(field_id="5", field_name="p", title="Period", operator="in", dynamic_default=True,
                       dynamics_filter_value="1", values=["now"], config=dict(target_unit_ids=["u"]))
        unit = dict(unitId="u", unitFilterList=[])
        args = (unit, [control], {"5": dict(title="p", org_param_type=2)}, {"period_field": "p", "period": "now"})
        f = dp.local_controls(*args)[0]
        self.assertEqual(f["format"]["filterValue"], [])
        self.assertTrue(f["format"]["dynamicsFilter"])
        self.assertEqual(control["values"], ["now"])
        control["values"] = ["old"]
        with self.assertRaises(UsageError):
            dp.local_controls(*args)

    def test_values_require_full_period_and_exact_sum(self):
        unit = dict(unitId="unit_1", unitDimensionList=[{"showName": "Channel"}], unitMeasureList=[{"showName": "N"}],
                    unitFilterList=[{"filterUnitId": "filter_1", "fieldId": "3"}])
        row = dict(unitId="unit_1", title=[dict(name="Channel", paramId="1"), dict(name="N", paramId="2")],
                   hasMore=False, data=[{"1": "x", "2": 5}], totalData={"2": 5})
        s = dict(period="now", expected_leads=5)
        with patch.object(dp, "post_json", return_value=dict(data={"unit_1": row})) as post:
            self.assertEqual(dp.values(None, unit, s)["leads"], 5)
            self.assertEqual(post.call_args.args[2]["filterList"][0]["filterValue"], ["now"])
            for change in ({"hasMore": True}, {"totalData": {"2": 4}}, {"data": []}):
                post.return_value = dict(data={"unit_1": {**row, **change}})
                with self.assertRaises(UsageError):
                    dp.values(None, unit, s)

    def test_failure_only_restores_own_projection(self):
        for drift in [False, True]:
            before = dict(layout="old")
            candidate = dict(layout="new")
            state = [copy.deepcopy(before)]
            receipt = dict(ok=False, resources=[], writes=[])
            plan = dict(selection=dict(target_id="d", target_name="n", source_id="s", source_name="o",
                                       container_id="grid", expected_leads=2),
                        target_schema=dp.sha(before), source_schema=dp.sha(before), target_units=dp.sha({}),
                        source_profile="baseline",
                        published_schema=dp.sha(before), target_profile="baseline", mapping={}, formulas={},
                        dataset=dict(owner="me"))
            def draft(*a, **k):
                return {"ownerList": ["me"], **state[0]}
            def save(page, did, name, schema, *a, **k):
                state[0] = schema
                if schema == candidate:
                    if drift:
                        state[0] = dict(layout="third")
                    raise RuntimeError("lost response")
            with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                dp, _snapshot_units=lambda *a: {}, fetch_dashboard_config=lambda *a: before,
                parse_dashboard_html=lambda x: {"layout": x["layout"]}, _draft=draft,
                _read_profile=lambda *a: ({}, {"profile_sha256": "baseline"}), _write_dashboard_schema=save,
                append_schema=lambda *a: candidate, datasets=lambda *a: (plan["dataset"],),
            ):
                dp.apply_group(None, SimpleNamespace(domain="qingcheng"), (plan, before, {}, []),
                               None, receipt, Path(tmp) / "attempt.json")
            self.assertEqual(state[0]["layout"], "third" if drift else "old")
            self.assertFalse(receipt["ok"])
            self.assertEqual(receipt["recovery"], "manual_review_required" if drift else "baseline_verified")
