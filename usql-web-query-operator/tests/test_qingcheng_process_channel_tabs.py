"""Offline fixtures and failure injection for the four process channel tabs."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from _shared.errors import UsageError
from read_dashboard import qingcheng_process_channel_tabs as c
from read_dashboard.cli import build_parser
from read_dashboard.commands import qingcheng_process_channel_tabs as cmd
from read_dashboard.commands import qingcheng_process_channel_tabs_bootstrap as boot
from read_dashboard.commands.qingcheng_ops_course_pivot import public_filter_payload
from read_dashboard.dashboard_change import artifact_sha256
from read_dashboard.draft_guard import dashboard_write_lock
from read_dashboard.edit_profile import extract_design_components
from read_dashboard.write_capabilities import load_capability_registry

IDS = [f"unit_{9007199254740993 + i}" for i in range(4)]


def field(fid, name, kind=2):
    return dict(fieldId=fid, showName=name, fieldType=kind, format=dict(orgParamType=kind))


def relation():
    wrappers = []
    for i, (label, fid, name, uid) in enumerate(c.FILTERS):
        parent = f"public_filter_relation_{100 + i}"
        param = dict(field(fid, name), unitIdList=list(c.TARGETS), subjectId=225961, modelId=3764)
        dimension = dict(field(fid, name), filterUnitId=uid)
        dimension["format"].update(displayFilterName=label, isDisplayFilter=1, condition="in",
                                   dynamicsFilter=i == 0, preFilterTaskId=";123", defaultFilterValue=[])
        binding = dict(dashboardUnitList=list(c.TARGETS), filterUnitParamList=[param],
                       unitConfig=dict(unitDimensionList=[dimension]))
        leaf = dict(unitId=uid, unitName=label, relationUnit=binding, format=dict(parentUnitId=parent, **deepcopy(binding)))
        wrappers.append(dict(unitId=parent, unitType="public_filter_relation", relationType="and", unitList=[leaf]))
    return dict(unitId=c.RELATION, unitType="public_filter_relation", relationType="public", unitList=wrappers)


def fixture():
    model = dict(applicationModelId=3764, dashboardId=c.PROD.dashboard_id, subjectId=225961, modelType=2)
    units = {c.RELATION: relation(), c.NON_DATA[0]: dict(unitType="u_material", unitId=c.NON_DATA[0]),
             c.NON_DATA[1]: dict(unitType="u_text", unitId=c.NON_DATA[1])}
    catalog = [dict(key=k, title=n, org_param_type=2, is_choice=True, data_type=2) for k, n in c.DIMENSIONS.items()]
    catalog.extend(dict(key=str(i), title=f"metric_{i}", org_param_type=1, data_type=1) for i in range(100, 128))
    formulas, measures = {}, []
    for fid, title, name in c.MEASURES:
        custom = fid.startswith("customized")
        catalog.append(dict(key=fid, title=name, org_param_type=4 if custom else 1, data_type=1))
        if custom:
            formulas[fid] = dict(columnKey=fid, columnName=name, subjectId=225961, formula="sum(v_lead)",
                                 dataType=1, dependencyIndicators=[dict(paramId=c.LEADS, orgParamType=1)],
                                 globalFilterSpecialConfig=[])
        metric = field(fid, title, 1)
        metric["format"].update(decimalPlaces=2, orgParamType=4 if custom else 1)
        measures.append(metric)
    measures[0]["sortValue"] = "desc"
    controls, local = {}, []
    for key, fid in zip(c.CONTROLS, c.LOCAL_FIELDS):
        entry = field(fid, c.DIMENSIONS[fid])
        local.append(dict(entry, filterUnitId=key))
        controls[key] = dict(unitId=key, unitType="filter", modelId=3764, dashboardModel=deepcopy(model),
                             unitDimensionList=[entry])
    names = ["渠道-整体", "渠道-年级", "渠道-主管", "地区", "伙伴数据"]
    for i, (uid, name) in enumerate(zip([*c.ORIGINAL, c.PARTNER], names)):
        dims = ([field("695195", "渠道大类"), field(c.TABS[i].dimension, c.TABS[i].display)] if i < 4
                else [field(k, k) for k in ("695201", "695200", "695196", "695197")])
        fields = deepcopy(measures[:24 if i < 3 else 22])
        for index, item in enumerate(dims + fields):
            item["uniqueKeyWithTimeStamp"] = c.instance_key(item["fieldId"], name, index)
        units[uid] = dict(unitId=uid, unitName=name, unitType="u_pivot", modelId=3764, dashboardModel=deepcopy(model),
                          unitDimensionList=dims, unitMeasureList=fields, unitColumnDimensionList=[],
                          unitAideMeasureList=[], unitFilterList=local if i == 4 else [],
                          format=dict(isTotal=1, isDownload=1, isOpen=c.TABS[i].expanded if i < 4 else 1,
                                      pageSize=c.TABS[i].page_size if i < 4 else 100,
                                      fieldMeasureNameSortList=[f["showName"] for f in fields]))

    def node(uid, index, kind):
        settings = dict(unitId=uid, componentType=units[uid]["unitType"], componentName=units[uid].get("unitName"))
        props = dict(settings=settings, componentOtherConfig={}, pivotTableConfig=dict(widthMode="standard"),
                     headerStyle={}, bodyStyle=dict(fontSize=12), cornerHeaderStyle=dict(fontSize=13))
        return dict(id="node_" + str(index), componentName=kind, props=props, hidden=False, isLocked=False)
    pivots = [node(uid, 10 + i, "PivotTable") for i, uid in enumerate(c.ORIGINAL)]
    slots = [c.pivot_slots([pivot], [tab.label], [f"key{i}"], height=tab.height)[0]
             for i, (pivot, tab) in enumerate(zip(pivots, c.TABS))]
    tabs = dict(id=c.SOURCE, componentName="SingleTabs", hidden=False, isLocked=False,
                props=dict(componentName="渠道大类", hideTab=False, tabPosition="left", list=slots,
                           componentOtherConfig=dict(componentPaddingType="wide")))
    partner = node(c.PARTNER, 5, "PivotTable")
    partner["props"]["settings"]["filterConfigList"] = deepcopy(local)
    children = [node(c.NON_DATA[0], 1, "TitleMaterial"), node(c.NON_DATA[1], 2, "Text"),
                node(c.RELATION, 3, "GlobalFilter"), tabs, partner]
    layout = [dict(i=".$" + child["id"], x=0, y=y, h=h, w=20, minH=5, static=False)
              for child, y, h in zip(children, (0, 4, 11, 19, 63), (4, 7, 8, 44, 47))]
    root = dict(id=c.ROOT, componentName="RootContentNew", props=dict(layoutMode="magnetic", layout=layout),
                children=children)
    schema = dict(componentsTree=[dict(id="node_page", componentName="Page", children=[root])])
    return refresh(dict(dashboard_id=c.PROD.dashboard_id, dashboard_name=c.PROD.dashboard_name, version="draft",
                        subject=c.DRAFT_SUBJECT, schema=schema, units=units, catalog=catalog, controls=controls,
                        formulas=formulas, metadata=dict(dashboardId=c.PROD.dashboard_id,
                        dashboardName=c.PROD.dashboard_name, owner=cmd.OWNER), html_id="html_123"))


def refresh(state):
    components = extract_design_components(state["schema"])
    for item in components:
        item["component_type"] = item["type"]
        item["title"] = item["title"] or item["component_name"] or ""
    state["profile"] = dict(components=components, data_units=[u for u in state["units"].values()
                            if u["unitType"] == "u_pivot"], public_filters=[{}] * 7, component_filters=[{}] * 5)
    state["hashes"] = dict(profile_sha256=c.sha(state["profile"]), snapshot_sha256=c.sha(components))
    return state


def published(state, version=c.VERSION):
    clone = boot.remap(state, {c.DRAFT_SUBJECT: c.PUBLIC_SUBJECT})
    clone.update(subject=c.PUBLIC_SUBJECT, version=version,
                 release=dict(versionId=version, versionDescription="渠道模块"))
    return refresh(clone)


def samples():
    return [dict(field_id=fid, field_name=name, filter_id=uid, value="选值") for _, fid, name, uid in c.FILTERS]


def plan(state):
    return dict(baseline=state, design=c.design(state, "test"), scope=dict(dashboard_id=c.PROD.dashboard_id),
                plan_sha256="a" * 64, registry_sha256="b" * 64, samples=samples())


def allocated_change(p):
    return cmd.expected_state(p, {uid: dict(body, unitId=uid) for uid, body in zip(IDS, p["design"]["pivots"])})


class ContractTests(unittest.TestCase):
    def test_projection_and_five_original_units(self):
        state = fixture()
        before = deepcopy(state)
        p = plan(state)
        updated = refresh(allocated_change(p))
        c.validate_pivots(updated, IDS)
        c.verify_layout(updated, p["design"]["container_id"], IDS)
        self.assertEqual(state, before)
        for tab, uid in zip(c.TABS, IDS):
            unit = updated["units"][uid]
            self.assertEqual([x["showName"] for x in unit["unitDimensionList"]], ["渠道", tab.display])
            self.assertEqual(unit["unitDimensionList"][0]["sortValue"], "" if tab.label == "年级" else "asc")
            self.assertEqual(len(unit["unitMeasureList"]), 24)
            self.assertEqual(unit["unitMeasureList"][-1]["showName"], "14天接通率")
            self.assertNotIn("id", unit)
        layout = c.grid(updated["schema"], c.ROOT)["props"]["layout"]
        self.assertEqual([x["y"] for x in layout], [0, 4, 11, 19, 63, 107])
        self.assertEqual(len(c.leaves(updated["units"][c.RELATION], c.DRAFT_SUBJECT, [*c.TARGETS, *IDS])), 7)
        self.assertEqual(updated["controls"], state["controls"])

    def test_later_nodes_shift_by_44(self):
        state = fixture()
        schema = state["schema"]
        root = c.grid(schema, c.ROOT)
        for i in range(2):
            root["children"].append(dict(id=f"node_extra{i}", componentName="Text"))
            root["props"]["layout"].append(dict(i=f".$node_extra{i}", y=110 + i * 6, x=0, w=20, h=6))
        after, _ = c.project_layout(schema, c.board_ids(state), IDS, "test")
        self.assertEqual([l["y"] for l in c.grid(after, c.ROOT)["props"]["layout"]][-3:], [107, 154, 160])

    def test_all_28_arrays(self):
        for i in range(7):
            for j in range(4):
                for fault in ("missing", "reorder", "duplicate", "omission"):
                    with self.subTest(leaf=i, array=j, fault=fault):
                        rel = relation()
                        leaf = rel["unitList"][i]["unitList"][0]
                        binding = leaf["relationUnit" if j < 2 else "format"]
                        parent, key = ((binding["filterUnitParamList"][0], "unitIdList") if j % 2
                                       else (binding, "dashboardUnitList"))
                        if fault == "missing":
                            del parent[key]
                        elif fault == "reorder":
                            parent[key].reverse()
                        elif fault == "duplicate":
                            parent[key].append(parent[key][0])
                        else:
                            parent[key].pop()
                        with self.assertRaises(UsageError):
                            c.link(rel, c.DRAFT_SUBJECT, list(c.TARGETS), IDS)

    def test_bad_identity_and_alias(self):
        for fault in ("subject", "name", "id", "alias", "catalog", "control", "instance"):
            state = fixture()
            pivot = state["units"][c.ORIGINAL[0]]
            if fault == "subject":
                pivot["dashboardModel"]["subjectId"] = 123
            elif fault == "name":
                pivot["unitName"] = "渠道-年级"
            elif fault == "id":
                pivot["unitMeasureList"][0]["fieldId"] = int(c.LEADS)
            elif fault == "alias":
                pivot["unitMeasureList"][-1]["showName"] = "14天沟通率"
            elif fault == "catalog":
                state["catalog"].pop()
            elif fault == "control":
                state["controls"].pop(c.CONTROLS[-1])
            else:
                pivot["unitMeasureList"][0]["uniqueKeyWithTimeStamp"] = "wrong"
            with self.subTest(fault=fault), self.assertRaises(UsageError):
                c.validate_pivots(state)
                c.semantic(state)
        with self.assertRaises(UsageError):
            c.unit_ids([IDS[0]] * 4)

    def test_cross_version_and_full_diff(self):
        state = fixture()
        online = published(state)
        key = next(iter(online["formulas"]))
        online = boot.remap(online, {key: "customized_9999999999999999999"})
        field = online["units"][c.ORIGINAL[0]]["unitMeasureList"][0]
        field["uniqueKeyWithTimeStamp"] = c.instance_key(c.LEADS, "new", 0)
        self.assertEqual(c.semantic(state), c.semantic(online))
        online["controls"][c.CONTROLS[-1]]["hidden"] = True
        online["units"][c.RELATION]["unitList"][0]["unitList"][0]["format"]["unitConfig"]["hidden"] = True
        online["schema"]["private"] = list(range(65))
        delta = list(c.differences(c.semantic(state), c.semantic(online)))
        self.assertEqual(len(delta), 3)
        self.assertEqual(len(list(c.differences([0] * 75, [1] * 75))), 75)
        field["uniqueKeyWithTimeStamp"] += "-different"
        self.assertNotEqual(c.semantic(state), c.semantic(online))

    def test_formula_collision_and_unknown_reference(self):
        state = fixture()
        keys = list(state["formulas"])
        state["formulas"][keys[1]]["columnName"] = state["formulas"][keys[0]]["columnName"]
        next(f for f in state["catalog"] if f["key"] == keys[1])["title"] = state["formulas"][keys[0]]["columnName"]
        with self.assertRaises(UsageError):
            c.semantic(state)
        state = fixture()
        state["schema"]["private"] = "customized_987654321"
        with self.assertRaises(UsageError):
            c.semantic(state)

    def test_clone_mapping(self):
        source = fixture()
        mapping = {c.PROD.dashboard_id: "dashboard_123", c.DRAFT_SUBJECT: "34567",
                   c.PARTNER: "unit_77777", c.CONTROLS[0]: "filter_88888"}
        clone = boot.remap(source, mapping)
        self.assertEqual(boot.compare_clone(source, clone, mapping), [])
        clone["units"][c.RELATION]["unitList"][0]["unitList"][0]["format"]["hidden"] = 123
        self.assertTrue(boot.compare_clone(source, clone, mapping))


class ValueTests(unittest.TestCase):
    def setUp(self):
        self.state = allocated_change(plan(fixture()))
        self.fault = None
        self.calls = []

    def request(self, uid, filters, draft, number):
        self.calls.append((uid, filters, draft, number))
        pivot = self.state["units"][uid]
        fields = pivot["unitDimensionList"] + pivot["unitMeasureList"]
        titles = [dict(paramId=f["fieldId"], name=f["showName"]) for f in fields]
        active_filter = any(f.get("filterValue") for f in filters)
        total = {f["fieldId"]: "10" if active_filter else "20" for f in pivot["unitMeasureList"]}
        row = dict(total)
        for dimension in pivot["unitDimensionList"]:
            row[dimension["fieldId"]] = "选值"
        value = dict(unitId=uid, title=titles, totalData=total, data=[row], hasMore=False)
        if self.fault:
            self.fault(value, uid, number)
        return value

    def verify(self):
        return c.verify_values(self.request, lambda key, draft: ["选值"], self.state, samples(),
                               IDS, public_filter_payload)

    def test_matrix_and_decimal_limits(self):
        checks = self.verify()
        self.assertEqual(len(checks), 8)
        self.assertEqual(len(self.calls), 43)
        self.assertEqual(sum(len(metrics) for case in checks for metrics in case["comparisons"].values()), 768)
        self.assertEqual(self.calls[0][1][0]["fieldId"], "695192")
        self.assertEqual(self.calls[0][1][0]["filterValue"], [])
        self.assertTrue(c.metric_equal("rate", Decimal("1"), Decimal("1.000001")))
        self.assertFalse(c.metric_equal("rate", Decimal("1"), Decimal("1.0000011")))
        with self.assertRaises(UsageError):
            c.metric_equal(c.LEADS, Decimal("1.1"), Decimal("1"))

    def test_invalid_data(self):
        for reason in ("empty", "more", "duplicate", "nan", "null", "alias", "drift", "wrong_total", "witness", "default"):
            def change(value, uid, number):
                if reason == "empty":
                    value["data"] = []
                if reason == "more":
                    value["hasMore"] = None
                if reason == "duplicate":
                    value["hasMore"] = number == 1
                if reason == "nan":
                    value["totalData"][c.LEADS] = "NaN"
                if reason == "null":
                    value["data"][0][c.LEADS] = None
                if reason == "alias":
                    value["title"][-1]["name"] = "wrong"
                if reason == "drift":
                    value["hasMore"] = number == 1
                    value["totalData"][c.LEADS] = str(number)
                if reason == "wrong_total" and uid == IDS[0]:
                    value["totalData"][c.LEADS] = "3"
                if reason == "witness" and uid == c.PARTNER:
                    value["data"][0]["695196"] = "其他"
                if reason == "default":
                    value["totalData"][c.LEADS] = "10"
            self.fault = change
            with self.subTest(reason=reason), self.assertRaises(UsageError):
                self.verify()

    def test_nullable_and_malformed_dimension_values(self):
        unit = self.state["units"][IDS[0]]
        dims = [f["fieldId"] for f in unit["unitDimensionList"]]
        titles = [dict(paramId=f["fieldId"], name=f["showName"])
                  for f in unit["unitDimensionList"] + unit["unitMeasureList"]]
        total = {f["fieldId"]: "10" for f in unit["unitMeasureList"]}

        def make_resp(dim_pairs):
            rows = []
            for d0, d1 in dim_pairs:
                row = dict(total)
                row[dims[0]] = d0
                row[dims[1]] = d1
                rows.append(row)
            return dict(unitId=unit["unitId"], title=titles, totalData=total, data=rows, hasMore=False)

        res = c.read_values(lambda *_: make_resp([(None, "部门A"), ("渠道B", "")]), unit, [], draft=True)
        self.assertEqual(res["rows"], [{dims[0]: "", dims[1]: "部门A"}, {dims[0]: "渠道B", dims[1]: ""}])
        with self.assertRaisesRegex(UsageError, "Filter witness"):
            c.witness(res, dims[0], "渠道B")
        res_empty = c.read_values(lambda *_: make_resp([("渠道B", None)]), unit, [], draft=True)
        with self.assertRaisesRegex(UsageError, "Filter witness"):
            c.witness(res_empty, dims[1], "部门A")
        for bad_val in (True, False, 1.5, ["x"], {"other": "x"}):
            with self.subTest(bad_val=bad_val), self.assertRaisesRegex(UsageError, "Null or malformed dimension value"):
                c.read_values(lambda *_, v=bad_val: make_resp([(v, "部门A")]), unit, [], draft=True)

    def test_collapsed_pivot_witness_rules(self):
        collapsed_unit = self.state["units"][IDS[1]]  # 渠道细分-年级, isOpen=0
        self.assertEqual(collapsed_unit["format"]["isOpen"], 0)
        dims = [f["fieldId"] for f in collapsed_unit["unitDimensionList"]]
        titles = [dict(paramId=f["fieldId"], name=f["showName"])
                  for f in collapsed_unit["unitDimensionList"] + collapsed_unit["unitMeasureList"]]
        total = {f["fieldId"]: "10" for f in collapsed_unit["unitMeasureList"]}

        def make_resp(dim_pairs):
            rows = []
            for d0, d1 in dim_pairs:
                row = dict(total)
                row[dims[0]] = d0
                row[dims[1]] = d1
                rows.append(row)
            return dict(unitId=collapsed_unit["unitId"], title=titles, totalData=total, data=rows, hasMore=False)

        res = c.read_values(lambda *_: make_resp([("私域", ""), ("APP", None)]), collapsed_unit, [], draft=True)
        self.assertEqual(res["collapsed_dimension_ids"], [dims[1]])
        c.witness(res, dims[1], "高二")
        with self.assertRaisesRegex(UsageError, "Filter witness"):
            c.witness(c.read_values(lambda *_: make_resp([("私域", "高一")]), collapsed_unit, [], draft=True),
                      dims[1], "高二")
        with self.assertRaisesRegex(UsageError, "Filter witness"):
            c.witness(c.read_values(lambda *_: make_resp([("", "")]), collapsed_unit, [], draft=True),
                      dims[0], "私域")


class FakeLive:
    def __init__(self, state, fault=None):
        self.current = deepcopy(state)
        self.allocated = {}
        self.fault = fault
        self.calls = []
        self.page = SimpleNamespace(url="https://udata.baijia.com/taitan/?dashboardId=" + c.PROD.dashboard_id
                                    + "&htmlId=html_123")
        self.online = None

    def draft(self):
        if self.fault == (len(self.calls), "read"):
            raise TimeoutError
        return deepcopy(self.current)

    def public(self):
        return deepcopy(self.online)

    def detail(self, uid):
        return deepcopy(self.allocated[uid])

    def request_body(self, endpoint, payload, before):
        return payload

    def values(self, state, p, ids):
        if self.fault == (6, "values"):
            raise UsageError("bad values")
        return [{}] * 8

    def send(self, endpoint, body, before, observations):
        self.calls.append(endpoint)
        observations.append(dict(endpoint=endpoint))
        fault = self.fault[1] if self.fault and len(self.calls) == self.fault[0] else None
        if fault in ("before", "timeout"):
            raise TimeoutError
        if endpoint == c.ENDPOINTS[0]:
            uid = IDS[len(self.allocated)]
            self.allocated[uid] = dict(deepcopy(body), unitId=uid)
            if fault == "after":
                raise TimeoutError
            if fault == "third":
                self.allocated[uid]["unitName"] = "unexpected"
            return {"data": uid}
        if endpoint == c.ENDPOINTS[1]:
            self.current["schema"] = deepcopy(body)
            if len(self.calls) == 5:
                self.current["units"].update(deepcopy(self.allocated))
            else:
                for key in self.allocated:
                    self.current["units"].pop(key)
        else:
            self.current["units"][c.RELATION] = deepcopy(body)
        if fault == "third":
            self.current["units"][c.RELATION]["unexpected"] = True
        refresh(self.current)
        if fault == "after":
            raise TimeoutError
        return {}


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = fixture()
        self.plan = plan(self.state)

    def transact(self, fault=None, sandbox=False):
        live = FakeLive(self.state, fault)
        transaction = cmd.Transaction(live, self.plan, self.root / f"{fault}.json")
        result = transaction.run(sandbox=sandbox)
        return live, result

    def test_rehearsal_and_one_shot(self):
        live, receipt = self.transact(sandbox=True)
        self.assertTrue(receipt["ok"], receipt.get("error"))
        self.assertEqual(live.calls, [c.ENDPOINTS[0]] * 4 + list(c.ENDPOINTS[1:]) + list(reversed(c.ENDPOINTS[1:])))
        self.assertEqual(live.current, self.state)
        self.assertEqual([x["id"] for x in receipt["orphaned_resources"]], IDS[::-1])
        self.assertEqual([x["write_calls"] for x in receipt["drift_probes"]], [0, 0, 0])
        self.assertFalse(receipt["registry_promoted"])
        with self.assertRaises(UsageError):
            self.transact(sandbox=True)

    def test_failures_at_six_steps(self):
        for step in range(1, 7):
            for fault in ("before", "timeout", "after", "third", "read"):
                with self.subTest(step=step, fault=fault):
                    live, receipt = self.transact((step, fault))
                    self.assertFalse(receipt["ok"])
                    if step <= 4 or fault in ("third", "read"):
                        self.assertEqual(len(live.calls), step)
                        self.assertEqual(receipt["recovery"], "blocked_uncertain_state")
                    else:
                        self.assertEqual(receipt["recovery"], "restored")
                        self.assertEqual(live.current, self.state)

    def test_recovery_failures_and_value_error(self):
        for fault in ((7, "third"), (8, "read"), (7, "before")):
            live, receipt = self.transact(fault, sandbox=True)
            self.assertEqual(len(live.calls), fault[0])
            self.assertEqual(receipt["recovery"], "blocked")
        live, result = self.transact((6, "values"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["recovery"], "restored")
        self.assertEqual(live.current, self.state)

    def test_lock_and_tampered_evidence(self):
        digest = load_capability_registry()["registry_sha256"]
        with dashboard_write_lock(self.root, c.PROD.dashboard_id, "a" * 64, digest):
            with self.assertRaises(UsageError), dashboard_write_lock(self.root, c.PROD.dashboard_id, "b" * 64, digest):
                self.fail("concurrent writer")
        artifact = dict(artifact_type=cmd.PLAN, operation=c.OPERATION, status="ready")
        artifact["plan_sha256"] = artifact_sha256(artifact, "plan_sha256")
        artifact["status"] = "blocked"
        path = self.root / "changed.json"
        cmd.save_new(path, artifact)
        with self.assertRaises(UsageError):
            cmd.checked_artifact(path, cmd.PLAN, "plan_sha256", artifact["plan_sha256"])

    def test_verify_release_is_read_only(self):
        live, applied = self.transact()
        self.assertTrue(applied["ok"])
        self.plan["published"] = published(self.state)
        live.online = published(live.current, "version_777")
        publication = dict(publish_receipt_sha256="c" * 64, version_description="渠道模块")
        before = list(live.calls)
        result = cmd.verify_release(live, self.plan, applied, publication)
        self.assertTrue(result["fully_verified"], result)
        live.online["release"]["versionDescription"] = "wrong"
        self.assertFalse(cmd.verify_release(live, self.plan, applied, publication)["fully_verified"])
        self.assertEqual(before, live.calls)

    def test_publish_once_and_warning(self):
        live, applied = self.transact()
        self.plan["published"] = live.online = published(self.state)
        self.plan["published_evidence"] = cmd.evidence(live.online)
        config = dict(live.current["metadata"], dashboardHtmlJson=json.dumps(live.current["schema"]), htmlId="html_123")
        with patch.object(cmd.rates, "checked_config", return_value=config), \
                patch.object(cmd, "registry_for", return_value=self.plan["registry_sha256"]), \
                patch.object(cmd.rates, "post_json", return_value={"data": ["warning"]}) as warn, \
                patch.object(cmd, "_recorded_post", return_value={"status": "success"}) as send, \
                patch.object(cmd, "version_row", return_value={"versionId": "version_777"}):
            blocked = cmd.publish(live, self.plan, applied, "渠道模块", self.root / "warn.json")
            self.assertFalse(blocked["submitted"])
            send.assert_not_called()
            warn.return_value = {"data": []}
            def release(*args):
                live.online = published(live.current, "version_777")
                return {"status": "success", "data": {"versionId": "version_777"}}
            send.side_effect = release
            journal = self.root / "publication.json"
            result = cmd.publish(live, self.plan, applied, "渠道模块", journal)
            self.assertTrue(result["fully_verified"], result.get("error"))
            with self.assertRaises(UsageError):
                cmd.publish(live, self.plan, applied, "渠道模块", journal)
            send.assert_called_once()
            live.online = published(self.state)
            send.side_effect = TimeoutError()
            result = cmd.publish(live, self.plan, applied, "渠道模块", self.root / "uncertain.json")
            self.assertEqual(result["status"], "publish_requested_unverified")
            self.assertFalse(result["fully_verified"])
            self.assertFalse(result["accepted"])

    def test_active_version_switch_and_layout_auto_link(self):
        live, applied = self.transact()
        self.plan["published"] = published(self.state)
        live.online = published(live.current, "version_777")
        publication = dict(publish_receipt_sha256="c" * 64, version_description="渠道模块")
        with patch.object(live, "public", side_effect=[live.online, published(live.current, "version_778")]):
            self.assertFalse(cmd.verify_release(live, self.plan, applied, publication)["fully_verified"])
        live = FakeLive(self.state)
        write = live.send
        def automatic_link(endpoint, body, before, observations):
            reply = write(endpoint, body, before, observations)
            if endpoint == c.ENDPOINTS[1]:
                live.current["units"][c.RELATION] = c.link(relation(), c.DRAFT_SUBJECT, list(c.TARGETS), IDS)
            return reply
        live.send = automatic_link
        result = cmd.Transaction(live, self.plan, self.root / "autolink.json").run(sandbox=False)
        self.assertEqual(result["recovery"], "blocked_uncertain_state")
        self.assertEqual(len(live.calls), 5)
        self.assertTrue(result["differences"])

    def test_plan_complete_differences_and_double_read(self):
        live = FakeLive(self.state)
        live.online = published(self.state)
        live.options = lambda key, draft: ["选值"]
        target = dict(mode="production", dashboard_id=c.PROD.dashboard_id, dashboard_name=c.PROD.dashboard_name)
        registry = load_capability_registry()["registry_sha256"]
        with patch.object(cmd, "folder_snapshot", return_value={"snapshot_sha256": "d" * 64}), \
                patch.object(c, "SCHEMA_SHA", c.sha(self.state["schema"])), \
                patch.object(c, "PROFILE_SHA", self.state["hashes"]["profile_sha256"]), \
                patch.object(c, "COMPARABLE_RELATION_SHA", c.sha(c.comparable(relation()))):
            ready = cmd.plan_for(live, target, registry, pinned=samples())
            self.assertEqual(ready["status"], "ready", ready["blocked_reasons"])
            cmd.check_fresh(live, ready, registry)
            live.online["schema"]["hidden"] = {str(i): i for i in range(65)}
            live.current["schema"]["hidden"] = {str(i): -1 for i in range(65)}
            blocked = cmd.plan_for(live, target, registry, pinned=samples())
            self.assertEqual(blocked["status"], "blocked")
            self.assertEqual(len(blocked["differences"]), 65)
            with self.assertRaises(UsageError):
                cmd.check_fresh(live, ready, registry)
            self.assertEqual(live.calls, [])

    def test_cross_unit_instance_keys_and_same_unit_duplicate(self):
        state = deepcopy(self.state)
        partner = state["units"][c.PARTNER]
        region = state["units"][c.ORIGINAL[3]]
        for p_m, r_m in zip(partner["unitMeasureList"], region["unitMeasureList"]):
            r_m["uniqueKeyWithTimeStamp"] = p_m["uniqueKeyWithTimeStamp"]
        self.assertEqual(list(c.differences(c.semantic(state), c.semantic(published(state)))), [])
        bad = deepcopy(state)
        bad["units"][c.PARTNER]["unitMeasureList"][1]["uniqueKeyWithTimeStamp"] = (
            bad["units"][c.PARTNER]["unitMeasureList"][0]["uniqueKeyWithTimeStamp"]
        )
        with self.assertRaisesRegex(UsageError, "Unbound or repeated field instance"):
            c.instance_aliases(bad, {})

    def test_legacy_region_and_partner_baseline_tolerance(self):
        state = deepcopy(self.state)
        state["units"][c.ORIGINAL[3]]["unitMeasureList"][1].setdefault("format", {}).setdefault(
            "conditionFormat", {}
        ).setdefault("progressBarFormat", {})["color"] = "#7ed321"
        state["units"][c.PARTNER]["unitMeasureList"][1].setdefault("format", {}).setdefault(
            "conditionFormat", {}
        ).setdefault("progressBarFormat", {})["color"] = "#7ed321"
        state["units"][c.PARTNER]["unitMeasureList"][0]["sortValue"] = None
        for uid in c.ORIGINAL[:3]:
            state["units"][uid]["unitMeasureList"][1].setdefault("format", {}).setdefault(
                "conditionFormat", {}
            ).setdefault("progressBarFormat", {})["color"] = "#89e234"
        self.assertEqual(c.validate_pivots(state), [*c.ORIGINAL, c.PARTNER])
        # New pivot must strictly match reference color and sortValue.
        strict_fail = deepcopy(state)
        new_units = dict(strict_fail["units"])
        ids = ["unit_901", "unit_902", "unit_903", "unit_904"]
        planned = c.design(strict_fail, "seed_tolerance")
        for uid, unit in zip(ids, planned["pivots"]):
            u = deepcopy(unit)
            u["unitId"] = uid
            new_units[uid] = u
        strict_fail["units"] = new_units
        rid = c.relation_id(strict_fail)
        strict_fail["units"][rid] = c.link(
            strict_fail["units"][rid], strict_fail["subject"], [c.PARTNER, *c.ORIGINAL], ids
        )
        new_units["unit_901"]["unitMeasureList"][1]["format"]["conditionFormat"]["progressBarFormat"]["color"] = "#7ed321"
        with self.assertRaisesRegex(UsageError, "Metric format or definition changed"):
            c.validate_pivots(strict_fail, ids)

    def test_prefilter_task_id_change_does_not_trip_freshness(self):
        live = FakeLive(self.state)
        live.online = published(self.state)
        live.options = lambda key, draft: ["选值"]
        target = dict(mode="production", dashboard_id=c.PROD.dashboard_id, dashboard_name=c.PROD.dashboard_name)
        registry = load_capability_registry()["registry_sha256"]
        with patch.object(cmd, "folder_snapshot", return_value={"snapshot_sha256": "d" * 64}), \
                patch.object(c, "SCHEMA_SHA", c.sha(self.state["schema"])), \
                patch.object(c, "PROFILE_SHA", self.state["hashes"]["profile_sha256"]), \
                patch.object(c, "COMPARABLE_RELATION_SHA", c.sha(c.comparable(relation()))):
            ready = cmd.plan_for(live, target, registry, pinned=samples())
            self.assertEqual(ready["status"], "ready", ready["blocked_reasons"])
            live.current["units"][c.RELATION]["unitList"][0]["unitList"][0]["format"]["unitConfig"][
                "unitDimensionList"
            ][0]["format"]["preFilterTaskId"] = ";999999"
            live.current["units"][c.RELATION]["unitList"][0]["unitList"][0]["relationUnit"]["unitConfig"][
                "unitDimensionList"
            ][0]["format"]["preFilterTaskId"] = ";999999"
            live.current["html_id"] = "html_999"
            cmd.check_fresh(live, ready, registry)

    def test_live_send_reuses_sealed_body_sha256(self):
        live = cmd.Live(object(), c.PROD, c.FOLDER)
        configs = [
            dict(dashboardId=c.PROD.dashboard_id, dashboardName=c.PROD.dashboard_name,
                 htmlId="html_101", dashboardHtmlJson=json.dumps(self.state["schema"])),
            dict(dashboardId=c.PROD.dashboard_id, dashboardName=c.PROD.dashboard_name,
                 htmlId="html_202", dashboardHtmlJson=json.dumps(self.state["schema"])),
        ]
        posted = []

        def fake_post(page, url, body, observations):
            posted.append((url, body))
            observations.append(dict(url=url, payload_sha256=c.sha(body)))
            return {"status": "success"}

        with patch.object(cmd.rates, "checked_config", side_effect=configs), \
                patch.object(cmd, "_recorded_post", side_effect=fake_post):
            body = live.request_body(c.ENDPOINTS[1], self.state["schema"], self.state)
            observations = []
            live.send(c.ENDPOINTS[1], body, self.state, observations)
            self.assertEqual(body["htmlId"], "html_202")
            self.assertEqual(observations[0]["payload_sha256"], c.sha(body))
            self.assertEqual(posted[0][1]["htmlId"], "html_202")


class PreflightTests(unittest.TestCase):
    def apply_arguments(self):
        return [
            "apply-qingcheng-process-channel-tabs", "--domain", "qingcheng",
            "--dashboard-id", c.PROD.dashboard_id, "--expected-dashboard-name", "过程数据",
            "--plan", str(cmd.ROOT / "missing-preflight-plan.json"), "--plan-sha256", "a" * 64,
            "--output", str(cmd.ROOT / "preflight-test-output.json"),
        ]

    def test_apply_requires_confirmation_before_browser(self):
        with patch.object(cmd.rates, "import_playwright") as browser, patch("sys.stderr") as stderr:
            with self.assertRaises(SystemExit) as error:
                build_parser().parse_args(self.apply_arguments())
            self.assertEqual(error.exception.code, 2)
            self.assertIn("--confirm-production-write", stderr.write.call_args.args[0])
            browser.assert_not_called()

    def test_apply_rejects_missing_plan_before_browser(self):
        args = build_parser().parse_args([*self.apply_arguments(), "--confirm-production-write"])
        with patch.object(cmd.rates, "import_playwright") as browser:
            with self.assertRaisesRegex(UsageError, "Unable to read QingchengProcessChannelTabsPlan JSON"):
                args.func(args)
            browser.assert_not_called()

    def test_apply_blocked_before_browser(self):
        args = build_parser().parse_args([*self.apply_arguments(), "--confirm-production-write"])
        registry = load_capability_registry()
        capability = next(item for item in registry["capabilities"] if item["operation"] == c.OPERATION)
        capability.update(maturity="unverified", write_policy="blocked", readback_coverage="none")
        with patch.object(cmd, "load_capability_registry", return_value=registry), \
                patch("read_dashboard.draft_guard.load_capability_registry", return_value=registry), \
                patch.object(cmd.rates, "import_playwright") as browser:
            with self.assertRaisesRegex(UsageError, "Missing verified write capability"):
                args.func(args)
            browser.assert_not_called()

    def test_sandbox_identity(self):
        args = SimpleNamespace(mode="sandbox", domain="qingcheng", sandbox_dashboard_id=c.PROD.dashboard_id,
                               expected_dashboard_name=c.SANDBOX_NAME, build_receipt=Path("receipt.json"))
        with self.assertRaises(UsageError):
            cmd.scope(args)
        args.sandbox_dashboard_id = "dashboard_789"
        self.assertEqual(cmd.scope(args)["mode"], "sandbox")
        args.bootstrap_in_folder_id = c.FOLDER["folder_id"]
        with self.assertRaises(UsageError):
            cmd.scope(args)
        args.domain = "market_consultant"
        with self.assertRaises(UsageError):
            cmd.scope(args)

    def test_gray_or_multiple_active_versions(self):
        row = dict(versionId=c.VERSION, versionStatus=1, isGrayscale=0, dashboardId=c.PROD.dashboard_id,
                   dashboardName=c.PROD.dashboard_name)
        for rows in ([row, row], [row, dict(row, isGrayscale=1)], [dict(row, isGrayscale=1)], []):
            with patch.object(cmd.rates, "post_json", return_value={"data": rows}), self.assertRaises(UsageError):
                cmd.version_row(None, c.PROD)

    def test_publish_warn_online_flag_and_rejections(self):
        state = fixture()
        p = plan(state)
        p["published"] = published(state)
        p["published_evidence"] = cmd.evidence(p["published"])
        live = FakeLive(state)
        live.online = p["published"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            applied = cmd.Transaction(live, p, root / "apply.json").run(sandbox=False)
            self.assertTrue(applied["ok"])
            config = dict(live.current["metadata"], dashboardHtmlJson=json.dumps(live.current["schema"]),
                          htmlId="html_123")
            for idx, bad_data in enumerate((
                {"online": 1, "grayscale": 1},
                {"online": 2, "grayscale": 0},
                {"online": 1, "grayscale": 0, "extra": 1},
                ["warning"],
            )):
                with self.subTest(bad_data=bad_data), \
                        patch.object(cmd.rates, "checked_config", return_value=config), \
                        patch.object(cmd, "registry_for", return_value=p["registry_sha256"]), \
                        patch.object(cmd.rates, "post_json", return_value={"data": bad_data, "errorCode": 0}), \
                        patch.object(cmd, "_recorded_post") as send:
                    res = cmd.publish(live, p, applied, "渠道模块", root / f"bad-{idx}.json")
                    self.assertFalse(res["submitted"])
                    self.assertEqual(res["status"], "blocked")
                    self.assertEqual(res["error"], "Unreviewed publish warning.")
                    send.assert_not_called()

            def release(*args):
                live.online = published(live.current, "version_888")
                return {"status": "success", "data": {"versionId": "version_888"}}

            with patch.object(cmd.rates, "checked_config", return_value=config), \
                    patch.object(cmd, "registry_for", return_value=p["registry_sha256"]), \
                    patch.object(cmd.rates, "post_json",
                                 return_value={"data": {"online": 1, "grayscale": 0}, "errorCode": 0}), \
                    patch.object(cmd, "_recorded_post", side_effect=release) as send, \
                    patch.object(cmd, "version_row", return_value={"versionId": "version_888"}):
                ok_res = cmd.publish(live, p, applied, "渠道模块", root / "ok.json")
                self.assertTrue(ok_res["fully_verified"], ok_res.get("error"))
                send.assert_called_once()

    def test_live_options_online_filters_nonempty_values(self):
        live = cmd.Live(object(), c.PROD, c.FOLDER)
        children = [
            {"label": "空"},
            {"value": "  "},
            {"value": 123},
            {"value": "选项A"},
            {"value": "选项A"},
            {"value": "选项B"},
        ]
        with patch.object(cmd.rates, "post_json", return_value={"data": {"f_1": {"children": children}}}):
            self.assertEqual(live.options("f_1", False), ["选项A", "选项B"])
        with patch.object(cmd.rates, "post_json", return_value={"data": {"f_1": {"children": [{"label": "无"}]}}}), \
                self.assertRaisesRegex(UsageError, "no observed nonempty candidate value"):
            live.options("f_1", False)

    def test_publish_journal_for_preserves_blocked_and_blocks_submitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            attempts = Path(tmp)
            plan_sha = "a" * 64
            reg = "f" * 64
            with patch.object(cmd, "ATTEMPTS", attempts):
                primary = cmd.attempt_path(c.PROD.dashboard_id, plan_sha, "publish")
                self.assertEqual(cmd.publish_journal_for(plan_sha, reg), (primary, None))
                blocked = dict(artifact_type=cmd.PUBLISH, operation=c.OPERATION, status="blocked",
                               submitted=False, accepted=False, writes=[])
                blocked["receipt_sha256"] = artifact_sha256(blocked, "receipt_sha256")
                cmd.save_new(primary, blocked)
                alt = cmd.attempt_path(c.PROD.dashboard_id, plan_sha, f"publish-{reg[:12]}")
                self.assertEqual(cmd.publish_journal_for(plan_sha, reg), (alt, blocked["receipt_sha256"]))
            with patch.object(cmd, "ATTEMPTS", attempts / "submitted"):
                sub_primary = cmd.attempt_path(c.PROD.dashboard_id, plan_sha, "publish")
                submitted = dict(artifact_type=cmd.PUBLISH, operation=c.OPERATION, status="publish_requested_unverified",
                                 submitted=True, accepted=False, writes=[])
                submitted["receipt_sha256"] = artifact_sha256(submitted, "receipt_sha256")
                cmd.save_new(sub_primary, submitted)
                with self.assertRaisesRegex(UsageError, "already submitted or uncertain"):
                    cmd.publish_journal_for(plan_sha, reg)

    def test_publish_preflight_allows_refreshed_release_registry_while_apply_stays_strict(self):
        live_registry = load_capability_registry()["registry_sha256"]
        old_registry = "1" * 64
        state = fixture()
        p = plan(state)
        p.update(
            artifact_type=cmd.PLAN, operation=c.OPERATION, status="ready",
            scope=dict(mode="production", dashboard_id=c.PROD.dashboard_id, dashboard_name=c.PROD.dashboard_name),
            registry_sha256=old_registry, sources={"stale": "2" * 64},
            blocked_reasons=[], differences=[], build_receipt_sha256=None,
            domain="qingcheng", owner=cmd.OWNER, model=c.MODEL, folder=c.FOLDER,
            capability=dict(maturity="verified", write_policy="allowlisted", readback_coverage="full"),
            published=published(state),
        )
        p["plan_sha256"] = artifact_sha256(p, "plan_sha256")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempts = root / "attempts"
            out_dir = root / "out"
            out_dir.mkdir()
            plan_path = out_dir / "plan.json"
            cmd.save_new(plan_path, p)
            live = FakeLive(state)
            applied = cmd.Transaction(live, p, attempts / c.PROD.dashboard_id / p["plan_sha256"] / "apply.json").run(sandbox=False)
            self.assertTrue(applied["ok"])
            applied["receipt_sha256"] = artifact_sha256(applied, "receipt_sha256")
            apply_path = out_dir / "apply.json"
            cmd.save_new(apply_path, applied)
            # Replace journal copy with exact sealed applied artifact.
            journal_apply = attempts / c.PROD.dashboard_id / p["plan_sha256"] / "apply.json"
            journal_apply.write_text(apply_path.read_text(encoding="utf-8"), encoding="utf-8")
            with patch.object(cmd, "ROOT", root), patch.object(cmd, "ATTEMPTS", attempts):
                pub_args = SimpleNamespace(
                    mode="publish", domain="qingcheng", sandbox=False,
                    dashboard_id=c.PROD.dashboard_id, expected_dashboard_name=c.PROD.dashboard_name,
                    plan=plan_path, plan_sha256=p["plan_sha256"],
                    apply_receipt=apply_path, receipt_sha256=applied["receipt_sha256"],
                    release_registry_sha256=live_registry, version_description="发布说明",
                    confirm_publish=True, output=out_dir / "pub.json", artifacts_dir=out_dir / "art",
                )
                _, reg_out, _, _, _, _ = cmd.preflight(pub_args)
                self.assertEqual(reg_out, live_registry)
                apply_args = SimpleNamespace(
                    mode="apply", domain="qingcheng", sandbox=False,
                    dashboard_id=c.PROD.dashboard_id, expected_dashboard_name=c.PROD.dashboard_name,
                    plan=plan_path, plan_sha256=p["plan_sha256"],
                    confirm_production_write=True, output=out_dir / "apply-out.json", artifacts_dir=out_dir / "art",
                )
                with self.assertRaisesRegex(UsageError, "exact reviewed, unblocked plan"):
                    cmd.preflight(apply_args)


if __name__ == "__main__":
    unittest.main()
