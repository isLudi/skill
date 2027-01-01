"""Offline tests with synthetic configuration, values and write failures only."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.cli import build_parser
from read_dashboard.native_pivot_tabs import pivot_slots
from read_dashboard.commands import qingcheng_conversion_tabs as c

q = c.q
PROD = c.PRODUCTION
SB = c.Scope(q.Target(c.OP, "sandbox", "dashboard_90", "转换沙箱", ()), 900, PROD.upper, PROD.lower,
             "public_filter_relation_91", {role: f"unit_{i}" for i, role in enumerate(c.ROLES, 100)},
             {k: f"public_filter_{i}" for i, k in enumerate(c.FILTERS, 200)}, ("filter_1", "filter_2", "filter_3"),
             "unit_108")
FORMULAS = {key: f"customized_{i}" for i, key in enumerate(c.FORMULA_NAMES, 500)}
ADVISOR = tuple(f"filter_{900+i}" for i in range(4))


def formula_fixture(scope):
    titles = dict(zip(c.SUMS, ("v_lead", "pay_user", "p_pay_user", "pay_sub", "p_pay_sub", "income",
                                "refund", "promit", "p_income", "refund_user"), strict=True))
    titles.update({"694660": "receiving_advisor_period_key", "694589": "advisor_positive_revenue_key",
                   "694588": "advisor_identity_key", c.NEGATIVE: "advisor_negative_income_rows",
                   "9931034303686667": "sc", **c.FORMULA_NAMES})
    titles.update({key: name for key, (name, _) in c.FILTERS.items()})
    catalog = {key: dict(key=key, title=name, data_type=1,
                         org_param_type=4 if key in c.FORMULA_NAMES else 2 if key in c.FILTERS else 1)
               for key, name in titles.items()}
    formulas = {}

    def add(key, expression, deps):
        formulas[key] = c._formula_projection(dict(
            subjectId=c.SUBJECT, columnKey=key, columnName=titles[key], formula=expression, dataType=1,
            dependencyIndicators=[dict(paramId=k, orgParamType=catalog[k]["org_param_type"]) for k in deps]))

    add(c.RECEIVING, "count(DISTINCT ${receiving_advisor_period_key})", ["694660"])
    add(c.BREAK_RATE, "if(sum(${advisor_negative_income_rows})>0,null,ifnull(1.0*count(DISTINCT "
        "${advisor_positive_revenue_key})/nullif(count(DISTINCT ${advisor_identity_key}),0),0))",
        [c.NEGATIVE, "694589", "694588"])
    add(c.MEASURES[12][0], "sum(${income})-sum(${p_income})", [c.SUMS[5], c.SUMS[8]])
    for key, (num, den) in c.RATIOS.items():
        denominator = "${接量人力}" if den == c.RECEIVING else "sum(${" + titles[den] + "})"
        add(key, "ifnull(sum(${" + titles[num] + "})/" + denominator + ",0)", [num, den])
    mapping = {**FORMULAS, str(c.SUBJECT): str(scope.subject)} if scope.sandbox else {}
    return c.remap(formulas, mapping), sorted(c.remap(list(catalog.values()), mapping), key=lambda f: f["key"])


def dimension(key):
    return dict(fieldId=key, fieldType=2, showName=key, sortValue="desc", uniqueKeyWithTimeStamp="old" + key,
                format=dict(dimensionType="row", orgParamType=2, dataType=2, definition=[]))


def relation(scope):
    wrappers = []
    for i, (key, (name, label)) in enumerate(c.FILTERS.items()):
        leaf = scope.leaves[key]
        field = dict(fieldId=key, filterUnitId=leaf, showName=name, fieldType=2,
                     format=dict(orgParamType=2, condition="in", isDisplayFilter=1, multipleFilter=1,
                                 displayFilterName=label,
                                 filterValue=[], dynamicsFilter=False))
        if key == c.PERIOD:
            field["format"].update(filterValue=["p2"], dynamicsFilter=True, dynamicsFilterValue="2")
        param = dict(fieldId=key, modelId=3761, subjectId=scope.subject, unitIdList=list(scope.units.values()),
                     fieldType=2, showName=name, format=dict(orgParamType=2))
        binding = dict(unitConfig=dict(unitDimensionList=[field]), filterUnitParamList=[param],
                       dashboardUnitList=list(reversed(param["unitIdList"])))
        second = deepcopy(binding)
        second["dashboardUnitList"] = second["dashboardUnitList"][i:] + second["dashboardUnitList"][:i]
        second["filterUnitParamList"][0]["unitIdList"].reverse()
        binding["parentUnitId"] = f"public_filter_relation_{i + 1}"
        wrappers.append(dict(unitId=binding["parentUnitId"], unitType="public_filter_relation", relationType="and", unitList=[
            dict(unitId=leaf, unitName=label, format=binding, relationUnit=second)]))
    return dict(unitId=scope.relation, unitType="public_filter_relation", relationType="public", unitList=wrappers)


def board_fixture(scope=PROD):
    target = scope.target
    model = dict(applicationModelId=3761, subjectId=scope.subject, dashboardId=target.dashboard_id, modelType=2)
    units, controls, nodes = {}, {}, {}
    formulas, catalog = formula_fixture(scope)
    mapping = FORMULAS if scope.sandbox else {}
    for index, role in enumerate(c.ROLES):
        uid = scope.units[role]
        name = c.OLD_NAMES[index]
        unit = dict(unitId=uid, unitName=name, modelId=3761, dashboardModel=deepcopy(model),
                    unitType="card" if role == "card" else "u_pivot", unitFilterList=[], style={"index": index})
        unit.update(modelName=c.DATASET_NAMES[0], id=index + 1)
        units[uid] = unit
        if role in c.UPPER:
            measures = [(mapping.get(k, k), name) for k, name in c.MEASURES]
            unit.update(unitDimensionList=[dimension(k) for k in c.ORIGINAL_DIMS[index]],
                        unitMeasureList=[dict(fieldId=k, showName=n, sortValue="asc", style={"k": k},
                                              uniqueKeyWithTimeStamp=k + "-123-abc-1")
                                         for k, n in measures],
                        format=dict(pageSize=500, isTotal=1, isOpen=0, isDownload=1,
                                    fieldMeasureNameSortList=[n for _, n in measures]))
        elif role == "card":
            unit["unitMeasureList"] = [dict(fieldId=mapping.get(k, k), showName=k) for k in c.CARD]
        elif role in c.LOWER:
            unit["unitDimensionList"] = [dimension("694583")]
        for key, (owner, fid, value, visible) in zip(scope.local, c.LOCAL, strict=True):
            if role == owner:
                field = dict(fieldId=fid, filterUnitId=key, fieldType=2, format=dict(
                    condition="in", isDisplayFilter=visible, filterValue=[value] if value else [], dynamicsFilter=False))
                unit["unitFilterList"].append(field)
                controls[key] = dict(unitId=key, unitType="filter", unitDimensionList=[deepcopy(field)],
                                     dashboardModel={"dashboardId": target.dashboard_id})
        if role == "advisor":
            for i, key in enumerate(ADVISOR if scope.sandbox else (f"filter_{800+j}" for j in range(4))):
                field = dict(fieldId=str(i), filterUnitId=key)
                unit["unitFilterList"].append(field)
                controls[key] = dict(unitId=key, unitType="filter", unitDimensionList=[deepcopy(field)],
                                     dashboardModel={"dashboardId": target.dashboard_id})
        for field in unit["unitFilterList"]:
            control = controls[field["filterUnitId"]]
            control["unitDimensionList"][0].pop("filterUnitId")
            control["dashboardModel"].update(applicationModelId=1, modelType=1)
            control.update(modelId=1, unitName=field["fieldId"], clientType=1)
        settings = dict(unitId=uid, componentType=unit["unitType"], componentName=name, isShowComponentName=False,
                        pageSize=500, isTotal=1, isOpen=0, showDownloadBtn=True,
                        filterConfigList=deepcopy(unit["unitFilterList"]))
        nodes[role] = dict(id="node_" + role, componentName="IndicatorCard" if role == "card" else "PivotTable",
                           props=dict(settings=settings, style=dict(color=index)))
    units[scope.relation] = relation(scope)
    nodes["relation"] = dict(id="node_relation", props=dict(settings={"unitId": scope.relation}))
    nodes["card"]["id"] = c.CARD_NODE
    pic = scope.material
    units[pic] = dict(unitId=pic, unitType="u_material", unitName="标题图", format=dict(materialId=19))
    nodes["image"] = dict(id=c.MATERIAL_NODE, props=dict(settings={"unitId": pic, "componentType": "u_material"}))
    for role, (_, nid) in zip(c.UPPER + c.LOWER, c.PROD_SLOTS, strict=True):
        nodes[role]["id"] = nid

    def tabs(ident, roles, labels):
        slots = pivot_slots([nodes[r] for r in roles], labels, c.KEYS[:len(roles)], height=7)
        for i, slot in enumerate(slots):
            j = (c.UPPER + c.LOWER).index(roles[i])
            slot["children"]["id"] = c.PROD_SLOTS[j][0]
            if i < 2:
                slot["children"]["name"] = ("slot_j44l", "slot_7bpy")[i]
        return dict(id=ident, componentName="SingleTabs", title="", isLocked=False, hidden=False,
                    props=dict(list=slots, componentName="", tabPosition="left", hideTab=False,
                               componentOtherConfig={"componentPaddingType": "wide"}, contentMargin={"margin": 16}))

    children = [nodes["relation"], nodes["card"], tabs(scope.upper, c.UPPER, c.OLD_LABELS),
                tabs(scope.lower, c.LOWER, ["小组", "顾问"])]
    children.append(nodes["image"])
    root = dict(id="node_root", children=children, componentName="RootContentNew",
                props=dict(layout=[dict(i=".$" + scope.upper, x=0, y=22, w=20, h=39)], layoutMode="magnetic"))
    schema = dict(componentsTree=[dict(componentName="Page", children=[root])],
                  componentsMap=[dict(componentName=name, exportName=name, version="1", package="taitan-components-pc")
                                 for name in ("SingleTabs", "PivotTable")])
    config = dict(dashboardId=target.dashboard_id, dashboardName=target.dashboard_name, ownerList=["lvshuai01"],
                  haveEditPermission=True, dashboardHtmlJson=json.dumps(schema), htmlId="html_1", **c.layout_lists(schema))
    board = q.Snapshot("draft", config, schema, units, {"domain": "qingcheng"}, {scope.subject: 3761},
                       {scope.subject: catalog}, formulas)
    return board, controls


def change_schema(board):
    board.config.update(dashboardHtmlJson=json.dumps(board.schema), **c.layout_lists(board.schema))


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.board, self.controls = board_fixture()

    def test_projection(self):
        before = deepcopy(self.board)
        after = c.project(self.board, PROD, self.controls)
        self.assertEqual(self.board, before)
        upper = c.find_component_node(after.schema, PROD.upper)
        self.assertEqual(upper["props"]["componentName"], "渠道")
        self.assertEqual(upper["title"], "")
        tabs = upper["props"]["list"]
        self.assertEqual([t["label"] for t in tabs], ["整体", "年级", "小组", "地区"])
        self.assertEqual([t["key"] for t in tabs], ["e8at", "758s", "h15o", "hol0"])
        keys = set()
        for i, (tab, name, second, label) in enumerate(zip(
            tabs, ["渠道-整体", "渠道-年级", "渠道-主管", "地区"],
            ["694582", "694576", "694583", "714366"], ["部门", "年级", "小组", "省份"], strict=True,
        )):
            settings = c.slot_settings(tab)
            uid = settings["unitId"]
            unit = after.units[uid]
            self.assertEqual(settings["componentName"], name)
            self.assertFalse(settings["isShowComponentName"])
            self.assertEqual(unit["unitName"], name)
            self.assertEqual(unit["unitFilterList"], [])
            self.assertEqual(settings["filterConfigList"], [])
            self.assertEqual(unit["format"]["isOpen"], 0)
            self.assertEqual(settings["isOpen"], 0)
            self.assertEqual(unit["style"], before.units[uid]["style"])
            self.assertEqual([m["fieldId"] for m in unit["unitMeasureList"]],
                             [m["fieldId"] for m in before.units[uid]["unitMeasureList"]])
            self.assertEqual([(m["fieldId"], m["sortValue"]) for m in unit["unitMeasureList"] if "sortValue" in m],
                             [("9931034303686656", "desc")])
            first, last = unit["unitDimensionList"]
            self.assertEqual((first["fieldId"], first["showName"]), ("717733", "渠道大类"))
            self.assertEqual(first.get("sortValue"), None if i == 1 else "asc")
            self.assertEqual((last["fieldId"], last["showName"]), (second, label))
            self.assertNotIn("sortValue", last)
            keys.update(f["uniqueKeyWithTimeStamp"] for f in (first, last))
        self.assertEqual(len(keys), 8)
        for node in (PROD.lower, "node_ocmoqwto591", "node_ocmoqwto59p"):
            self.assertEqual(c.find_component_node(before.schema, node), c.find_component_node(after.schema, node))
        for role in ("card", "leader", "advisor"):
            self.assertEqual(after.units[PROD.units[role]], before.units[PROD.units[role]])
        self.assertEqual(len(after.config["saveUnitList"]), 9)
        self.assertEqual(len(after.config["allUnitList"]), 13)
        for key in (*PROD.local, PROD.units["private"], "node_ocmy19emhs2", "node_ocmy19emhs3"):
            self.assertNotIn(key, json.dumps(after.config))
        self.assertEqual(c.project(before, PROD, self.controls), after)

    def test_no_invented_isopen(self):
        node = c.find_component_node(self.board.schema, PROD.upper)
        del c.slot_settings(node["props"]["list"][0])["isOpen"]
        change_schema(self.board)
        after = c.project(self.board, PROD, self.controls)
        tab = c.find_component_node(after.schema, PROD.upper)["props"]["list"][0]
        self.assertNotIn("isOpen", c.slot_settings(tab))

    def test_all_arrays_keep_independent_order(self):
        before = c.relation_arrays(self.board.units[PROD.relation], PROD)
        after = c.project(self.board, PROD, self.controls)
        arrays = c.relation_arrays(after.units[PROD.relation], PROD, detached=True)
        self.assertEqual(len(arrays), 28)
        for raw, projected in zip(before, arrays, strict=True):
            self.assertEqual(projected, [k for k in raw if k != "unit_4224950031207706635"])
            self.assertEqual(len(projected), 7)

    def test_bad_arrays_and_binding(self):
        for mutation in ("duplicate", "missing", "model", "subject", "field", "default"):
            with self.subTest(mutation=mutation):
                rel = relation(PROD)
                leaf = rel["unitList"][0]["unitList"][0]["relationUnit"]
                param = leaf["filterUnitParamList"][0]
                if mutation == "duplicate":
                    param["unitIdList"][0] = param["unitIdList"][1]
                elif mutation == "missing":
                    leaf["dashboardUnitList"].pop()
                elif mutation == "default":
                    leaf["unitConfig"]["unitDimensionList"][0]["format"]["dynamicsFilterValue"] = "1"
                else:
                    param[{"model": "modelId", "subject": "subjectId", "field": "fieldId"}[mutation]] = 0
                with self.assertRaises(UsageError):
                    c.detach_relation(rel, PROD)

    def test_templates_only_from_rows(self):
        unit = self.board.units[PROD.units["app"]]
        unit["unitDimensionList"][0].update(filterUnitId="filter_wrong", filterValue=["APP"])
        unit["unitDimensionList"][0]["format"].update(filterValue=["APP"], isDisplayFilter=0,
                                                       defaultFilterValue=["APP"], dynamicsFilter=True)
        after = c.project(self.board, PROD, self.controls)
        for role in c.UPPER[:4]:
            self.assertNotIn("APP", json.dumps(after.units[PROD.units[role]]["unitDimensionList"]))
        unit["unitDimensionList"].pop(0)
        self.board.units[PROD.units["private"]]["unitDimensionList"].pop(0)
        with self.assertRaises(UsageError):
            c.dimension_templates(self.board, PROD)

    def test_wrong_identity(self):
        for field, value in (("dashboardId", "dashboard_9"), ("dashboardName", "错误"), ("ownerList", ["x"]),
                             ("haveEditPermission", False)):
            with self.subTest(field=field):
                board = deepcopy(self.board)
                board.config[field] = value
                with self.assertRaises(UsageError):
                    c.check_board(board, PROD, self.controls)
        self.board.profile["domain"] = "market_consultant"
        with self.assertRaises(UsageError):
            c.check_board(self.board, PROD, self.controls)

    def test_wrong_model_and_subject(self):
        for field in ("subjectId", "applicationModelId", "modelType", "dashboardId"):
            with self.subTest(field=field):
                board = deepcopy(self.board)
                board.units[PROD.units["card"]]["dashboardModel"][field] = 1
                with self.assertRaises(UsageError):
                    c.project(board, PROD, self.controls)

    def test_release_subject_remap_does_not_relax_draft_identity(self):
        board = deepcopy(self.board)
        board.version = c.BASE_VERSION
        board.subjects = {777: c.MODEL}
        for uid in PROD.units.values():
            board.units[uid]["dashboardModel"]["subjectId"] = 777
        for wrapper in board.units[PROD.relation]["unitList"]:
            leaf = wrapper["unitList"][0]
            for side in ("format", "relationUnit"):
                leaf[side]["filterUnitParamList"][0]["subjectId"] = 777
        c.check_board(board, PROD, self.controls)
        board.version = "draft"
        with self.assertRaises(UsageError):
            c.check_board(board, PROD, self.controls)

    def test_bad_tab_and_protected_unit(self):
        for fault in ("key", "slot", "metric", "local", "layout", "card"):
            with self.subTest(fault=fault):
                board = deepcopy(self.board)
                tab = c.find_component_node(board.schema, PROD.upper)["props"]["list"][1]
                if fault == "key":
                    tab["key"] = "e8at"
                elif fault == "slot":
                    tab["children"]["id"] = "node_other"
                elif fault == "metric":
                    board.units[PROD.units["group"]]["unitMeasureList"].pop()
                elif fault == "local":
                    c.slot_settings(tab)["filterConfigList"].append({"filterUnitId": PROD.local[0]})
                elif fault == "card":
                    board.units[PROD.units["card"]]["unitMeasureList"].reverse()
                else:
                    c.find_layout_item(board.schema, PROD.upper)["h"] = 40
                change_schema(board)
                with self.assertRaises(UsageError):
                    c.project(board, PROD, self.controls)

    def test_private_ui_options_only(self):
        tab = c.find_component_node(self.board.schema, PROD.upper)["props"]["list"][-1]
        visual = c.slot_settings(tab)["filterConfigList"][1]
        visual["format"].pop("condition")
        visual["options"] = [{"value": "私域"}]
        change_schema(self.board)
        c.project(self.board, PROD, self.controls)
        visual["format"]["filterValue"] = ["APP"]
        with self.assertRaises(UsageError):
            c.project(self.board, PROD, self.controls)


class OfflineTransaction:
    """Model the independent unit, relation and layout stores, including lost responses."""

    def __init__(self, test, *, fail=0, committed=True, third=False, automatic=False):
        self.before, self.controls = board_fixture(SB)
        self.after = c.project(self.before, SB, self.controls)
        self.live = deepcopy(self.before)
        self.fail, self.committed, self.third, self.automatic = fail, committed, third, automatic
        self.calls = []
        self.reads = 0
        self.opens = 0
        self.journal = Path(test.temp) / "journal.json"
        self.receipt = dict(writes=[], attempted=[], recovery="not_needed", ok=False,
                            pre_profile_sha256=self.fingerprints(self.before)["profile_sha256"])
        self.remaining = {k: self.controls[k] for k in ADVISOR}
        self.plan = dict(expected=c.state(self.after, self.remaining), values={"periods": {}},
                         expected_semantic_sha256="semantic")
        q.mark(self.journal, self.receipt)
        for obj, name, effect in (
            (q, "equal_formula", lambda *a: None),
            (q, "checked_config", self.config), (q, "fetch_edit_unit_detail", self.detail),
            (c, "_write_unit_detail", self.write), (c, "_write_filter_detail", self.write),
            (c, "_write_dashboard_schema", self.layout), (c, "reopen", self.reopen),
            (c, "read_board", self.read_board), (c, "query", lambda *a: ([{c.CHANNEL: "APP"}], {})),
            (c, "baseline_values", lambda *a: self.plan["values"]), (c, "verify_values", self.verify_values),
            (q, "fingerprints", self.fingerprints),
            (q, "semantic_sha256", lambda b: "semantic"), (c, "version_guard", lambda *a: None),
        ):
            test.context.enter_context(patch.object(obj, name, side_effect=effect))

    @staticmethod
    def fingerprints(board):
        return {"profile_sha256": c.sha([board.schema, board.units, board.formulas, board.catalogs])}

    def verify_values(self, page, board, scope, before):
        if self.opens != 1 or board.units[scope.units["app"]]["unitFilterList"]:
            raise AssertionError("Region values must be read after reopening the unfiltered pivot.")
        rows = [{c.CHANNEL: "APP"}, {c.CHANNEL: "B"}]
        return {"non_app_rows": c.check_region(rows, ["APP", "B"])}

    def config(self, *args):
        self.reads += 1
        return deepcopy(self.live.config)

    def detail(self, page, uid, *args):
        return deepcopy((self.live.units | self.controls)[uid])

    def write(self, page, dashboard, unit, writes):
        uid = unit["unitId"]
        self.call(uid, lambda: self.live.units.update({uid: deepcopy(unit)}))

    def layout(self, page, dashboard, name, schema, writes, **kwargs):
        def commit():
            self.live.schema = deepcopy(schema)
            change_schema(self.live)
            if schema == self.before.schema and self.automatic:
                self.live.units[SB.relation] = deepcopy(self.before.units[SB.relation])
        self.call("layout", commit)

    def call(self, key, commit):
        if self.reads < 2:
            raise AssertionError("Missing double-read")
        self.reads = 0
        self.calls.append(key)
        self.receipt["writes"].append({"target": key})
        if len(self.calls) == self.fail:
            if self.committed:
                commit()
            if self.third:
                self.live.units[SB.units["card"]]["unitName"] = "concurrent change"
            raise TimeoutError("lost response")
        commit()

    def reopen(self, *args):
        self.opens += 1

    def read_board(self, *args, detached=False):
        live = deepcopy(self.live)
        if detached:
            del live.units[SB.units["private"]]
        return live, self.remaining if detached else self.controls

    def run(self):
        c.apply(None, None, SB, None, self.plan, self.before, self.after, self.controls, self.receipt, self.journal)


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.context = ExitStack()
        self.addCleanup(self.context.close)
        self.temp = self.context.enter_context(tempfile.TemporaryDirectory())
        self.order = [*(SB.units[r] for r in c.UPPER[:4]), SB.relation, "layout"]

    def test_sandbox_roundtrip(self):
        txn = OfflineTransaction(self)
        txn.run()
        self.assertEqual(txn.calls, self.order + self.order[::-1])
        self.assertEqual(txn.opens, 2)
        self.assertTrue(txn.receipt["drift_rejected_without_write"])
        self.assertTrue(txn.receipt["ok"])
        self.assertEqual(txn.receipt["status"], "sandbox_verified_restored")
        self.assertEqual(txn.receipt["restored_profile_sha256"], txn.receipt["pre_profile_sha256"])
        self.assertEqual(txn.receipt["values"]["non_app_rows"], 1)
        self.assertEqual(txn.receipt["restored_app_rows"], 1)
        self.assertEqual(txn.live, txn.before)

    def test_restored_profile_hash_mismatch_stops_verification(self):
        txn = OfflineTransaction(self)
        txn.receipt["pre_profile_sha256"] = "wrong"
        with self.assertRaises(UsageError):
            txn.run()
        self.assertFalse(txn.receipt["ok"])
        self.assertEqual(txn.receipt["status"], "recovery_stopped")
        self.assertEqual(txn.receipt["error"], "Full restoration differs from the original profile.")

    def test_drift_rejected_before_write(self):
        txn = OfflineTransaction(self)
        txn.live.units[SB.units["leader"]]["style"] = "changed"
        with self.assertRaises(c.Drift):
            txn.run()
        self.assertEqual(txn.calls, [])

    def test_layout_reconciles_relation(self):
        txn = OfflineTransaction(self, automatic=True)
        txn.run()
        self.assertEqual(txn.calls, self.order + ["layout"] + self.order[:4][::-1])
        self.assertEqual(txn.live, txn.before)
        self.assertTrue(txn.receipt["relation_restored_by_layout"])

    def test_third_state_stops_immediately(self):
        txn = OfflineTransaction(self, fail=4, third=True)
        with self.assertRaises(c.Drift):
            txn.run()
        self.assertEqual(txn.calls, self.order[:4])
        self.assertEqual(txn.receipt["status"], "recovery_stopped")

    def test_recovery_write_failure_stops(self):
        txn = OfflineTransaction(self, fail=8)
        with self.assertRaises(TimeoutError):
            txn.run()
        self.assertEqual(txn.calls, self.order + ["layout", SB.relation])
        self.assertEqual(txn.receipt["recovery"], "unverified")
        self.assertEqual(txn.receipt["error"], "TimeoutError")

    def test_readback_drift_after_saving(self):
        txn = OfflineTransaction(self)
        txn.plan["expected"] = {}
        txn.run()
        self.assertEqual(txn.calls, self.order + self.order[::-1])
        self.assertFalse(txn.receipt["ok"])
        self.assertEqual(txn.receipt["error"], "Projected draft, protected units or local controls differ.")
        self.assertGreater(txn.receipt["failed_line"], 0)
        self.assertEqual(txn.live, txn.before)

    def test_duplicate_attempt(self):
        txn = OfflineTransaction(self)
        with self.assertRaises(UsageError):
            q.mark(txn.journal, txn.receipt)


def failure_test(index, committed):
    def run(self):
        txn = OfflineTransaction(self, fail=index, committed=committed)
        txn.run()
        self.assertEqual(txn.calls, self.order[:index] + self.order[:index if committed else index - 1][::-1])
        self.assertFalse(txn.receipt["ok"])
        self.assertEqual(txn.receipt["recovery"], "restored")
        self.assertEqual(txn.live, txn.before)
    return run


for step in range(1, 7):
    for applied in (True, False):
        setattr(TransactionTests, f"test_step_{step}_committed_{applied}", failure_test(step, applied))


class ValuesTests(unittest.TestCase):
    def test_all_filter_scenarios_and_reset(self):
        board, controls = board_fixture(SB)
        projected = c.project(board, SB, controls)
        # A sparse channel/province cross makes one empty intersection observable.
        rows = [
            {c.PERIOD: "p2", c.CHANNEL: "APP", c.PROVINCE: "X"},
            {c.PERIOD: "p2", c.CHANNEL: "B", c.PROVINCE: "Y"},
            {c.PERIOD: "p2", c.CHANNEL: "B", c.PROVINCE: "Z"},
            {c.PERIOD: "p1", c.CHANNEL: "APP", c.PROVINCE: "Y"},
            {c.PERIOD: "p1", c.CHANNEL: "B", c.PROVINCE: "X"},
        ]
        for index, row in enumerate(rows):
            row.update({key: str(index) for key in c.FILTERS if key not in row})
        calls = []

        def options(page, board, scope, key):
            return list(dict.fromkeys(row[key] for row in rows))

        def query(page, board, scope, role, selected):
            calls.append((role, selected))
            matches = [row for row in rows if all(row[key] in values for key, values in selected.items())]
            if role == "app" and board is not projected:
                matches = [row for row in matches if row[c.CHANNEL] == "APP"]
            keys = [key for key, _ in c.MEASURES] + [c.REFUND_SHARE]
            output = [{**row, **{k: Decimal(1) for k in keys}} for row in matches]
            totals = {k: Decimal(len(output)) for k in keys}
            return output, totals

        with patch.object(c, "query", side_effect=query), patch.object(c, "option_values", side_effect=options):
            base = c.baseline_values(None, board, SB)
            self.assertEqual(set(base["periods"]), {"p1", "p2"})
            result = c.verify_values(None, projected, SB, base)
            self.assertEqual(result["non_app_rows"], 2)
            self.assertEqual(result["single"].keys(), c.FILTERS.keys())
            self.assertEqual(result["multi"].keys(), c.FILTERS.keys())
            self.assertTrue(result["reset"])
            self.assertTrue(all(x["rows"] == 0 for x in result["empty"].values()))
            self.assertEqual(result["selected_values"][c.CHANNEL][0], "B")
            self.assertTrue(all(any(role == target and key in selection for role, selection in calls)
                                for target in c.UPPER[:4] for key in c.FILTERS))
            with self.assertRaises(UsageError):
                c.verify_values(None, board, SB, base)

    def test_precision_and_sum(self):
        rows = [{k: Decimal("0.10") for k in c.SUMS}, {k: Decimal("0.20") for k in c.SUMS}]
        total = {k: Decimal("0.30") for k in c.SUMS}
        c.check_sums(rows, total)
        total[c.SUMS[5]] = Decimal("0.3000000002")  # IEEE-754 double summation noise observed live
        c.check_sums(rows, total)
        total[c.SUMS[5]] = Decimal("0.3000001")
        with self.assertRaises(UsageError):
            c.check_sums(rows, total)
        total[c.SUMS[5]] = Decimal("0.30")
        total[c.SUMS[0]] = Decimal("0.3000000002")  # integer count stays exact
        with self.assertRaises(UsageError):
            c.check_sums(rows, total)

    def test_native_card_list_shape_and_float_digest(self):
        board, _ = board_fixture(SB)
        uid = SB.units["card"]
        unit = board.units[uid]
        card_items = [
            {"paramId": f["fieldId"], "name": f["showName"], "value": "197053.87000000002" if f["fieldId"] == c.SUMS[6] else "0",
             "measure": {"paramId": f["fieldId"], "name": f["showName"]}}
            for f in unit["unitMeasureList"]
        ]
        response = {"data": {uid: {"unitId": uid, "data": card_items}}}
        with patch.object(q, "post_json", return_value=response):
            rows, totals = c.query(None, board, SB, "card", {c.PERIOD: ["20261225期"]})
        self.assertEqual(len(rows), 1)
        self.assertEqual(totals[c.SUMS[6]], Decimal("197053.87000000002"))
        empty_resp = {"data": {uid: {"unitId": uid, "data": []}}}
        with patch.object(q, "post_json", return_value=empty_resp):
            rows_e, totals_e = c.query(None, board, SB, "card", {c.PERIOD: ["20261225期"]})
        self.assertEqual((rows_e, totals_e), ([], {}))
        empty_no_value_items = [
            {"paramId": f["fieldId"], "name": f["showName"], "measure": {"paramId": f["fieldId"]}}
            for f in unit["unitMeasureList"]
        ]
        empty_no_value_resp = {"data": {uid: {"unitId": uid, "data": empty_no_value_items}}}
        with patch.object(q, "post_json", return_value=empty_no_value_resp):
            rows_nv, totals_nv = c.query(None, board, SB, "card", {c.PERIOD: ["20261225期"]})
        self.assertEqual((rows_nv, totals_nv), ([], {}))
        s1 = c.summary([], {c.SUMS[6]: Decimal("197053.87000000002"), c.LEADS: Decimal("10")})
        s2 = c.summary([], {c.SUMS[6]: Decimal("197053.87"), c.LEADS: Decimal("10")})
        s3 = c.summary([], {c.SUMS[6]: Decimal("197053.88"), c.LEADS: Decimal("10")})
        self.assertEqual(s1["total_sha256"], s2["total_sha256"])
        self.assertNotEqual(s1["total_sha256"], s3["total_sha256"])

    def test_ifnull_and_negative_income(self):
        self.assertEqual(c.ifnull_ratio(Decimal(5), Decimal(0)), 0)
        self.assertEqual(c.ifnull_ratio(None, Decimal(7)), 0)
        c.check_break_rate(None, Decimal("1"))
        c.check_break_rate(Decimal(0), Decimal(0), Decimal(0), Decimal(0))
        c.check_break_rate(Decimal("0.5"), Decimal(0), Decimal(2), Decimal(4))
        for rate, negative in ((Decimal(0), 1), (None, 0), (Decimal(2), 0), (Decimal("-0.1"), None)):
            with self.assertRaises(UsageError):
                c.check_break_rate(rate, negative)

    def test_null_total_follows_negative_income_group(self):
        rows = [{k: Decimal(1) for k in c.SUMS} for _ in range(2)]
        rows[0].update({c.BREAK_RATE: None, c.NEGATIVE: Decimal(1)})
        rows[1].update({c.BREAK_RATE: Decimal("0.5"), c.NEGATIVE: Decimal(0)})
        total = {k: Decimal(2) for k in c.SUMS}
        total.update({c.BREAK_RATE: None, c.NEGATIVE: Decimal(1)})
        c.check_sums(rows, total)
        with self.assertRaises(UsageError):
            c.check_sums(rows, {**total, c.BREAK_RATE: Decimal(0)})
        with self.assertRaises(UsageError):
            c.check_sums(rows, {**total, c.NEGATIVE: Decimal(0)})

    def test_formula_and_card_closure(self):
        row = {k: Decimal(10) for k in c.SUMS}
        row.update({key: Decimal(1) for key in c.RATIOS})
        row.update({c.MEASURES[12][0]: Decimal(0), c.BREAK_RATE: None, c.NEGATIVE: Decimal(1),
                    c.RECEIVING: Decimal(10), "9931034303686667": Decimal(10)})
        c.check_computed(row)
        c.compare_card({k: row[k] for k in c.CARD}, row, PROD)
        for key in c.RATIOS:
            with self.subTest(key=key), self.assertRaises(UsageError):
                c.check_computed({**row, key: Decimal(2)})
        with self.assertRaises(UsageError):
            c.compare_card({**row, c.REFUND_SHARE: Decimal(0)}, row, PROD)

    def test_app_leak_and_stale_region(self):
        rows = [{c.CHANNEL: "APP"}, {c.CHANNEL: "B"}]
        self.assertEqual(c.app_only(rows[:1]), 1)
        self.assertEqual(c.check_region(rows, ["APP", "B"]), 1)
        for test in (lambda: c.app_only(rows), lambda: c.check_region(rows[:1], ["APP", "B"]),
                     lambda: c.check_region(rows, ["APP", "B", "C"])):
            with self.assertRaises(UsageError):
                test()

    def test_missing_or_truncated_read(self):
        for changes in ({"hasMore": True}, {"hasMore": None}, {"error": "failed"},
                        {"errorCode": 4}, {"unitId": "other"}):
            with self.subTest(changes=changes), self.assertRaises(UsageError):
                c.complete_value({"data": {"u": {"unitId": "u", "hasMore": False, **changes}}}, "u")

    def test_empty_cross_falls_back_to_other_global_fields(self):
        choices = {k: ["a"] for k in c.FILTERS}
        region = [{c.CHANNEL: "APP", c.PROVINCE: "X"}, {c.CHANNEL: "B", c.PROVINCE: "X"}]
        with patch.object(c, "query", return_value=([], {})):
            result = c.empty_selection(None, None, SB, {c.PERIOD: ["p"]}, ["APP", "B"], region, choices)
            self.assertEqual(set(result), {c.PERIOD, "694575", "694576"})

    def test_native_value_request(self):
        board, leaves = board_fixture(SB)
        uid = SB.units["app"]
        unit = board.units[uid]
        columns = unit["unitDimensionList"] + unit["unitMeasureList"]
        row = {k: "0.10" for k in c.SUMS}
        row.update({FORMULAS[key]: "1" for key in c.RATIOS if key != c.REFUND_SHARE})
        row.update({FORMULAS[c.BREAK_RATE]: "0.5", FORMULAS[c.MEASURES[12][0]]: "0",
                    FORMULAS[c.RECEIVING]: "0.10", "9931034303686667": "0.10"})
        row.update({c.CHANNEL: "APP", "694576": "A", c.PROVINCE: "X"})
        value = dict(unitId=uid, hasMore=False, title=[dict(paramId=f["fieldId"], name=f["showName"]) for f in columns],
                     totalData=row, data=[row])
        with patch.object(q, "post_json", return_value={"data": {uid: value}}) as post:
            rows, totals = c.query(None, board, SB, "app", {c.PERIOD: ["p2"]})
            self.assertEqual(totals[c.LEADS], Decimal("0.10"))
            self.assertEqual(totals[c.RECEIVING], Decimal("0.10"))
            self.assertEqual(totals[c.BREAK_RATE], Decimal("0.5"))
            payload = post.call_args.args[2]
            self.assertEqual(payload["publicFilterList"][0]["filterUnitId"], SB.leaves[c.PERIOD])
            self.assertEqual(payload["filterList"], [c.native_filter(c.CHANNEL, SB.local[0], ["APP"])])
            self.assertEqual(c.app_only(rows), 1)
            value["data"] = [row, row]
            with self.assertRaises(UsageError):
                c.query(None, board, SB, "app", {})
            value["data"] = [row]
            value["title"][0]["name"] = "old"
            with self.assertRaises(UsageError):
                c.query(None, board, SB, "app", {})

    def test_collapsed_second_dim_filter_and_zero_lead_skip(self):
        board, controls = board_fixture(SB)
        projected = c.project(board, SB, controls)
        uid_app = SB.units["app"]
        unit_app = projected.units[uid_app]
        cols_app = unit_app["unitDimensionList"] + unit_app["unitMeasureList"]
        row_app = {k: "1" for k in c.SUMS}
        row_app.update({FORMULAS[key]: "1" for key in c.RATIOS if key != c.REFUND_SHARE})
        row_app.update({FORMULAS[c.BREAK_RATE]: "0.5", FORMULAS[c.MEASURES[12][0]]: "0",
                        FORMULAS[c.RECEIVING]: "1", "9931034303686667": "1",
                        c.CHANNEL: "B", c.PROVINCE: ""})
        val_app = dict(unitId=uid_app, hasMore=False,
                       title=[dict(paramId=f["fieldId"], name=f["showName"]) for f in cols_app],
                       totalData=row_app, data=[row_app])
        with patch.object(q, "post_json", return_value={"data": {uid_app: val_app}}):
            # isOpen=0 allows "" in collapsed 2nd dim (province) when filtering by province
            rows, _ = c.query(None, projected, SB, "app", {c.PERIOD: ["p2"], c.CHANNEL: ["B"], c.PROVINCE: ["Y"]})
            self.assertEqual(len(rows), 1)
            # Still enforces 1st dim (channel)
            with self.assertRaises(UsageError):
                c.query(None, projected, SB, "app", {c.PERIOD: ["p2"], c.CHANNEL: ["APP"]})
            # isOpen=1 enforces both dims
            unit_app["format"]["isOpen"] = 1
            with self.assertRaises(UsageError):
                c.query(None, projected, SB, "app", {c.PERIOD: ["p2"], c.CHANNEL: ["B"], c.PROVINCE: ["Y"]})
            unit_app["format"]["isOpen"] = 0

        # verify_values with collapsed region (province="") and zero-lead filter candidate
        rows_data = [
            {c.PERIOD: "p2", c.CHANNEL: "ZERO", c.PROVINCE: "X", c.LEADS: Decimal(0)},
            {c.PERIOD: "p2", c.CHANNEL: "APP", c.PROVINCE: "X", c.LEADS: Decimal(1)},
            {c.PERIOD: "p2", c.CHANNEL: "B", c.PROVINCE: "Y", c.LEADS: Decimal(2)},
            {c.PERIOD: "p2", c.CHANNEL: "B", c.PROVINCE: "Z", c.LEADS: Decimal(3)},
            {c.PERIOD: "p1", c.CHANNEL: "APP", c.PROVINCE: "Y", c.LEADS: Decimal(1)},
            {c.PERIOD: "p1", c.CHANNEL: "B", c.PROVINCE: "X", c.LEADS: Decimal(1)},
        ]
        for idx, r in enumerate(rows_data):
            r.update({key: str(idx) for key in c.FILTERS if key not in r})
        all_provinces = ["X", "Y", "Z", "EMPTY_P"]

        def options(page, bd, scope, key):
            if key == c.PROVINCE:
                return all_provinces
            return list(dict.fromkeys(r[key] for r in rows_data))

        def mock_query(page, bd, scope, role, selected):
            matches = [r for r in rows_data if all(r[k] in vs for k, vs in selected.items())]
            if role == "app" and bd is not projected:
                matches = [r for r in matches if r[c.CHANNEL] == "APP"]
            keys = [k for k, _ in c.MEASURES] + [c.REFUND_SHARE]
            if not matches:
                return [], {}
            if role == "app" and bd is projected:
                by_ch = {}
                for r in matches:
                    by_ch[r[c.CHANNEL]] = by_ch.get(r[c.CHANNEL], Decimal(0)) + r[c.LEADS]
                out = [{c.CHANNEL: ch, c.PROVINCE: "", **{k: Decimal(1) for k in keys}, c.LEADS: ld}
                       for ch, ld in by_ch.items()]
                tot = {k: Decimal(len(matches)) for k in keys}
                tot[c.LEADS] = sum(r[c.LEADS] for r in matches)
                return out, tot
            out = [{**r, **{k: Decimal(1) for k in keys}, c.LEADS: r[c.LEADS]} for r in matches]
            tot = {k: Decimal(len(out)) for k in keys}
            tot[c.LEADS] = sum(r[c.LEADS] for r in matches)
            return out, tot

        with patch.object(c, "query", side_effect=mock_query), patch.object(c, "option_values", side_effect=options):
            base = c.baseline_values(None, board, SB)
            res = c.verify_values(None, projected, SB, base)
            self.assertEqual(res["selected_values"][c.CHANNEL][0], "B")
            self.assertEqual(res["combination"][c.CHANNEL], ["B"])
            self.assertTrue(res["reset"])

    def test_close_error_message_is_receipt_safe(self):
        import io
        from contextlib import redirect_stderr
        buf = io.StringIO()
        with redirect_stderr(buf), self.assertRaises(UsageError) as ctx:
            c.close(Decimal("12.345"), Decimal("1.234"), label="app 综合单效 none False")
        self.assertIn("[close-mismatch]", buf.getvalue())
        self.assertIn("12.345", buf.getvalue())
        details = c.error_details(ctx.exception)
        self.assertIn("综合单效", details["error"])
        self.assertNotIn("12.345", details["error"])


class OfflineBootstrap:
    """Emulate independent UI allocations, unit storage, formula catalog and layout saves."""

    def __init__(self, test):
        self.test = test
        self.source, self.controls = board_fixture()
        self.sandbox, self.cloned_controls = board_fixture(SB)
        self.expected = deepcopy(self.sandbox)
        self.sandbox.units.clear()
        self.sandbox.formulas.clear()
        self.cloned_controls.clear()
        self.sandbox.catalogs[SB.subject] = [f for f in self.sandbox.catalogs[SB.subject]
                                            if f["key"] not in FORMULAS.values()]
        self.grid = self.sandbox.schema["componentsTree"][0]["children"][0]
        self.grid["children"] = []
        change_schema(self.sandbox)
        self.ui, self.api, self.formulas, self.saved = [], [], [], []
        self.pending_ids = iter([*SB.local, *ADVISOR, *(SB.units[r] for r in c.ROLES[1:]), SB.material])
        self.context = ExitStack()
        test.addCleanup(self.context.close)
        self.root = Path(self.context.enter_context(tempfile.TemporaryDirectory()))
        self.args = SimpleNamespace(expected_dashboard_name=SB.target.dashboard_name, output=self.root / "proof.json",
                                    dashboard_id=SB.target.dashboard_id, bootstrap_receipt=self.root / "proof.json")
        adapter = self.context.enter_context(patch.object(c, "TaitanDashboardBuildV1Adapter"))
        self.shell = adapter.return_value.ensure_dashboard_shell
        self.shell.return_value = {"resource": {"dashboard_id": SB.target.dashboard_id}}
        for obj, method, effect in (
            (c, "check_folder", lambda *a: None), (c, "reopen", lambda *a: None),
            (q, "dashboard_write_lock", lambda *a: c.nullcontext()),
            (q, "checked_config", lambda page, target, version: self.board(target).config),
            (q, "capture", lambda page, target, *a: self.board(target)),
            (q, "post_json", lambda *a: {"data": []}),
            (q, "fetch_edit_unit_detail", self.detail),
            (q, "fetch_dataset_fields", self.fields), (q, "equal_formula", lambda *a: None),
            (q, "active_version", lambda *a: dict(version=c.BASE_VERSION, schema_sha256=c.BASE_SCHEMA)),
            (q, "fingerprints", lambda board: {"profile_sha256": c.sha(board.schema)}),
            (c, "baseline_values", lambda *a: {"checked": True}),
            (c, "fetch_dashboard_menu", lambda page: []),
            (c, "menu_folder_snapshot", lambda *a, **kw: {"dashboards": []}),
            (c, "_automate_dashboard_component_creation", self.create),
            (c, "_write_formula", self.write_formula), (c, "_formula_item", self.read_formula),
            (c, "_recorded_post", self.allocate), (c, "_write_unit_detail", self.save_detail),
            (c, "_write_filter_detail", self.save_detail), (c, "_write_dashboard_schema", self.save_layout),
        ):
            self.context.enter_context(patch.object(obj, method, side_effect=effect))

    def board(self, target):
        return self.source if target == c.PROD else self.sandbox

    def detail(self, page, uid, dashboard, version):
        if dashboard == c.PROD.dashboard_id:
            return deepcopy((self.source.units | self.controls)[uid])
        self.test.assertEqual(dashboard, SB.target.dashboard_id)
        return deepcopy((self.sandbox.units | self.cloned_controls)[uid])

    def fields(self, page, dashboard, subjects, models, selected):
        self.test.assertEqual((dashboard, subjects, models), (SB.target.dashboard_id, [SB.subject], [2]))
        rows = self.sandbox.catalogs[SB.subject]
        return [dict(subject_id=SB.subject, model_type=2, field_count=len(rows), fields=deepcopy(rows))]

    def create(self, page, args, manifest, folder):
        self.test.assertEqual(args.sandbox_dashboard_id, SB.target.dashboard_id)
        self.ui.append((args.operation, deepcopy(manifest)))
        if args.operation == "create_pivot_component":
            uid = SB.units["channel"]
            detail = deepcopy(self.expected.units[uid])
            detail["unitMeasureList"] = detail["unitMeasureList"][:1]
        else:
            index = len(self.ui) - 2
            uid = SB.relation if not index else f"public_filter_relation_{300 + index}"
            detail = relation(SB)
            wrapper = detail["unitList"][index]
            leaf = wrapper["unitList"][0]
            wrapper["unitId"] = f"public_filter_relation_{400 + index}"
            leaf["format"]["parentUnitId"] = wrapper["unitId"]
            for side in ("format", "relationUnit"):
                binding = leaf[side]
                binding["dashboardUnitList"] = [SB.units["channel"]]
                binding["filterUnitParamList"][0]["unitIdList"] = [SB.units["channel"]]
            detail.update(unitId=uid, unitList=[wrapper])
        self.sandbox.units[uid] = detail
        self.grid["children"].append(dict(id="node_" + uid, props=dict(settings={"unitId": uid})))
        change_schema(self.sandbox)

    def write_formula(self, page, body, writes):
        self.test.assertIsNone(body["columnKey"])
        self.test.assertEqual(body["subjectId"], SB.subject)
        for dep in body["dependencyIndicators"]:
            if dep["paramId"].startswith("customized_"):
                self.test.assertIn(dep["paramId"], self.sandbox.formulas)
        self.formulas.append(body["columnName"])
        uid = next(k for k, f in self.expected.formulas.items() if f["columnName"] == body["columnName"])
        self.sandbox.formulas[uid] = dict(body, columnKey=uid)
        self.sandbox.catalogs[SB.subject].append(next(f for f in self.expected.catalogs[SB.subject] if f["key"] == uid))

    def read_formula(self, page, uid):
        return deepcopy(self.sandbox.formulas[uid])

    def allocate(self, page, api, payload, writes):
        if api == c.PUBLIC_FILTER_UPDATE_API:
            self.test.assertEqual(payload["unitType"], "public_filter_relation")
            self.test.assertEqual(payload["relationType"], "public")
            self.test.assertEqual(len(payload["unitList"]), 7)
            detail = relation(SB)
            for idx, (req_w, dst_w) in enumerate(zip(payload["unitList"], detail["unitList"], strict=True)):
                dst_w["unitId"] = f"public_filter_relation_{400 + idx}"
                dst_leaf = dst_w["unitList"][0]
                req_leaf = req_w["unitList"][0]
                self.test.assertEqual(dst_leaf["unitName"], req_leaf["unitName"])
                dst_leaf["format"]["parentUnitId"] = dst_w["unitId"]
                self.test.assertNotIn("filterUnitId", req_leaf["relationUnit"]["unitConfig"]["unitDimensionList"][0])
                self.test.assertEqual(len(req_leaf["format"]["dashboardUnitList"]), 8)
                self.test.assertEqual(len(req_leaf["relationUnit"]["filterUnitParamList"][0]["unitIdList"]), 8)
            detail["unitId"] = SB.relation
            self.api.append((SB.relation, deepcopy(payload)))
            self.sandbox.units[SB.relation] = detail
            return {"data": SB.relation}
        self.test.assertEqual(api, c.UPDATE_UNIT_API)
        self.test.assertNotIn("unitId", payload)
        self.test.assertNotIn("id", payload)
        self.test.assertEqual(payload["dashboardId"], SB.target.dashboard_id)
        uid = next(self.pending_ids)
        self.api.append((uid, deepcopy(payload)))
        stored = {key: v for key, v in payload.items() if key not in ("dashboardId", "clientType", "versionId", "htmlId")}
        if payload["unitType"] == "filter":
            stored["clientType"] = 1
        store = self.cloned_controls if payload["unitType"] == "filter" else self.sandbox.units
        store[uid] = dict(stored, id=123, unitId=uid)
        return {"data": {"unitId": uid} if len(self.api) % 2 else uid}

    def save_detail(self, page, dashboard, body, writes):
        self.test.assertEqual(dashboard, SB.target.dashboard_id)
        self.saved.append(body["unitId"])
        self.sandbox.units[body["unitId"]] = deepcopy(body)

    def save_layout(self, page, dashboard, name, schema, writes, expected_schema_sha256):
        self.test.assertEqual(c.sha(self.sandbox.schema), expected_schema_sha256)
        self.sandbox.schema = deepcopy(schema)
        change_schema(self.sandbox)
        self.sandbox.units = {k: self.sandbox.units[k] for k in self.sandbox.config["saveUnitList"]}
        self.sandbox.catalogs[SB.subject].sort(key=lambda f: f["key"])

    def run(self):
        return c.bootstrap(None, self.args, None, "reg", self.root)


class BootstrapTests(unittest.TestCase):
    def test_remap_whole_ids_keys_and_instances(self):
        mapping = {"customized_12": "customized_40", "customized_123": "customized_50",
                   "unit_1": "unit_2", "unit_12": "unit_5", "unit_2": "unit_4",
                   "225950": "900", c.PROD.dashboard_id: SB.target.dashboard_id}
        obj = {"unit_12": {"customized_123-55-abc": ["unit_1", "unit_2", "unit_123", "customized_1234",
                                                       "xunit_1", "subject_225950"]},
               "subjectId": "225950", "dashboardId": c.PROD.dashboard_id,
               "uniqueKeyWithTimeStamp": "customized_12-456-abc-2",
               "expression": "(${customized_123} + ${customized_12})"}
        mapped = c.remap(obj, mapping)
        self.assertEqual(mapped["unit_5"], {"customized_50-55-abc": [
            "unit_2", "unit_4", "unit_123", "customized_1234", "xunit_1", "subject_900"]})
        self.assertEqual(mapped["expression"], "(${customized_50} + ${customized_40})")
        self.assertEqual(mapped["uniqueKeyWithTimeStamp"], "customized_40-456-abc-2")
        self.assertIs(type(mapped["subjectId"]), int)
        self.assertEqual(mapped["subjectId"], 900)
        self.assertEqual(mapped["dashboardId"], SB.target.dashboard_id)
        self.assertEqual(obj["subjectId"], "225950")
        with self.assertRaises(UsageError):
            c.remap({"unit_1": 1, "unit_2": 2}, {"unit_1": "unit_2"})
        with self.assertRaises(UsageError):
            c.remap({"subjectId": 12}, mapping)

    def test_assemble_native_sandbox_and_reopen_projection(self):
        live = OfflineBootstrap(self)
        receipt = live.run()
        self.assertTrue(receipt["ok"], receipt.get("error"))
        live.shell.assert_called_once_with(dict(dashboard_name=SB.target.dashboard_name, target_folder=c.FOLDER), {})
        self.assertEqual([op for op, _ in live.ui], ["create_pivot_component"])
        first = live.ui[0][1]
        self.assertEqual([f["field_id"] for f in first["dimensions"]], ["694575", "694576"])
        self.assertEqual([(f["field_id"], f["physical_name"]) for f in first["measures"]], [(c.LEADS, "v_lead")])
        self.assertEqual(live.saved, [SB.units["channel"], SB.relation])
        self.assertEqual([p["unitType"] for _, p in live.api], ["filter"] * 7 + ["u_pivot"] * 4
                         + ["card", "u_pivot", "u_pivot", "u_material", "public_filter_relation"])
        self.assertNotIn("dashboardModel", live.api[-2][1])
        self.assertEqual(len(live.formulas), 15)
        self.assertLess(live.formulas.index("接量人力"), live.formulas.index("人效"))
        self.assertEqual(live.sandbox.formulas, live.expected.formulas)
        self.assertEqual(receipt["detached_resources"], [])
        payload = json.dumps([live.sandbox.units, live.sandbox.schema, live.sandbox.formulas, live.cloned_controls])
        for old in receipt["mapping"]:
            self.assertIsNone(re.search(r"(?<![\w])" + re.escape(old) + r"(?![\w])", payload), old)
        self.assertEqual(receipt["public_target_arrays"], 28)
        live.args.bootstrap_receipt_sha256 = receipt["bootstrap_receipt_sha256"]
        scope, proof = c.bootstrap_scope(live.args, "reg")
        self.assertEqual(scope, SB)
        with self.assertRaises(UsageError):
            c.bootstrap_scope(live.args, "different")
        plan, before, after, controls = c.inspect(None, scope, None, "reg", proof)
        self.assertEqual(plan["baseline"]["profile_sha256"], receipt["profile_sha256"])
        self.assertEqual(len(before.formulas), 15)
        self.assertEqual(len(controls), 7)
        self.assertEqual(len(after.units), 9)
        self.assertEqual(after.units[scope.material], before.units[scope.material])
        self.assertEqual(after.units[scope.units["app"]]["unitFilterList"], [])
        self.assertEqual(after.units[scope.units["group"]]["unitDimensionList"][1]["showName"], "小组")
        self.assertEqual([len(after.units[scope.units[r]]["unitMeasureList"]) for r in c.UPPER[:4]], [23] * 4)
        self.assertEqual([after.units[scope.units[r]]["format"]["isOpen"] for r in c.UPPER[:4]], [0, 0, 0, 0])
        self.assertEqual(c.find_component_node(after.schema, scope.upper)["props"]["componentName"], "渠道")
        for role in c.UPPER[:4]:
            measures = after.units[scope.units[role]]["unitMeasureList"]
            self.assertEqual([(m["showName"], m["sortValue"]) for m in measures if "sortValue" in m],
                             [("线索量", "desc")])
        self.assertEqual([len(a) for a in c.relation_arrays(after.units[scope.relation], scope, detached=True)],
                         [7] * 28)
        self.assertNotIn(scope.units["private"], after.units)

    def test_compare_clone_rejects_any_protected_change(self):
        live = OfflineBootstrap(self)
        receipt = live.run()
        self.assertTrue(receipt["ok"], receipt.get("error"))
        mapping = receipt["mapping"]
        c.compare_clone(live.source, live.sandbox, mapping, live.controls, live.cloned_controls)
        for fault in ("style", "formula", "instance", "material", "filter", "catalog", "relation"):
            with self.subTest(fault=fault), self.assertRaises(UsageError):
                clone, controls = deepcopy((live.sandbox, live.cloned_controls))
                if fault == "style":
                    c.find_component_node(clone.schema, SB.lower)["props"]["contentMargin"]["margin"] = 99
                elif fault == "formula":
                    clone.formulas[FORMULAS[c.RECEIVING]]["formula"] = "changed"
                elif fault == "instance":
                    clone.units[SB.units["card"]]["unitMeasureList"][0]["uniqueKeyWithTimeStamp"] = "stale"
                elif fault == "material":
                    clone.units[SB.material]["format"]["materialId"] = 20
                elif fault == "filter":
                    controls[ADVISOR[0]]["unitName"] = "changed"
                elif fault == "catalog":
                    clone.catalogs[SB.subject][0]["data_type"] = 3
                elif fault == "relation":
                    c.relation_arrays(clone.units[SB.relation], SB)[1].reverse()
                c.compare_clone(live.source, clone, mapping, live.controls, controls)

    def test_formula_readback_mismatch_stops_before_units(self):
        live = OfflineBootstrap(self)
        with patch.object(c, "_formula_item", side_effect=lambda page, uid: dict(live.read_formula(page, uid),
                                                                                 formula="different")):
            receipt = live.run()
        self.assertEqual(receipt["error"], "Calculated field readback differs.")
        self.assertEqual(len(live.formulas), 1)
        self.assertEqual(live.api, [])
        self.assertEqual(len(live.ui), 1)

    def test_control_readback_drift_blocks_unit_creation(self):
        live = OfflineBootstrap(self)

        def drift(page, uid, dashboard, version):
            detail = live.detail(page, uid, dashboard, version)
            if uid == SB.local[0]:
                detail["unitDimensionList"][0]["format"]["filterValue"] = []
            return detail

        with patch.object(q, "fetch_edit_unit_detail", side_effect=drift):
            receipt = live.run()
        self.assertEqual(receipt["error"], "Sandbox unit readback differs.")
        self.assertEqual(len(live.api), 1)
        self.assertFalse(live.saved)

    def test_invalid_reference_subject_stops_before_formulas(self):
        live = OfflineBootstrap(self)
        live.expected.units[SB.units["channel"]]["dashboardModel"]["subjectId"] = c.SUBJECT
        receipt = live.run()
        self.assertFalse(receipt["ok"])
        self.assertEqual(receipt["error"], "Sandbox subject is not isolated.")
        self.assertEqual(live.formulas, [])
        self.assertEqual(live.api, [])

    def test_filter_shell_collision_stops_before_relation_write(self):
        live = OfflineBootstrap(self)
        def duplicate(page, uid, dashboard, version):
            detail = live.detail(page, uid, dashboard, version)
            if uid == SB.relation:
                detail["unitList"][1]["unitId"] = detail["unitList"][0]["unitId"]
            return detail
        with patch.object(q, "fetch_edit_unit_detail", side_effect=duplicate):
            receipt = live.run()
        self.assertEqual(receipt["error"], "Expected a fresh, unique sandbox resource.")
        self.assertEqual(live.saved, [SB.units["channel"]])

    def test_build_tabs_preserves_shared_keys_but_unique_slots(self):
        source, _ = board_fixture()
        schema = c.remap(source.schema, {PROD.units[r]: SB.units[r] for r in c.ROLES})
        upper = c.find_component_node(schema, SB.upper)
        lower = c.find_component_node(schema, SB.lower)
        slots = upper["props"]["list"] + lower["props"]["list"]
        self.assertEqual([s["key"] for s in slots], [*c.KEYS, *c.KEYS[:2]])
        self.assertEqual(len({s["children"]["id"] for s in slots}), 7)
        self.assertEqual(upper["props"]["componentName"], "")
        self.assertEqual([s["children"]["name"] for s in slots[-2:]], ["slot_j44l", "slot_7bpy"])
        self.assertEqual([c.slot_settings(s)["unitId"] for s in slots], [SB.units[r] for r in c.UPPER + c.LOWER])

    def test_plan_ignores_volatile_filter_task_but_binds_baseline(self):
        board, controls = board_fixture(SB)
        proof = dict(profile_sha256="profile", baseline=c.state(board, controls), bootstrap_receipt_sha256="proof")
        with patch.object(c, "read_board", return_value=(board, controls)), patch.object(c, "guard"), patch.object(
                c, "check_folder"), patch.object(c, "version_guard"), patch.object(c, "baseline_values", return_value={}), \
                patch.object(q, "fingerprints", return_value={"profile_sha256": "profile"}):
            first = c.inspect(None, SB, None, "reg", proof)[0]
            self.assertEqual(first["plan_sha256"], c.artifact_sha256(first, "plan_sha256"))
            self.assertFalse(first["registry_promoted"])
            leaf = board.units[SB.relation]["unitList"][0]["unitList"][0]
            for side in ("format", "relationUnit"):
                leaf[side]["unitConfig"]["unitDimensionList"][0]["format"]["preFilterTaskId"] = ";123"
            self.assertEqual(c.inspect(None, SB, None, "reg", proof)[0], first)
            board.units[SB.units["leader"]]["style"] = {"changed": 1}
            with self.assertRaises(UsageError):
                c.inspect(None, SB, None, "reg", proof)

    def test_dataset_exact_live_name(self):
        board, _ = board_fixture()
        for name in c.DATASET_NAMES:
            for uid in PROD.units.values():
                board.units[uid]["modelName"] = name
            manifest = c.dataset_manifest(board)
            self.assertEqual(manifest["dataset_name"], name)
            self.assertEqual(manifest["application_model_id"], 3761)
            self.assertTrue(manifest["reuse_existing_dataset_for_sandbox"])
        board.units[PROD.units["app"]]["modelName"] = "转化数据"
        with self.assertRaises(UsageError):
            c.dataset_manifest(board)

    def test_sandbox_isolation(self):
        c.checked_scope(SB)
        for change in ({"subject": 225950}, {"units": PROD.units}, {"local": PROD.local},
                       {"leaves": PROD.leaves}, {"target": c.replace(SB.target, dashboard_id=c.PROD.dashboard_id)},
                       {"target": c.replace(SB.target, dashboard_name="转化看板")}):
            with self.subTest(change=change), self.assertRaises(UsageError):
                c.checked_scope(c.replace(SB, **change))
        with patch.object(q, "post_json", return_value={"data": [{"versionId": "version_1"}]}):
            with self.assertRaises(UsageError):
                c.version_guard(None, SB)

    def test_merge_native_leaves(self):
        live = OfflineBootstrap(self)
        receipt = live.run()
        self.assertTrue(receipt["ok"], receipt.get("error"))
        for _, manifest in live.ui[1:]:
            self.assertEqual(manifest["target_component_names"], ["渠道-总"])
            self.assertEqual(manifest["target_components"], [dict(name="渠道-总", unit_id=SB.units["channel"],
                                                               component_id="node_" + SB.units["channel"])])
        merged = live.sandbox.units[SB.relation]
        self.assertEqual(merged, c.remap(live.source.units[PROD.relation], receipt["mapping"]))
        self.assertEqual(len(c.relation_arrays(merged, SB)), 28)
        self.assertEqual(c.default_period(live.sandbox, SB), "p2")
        for side in ("format", "relationUnit"):
            fmt = merged["unitList"][0]["unitList"][0][side]["unitConfig"]["unitDimensionList"][0]["format"]
            self.assertEqual(fmt["dynamicsFilterValue"], "2")

    def test_native_local_filters(self):
        live = OfflineBootstrap(self)
        receipt = live.run()
        self.assertTrue(receipt["ok"], receipt.get("error"))
        self.assertEqual(set(live.cloned_controls), {*SB.local, *ADVISOR})
        for old, detail in live.controls.items():
            uid = receipt["mapping"][old]
            control = live.cloned_controls[uid]
            self.assertEqual(c.clone_detail(control), c.remap(detail, receipt["mapping"]))
            self.assertEqual(control["dashboardModel"], dict(applicationModelId=1, modelType=1,
                                                              dashboardId=SB.target.dashboard_id))
        for key, (_, _, value, display) in zip(SB.local, c.LOCAL, strict=True):
            field = live.cloned_controls[key]["unitDimensionList"][0]
            self.assertEqual(field["format"]["filterValue"], [value] if value else [])
            self.assertEqual(field["format"]["isDisplayFilter"], display)

    def test_bootstrap_receipt_binding(self):
        registry = "r"
        proof = dict(artifact_type=c.BOOTSTRAP, operation=c.OP, status="sandbox_bootstrapped", ok=True,
                     published=False, registry_promoted=False, version_list=[], registry_sha256=registry,
                     adapter_sha256=c.code_hash(), **SB.identity())
        proof["retained_resources"] = [dict(id=k, status="created") for k in (
            SB.target.dashboard_id, *SB.units.values(), SB.material, SB.relation, *SB.local, *ADVISOR,
            *FORMULAS.values())]
        proof["baseline"] = dict(controls={key: "hash" for key in (*SB.local, *ADVISOR)})
        proof["bootstrap_receipt_sha256"] = c.sha(proof)
        args = SimpleNamespace(bootstrap_receipt=None, bootstrap_receipt_sha256=proof["bootstrap_receipt_sha256"],
                               dashboard_id=SB.target.dashboard_id, expected_dashboard_name=SB.target.dashboard_name)
        with patch.object(q, "read_json_artifact", return_value=proof):
            self.assertEqual(c.bootstrap_scope(args, registry)[0], SB)
            with self.assertRaises(UsageError):
                c.bootstrap_scope(args, "different")
            proof["subject_id"] = 225950
            with self.assertRaises(UsageError):
                c.bootstrap_scope(args, registry)


class ErrorTests(unittest.TestCase):
    def test_sanitized_usage_error(self):
        message = "校验失败 " * 60
        self.assertEqual(c.error_details(UsageError(message))["error"], message[:220])
        for detail in ("https://example.invalid/path", "Cookie abc", "TOKEN abc", "Bearer abc",
                       "Authorization abc", "password abc", "密钥 abc", "api_key abc", "sessionId abc",
                       "字段不匹配 " + "x" * 220 + " Token", "a=b", "line\nnext", "user@example.invalid"):
            with self.subTest(detail=detail):
                self.assertEqual(c.error_details(UsageError(detail))["error"], "UsageError")
        self.assertEqual(c.error_details(RuntimeError("raw request"))["error"], "RuntimeError")

    def test_verify_receipt_redacts_usage_error(self):
        plan = dict(plan_sha256="plan", registry_sha256="registry")
        applied = dict(receipt_sha256="apply")
        receipt = dict(artifact_type=c.PUBLISH, receipt_sha256="receipt")
        args = SimpleNamespace(mode="verify")
        with patch.object(q, "read_json_artifact", side_effect=[applied, receipt]), patch.object(
                c, "artifact_sha256", return_value="receipt"), patch.object(
                c, "verify_online", side_effect=UsageError("Token hidden-value")):
            result = c.release(None, args, plan, applied, None, Path("."))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "UsageError")
        self.assertGreater(result["failed_line"], 0)
        self.assertNotIn("hidden-value", json.dumps(result))

    def test_bootstrap_receipt_redacts_before_persisting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(expected_dashboard_name="沙箱", output=root / "receipt.json")
            with patch.object(c.BootstrapBuilder, "run", side_effect=UsageError("Cookie hidden-value")):
                receipt = c.bootstrap(None, args, None, "reg", root)
            self.assertEqual(receipt["error"], "UsageError")
            self.assertEqual(receipt["error_type"], "UsageError")
            self.assertGreater(receipt["failed_line"], 0)
            self.assertEqual(receipt["status"], "bootstrap_failed")
            for path in (args.output, root / "bootstrap.json"):
                self.assertNotIn("hidden-value", path.read_text(encoding="utf-8"))


class GateTests(unittest.TestCase):
    def setUp(self):
        # Keep unit tests independent of unrelated evidence files being edited in parallel.
        operations = (*c.BUILD_CAPS, *c.PREREQUISITES, "create_formula")
        capabilities = [dict(operation=op, maturity="verified", write_policy="allowlisted",
                             readback_coverage="full") for op in operations]
        capabilities.append(dict(operation="publish_dashboard", phase="publish", write_policy="separate_confirmation",
                                 adapter="read_dashboard.filter_edit.publish_dashboard"))
        registry = dict(capabilities=capabilities, registry_sha256="registry")
        for module in (c, sys.modules["read_dashboard.draft_guard"]):
            mock = patch.object(module, "load_capability_registry", return_value=registry)
            mock.start()
            self.addCleanup(mock.stop)

    def test_registry_blocks_every_production_entry(self):
        for mode in ("plan", "apply", "publish", "verify"):
            args = SimpleNamespace(mode=mode, sandbox=False)
            with self.subTest(mode=mode), patch.object(q, "import_playwright") as browser:
                with self.assertRaisesRegex(UsageError, c.OP):
                    c.cmd_qingcheng_conversion_tabs(args)
                browser.assert_not_called()
        for mode in ("bootstrap", "plan", "verify"):
            self.assertEqual(c.registry_for(SimpleNamespace(mode=mode, sandbox=True)),
                             c.load_capability_registry()["registry_sha256"])

    def test_bootstrap_requires_formula_capability(self):
        registry = c.load_capability_registry()
        cap = next(x for x in registry["capabilities"] if x["operation"] == "create_formula")
        cap["write_policy"] = "blocked"
        with self.assertRaises(UsageError):
            c.registry_for(SimpleNamespace(mode="bootstrap", sandbox=True))

    def test_phase_specific_cli(self):
        parser = build_parser()
        common = ["--domain", "qingcheng", "--output", "out", "--expected-dashboard-name", "沙箱"]
        target = ["--dashboard-id", "dashboard_1"]
        proof = ["--bootstrap-receipt", "proof", "--bootstrap-receipt-sha256", "digest"]
        plan = ["--plan", "plan", "--plan-sha256", "digest"]
        sandbox = ["--headed", "--confirm-sandbox-write"]
        release = ["--apply-receipt", "receipt", "--receipt-sha256", "digest", "--release-registry-sha256", "reg"]
        for mode, suffix, params in (
            ("bootstrap", "-sandbox", sandbox), ("plan", "-sandbox", target + proof),
            ("verify", "-sandbox", target + proof + plan + sandbox), ("plan", "", target),
            ("apply", "", target + plan + ["--confirm-production-write"]),
            ("publish", "", target + plan + release + ["--confirm-publish"]), ("verify", "", target + plan + release),
        ):
            verb = f"{mode}-qingcheng-conversion-tabs{suffix}"
            args = parser.parse_args([verb, *common, *params])
            self.assertIs(args.func, c.cmd_qingcheng_conversion_tabs)
            self.assertEqual(args.mode, mode)
            self.assertEqual(args.sandbox, bool(suffix))

    def test_sandbox_requires_explicit_grant_and_name(self):
        args = SimpleNamespace(domain="qingcheng", mode="bootstrap", sandbox=True, headed=True,
                               confirm_sandbox_write=False, expected_dashboard_name="沙箱")
        with self.assertRaises(UsageError):
            c.preflight(args, "registry")
        args.confirm_sandbox_write = True
        args.expected_dashboard_name = "转化看板"
        with self.assertRaises(UsageError):
            c.preflight(args, "registry")
        args.expected_dashboard_name = "渠道测试"
        self.assertEqual(c.preflight(args, "registry"), (None, None, None, None))

    def test_release_needs_separate_confirmation_and_successful_draft(self):
        plan = dict(plan_sha256="plan", expected={}, expected_semantic_sha256="semantic")
        args = SimpleNamespace(mode="publish", confirm_publish=False, release_registry_sha256="registry",
                               apply_receipt=None, receipt_sha256="")
        draft = dict(artifact_type=c.APPLY, ok=True, published=False, published_unchanged=True,
                     recovery="not_needed", status="draft_verified", plan_sha256="plan", registry_sha256="registry",
                     result_state={}, result={"semantic_sha256": "semantic"}, **PROD.identity(),
                     values=dict(non_app_rows=1, single=list(c.FILTERS)),
                     attempted=[dict(readback=True, restoring=False)] * 6)
        with patch.object(q, "read_json_artifact", return_value=draft):
            args.receipt_sha256 = q.seal(draft)["receipt_sha256"]
            with self.assertRaises(UsageError):
                c.release_preflight(args, "registry", plan)
            args.confirm_publish = True
            self.assertEqual(c.release_preflight(args, "registry", plan), draft)
            for field, value in (("ok", False), ("published", True), ("status", "failed"), ("recovery", "restored")):
                original = draft[field]
                draft[field] = value
                args.receipt_sha256 = q.seal(draft)["receipt_sha256"]
                with self.assertRaises(UsageError):
                    c.release_preflight(args, "registry", plan)
                draft[field] = original

    def test_unknown_release_cannot_be_verified(self):
        receipt = dict(artifact_type=c.PUBLISH, plan_sha256="plan", apply_sha256="apply", registry_sha256="reg",
                       result={"publish_status": "unknown"})
        with patch.object(c, "read_board") as read, self.assertRaises(UsageError):
            c.verify_online(None, receipt, {"receipt_sha256": "apply"}, None, receipt)
        read.assert_not_called()

    def test_active_version_must_be_new_and_match_approved_draft(self):
        plan = dict(plan_sha256="plan", registry_sha256="reg", expected_semantic_sha256="expected", values={})
        receipt = dict(artifact_type=c.PUBLISH, plan_sha256="plan", apply_sha256="apply", registry_sha256="reg",
                       result={"publish_status": "success"})
        applied = {"receipt_sha256": "apply"}
        board, controls = board_fixture()
        board.version = c.BASE_VERSION
        with patch.object(c, "read_board", return_value=(board, controls)), patch.object(
                q, "semantic_sha256", return_value="expected") as semantic, patch.object(
                c, "verify_values", return_value={}), patch.object(q, "fingerprints", return_value={}), patch.object(
                q, "active_version", return_value=dict(version="version_9", schema_sha256=c.sha(board.schema))):
            with self.assertRaises(UsageError):
                c.verify_online(None, plan, applied, None, receipt)
            board.version = "version_9"
            semantic.return_value = "different"
            with self.assertRaises(UsageError):
                c.verify_online(None, plan, applied, None, receipt)
            semantic.return_value = "expected"
            c.verify_online(None, plan, applied, None, receipt)
            self.assertTrue(receipt["fully_verified"])
            self.assertEqual(receipt["status"], "published_verified")

    def test_cross_day_publish_allows_live_registry_and_uses_contemporaneous_baseline(self):
        plan = dict(
            artifact_type=c.PLAN, operation=c.OP, registry_sha256="old_reg", adapter_sha256="old_adapter",
            publish=False, sandbox=False, registry_promoted=False, bootstrap_receipt_sha256=None,
            draft_semantic_equals_published=True, draft_schema_equals_published=True,
            published={"fingerprints": {"version": c.BASE_VERSION, "schema_sha256": c.BASE_SCHEMA}},
            expected={}, expected_semantic_sha256="semantic", values={"default_period": "old_day"},
            **PROD.identity(),
        )
        plan["plan_sha256"] = c.sha(plan)
        draft = dict(
            artifact_type=c.APPLY, ok=True, published=False, published_unchanged=True,
            recovery="not_needed", status="draft_verified", plan_sha256=plan["plan_sha256"],
            registry_sha256="old_reg", adapter_sha256="old_adapter",
            result_state={}, result={"semantic_sha256": "semantic"}, **PROD.identity(),
            values=dict(non_app_rows=1, single=list(c.FILTERS)),
            attempted=[dict(readback=True, restoring=False)] * 6,
        )
        draft_sha = q.seal(draft)["receipt_sha256"]
        reg_info = {"status": "registered"}
        args = SimpleNamespace(
            domain=q.DOMAIN, mode="publish", sandbox=False,
            dashboard_id=PROD.target.dashboard_id, expected_dashboard_name=PROD.target.dashboard_name,
            plan=None, plan_sha256=plan["plan_sha256"], apply_receipt=None, receipt_sha256=draft_sha,
            release_registry_sha256="live_reg", confirm_publish=True, confirm_production_write=True,
        )
        with patch.object(q, "_core_api", return_value=SimpleNamespace(
                validate_dashboard_domain_registration=lambda *a: (reg_info, []))), \
             patch.object(q, "read_json_artifact", side_effect=[plan, draft]):
            res = c.preflight(args, "live_reg")
        self.assertEqual(res[3], draft)

        # Apply still strictly rejects mismatched registry_sha256 or adapter_sha256.
        args.mode = "apply"
        with patch.object(q, "_core_api", return_value=SimpleNamespace(
                validate_dashboard_domain_registration=lambda *a: (reg_info, []))), \
             patch.object(q, "read_json_artifact", return_value=plan):
            with self.assertRaises(UsageError):
                c.preflight(args, "live_reg")

        # verify_online prefers receipt["publish_baseline"] over stale plan["values"].
        receipt = dict(
            artifact_type=c.PUBLISH, plan_sha256=plan["plan_sha256"], apply_sha256=draft_sha,
            registry_sha256="live_reg", plan_registry_sha256="old_reg",
            publish_baseline={"default_period": "today"}, result={"publish_status": "success"},
        )
        board, controls = board_fixture()
        board.version = "version_9"
        with patch.object(c, "read_board", return_value=(board, controls)), \
             patch.object(q, "semantic_sha256", return_value="semantic"), \
             patch.object(c, "verify_values", return_value={}) as vv, \
             patch.object(q, "fingerprints", return_value={}), \
             patch.object(q, "active_version", return_value=dict(version="version_9", schema_sha256=c.sha(board.schema))):
            c.verify_online(None, plan, draft, None, receipt)
        self.assertEqual(vv.call_args.args[3], {"default_period": "today"})
        self.assertEqual(receipt["status"], "published_verified")


if __name__ == "__main__":
    unittest.main()
