"""Offline native-DTO, authorization, transaction and publication regressions.

All rows, values, sessions and responses here are synthetic. These tests are
not sandbox evidence and cannot promote the capability registry.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
from decimal import Decimal
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from _shared.errors import UsageError
from read_dashboard import qingcheng_course_pivot as contract
from read_dashboard.cli import build_parser
from read_dashboard.commands import qingcheng_ops_course_pivot as course
from read_dashboard.commands import qingcheng_course_pivot_bootstrap as bootstrap
from read_dashboard.profile import extract_component_units
from read_dashboard.write_capabilities import capability_by_operation, load_capability_registry


def dim(name, title=None):
    return {"fieldId": contract.DIMENSIONS[name], "fieldType": 2, "showName": title or name,
            "sortValue": "desc" if name == "qici" else "", "frontRender": 1,
            "format": {"dimensionType": "row", "dataType": 2, "definition": [], "condition": "in", "isAggregation": False,
                       "changeParamType": 2, "orgParamType": 2, "filterType": ["detailFilter"]}}


def measure(field_id, name, *, formula=False):
    fmt = {"measureType": "main", "dataType": 1, "numberType": 1, "decimalPlaces": 2,
           "isAggregation": not formula, "changeParamType": 4 if formula else 1, "orgParamType": 4 if formula else 1,
           "filterType": ["aggregationFilter" if formula else "detailFilter"]}
    if not formula:
        fmt["definition"] = [{"label": "sum", "type": 3, "functionParams": [{"label": field_id, "type": 1}]}]
    return {"fieldId": field_id, "fieldType": 1, "showName": name, "frontRender": 0, "format": fmt}


def definition(subject, key, name, expression, deps):
    return {"subjectId": subject, "columnKey": key, "columnName": name, "columnDesc": "", "dataType": 1,
            "formula": expression, "dependencyIndicators": deps, "globalFilterSpecialConfig": []}


def catalog_row(field_id, name, kind):
    return {"key": field_id, "title": name, "org_param_type": kind, "change_param_type": kind,
            "data_type": 2 if kind == 2 else 1, "is_choice": True, "is_aggregation": kind == 1,
            "definition": [], "path": name}


def fixture(*, sandbox=False):
    scope = (contract.CoursePivotScope("dashboard_88", "青橙分课程P4C沙箱", "public_filter_relation_88", "unit_88", 999, sandbox=True)
             if sandbox else contract.CoursePivotScope())
    subject = scope.subject_id
    ids = {"接量人力": contract.RECEIVING_ID, "人效": "customized_1049348965810098176",
           "退费率": "customized_1049348967252938752", "综合单效": "customized_1049348966804148225"}
    formulas = {
        ids["接量人力"]: definition(subject, ids["接量人力"], "接量人力", contract.OLD_RECEIVING, contract.dependencies(("legacy_receiving_key",), 2)),
        ids["人效"]: definition(subject, ids["人效"], "人效", "ifnull(sum(${promit})/${接量人力},0)",
                             [*contract.dependencies(("promit",)), {"paramId": ids["接量人力"], "orgParamType": 4, "needBoundaryValue": False}]),
        ids["退费率"]: definition(subject, ids["退费率"], "退费率", "ifnull(sum(${refund})/sum(${income}),0)", contract.dependencies(("refund", "income"))),
        ids["综合单效"]: definition(subject, ids["综合单效"], "综合单效", "ifnull(sum(${promit})/sum(${v_lead}),0)", contract.dependencies(("promit", "v_lead"))),
    }
    fields = [catalog_row(key, name, 2 if name in contract.DIMENSIONS else 1) for name, key in contract.PHYSICAL.items()]
    fields += [catalog_row(key, f["columnName"], 4) for key, f in formulas.items()]
    targets = [scope.reference_unit_id] if sandbox else list(contract.ORIGINAL_TARGETS)
    units, children, layout = {}, [], []
    for index, uid in enumerate(targets):
        rows = [dim(name, label) for name, label in contract.ROWS]
        if sandbox:
            rows += [dim("xiaozu", "小组"), dim("dazu", "大组")]
        elif index == 1:
            rows += [dim("xiaozu", "小组")]
        selected = [measure(contract.MEASURES[name], name) for name in ("income", "refund", "promit")]
        selected += [measure(ids[name], name, formula=True) for name in ("人效", "退费率", "综合单效")]
        units[uid] = {"id": 100 + index, "unitId": uid, "unitName": "转化渠道汇总" if uid == scope.reference_unit_id else f"旧表{index}",
                      "unitType": "u_pivot", "modelId": 2460, "description": "unchanged", "clientType": 1,
                      "dashboardModel": {"applicationModelId": 2460, "dashboardId": scope.dashboard_id, "subjectId": subject, "modelType": 2},
                      "unitDimensionList": rows, "unitColumnDimensionList": [], "unitMeasureList": selected,
                      "unitAideMeasureList": [], "unitFilterList": [],
                      "format": {"pageSize": 50, "isTotal": 1, "fieldMeasureNameSortList": [x["showName"] for x in selected], "isOpen": int(sandbox)}}
        node = f"node_old_{index}"
        children.append({"id": node, "componentName": "PivotTable", "props": {"settings": {
            "unitId": uid, "componentType": "u_pivot", "componentName": units[uid]["unitName"],
            "isShowComponentName": False, "filterConfigList": []}, "style": {"color": "#123456"}}})
        layout.append({"i": ".$" + node, "x": 0, "y": index * 18, "w": 20, "h": 17 if index == len(targets) - 1 else 18})
    wrappers = []
    for index, (name, title) in enumerate(contract.FILTERS):
        param = {"unitIdList": list(targets), "modelId": 2460, "subjectId": subject,
                 "fieldId": contract.DIMENSIONS[name], "fieldType": 2, "showName": name}
        leaf = {"unitId": f"public_filter_{100 + index}", "unitName": title,
                "relationUnit": {"dashboardUnitList": list(targets), "filterUnitParamList": [deepcopy(param)],
                                 "unitConfig": {"unitDimensionList": [dim(name)]}},
                "format": {"dashboardUnitList": list(targets), "multipleFilter": 1, "defaultFilterValue": ["unchanged"],
                           "filterUnitParamList": [deepcopy(param)], "unitConfig": {"unitDimensionList": [dim(name)]}}}
        wrappers.append({"unitId": f"public_filter_relation_{200 + index}", "unitName": "全局筛选器1", "unitType": "public_filter_relation",
                         "unitList": [leaf], "relationType": "and"})
    units[scope.relation_id] = {"unitId": scope.relation_id, "unitName": "全局筛选器", "unitType": "public_filter_relation", "unitList": wrappers, "relationType": "public"}
    children.append({"id": "node_filters", "componentName": "PublicFilter", "props": {"settings": {
        "unitId": scope.relation_id, "componentType": "public_filter_relation"}}})
    layout.append({"i": ".$node_filters", "x": 0, "y": 0, "w": 20, "h": 5})
    schema = {"componentsTree": [{"id": "node_page", "componentName": "Page", "props": {"style": {"backgroundColor": "#FFFFFF"}},
                                 "children": [{"id": "node_grid", "componentName": "RootContentNew", "props": {"layoutMode": "magnetic", "layout": layout}, "children": children}]}],
              "config": {"themeType": "unchanged"}, "componentsMap": ["native-unmodified"]}
    config = {"dashboardId": scope.dashboard_id, "dashboardName": scope.dashboard_name, "ownerList": [contract.OWNER],
              "haveEditPermission": True, "htmlId": "html_1", "description": "keep", "jsPackages": ["native"], "clientInfo": {"type": 1}}
    state = course.LiveBoard(scope, "draft", config, schema, units, {subject: fields}, formulas)
    state.profile = {"profile_sha256": course.canonical_sha256(state.body())}
    return state


def make_plan(state):
    before, shared, targets, reference_node = course.validate_baseline(state)
    witnesses = {}
    for name, _ in contract.FILTERS:
        witnesses[name] = next((uid for uid, u in state.units.items()
                                if (state.scope.sandbox or name == "qici")
                                and any(x["fieldId"] == contract.DIMENSIONS[name] for x in u.get("unitDimensionList", []))), None)
    node_id = "node_qccourse_" + course.canonical_sha256(state.body())[:16]
    plan = {"artifact_type": contract.PLAN_TYPE, "schema_version": "1.0.0", "operation": contract.OPERATION, "status": "ready",
            "scope": asdict(state.scope), "baseline": state.body(), "draft_profile_sha256": state.profile["profile_sha256"],
            "published": None if state.scope.sandbox else {"version_id": "version_1", "semantic_sha256": "a" * 64},
            "receiving_before": before, "receiving_after": contract.receiving_definition(before), "shared_formula_ids": shared,
            "reusable_formula_ids": course.reusable_formulas(state), "targets": targets, "reference_node_id": reference_node,
            "node_id": node_id, "layout": contract.bottom_layout(state.schema, node_id, production=not state.scope.sandbox),
            "filter_checks": [{"field_name": name, "field_id": contract.DIMENSIONS[name], "filter_id": leaf["unitId"],
                               "value": "20261204期" if name == "qici" else "sample",
                               "witness_unit_id": witnesses[name] or state.scope.reference_unit_id,
                               "witness_mode": "dimension_rows" if witnesses[name] else "filter_option_and_totals_delta"}
                              for leaf, (name, _) in zip(contract.filter_leaves(state.units[state.scope.relation_id]), contract.FILTERS)]}
    plan["plan_sha256"] = course.artifact_hash(plan, "plan_sha256")
    return plan


def value_checks():
    return [{"case": label, "arithmetic_verified": True, "six_shared_totals_equal": True, "same_grain_rows_equal": True,
             "filter_witness_verified": label != "unfiltered", "rows_sha256": "a" * 64, "filter_sha256": "b" * 64, "row_count": 1}
            for label in ("unfiltered", *(x[0] for x in contract.FILTERS))]


class NativePlatform:
    """Mocks native responses and observes actual adapter payload projections."""
    def __init__(self, state, failure=None):
        self.state, self.failure = deepcopy(state), failure
        self.calls = []
        self.counter = 9000

    def read(self, _page=None, scope=None, artifacts=None, version="draft", *, full=False):
        result = deepcopy(self.state)
        bound = {x["unit_id"] for x in extract_component_units(result.schema)}
        result.units = {uid: u for uid, u in result.units.items() if uid in bound}
        result.config["dashboardHtmlJson"] = json.dumps(result.schema, ensure_ascii=False)
        result.profile = {"profile_sha256": course.canonical_sha256(result.body())} if full else None
        return result

    def write_formula(self, _page, item, observations):
        restoring = item["formula"] == contract.OLD_RECEIVING
        stage = ("restore_receiving" if restoring else "receiving") if item["columnName"] == "接量人力" else item["columnName"]
        self.calls.append(stage)
        if self.failure == stage + "_before":
            raise UsageError("injected before request")
        key = item.get("columnKey")
        if key is None:
            self.counter += 1
            key = f"customized_{self.counter}"
            self.state.catalogs[self.state.scope.subject_id].append(catalog_row(key, item["columnName"], 4))
        self.state.formulas[key] = {**deepcopy(item), "columnKey": key}
        observations.append({"method": "POST", "url_path": "/model/customized/column/saveAndUpdate", "payload_sha256": course.canonical_sha256(item)})
        if self.failure == stage + "_after":
            raise UsageError("injected response loss")
        return {"status": "success"}

    def create(self, _page, endpoint, payload, observations):
        self.asserted_payload = deepcopy(payload)
        self.calls.append("create_pivot")
        if self.failure == "create_pivot_before":
            raise UsageError("injected create failure")
        self.counter += 1
        key = f"unit_{self.counter}"
        self.state.units[key] = {k: deepcopy(v) for k, v in payload.items() if k not in ("dashboardId", "htmlId", "versionId")}
        self.state.units[key]["unitId"] = key
        if self.failure == "new_subject":
            self.state.units[key]["dashboardModel"]["subjectId"] = 12345
        observations.append({"url_path": "/config/update/unit", "payload_sha256": course.canonical_sha256(payload)})
        if self.failure == "create_pivot_after":
            raise UsageError("injected create response loss")
        return {"data": key, "status": "success"}

    def detail(self, _page, uid, _dashboard, _version):
        return deepcopy(self.state.units[uid])

    def write_schema(self, _page, _dashboard, _name, schema, observations, expected_schema_sha256=None):
        restoring = not any(x.get("component_name") == contract.TITLE for x in extract_component_units(schema))
        name = "restore_schema" if restoring else "schema"
        self.calls.append(name)
        if self.failure == name + "_before":
            raise UsageError("injected schema failure")
        if course.canonical_sha256(self.state.schema) != expected_schema_sha256:
            raise UsageError("mock native schema drift")
        self.state.schema = deepcopy(schema)
        observations.append({"url_path": "/config/save/dashboardHtml", "payload_sha256": course.canonical_sha256(schema)})
        if self.failure == name + "_after":
            raise UsageError("injected schema response loss")

    def write_filters(self, _page, _dashboard, _html, detail):
        restoring = len(contract.target_arrays(contract.filter_leaves(detail)[0])[0]) == (1 if self.state.scope.sandbox else 9)
        name = "restore_filters" if restoring else "filters"
        self.calls.append(name)
        if self.failure == name + "_before":
            raise UsageError("injected filter failure")
        self.state.units[self.state.scope.relation_id] = deepcopy(detail)
        if self.failure == name + "_after":
            raise UsageError("injected filter response loss")


class CoursePivotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = fixture()
        self.plan = make_plan(self.state)
        self.sequence = 0

    def run_transaction(self, failure=None, *, sandbox=False, values=None):
        state = fixture(sandbox=sandbox)
        plan = make_plan(state)
        platform = NativePlatform(state, failure)
        self.sequence += 1
        artifacts = self.root / f"run_{self.sequence}"
        def verify(*args, **kwargs):
            if values:
                return values(platform)
            return value_checks()
        with patch.object(course, "read_board", side_effect=platform.read), patch.object(course, "_write_formula", side_effect=platform.write_formula), \
             patch.object(course, "_recorded_post", side_effect=platform.create), patch.object(course, "_write_dashboard_schema", side_effect=platform.write_schema), \
             patch.object(course, "fetch_edit_unit_detail", side_effect=platform.detail), patch.object(course, "update_public_filter_detail", side_effect=platform.write_filters), \
             patch.object(course, "fetch_edit_dashboard_config", return_value=state.config), patch.object(course, "assert_public_baseline"), \
             patch.object(course, "verify_values", side_effect=verify):
            transaction = course.CoursePivotTransaction(Mock(), plan, artifacts, artifacts / "receipt.json")
            receipt = transaction.run(sandbox_restore=sandbox)
        return receipt, platform, plan

    def test_exact_scope_and_sandbox_guards(self):
        contract.CoursePivotScope().validate()
        fixture(sandbox=True).scope.validate()
        for changed in ({"domain": "market_consultant"}, {"owner": "other"}, {"model_id": 2054}, {"subject_id": 1},
                        {"reference_unit_id": "unit_1"}, {"relation_id": "public_filter_relation_1"}, {"dashboard_name": "other"}):
            with self.subTest(changed=changed), self.assertRaises(UsageError):
                replace(contract.CoursePivotScope(), **changed).validate()
        with self.assertRaises(UsageError):
            replace(fixture(sandbox=True).scope, subject_id=219969).validate()
        for label in ("沙箱", "测试", "P4B", "P4C"):
            self.assertTrue(contract.sandbox_name(label))
        self.assertFalse(contract.sandbox_name("青橙运营侧看板"))

    def test_all_forty_fields_and_long_ids_are_strings(self):
        contract.validate_physical_fields(self.state.catalogs[219969])
        for raw in (9928018101037056, float(9928018101037057), "9.928018101037056e15", None):
            with self.subTest(raw=raw), self.assertRaises(UsageError):
                contract.checked_id(raw)
        for mutation in ("numeric", "type", "missing", "duplicate"):
            fields = deepcopy(self.state.catalogs[219969])
            index = next(i for i, row in enumerate(fields) if row["title"] == "class_refund")
            if mutation == "numeric": fields[index]["key"] = int(fields[index]["key"])
            if mutation == "type": fields[index]["org_param_type"] = 2
            if mutation == "missing": fields.pop(index)
            if mutation == "duplicate": fields.append(deepcopy(fields[index]))
            with self.subTest(mutation=mutation), self.assertRaises(UsageError):
                contract.validate_physical_fields(fields)

    def test_receiving_formula_exact_no_minus_one_and_human_unchanged(self):
        before = self.plan["receiving_before"]
        after = contract.receiving_definition(before)
        self.assertEqual(after["formula"], contract.NEW_RECEIVING)
        self.assertEqual(after["dependencyIndicators"], contract.dependencies(("receiving_advisor_period_key",), 2))
        self.assertEqual(before["formula"], contract.OLD_RECEIVING)
        for expr in ("count(DISTINCT ${legacy_receiving_key})", "count(DISTINCT ${legacy_receiving_key}) - 2"):
            with self.assertRaises(UsageError): contract.receiving_definition({**before, "formula": expr})

    def test_new_formula_definitions_ordered_and_idempotence_conflicts(self):
        for name in contract.NEW_FORMULAS:
            expected = contract.formula_definition(name, 219969)
            actual = {**expected, "columnKey": "customized_1"}
            contract.assert_formula(actual, expected, "customized_1")
            for mutated in ({**actual, "dependencyIndicators": list(reversed(actual["dependencyIndicators"]))},
                            {**actual, "formula": actual["formula"] + "+1"}, {**actual, "subjectId": 999}):
                with self.assertRaises(UsageError): contract.assert_formula(mutated, expected, "customized_1")
        state = deepcopy(self.state)
        item = {**contract.formula_definition("班课退费率", 219969), "columnKey": "customized_99"}
        state.formulas[item["columnKey"]] = item
        self.assertEqual(course.reusable_formulas(state)["班课退费率"], "customized_99")
        item["dependencyIndicators"].reverse()
        with self.assertRaises(UsageError): course.reusable_formulas(state)

    def test_native_eighteen_columns_order_format_and_local_alias_only(self):
        original = deepcopy(self.state.units[contract.REFERENCE])
        ids = {**self.plan["shared_formula_ids"], "班课退费率": "customized_1", "一对一客单价": "customized_2"}
        unit = contract.build_pivot(original, self.state.scope, ids)
        self.assertEqual(len(unit["unitDimensionList"]) + len(unit["unitMeasureList"]), 18)
        self.assertEqual([x["fieldId"] for x in unit["unitDimensionList"]], [contract.DIMENSIONS[x[0]] for x in contract.ROWS])
        self.assertEqual([x["showName"] for x in unit["unitMeasureList"]], [x[1] for x in contract.COLUMNS])
        self.assertEqual(unit["unitDimensionList"][0]["sortValue"], "desc")
        self.assertFalse(unit["unitColumnDimensionList"] or unit["unitFilterList"])
        for field, (name, label, number_type, decimals) in zip(unit["unitMeasureList"], contract.COLUMNS):
            self.assertIsInstance(field["fieldId"], str)
            self.assertEqual((field["format"]["numberType"], field["format"]["decimalPlaces"]), (number_type, decimals))
            self.assertEqual(field["fieldId"], contract.MEASURES.get(name, ids.get(name)))
        self.assertEqual(unit["dashboardModel"], {"applicationModelId": 2460, "dashboardId": contract.BOARD, "subjectId": 219969, "modelType": 2})
        self.assertEqual(original, self.state.units[contract.REFERENCE])
        self.assertEqual(course.formula_by_name(self.state, "人效")["columnName"], "人效")
        contract.assert_pivot({**unit, "unitId": "unit_999"}, unit, "unit_999")
        wrong = deepcopy(unit)
        wrong["unitMeasureList"][12]["showName"] = "人效"
        with self.assertRaises(UsageError): contract.assert_pivot({**wrong, "unitId": "unit_999"}, unit, "unit_999")

    def test_four_leaves_four_arrays_append_exact_and_restore(self):
        before = self.state.units[contract.RELATION]
        after = contract.append_filter_targets(before, self.state.scope, self.plan["targets"], "unit_999")
        for old, new in zip(contract.filter_leaves(before), contract.filter_leaves(after)):
            self.assertEqual(len(contract.target_arrays(new)), 4)
            for array in contract.target_arrays(new): self.assertEqual(array, [*self.plan["targets"], "unit_999"])
            self.assertEqual(new["format"]["filterUnitParamList"][0]["unitIdList"], [*self.plan["targets"], "unit_999"])
            self.assertEqual({k: v for k, v in old["format"]["filterUnitParamList"][0].items() if k != "unitIdList"},
                             {k: v for k, v in new["format"]["filterUnitParamList"][0].items() if k != "unitIdList"})
            self.assertEqual(old["format"]["defaultFilterValue"], new["format"]["defaultFilterValue"])
            for array in contract.target_arrays(new): array.pop()
        self.assertEqual(after, before)
        with self.assertRaises(UsageError): contract.append_filter_targets(before, self.state.scope, self.plan["targets"], contract.REFERENCE)
        wrong = deepcopy(before)
        contract.filter_leaves(wrong)[2]["format"]["dashboardUnitList"].reverse()
        with self.assertRaises(UsageError): contract.append_filter_targets(wrong, self.state.scope, self.plan["targets"], "unit_999")
        wrong = contract.append_filter_targets(before, self.state.scope, self.plan["targets"], "unit_999")
        contract.filter_leaves(wrong)[2]["format"]["filterUnitParamList"][0]["unitIdList"].pop()
        with self.assertRaises(UsageError):
            contract.validate_filters(wrong, self.state.scope, [*self.plan["targets"], "unit_999"])

    def test_four_filter_target_arrays_readback_and_transaction_restore(self):
        readbacks = []
        def inspect_then_fail(platform):
            readbacks.append(platform.read().units[contract.RELATION])
            raise UsageError("injected failure after four-array native readback")

        receipt, platform, plan = self.run_transaction(values=inspect_then_fail)
        self.assertEqual(len(readbacks), 1)
        expected_targets = [*plan["targets"], receipt["new_unit_id"]]
        contract.validate_filters(readbacks[0], self.state.scope, expected_targets)
        leaves = contract.filter_leaves(readbacks[0])
        self.assertEqual(len(leaves), 4)
        for leaf in leaves:
            self.assertEqual(contract.target_arrays(leaf), (expected_targets,) * 4)
            self.assertEqual(leaf["format"]["filterUnitParamList"][0]["unitIdList"], expected_targets)
        self.assertFalse(receipt["ok"])
        self.assertEqual(platform.calls[-3:], ["restore_filters", "restore_schema", "restore_receiving"])
        restored = platform.read().units[contract.RELATION]
        self.assertEqual(restored, plan["baseline"]["units"][contract.RELATION])
        for leaf in contract.filter_leaves(restored):
            self.assertEqual(contract.target_arrays(leaf), (plan["targets"],) * 4)
        self.assertEqual(receipt["recovery"]["status"], "restored")
        self.assertEqual(receipt["recovery"]["restored_protected_sha256"], receipt["recovery"]["baseline_sha256"])

    def test_bottom_append_preserves_existing_canvas_and_layout(self):
        new = contract.append_schema(self.state.schema, self.plan["reference_node_id"], self.plan["node_id"], "unit_999", self.plan["layout"])
        grid = contract.root_grid(new)
        self.assertEqual((self.plan["layout"]["x"], self.plan["layout"]["y"], self.plan["layout"]["w"], self.plan["layout"]["h"]), (0, 161, 20, 36))
        self.assertEqual(grid["children"][:-1], contract.root_grid(self.state.schema)["children"])
        self.assertEqual(grid["props"]["layout"][:-1], contract.root_grid(self.state.schema)["props"]["layout"])
        self.assertEqual(new["config"], self.state.schema["config"])
        changed = deepcopy(self.state.schema)
        contract.root_grid(changed)["props"]["layout"][0]["h"] = 999
        with self.assertRaises(UsageError): contract.bottom_layout(changed, "node_new", production=True)

    def test_missing_consumer_and_formula_drift_block_baseline(self):
        for mutation in ("consumer", "formula", "targets", "title"):
            state = deepcopy(self.state)
            if mutation == "consumer": state.units[contract.ORIGINAL_TARGETS[0]]["unitMeasureList"] = []
            if mutation == "formula": course.formula_by_name(state, "人效")["formula"] += "+1"
            if mutation == "targets": contract.filter_leaves(state.units[contract.RELATION])[0]["relationUnit"]["dashboardUnitList"].pop()
            if mutation == "title": contract.root_grid(state.schema)["children"][0]["props"]["settings"]["componentName"] = contract.TITLE
            with self.subTest(mutation=mutation), self.assertRaises(UsageError): course.validate_baseline(state)

    def test_successful_transaction_is_draft_only_and_receipt_hash_bound(self):
        before_human = deepcopy(course.formula_by_name(self.state, "人效"))
        receipt, platform, plan = self.run_transaction()
        self.assertTrue(receipt["ok"] and receipt["saved_draft_verified"])
        self.assertFalse(receipt["published"] or receipt["automatic_delete_attempted"])
        self.assertEqual(platform.calls, ["receiving", "班课退费率", "一对一客单价", "create_pivot", "schema", "filters"])
        self.assertEqual(course.formula_by_name(platform.state, "人效"), before_human)
        self.assertEqual(platform.asserted_payload["dashboardModel"]["subjectId"], 219969)
        self.assertTrue(all(isinstance(x["fieldId"], str) for x in platform.asserted_payload["unitMeasureList"]))
        course.validate_applied_body(plan, receipt)
        self.assertEqual(course.artifact_hash(receipt, "apply_receipt_sha256"), receipt["apply_receipt_sha256"])
        file = self.root / "applied.json"
        course._save(file, receipt)
        self.assertEqual(course.checked_apply_receipt(file, receipt["apply_receipt_sha256"], plan), receipt)
        with self.assertRaises(UsageError): course.checked_apply_receipt(file, "0" * 64, plan)
        tampered = deepcopy(receipt)
        tampered["post_state"]["units"][contract.REFERENCE]["description"] = "unreviewed"
        with self.assertRaises(UsageError): course.validate_applied_body(plan, tampered)

    def test_failures_before_and_after_each_native_request_restore_known_states(self):
        for stage in ("receiving", "班课退费率", "一对一客单价", "create_pivot", "schema", "filters"):
            for timing in ("before", "after"):
                with self.subTest(stage=stage, timing=timing):
                    receipt, platform, plan = self.run_transaction(f"{stage}_{timing}")
                    self.assertFalse(receipt["ok"])
                    self.assertFalse(receipt["automatic_delete_attempted"])
                    self.assertEqual(receipt["recovery"]["status"], "restored")
                    self.assertEqual(receipt["recovery"]["restored_protected_sha256"], course.canonical_sha256(plan["baseline"]))
                    self.assertEqual(platform.state.schema, self.state.schema)
                    self.assertEqual(course.formula_by_name(platform.state, "接量人力")["formula"], contract.OLD_RECEIVING)
                    self.assertEqual(platform.calls.count("create_pivot"), 1 if stage in ("create_pivot", "schema", "filters") else 0)
                    self.assertFalse(any("delete" in x.casefold() or "publish" in x.casefold() for x in platform.calls))
                    if stage != "receiving": self.assertTrue(receipt["orphaned_resources"])

    def test_value_failure_restores_filters_schema_formula_in_reverse(self):
        def fail(_platform): raise UsageError("injected value failure")
        receipt, platform, plan = self.run_transaction(values=fail)
        self.assertFalse(receipt["ok"])
        self.assertEqual(platform.calls[-3:], ["restore_filters", "restore_schema", "restore_receiving"])
        self.assertEqual(receipt["recovery"]["status"], "restored")
        self.assertEqual(len(receipt["orphaned_resources"]), 3)
        self.assertTrue(all(x["status"] == "created" for x in receipt["orphaned_resources"]))
        self.assertEqual(len(platform.state.formulas), len(self.state.formulas) + 2)
        self.assertEqual(receipt["recovery"]["baseline_sha256"], receipt["recovery"]["restored_protected_sha256"])
        self.assertNotEqual(receipt["recovery"]["restored_profile_sha256"], plan["draft_profile_sha256"])

    def test_third_state_stops_all_compensation_and_records_resources(self):
        def fail(platform):
            platform.state.units[contract.REFERENCE]["description"] = "third-party edit"
            raise UsageError("injected readback failure")
        receipt, platform, _ = self.run_transaction(values=fail)
        self.assertFalse(receipt["ok"])
        self.assertTrue(receipt["recovery"]["status"].startswith("blocked"))
        self.assertFalse(any(x.startswith("restore_") for x in platform.calls))
        self.assertEqual(platform.state.units[contract.REFERENCE]["description"], "third-party edit")
        self.assertEqual(len(receipt["orphaned_resources"]), 3)
        self.assertFalse(receipt["automatic_delete_attempted"])

    def test_new_subject_is_rejected_and_unit_is_retained(self):
        receipt, platform, _ = self.run_transaction("new_subject")
        self.assertFalse(receipt["ok"])
        self.assertEqual(receipt["recovery"]["status"], "restored")
        unit = next(x for x in receipt["orphaned_resources"] if x["type"] == "u_pivot")
        self.assertIsNotNone(unit["id"])
        self.assertEqual(platform.state.units[unit["id"]]["dashboardModel"]["subjectId"], 12345)

    def test_sandbox_full_transaction_drift_probe_and_protected_baseline_restore(self):
        registry_before = load_capability_registry()
        receipt, platform, plan = self.run_transaction(sandbox=True)
        self.assertTrue(receipt["ok"] and receipt["sandbox_verified_and_restored"])
        self.assertFalse(receipt["saved_draft_verified"] or receipt["published"])
        self.assertEqual(receipt["drift_probe"], {"kind": "live_read_vs_stale_in_memory_baseline", "rejected": True, "write_calls": 0})
        self.assertEqual(platform.state.schema, fixture(sandbox=True).schema)
        evidence = course.sandbox_evidence(plan, {**receipt, "password": "DO_NOT_EXPORT", "cookie": "DO_NOT_EXPORT"})
        serialized = json.dumps(evidence, ensure_ascii=False)
        self.assertNotIn("DO_NOT_EXPORT", serialized)
        self.assertNotIn("20261204期", serialized)
        self.assertNotIn("post_state\"", serialized)
        self.assertEqual((evidence["maturity"], evidence["write_policy"]), ("unverified", "blocked"))
        self.assertFalse(evidence["registry_promoted"])
        self.assertEqual(registry_before, load_capability_registry())

    def test_guard_refuses_drift_before_any_write(self):
        platform = NativePlatform(self.state)
        platform.state.units[contract.REFERENCE]["description"] = "drift"
        with patch.object(course, "read_board", side_effect=platform.read), patch.object(course, "_write_formula") as write:
            transaction = course.CoursePivotTransaction(Mock(), self.plan, self.root, self.root / "guard.json")
            with self.assertRaisesRegex(UsageError, "third state"): transaction.guard()
            write.assert_not_called()

    def test_single_attempt_and_concurrent_dashboard_lock(self):
        with patch.object(course, "RUNTIME_DIR", self.root):
            with course.attempt_lock(self.state.scope, self.plan["plan_sha256"], "apply"):
                with self.assertRaisesRegex(UsageError, "holds this dashboard lock"):
                    with course.attempt_lock(self.state.scope, "b" * 64, "apply"): pass
            with self.assertRaisesRegex(UsageError, "already attempted"):
                with course.attempt_lock(self.state.scope, self.plan["plan_sha256"], "apply"): pass
            with course.attempt_lock(self.state.scope, self.plan["plan_sha256"], "publish"): pass

    def test_plan_hash_is_canonical_and_production_rejects_sandbox_plan(self):
        path = self.root / "plan.json"
        course._save(path, self.plan)
        self.assertEqual(course.checked_plan(path, self.plan["plan_sha256"]), self.plan)
        with self.assertRaises(UsageError): course.checked_plan(path, "b" * 64)
        self.plan["scope"]["owner"] = "other"
        self.plan["plan_sha256"] = course.artifact_hash(self.plan, "plan_sha256")
        course._save(path, self.plan)
        with self.assertRaises(UsageError): course.checked_plan(path, self.plan["plan_sha256"])
        sandbox = make_plan(fixture(sandbox=True))
        course._save(path, sandbox)
        with self.assertRaises(UsageError): course.checked_plan(path, sandbox["plan_sha256"])

    def test_plan_filter_modes_require_exact_nonempty_identities_and_witnesses(self):
        path = self.root / "filter-plan.json"
        for sandbox in (False, True):
            valid = make_plan(fixture(sandbox=sandbox))
            course._save(path, valid)
            self.assertEqual(course.checked_plan(path, valid["plan_sha256"], production=not sandbox), valid)
        mutations = (("witness_mode", "unknown"), ("witness_mode", "dimension_rows"), ("witness_mode", None),
                     ("witness_unit_id", contract.ORIGINAL_TARGETS[0]), ("witness_unit_id", ""),
                     ("value", ""), ("value", " \t"), ("value", 0), ("field_name", ""),
                     ("field_id", ""), ("field_id", int(contract.DIMENSIONS["xiaozu"])), ("filter_id", ""))
        for key, value in mutations:
            plan = deepcopy(self.plan)
            plan["filter_checks"][1][key] = value
            plan["plan_sha256"] = course.artifact_hash(plan, "plan_sha256")
            course._save(path, plan)
            with self.subTest(key=key, value=value), self.assertRaises(UsageError):
                course.checked_plan(path, plan["plan_sha256"])
        plan = deepcopy(self.plan)
        plan["filter_checks"][0].pop("witness_mode")
        plan["plan_sha256"] = course.artifact_hash(plan, "plan_sha256")
        course._save(path, plan)
        with self.assertRaises(UsageError): course.checked_plan(path, plan["plan_sha256"])

    def test_production_unverified_blocked_before_browser_or_file_read(self):
        cap = {"operation": contract.OPERATION, "maturity": "unverified", "write_policy": "blocked",
               "readback_coverage": "none", "adapter": contract.ADAPTER}
        for mode in ("apply", "publish"):
            with self.subTest(mode=mode), patch.object(course, "load_capability_registry", return_value={"capabilities": [cap]}), \
                 patch.object(course, "import_playwright") as browser, patch.object(course, "_read") as read:
                with self.assertRaisesRegex(UsageError, "blocked"):
                    course.cmd_qingcheng_course_pivot(SimpleNamespace(domain="qingcheng", course_mode=mode))
                browser.assert_not_called()
                read.assert_not_called()

    def test_current_registry_is_reviewed_verified_allowlisted_full(self):
        cap = capability_by_operation(load_capability_registry(), contract.OPERATION)
        self.assertEqual((cap["maturity"], cap["write_policy"], cap["readback_coverage"]), ("verified", "allowlisted", "full"))
        self.assertEqual(cap["adapter"], contract.ADAPTER)
        self.assertIn("value/filter", cap["readback_endpoints"])
        self.assertIn("references/dashboard_qingcheng_ops_course_pivot_evidence_20261206.json",
                      [item["source_path"] for item in cap["evidence"]])
        course.require_capability()

    def test_capability_requires_exact_adapter_and_full_readback(self):
        valid = {"maturity": "verified", "write_policy": "allowlisted", "readback_coverage": "full", "adapter": contract.ADAPTER}
        for key, value in (("maturity", "unverified"), ("write_policy", "blocked"), ("readback_coverage", "partial"), ("adapter", "generic")):
            with self.subTest(key=key), patch.object(course, "load_capability_registry", return_value={}), \
                 patch.object(course, "capability_by_operation", return_value={**valid, key: value}):
                with self.assertRaises(UsageError): course.require_capability()

    def test_cli_registers_four_independent_commands_and_required_confirmations(self):
        parser = build_parser()
        common = ["--domain", "qingcheng", "--output", "out.json"]
        cases = (
            ("plan-qingcheng-course-pivot", [], "plan"),
            ("verify-qingcheng-course-pivot-sandbox", ["--confirm-sandbox-write", "--sandbox-dashboard-id", "dashboard_88", "--expected-dashboard-name", "沙箱"], "verify"),
            ("apply-qingcheng-course-pivot", ["--plan", "p.json", "--plan-sha256", "a" * 64, "--confirm-production-write"], "apply"),
            ("publish-qingcheng-course-pivot", ["--plan", "p.json", "--plan-sha256", "a" * 64, "--apply-receipt", "r.json",
                                               "--apply-receipt-sha256", "b" * 64, "--version-description", "reviewed", "--confirm-publish"], "publish"),
        )
        for name, options, mode in cases:
            args = parser.parse_args([name, *common, *options])
            self.assertEqual(args.course_mode, mode)
            self.assertIs(args.func, course.cmd_qingcheng_course_pivot)
            if mode in ("apply", "publish", "verify"):
                confirmation = {"apply": "--confirm-production-write", "publish": "--confirm-publish", "verify": "--confirm-sandbox-write"}[mode]
                with self.subTest(mode=mode), patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit):
                    parser.parse_args([name, *common, *[x for x in options if x != confirmation]])
        with patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["plan-qingcheng-course-pivot", *common, "--confirm-production-write"])

    def test_verify_preflight_domain_confirmation_and_mode_exclusion(self):
        args = SimpleNamespace(domain="qingcheng", course_mode="verify", confirm_sandbox_write=True, sandbox_dashboard_id="dashboard_88",
                               expected_dashboard_name="P4C测试", bootstrap_in_folder_id=None, bootstrap_dashboard_name=None, headed=True)
        course.preflight(args)
        for key, value in (("domain", "market_consultant"), ("confirm_sandbox_write", False), ("sandbox_dashboard_id", contract.BOARD),
                           ("expected_dashboard_name", "production"), ("bootstrap_in_folder_id", contract.FOLDER)):
            with self.subTest(key=key), self.assertRaises(UsageError): course.preflight(SimpleNamespace(**{**vars(args), key: value}))
        args.sandbox_dashboard_id = args.expected_dashboard_name = None
        for folder in (contract.FOLDER, contract.QINGCHENG_FOLDER):
            args.bootstrap_in_folder_id, args.bootstrap_dashboard_name = folder, "青橙P4C沙箱_unique"
            course.preflight(args)
            for key, value in (("headed", False), ("confirm_sandbox_write", False), ("bootstrap_dashboard_name", "正式看板")):
                with self.subTest(folder=folder, key=key), self.assertRaises(UsageError):
                    course.preflight(SimpleNamespace(**{**vars(args), key: value}))
        args.bootstrap_in_folder_id = "menu_dashboard_1"
        with self.assertRaises(UsageError): course.preflight(args)

    def test_bootstrap_requires_fixed_folder_and_verified_p4c_before_ui(self):
        args = SimpleNamespace(domain="qingcheng", headed=True, confirm_sandbox_write=True,
                               bootstrap_in_folder_id="menu_dashboard_1", bootstrap_dashboard_name="P4C沙箱")
        with patch.object(bootstrap, "TaitanDashboardBuildV1Adapter") as adapter, self.assertRaises(UsageError):
            bootstrap.bootstrap_sandbox(Mock(), args, self.root)
        adapter.assert_not_called()
        for folder in (contract.FOLDER, contract.QINGCHENG_FOLDER):
            args.bootstrap_in_folder_id = folder
            with self.subTest(folder=folder), patch.object(bootstrap, "load_capability_registry", return_value={}), \
                 patch.object(bootstrap, "capability_by_operation", return_value={"maturity": "unverified"}), \
                 patch.object(bootstrap, "read_board") as read, self.assertRaises(UsageError):
                bootstrap.bootstrap_sandbox(Mock(), args, self.root)
            read.assert_not_called()

    def test_bootstrap_allowlisted_folder_shell_recovery_and_expanded_six_dimensions(self):
        self.assertEqual(contract.ALLOWED_BOOTSTRAP_FOLDERS, {
            contract.FOLDER: (contract.FOLDER_NAME, contract.FOLDER_PATH),
            contract.QINGCHENG_FOLDER: ("青橙项目部", "通用/H业务线/市场部/市场顾问部/青橙项目部"),
        })
        for folder, (name, path) in contract.ALLOWED_BOOTSTRAP_FOLDERS.items():
            state = fixture(sandbox=True)
            args = SimpleNamespace(domain="qingcheng", headed=True, confirm_sandbox_write=True,
                                   bootstrap_in_folder_id=folder, bootstrap_dashboard_name=state.scope.dashboard_name)
            empty_schema = deepcopy(state.schema)
            grid = contract.root_grid(empty_schema)
            grid["children"], grid["props"]["layout"] = [], []
            pivot_schema = deepcopy(state.schema)
            grid = contract.root_grid(pivot_schema)
            grid["children"], grid["props"]["layout"] = grid["children"][:1], grid["props"]["layout"][:1]
            configs = [{**state.config, "dashboardHtmlJson": json.dumps(schema)} for schema in (empty_schema, pivot_schema)]
            pivot = deepcopy(state.units[state.scope.reference_unit_id])
            pivot["format"]["isOpen"] = 0
            pivot["unitMeasureList"] = pivot["unitMeasureList"][:3]
            snapshot = {"dashboards": [], "snapshot_sha256": "a" * 64}
            ids = [course.formula_by_name(state, label)["columnKey"] for label in ("接量人力", "退费率", "综合单效", "人效")]
            adapter = Mock()
            adapter.ensure_dashboard_shell.return_value = {"resource": {"dashboard_id": state.scope.dashboard_id}}
            with self.subTest(folder=folder), patch.object(bootstrap, "load_capability_registry", return_value={}), \
                 patch.object(bootstrap, "capability_by_operation", return_value={"maturity": "verified", "write_policy": "allowlisted", "readback_coverage": "full"}), \
                 patch.object(bootstrap, "read_board", side_effect=[self.state, state]), \
                 patch.object(bootstrap, "fetch_dashboard_menu", return_value={}), \
                 patch.object(bootstrap, "menu_folder_snapshot", return_value=snapshot) as inventory, \
                 patch.object(bootstrap, "TaitanDashboardBuildV1Adapter", return_value=adapter), \
                 patch.object(bootstrap, "fetch_edit_dashboard_config", side_effect=configs), \
                 patch.object(bootstrap, "fetch_edit_unit_detail", return_value=pivot), \
                 patch.object(bootstrap, "_automate_dashboard_component_creation"), patch.object(bootstrap, "_formula", side_effect=ids), \
                 patch.object(bootstrap, "_write_unit_detail", side_effect=UsageError("stop after baseline write")) as write:
                with self.assertRaisesRegex(UsageError, "stop after baseline write"):
                    bootstrap.bootstrap_sandbox(None, args, self.root / folder)
            expected_folder = {"folder_id": folder, "folder_path": path, "folder_name": name}
            self.assertEqual(adapter.ensure_dashboard_shell.call_args.args[0]["target_folder"], expected_folder)
            self.assertEqual(len(inventory.call_args_list), 2)
            self.assertTrue(all(call.kwargs == expected_folder for call in inventory.call_args_list))
            written = write.call_args.args[2]
            self.assertEqual(written["format"]["isOpen"], 1)
            self.assertEqual([x["fieldId"] for x in written["unitDimensionList"]],
                             [contract.DIMENSIONS[x] for x in ("qici", "channel_1", "channel_map_2", "grade_1", "xiaozu", "dazu")])

    def test_bootstrap_formula_native_readback_and_resource_receipt(self):
        state = fixture(sandbox=True)
        name = "bootstrap_test"
        expected = definition(state.scope.subject_id, None, name, "sum(${income})", contract.dependencies(("income",)))
        after = deepcopy(state)
        after.formulas["customized_99"] = {**expected, "columnKey": "customized_99"}
        receipt = {"retained_resources": [], "writes": []}
        persist = Mock()
        with patch.object(bootstrap, "read_board", side_effect=[state, after]), patch.object(bootstrap, "_write_formula") as write:
            key = bootstrap._formula(None, state.scope, self.root, expected, receipt, persist)
        self.assertEqual(key, "customized_99")
        self.assertEqual(receipt["retained_resources"][0]["status"], "created")
        self.assertEqual(persist.call_count, 2)
        self.assertEqual(write.call_count, 1)

    def test_plan_self_consistent_hash_cannot_expand_scope_or_layout(self):
        for key, value in (("targets", [contract.REFERENCE]), ("layout", {**self.plan["layout"], "y": 0}),
                           ("node_id", "node_other"), ("shared_formula_ids", {}), ("published", None)):
            plan = {**deepcopy(self.plan), key: value}
            plan["plan_sha256"] = course.artifact_hash(plan, "plan_sha256")
            path = self.root / "tampered-plan.json"
            course._save(path, plan)
            with self.subTest(key=key), self.assertRaises(UsageError): course.checked_plan(path, plan["plan_sha256"])

    def test_reused_formula_needs_no_create_or_deletion(self):
        state = deepcopy(self.state)
        expected = contract.formula_definition("班课退费率", 219969)
        state.formulas["customized_99"] = {**expected, "columnKey": "customized_99"}
        state.catalogs[219969].append(catalog_row("customized_99", "班课退费率", 4))
        state.profile = {"profile_sha256": course.canonical_sha256(state.body())}
        plan = make_plan(state)
        platform = NativePlatform(state)
        with patch.object(course, "read_board", side_effect=platform.read), patch.object(course, "_write_formula") as write:
            transaction = course.CoursePivotTransaction(None, plan, self.root, self.root / "reuse.json")
            self.assertEqual(transaction.ensure_formula("班课退费率"), "customized_99")
        write.assert_not_called()
        self.assertEqual(transaction.receipt["retained_resources"][0]["status"], "reused")

    def test_arithmetic_checks_raw_ratios_zero_denominators_and_nonfinite(self):
        row = {"班课营收": Decimal(100), "班课退费": Decimal(20), "班课净收": Decimal(80), "班课退费率": Decimal("0.2"),
               "一对一营收": Decimal(300), "一对一退费": Decimal(40), "一对一报名人数": Decimal(2), "一对一客单价": Decimal(130)}
        contract.check_course_arithmetic(row)
        for key, value in (("班课净收", 99), ("班课退费率", 20), ("一对一客单价", 150), ("一对一报名人数", "2.5")):
            with self.subTest(key=key), self.assertRaises(UsageError): contract.check_course_arithmetic({**row, key: Decimal(value)})
        contract.check_course_arithmetic({key: Decimal(0) for key in row})
        for value in (None, "NaN", "Infinity", "not numeric"):
            with self.subTest(value=value), self.assertRaises(UsageError): contract.numeric(value)

    def test_native_values_pagination_complete_totals_and_string_titles(self):
        unit = deepcopy(self.state.units[contract.REFERENCE])
        unit["unitDimensionList"] = [dim("qici", "期次")]
        unit["unitMeasureList"] = [measure(contract.MEASURES["income"], "总营收")]
        dim_id, metric_id = contract.DIMENSIONS["qici"], contract.MEASURES["income"]
        titles = [{"paramId": dim_id, "name": "期次"}, {"paramId": metric_id, "name": "总营收"}]
        def reply(period, value, more=False):
            return {"data": {unit["unitId"]: {"unitId": unit["unitId"], "title": titles, "errorCode": 0,
                                             "data": [{dim_id: period, metric_id: value}], "totalData": {metric_id: 3}, "hasMore": more}}}
        with patch.object(course, "post_json", side_effect=[reply("p1", 2, True), reply("p2", 1)]) as post:
            observed = course.query_values(None, unit, [], draft=True)
        self.assertEqual(len(observed["rows"]), 2)
        self.assertEqual(observed["totals"][metric_id], Decimal(3))
        self.assertEqual([x.args[2]["page"]["pageNo"] for x in post.call_args_list], [1, 2])
        for bad in (reply("p1", None), reply("p1", "NaN"), reply("p1", 2, None)):
            with self.subTest(bad=bad), patch.object(course, "post_json", return_value=bad), self.assertRaises(UsageError):
                course.query_values(None, unit, [], draft=True)
        with patch.object(course, "post_json", side_effect=[reply("same", 2, True), reply("same", 1)]), self.assertRaisesRegex(UsageError, "Duplicate"):
            course.query_values(None, unit, [], draft=True)
        bad = deepcopy(reply("p1", 3))
        bad["data"][unit["unitId"]]["title"][1]["paramId"] = int(metric_id)
        with patch.object(course, "post_json", return_value=bad), self.assertRaises(UsageError): course.query_values(None, unit, [], draft=True)

        empty = reply("p1", 3)
        empty["data"][unit["unitId"]]["data"] = []
        with patch.object(course, "post_json", return_value=empty):
            self.assertEqual(course.query_values(None, unit, [], draft=True, allow_empty=True)["rows"], [])
            with self.assertRaisesRegex(UsageError, "nonempty"):
                course.query_values(None, unit, [], draft=True)

    def test_paginated_total_data_allows_float_jitter_but_rejects_material_drift(self):
        unit = deepcopy(self.state.units[contract.REFERENCE])
        unit["unitDimensionList"] = [dim("qici", "期次")]
        unit["unitMeasureList"] = [measure(contract.MEASURES["income"], "总营收")]
        dim_id, metric_id = contract.DIMENSIONS["qici"], contract.MEASURES["income"]
        titles = [{"paramId": dim_id, "name": "期次"}, {"paramId": metric_id, "name": "总营收"}]
        def reply(period, total, more):
            return {"data": {unit["unitId"]: {"unitId": unit["unitId"], "title": titles, "errorCode": 0,
                                             "data": [{dim_id: period, metric_id: 1}],
                                             "totalData": {metric_id: total}, "hasMore": more}}}

        for delta in (Decimal("1e-9"), Decimal("-1e-9"), Decimal("0.01"), Decimal("-0.01")):
            total = float(Decimal(3) + delta)
            with self.subTest(delta=delta), patch.object(course, "post_json", side_effect=[reply("p1", 3.0, True), reply("p2", total, False)]) as post:
                if abs(delta) == Decimal("0.01"):
                    with self.assertRaisesRegex(UsageError, "Server totals drifted during pagination"):
                        course.query_values(None, unit, [], draft=True)
                else:
                    observed = course.query_values(None, unit, [], draft=True)
                    self.assertEqual(len(observed["rows"]), 2)
                    self.assertEqual(observed["totals"][metric_id], Decimal(str(total)))
                self.assertEqual([call.args[2]["page"]["pageNo"] for call in post.call_args_list], [1, 2])

    def test_filter_options_read_exact_leaf_payload_and_preserve_candidate_order(self):
        leaf = contract.filter_leaves(self.state.units[contract.RELATION])[3]
        fake = NativeValueResponses(self.state)
        with patch.object(course, "post_json", side_effect=fake.post) as post:
            self.assertEqual(course.filter_option_values(None, leaf), ["empty", "all", "sample"])
        self.assertEqual(post.call_args.args[1], f"{course.EDIT_API_ROOT}/value/filter")
        self.assertEqual(post.call_args.args[2], {"id": leaf["unitId"], "displayDataList": [], "filterList": [], "isConfig": True, "versionId": "draft"})
        for bad in ({}, {"data": []}, {"data": {leaf["unitId"]: {"children": {}}}},
                    {"data": {leaf["unitId"]: {"children": [None]}}},
                    {"data": {leaf["unitId"]: {"children": [{"key": "label only", "label": "label only"}, {"value": " "}]}}}):
            with self.subTest(bad=bad), patch.object(course, "post_json", return_value=bad), self.assertRaises(UsageError):
                course.filter_option_values(None, leaf)

    def test_filter_checks_prefer_expanded_dimension_rows_without_options(self):
        state = fixture(sandbox=True)
        with patch.object(course, "post_json", side_effect=NativeValueResponses(state).post) as post:
            checks = course.choose_filter_checks(None, state)
        self.assertEqual([x["witness_mode"] for x in checks], ["dimension_rows"] * 4)
        self.assertEqual({x["witness_unit_id"] for x in checks}, {state.scope.reference_unit_id})
        self.assertEqual(post.call_count, 1)
        self.assertTrue(post.call_args.args[1].endswith("/value/unit"))

    def test_filter_checks_search_later_target_for_nonempty_dimension_rows(self):
        state = deepcopy(self.state)
        witness_id = contract.ORIGINAL_TARGETS[1]
        state.units[witness_id]["format"]["isOpen"] = 1
        with patch.object(course, "post_json", side_effect=NativeValueResponses(state).post):
            checks = course.choose_filter_checks(None, state)
        self.assertEqual(checks[2]["witness_mode"], "dimension_rows")
        self.assertEqual(checks[2]["witness_unit_id"], witness_id)

    def test_filter_checks_probe_options_until_nonempty_shared_totals_change(self):
        self.assertFalse(any(x["fieldId"] == contract.DIMENSIONS["dazu"] for u in self.state.units.values() for x in u.get("unitDimensionList", [])))
        with patch.object(course, "post_json", side_effect=NativeValueResponses(self.state).post) as post:
            checks = course.choose_filter_checks(None, self.state)
        self.assertEqual([x["witness_mode"] for x in checks], ["dimension_rows"] + ["filter_option_and_totals_delta"] * 3)
        self.assertEqual({x["witness_unit_id"] for x in checks[1:]}, {contract.REFERENCE})
        self.assertEqual([x["value"] for x in checks[1:]], ["sample"] * 3)
        for check in checks[1:]:
            probes = [call.args[2] for call in post.call_args_list if call.args[1].endswith("/value/unit")
                      and call.args[2]["publicFilterList"] and call.args[2]["publicFilterList"][0]["filterUnitId"] == check["filter_id"]]
            self.assertEqual([p["publicFilterList"][0]["filterValue"][0] for p in probes], ["empty", "all", "sample"])
            self.assertTrue(all(p["id"] == contract.REFERENCE for p in probes))
        fake = NativeValueResponses(self.state)
        with patch.object(course, "post_json", side_effect=fake.post), \
             patch.object(course, "filter_option_values", return_value=["empty", "all"]), self.assertRaisesRegex(UsageError, "shared-totals delta"):
            course.choose_filter_checks(None, self.state)

    def test_values_all_five_cases_six_shared_metrics_and_filter_witnesses(self):
        receipt, platform, plan = self.run_transaction()
        state = platform.read(full=True)
        fake = NativeValueResponses(state)
        with patch.object(course, "post_json", side_effect=fake.post) as post:
            checks = course.verify_values(None, plan, state, receipt["new_unit_id"], draft=True)
        self.assertEqual([x["case"] for x in checks], ["unfiltered", "qici", "xiaozu", "grade_1", "dazu"])
        self.assertTrue(all(x["arithmetic_verified"] and x["six_shared_totals_equal"] for x in checks))
        self.assertTrue(all(x["same_grain_rows_equal"] for x in checks))
        filtered = [call.args[2]["publicFilterList"] for call in post.call_args_list if call.args[2]["publicFilterList"]]
        self.assertEqual({x[0]["fieldId"] for x in filtered}, {contract.DIMENSIONS[x[0]] for x in contract.FILTERS})
        for key in ("net", "shared", "ignored_filter"):
            with self.subTest(key=key), patch.object(course, "post_json", side_effect=NativeValueResponses(state, failure=key).post), self.assertRaises(UsageError):
                course.verify_values(None, plan, state, receipt["new_unit_id"], draft=True)

    def test_totals_delta_verification_rejects_ignored_filters_and_mismatched_reference(self):
        receipt, platform, plan = self.run_transaction()
        state = platform.read(full=True)
        self.assertEqual(plan["filter_checks"][0]["witness_mode"], "dimension_rows")
        self.assertTrue(all(x["witness_mode"] == "filter_option_and_totals_delta" for x in plan["filter_checks"][1:]))
        for draft in (True, False):
            for failure, message in ((None, None), ("ignored_totals_filter", "did not change.*six shared totals"),
                                     ("ignored_new_totals_filter", "different shared totals")):
                with self.subTest(draft=draft, failure=failure), \
                     patch.object(course, "post_json", side_effect=NativeValueResponses(state, failure=failure).post):
                    if message:
                        with self.assertRaisesRegex(UsageError, message):
                            course.verify_values(None, plan, state, receipt["new_unit_id"], draft=draft)
                    else:
                        checks = course.verify_values(None, plan, state, receipt["new_unit_id"], draft=draft)
                        self.assertTrue(all(x["filter_witness_verified"] for x in checks[1:]))

    def test_read_board_checks_owner_completeness_and_native_field_ids(self):
        config = {**self.state.config, "dashboardHtmlJson": json.dumps(self.state.schema)}
        def raw_formula(_page, key):
            return {**self.state.formulas[key], "indicatorType": "CUSTOMIZED_MEASURE"}
        trees = [{"subject_id": 219969, "model_type": 2, "fields": self.state.catalogs[219969]}]
        with patch.object(course, "fetch_edit_dashboard_config", return_value=config), \
             patch.object(course, "fetch_edit_unit_detail", side_effect=lambda p, u, b, v: deepcopy(self.state.units[u])), \
             patch.object(course, "fetch_dataset_fields", return_value=trees), patch.object(course, "_formula_item", side_effect=raw_formula), \
             patch.object(course, "_write_formula") as write:
            state = course.read_board(Mock(), self.state.scope, self.root)
            self.assertEqual(state.body(), self.state.body())
            write.assert_not_called()
            with patch.object(course, "profile_edit_dashboard", return_value={}), \
                 patch.object(course, "require_complete_profile", side_effect=UsageError("incomplete")), self.assertRaises(UsageError):
                course.read_board(Mock(), self.state.scope, self.root, full=True)
        with patch.object(course, "fetch_edit_dashboard_config", return_value={**config, "ownerList": ["other"]}), self.assertRaises(UsageError):
            course.read_board(Mock(), self.state.scope, self.root)

    def test_read_board_ignores_material_without_subject_but_requires_data_component_binding(self):
        state = deepcopy(self.state)
        material_id = "unit_777"
        material = {"unitId": material_id, "unitType": "u_material",
                    "dashboardModel": {"applicationModelId": 1, "dashboardId": contract.BOARD, "modelType": 1}}
        state.units[material_id] = material
        grid = contract.root_grid(state.schema)
        grid["children"].append({"id": "node_material", "componentName": "Material", "props": {
            "settings": {"unitId": material_id, "componentType": "u_material"}}})
        grid["props"]["layout"].append({"i": ".$node_material", "x": 0, "y": 0, "w": 2, "h": 2})
        config = {**state.config, "dashboardHtmlJson": json.dumps(state.schema)}
        trees = [{"subject_id": 219969, "model_type": 2, "fields": state.catalogs[219969]}]
        with patch.object(course, "fetch_edit_dashboard_config", return_value=config), \
             patch.object(course, "fetch_edit_unit_detail", side_effect=lambda p, u, b, v: deepcopy(state.units[u])), \
             patch.object(course, "fetch_dataset_fields", return_value=trees) as fields, \
             patch.object(course, "_formula_item", side_effect=lambda p, key: {**state.formulas[key], "indicatorType": "CUSTOMIZED_MEASURE"}):
            observed = course.read_board(None, state.scope, self.root)
            self.assertEqual(observed.units[material_id], material)
            self.assertEqual(observed.catalogs, state.catalogs)
            self.assertEqual(fields.call_args.args[2:4], ([219969], [2]))
            for unit_type in ("u_pivot", "card", "u_bar", "u_pie"):
                state.units[material_id] = {**material, "unitType": unit_type}
                with self.subTest(unit_type=unit_type), self.assertRaisesRegex(UsageError, "SQL model binding"):
                    course.read_board(None, state.scope, self.root)

    def test_plan_double_read_published_isolation_and_zero_native_writes(self):
        online = published_clone(self.state)
        row = {"versionId": "version_1"}
        checks = self.plan["filter_checks"]
        with patch.object(course, "read_board", return_value=deepcopy(self.state)) as read, \
             patch.object(course, "read_published", return_value=(row, online)), patch.object(course, "choose_filter_checks", return_value=checks), \
             patch.object(course, "_write_formula") as write, patch.object(course, "_recorded_post") as create, \
             patch.object(course, "_write_dashboard_schema") as schema:
            plan, _ = course.build_plan(None, self.state.scope, self.root)
        self.assertEqual(read.call_count, 2)
        self.assertTrue(all(x.kwargs.get("full") is True for x in read.call_args_list))
        self.assertEqual(plan["plan_sha256"], course.artifact_hash(plan, "plan_sha256"))
        write.assert_not_called(); create.assert_not_called(); schema.assert_not_called()
        changed = deepcopy(self.state)
        changed.schema["config"]["themeType"] = "drift"
        with patch.object(course, "read_board", side_effect=[self.state, changed]), self.assertRaisesRegex(UsageError, "double-read"):
            course.build_plan(None, self.state.scope, self.root)
        with patch.object(course, "read_board", return_value=self.state), patch.object(course, "read_published", return_value=(row, self.state)), \
             self.assertRaisesRegex(UsageError, "isolated"):
            course.build_plan(None, self.state.scope, self.root)
        online.formulas[next(iter(online.formulas))]["formula"] += "+1"
        with patch.object(course, "read_board", return_value=self.state), patch.object(course, "read_published", return_value=(row, online)), \
             self.assertRaisesRegex(UsageError, "different semantics"):
            course.build_plan(None, self.state.scope, self.root)

    def test_exact_unique_full_release_and_published_drift(self):
        row = {"versionId": "version_1", "versionStatus": 1, "isGrayscale": 0,
               "dashboardId": contract.BOARD, "dashboardName": contract.BOARD_NAME}
        with patch.object(course, "post_json", return_value={"data": [row, {**row, "isGrayscale": 1}]}):
            self.assertEqual(course.active_version(None, self.state.scope), row)
        with patch.object(course, "post_json", return_value={"data": [row, row]}), self.assertRaises(UsageError):
            course.active_version(None, self.state.scope)
        with patch.object(course, "post_json", return_value={"data": []}), self.assertRaises(UsageError):
            course.active_version(None, self.state.scope)
        with patch.object(course, "read_published", return_value=({**row, "versionId": "version_2"}, self.state)), self.assertRaises(UsageError):
            course.assert_public_baseline(None, self.plan, self.root)

    def test_publish_confirmation_is_independent_even_after_successful_apply(self):
        receipt, _, plan = self.run_transaction()
        args = SimpleNamespace(domain="qingcheng", course_mode="publish", plan=Path("p"), plan_sha256=plan["plan_sha256"],
                               apply_receipt=Path("r"), apply_receipt_sha256=receipt["apply_receipt_sha256"],
                               confirm_publish=False, version_description="approved")
        with patch.object(course, "require_capability"), patch.object(course, "checked_plan", return_value=plan), \
             patch.object(course, "load_capability_registry", return_value={}), \
             patch.object(course, "capability_by_operation", return_value={"write_policy": "separate_confirmation"}), \
             patch.object(course, "checked_apply_receipt", return_value=receipt) as check:
            with self.assertRaisesRegex(UsageError, "independent"): course.preflight(args)
            check.assert_not_called()
            args.confirm_publish = True
            self.assertEqual(course.preflight(args), (plan, receipt))
            args.version_description = "  "
            with self.assertRaises(UsageError): course.preflight(args)

    def publish_fixture(self, *, bad_online=False, publish_error=False, draft_drift=False):
        applied, platform, plan = self.run_transaction()
        draft = platform.read(full=True)
        online = published_clone(draft)
        row = {"versionId": "version_2", "versionDescription": "approved", "versionStatus": 1, "isGrayscale": 0,
               "dashboardId": contract.BOARD, "dashboardName": contract.BOARD_NAME}
        if bad_online:
            course.formula_by_name(online, "接量人力")["formula"] += "-1"
        if draft_drift:
            draft.schema["config"]["themeType"] = "unreviewed"
        publish = Mock(side_effect=UsageError("response lost")) if publish_error else Mock(return_value={"publish_status": "success", "publish_error_code": 0})
        page = SimpleNamespace(url="https://udata.baijia.com/editor?htmlId=html_12")
        with patch.object(course, "assert_public_baseline"), patch.object(course, "read_board", return_value=draft), \
             patch.object(course, "extract_loaded_html_id", return_value="html_12"), patch.object(course, "publish_dashboard", publish), \
             patch.object(course, "active_version", return_value=row), patch.object(course, "read_published", return_value=(row, online)), \
             patch.object(course, "verify_values", return_value=value_checks()) as values:
            result = course.publish_once(page, plan, applied, "approved", self.root, self.root / "published.json")
        return result, publish, values

    def test_publish_pins_loaded_html_and_reads_new_full_release_and_online_values(self):
        result, publish, values = self.publish_fixture()
        self.assertTrue(result["ok"] and result["fully_verified"])
        self.assertEqual(result["published_version"], "version_2")
        self.assertEqual(publish.call_count, 1)
        self.assertEqual(publish.call_args.args[3], "html_12")
        self.assertFalse(values.call_args.kwargs["draft"])
        self.assertEqual(len(result["value_checks"]), 5)

    def test_publish_response_loss_never_retries_and_drift_prevents_submission(self):
        result, publish, values = self.publish_fixture(publish_error=True)
        self.assertTrue(result["publish_submitted"])
        self.assertFalse(result["fully_verified"])
        self.assertEqual(publish.call_count, 1)
        values.assert_not_called()
        result, publish, _ = self.publish_fixture(draft_drift=True)
        self.assertFalse(result["publish_submitted"])
        publish.assert_not_called()

    def test_publish_new_version_semantic_mismatch_is_not_accepted(self):
        result, publish, values = self.publish_fixture(bad_online=True)
        self.assertTrue(result["publish_submitted"])
        self.assertFalse(result["fully_verified"])
        self.assertEqual(publish.call_count, 1)
        values.assert_not_called()


def published_clone(state):
    clone = deepcopy(state)
    subject = course.model_subject(state)
    new_subject = subject + 100000
    mapping = {key: f"customized_{800000 + index}" for index, key in enumerate(state.formulas)}
    normalize = lambda value: course._sanitize_version_fields(value, mapping, {subject: new_subject})
    clone.schema = normalize(clone.schema)
    clone.units = {uid: normalize(unit) for uid, unit in clone.units.items()}
    clone.catalogs = {new_subject: [normalize(row) for row in clone.catalogs[subject]]}
    clone.formulas = {mapping[key]: normalize(value) for key, value in clone.formulas.items()}
    clone.version = "version_2"
    clone.profile = {"profile_sha256": course.canonical_sha256(clone.body())}
    return clone


class NativeValueResponses:
    def __init__(self, state, failure=None):
        self.state, self.failure = state, failure

    def post(self, _page, _url, payload, **_kwargs):
        if _url == f"{course.EDIT_API_ROOT}/value/filter":
            return {"data": {payload["id"]: {"children": [
                {"orgParamType": 2, "drilling": False, "level": 0, "key": value, "value": value, "label": value}
                for value in (None, "", " ", "empty", "all", "sample", "sample")
            ]}}}
        unit = self.state.units[payload["id"]]
        ids = {f["columnName"]: f["columnKey"] for f in self.state.formulas.values()}
        metrics = {contract.MEASURES["class_income"]: 100, contract.MEASURES["class_refund"]: 20, contract.MEASURES["class_promit"]: 80,
                   contract.MEASURES["one_on_one_income"]: 300, contract.MEASURES["one_on_one_refund"]: 40, contract.MEASURES["one_on_one_pay_user"]: 2,
                   contract.MEASURES["income"]: 400, contract.MEASURES["refund"]: 60, contract.MEASURES["promit"]: 340,
                   ids["退费率"]: "0.15", ids["人效"]: 170, ids["综合单效"]: 34}
        for name, value in (("班课退费率", "0.2"), ("一对一客单价", 130)):
            if name in ids:
                metrics[ids[name]] = value
        if self.failure == "net" and unit["unitName"] == contract.TITLE: metrics[contract.MEASURES["class_promit"]] = 90
        if self.failure == "shared" and unit["unitId"] == self.state.scope.reference_unit_id: metrics[contract.MEASURES["income"]] = 401
        filters = payload["publicFilterList"]
        selected_value = filters[0]["filterValue"][0] if filters else None
        ignored = (filters and filters[0]["fieldId"] != contract.DIMENSIONS["qici"]
                   and (self.failure == "ignored_totals_filter" or self.failure == "ignored_new_totals_filter" and unit["unitName"] == contract.TITLE))
        if not filters or selected_value == "all" or ignored:
            metrics = {key: value * 2 if key in contract.MEASURES.values() else value for key, value in metrics.items()}
        row = {}
        for field in unit["unitDimensionList"]:
            key = field["fieldId"]
            row[key] = "20261204期" if key == contract.DIMENSIONS["qici"] else "sample" if unit["format"].get("isOpen") == 1 else ""
        if self.failure == "ignored_filter" and payload["publicFilterList"]:
            key = payload["publicFilterList"][0]["fieldId"]
            if key in row: row[key] = "ignored"
        selected = {field["fieldId"]: metrics[field["fieldId"]] for field in unit["unitMeasureList"]}
        row.update(selected)
        titles = [{"paramId": field["fieldId"], "name": field["showName"]} for field in [*unit["unitDimensionList"], *unit["unitMeasureList"]]]
        return {"data": {unit["unitId"]: {"unitId": unit["unitId"], "title": titles, "errorCode": 0,
                                         "data": [] if selected_value == "empty" else [row], "totalData": selected, "hasMore": False}}}


if __name__ == "__main__":
    unittest.main()
