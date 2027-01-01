"""Offline tests for the Qingcheng operations profile. No credential or live dashboard dependency."""
from __future__ import annotations

import sys
from copy import deepcopy
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard import dashboard_dataset_rebind as rebind
from read_dashboard import qingcheng_ops_rebind as ops
from read_dashboard.commands import ops_native_filters as native
from read_dashboard.commands import ops_rebind_stage as stage
from read_dashboard.commands import ops_channel_tabs as tabs


def selection(mid):
    panel = ops.PANELS[mid]
    return dict(
        rebind_profile=ops.PROFILE, domain="qingcheng", dashboard_id=ops.DASHBOARD,
        dashboard_name="青橙运营侧看板", owner="lvshuai01", source_model_id=mid, source_subject_id=123,
        target_model_id=panel.target_model, target_dataset_name=panel.target_name,
        target_model_list_key=panel.target_key, target_unit_ids=sorted(panel.ids),
        verification_filters=[dict(field_name="qici", filter_id=panel.period_id, values=["20261218期"])],
    )


def filters(panel, uid):
    if uid in panel.channel_tabs:
        name = "channel_1" if panel.target_model == 3761 else "channel_map_1"
        value = ops.CATEGORIES[panel.channel_tabs.index(uid)]
        return [dict(relationType="and", childrenList=[
            dict(fieldId=panel.source_channels[0], showName=name,
                 uniqueKeyWithTimeStamp=panel.source_channels[0] + "-timestamp",
                 format=dict(condition="in", filterValue=[value], isDisplayFilter=0, displayFilterName=name)),
            dict(fieldId="grp", showName="xiaozu", format=dict(displayFilterName="小组", filterValue=[])),
        ])]
    if uid == ops.COURSE:
        return [dict(fieldId=panel.source_channels[1], showName="channel_map_2",
                     format=dict(condition="in", isDisplayFilter=1, displayFilterName="二级渠道",
                                 isSelectAll=1, filterValue=[]))]
    return []


def schema(panel):
    nodes = [dict(props=dict(settings=dict(unitId=u, filterConfigList=filters(panel, u)),
                             colWidthsConfigPivot={"grp": 97, "customized_23": 62},
                             headerStyle=dict(bgColor="rgba(74,144,226,0.35)", fontSize=10)))
             for u in sorted(panel.ids)]
    return {"componentsTree": [{"children": nodes}, {"props": {"settings": {"unitId": "unit_999"},
                                                             "colWidthsConfigPivot": {"grp": 12}}}]}


class OperationsRebindTest(unittest.TestCase):
    def test_historical_totals_reject_semantic_drift_and_allow_sub_cent_noise(self):
        def report(value):
            return {"unit": dict(columns=3, count="2508", period="20261106期", num_local_conditions=0,
                                 ordered_totals=[value])}
        field = dict(showName="总退费", fieldId="x", format=dict(numberType=1, decimalPlaces=2))
        units = {"unit": dict(unitMeasureList=[field])}
        delta = tabs.compare_totals(units, report("149819.09"), report("149819.09000000003"))
        self.assertEqual(delta["max_gap"], "3E-11")
        self.assertEqual(delta["count"], 1)
        for old, new in [("149819.09", "149819.0901"), ("10.004999999999999", "10.005"),
                         ("1", None), ("0", "0.00000000000000001"), ("NaN", "NaN")]:
            with self.assertRaises(UsageError):
                tabs.compare_totals(units, report(old), report(new))
        field["showName"] = "退费人数"
        with self.assertRaises(UsageError):
            tabs.compare_totals(units, report("100"), report("100.00000000000001"))

    def test_only_reviewed_middle_slot_and_target_are_retired(self):
        slots = []
        ids = ["unit_11", "unit_22", "unit_33"]
        for i, (label, uid) in enumerate(zip(["渠道汇总", "公域", "抖音私信"], ids)):
            node = dict(componentName="PivotTable", id=f"node_{i}", props=dict(
                headerStyle=dict(bgColor="blue"), settings=dict(unitId=uid)))
            slots.append(dict(label=label, key=f"k{i}", children=dict(type="JSSlot", value=[node]),
                              layouts=[dict(i=".$"+node["id"])]))
        obj = dict(componentsTree=[dict(componentName="SingleTabs", id="tab",
                                       props=dict(componentName="标题", list=slots))])
        original = deepcopy(obj)
        args = ("tab", "标题", ["渠道汇总", "公域", "抖音私信"], "k1", "node_1", ids[1], ids)
        projected = tabs.without_slot(obj, *args)
        self.assertEqual(original, obj)
        self.assertEqual([slots[0], slots[2]], tabs.tab(projected, "tab")["list"])
        for pos, val in [(0,"other"), (3,"k0"), (4,"node_2"), (5,ids[0]), (6,ids[::-1])]:
            bad = list(args)
            bad[pos] = val
            with self.assertRaises(UsageError):
                tabs.without_slot(obj, *bad)
        config = dict(dashboardUnitList=ids, filterUnitParamList=[dict(unitIdList=ids, fieldId="dim")],
                      unitConfig=dict(unitDimensionList=[dict(fieldId="dim")]))
        relation = dict(unitList=[dict(relationUnit=config, format=deepcopy(config))])
        kept = tabs.unlink(relation, ids, ids[1], 1)
        for k in ("relationUnit", "format"):
            leaf = kept["unitList"][0][k]
            self.assertEqual([ids[0], ids[2]], leaf["dashboardUnitList"])
            self.assertEqual([ids[0], ids[2]], leaf["filterUnitParamList"][0]["unitIdList"])
        relation["unitList"][0]["format"]["dashboardUnitList"] = ids[1:]
        with self.assertRaises(UsageError):
            tabs.unlink(relation, ids, ids[1], 1)

    def test_douyin_split_and_retained_scope(self):
        for panel in ops.PANELS.values():
            uid = panel.channel_tabs[3]
            tree = filters(panel, uid)
            fields = tree[0]["childrenList"]
            fields[0].update(showName="channel_map_1", fieldId=panel.target_channels[0])
            fields[0]["format"]["isDisplayFilter"] = 0
            fields[1]["format"]["isDisplayFilter"] = 1
            updated = stage.douyin_fields(fields, panel.target_channels[1])
            self.assertEqual([["信息流"], ["抖音私信"], []], [f["format"]["filterValue"] for f in updated])
            self.assertEqual(["抖音私信"],fields[0]["format"]["filterValue"])
            self.assertEqual(fields[1], updated[-1])
            self.assertNotIn(panel.channel_tabs[1], panel.retained().ids)
            self.assertEqual(panel.retained().ids, panel.ids - {panel.channel_tabs[1]})
            fields[0]["format"]["filterValue"] = ["信息流"]
            with self.assertRaises(UsageError):
                stage.douyin_fields(fields, panel.target_channels[1])

    def test_slot_apply_scope_and_immutable_evidence(self):
        from types import SimpleNamespace
        from pathlib import Path
        for domain, sandbox in (("market_consultant", False), ("qingcheng", True)):
            with self.assertRaises(UsageError):
                tabs.cmd_ops_channel_tabs(SimpleNamespace(rebind_mode="apply", domain=domain,
                    sandbox=sandbox, output=Path("not_used.json")), {"selection": tabs.SCOPE})
        self.assertEqual(64, len(tabs.registry(False)))
        self.assertNotEqual(tabs.SB, tabs.SCOPE)
    def test_native_link_replaces_both_trees_and_parent_without_changing_selection(self):
        for panel in ops.PANELS.values():
            for uid in stage.fixed_ids(panel):
                template = filters(panel, uid)
                if uid == ops.COURSE:
                    template[0]["fieldId"] = "694575"
                    template[0]["format"]["displayFilterName"] = "渠道"
                    template[0]["filterUnitId"] = "filter_1"
                else:
                    template[0]["filterUnitId"] = "filter_relation_1"
                    for j, row in enumerate(template[0]["childrenList"]):
                        row.update(filterUnitId=f"filter_{j+2}", parentFilterId="filter_relation_1")
                        row["format"]["isDisplayFilter"] = j
                        row["format"]["preFilterValueList"] = ["old"]
                    template[0]["childrenList"][0]["showName"] = "channel_map_1"
                unit = dict(unitId=uid, unitFilterList=deepcopy(template))
                slot = dict(unitId=uid, componentType="u_pivot", filterConfigList=deepcopy(template))
                layout = dict(componentsTree=[slot])
                mapping = {v["filterUnitId"]: f"unit_{i+100}" if v.get("childrenList") else f"filter_{i+100}"
                           for i, v in enumerate(stage.nodes(template))}
                old_values = [f["format"].get("filterValue") for f in stage.nodes(template) if "format" in f]
                with self.assertRaises(UsageError):
                    stage.mount_ids(deepcopy(unit), deepcopy(layout), {})
                stage.mount_ids(unit, layout, mapping)
                self.assertEqual(slot["filterConfigList"], unit["unitFilterList"])
                group, leaves = stage.index_tree(unit["unitFilterList"], uid)
                self.assertEqual(old_values, [f["format"].get("filterValue") for f in leaves])
                self.assertTrue(all("preFilterValueList" not in f["format"] for f in leaves))
                if group:
                    self.assertEqual("unit_100", group["filterUnitId"])
                    self.assertEqual(["filter_101", "filter_102"], [f["filterUnitId"] for f in leaves])
                    self.assertTrue(all(f["parentFilterId"] == "unit_100" for f in leaves))

    def test_unbound_or_cross_panel_completion_blocked(self):
        for mid in (2064, 2460):
            s = selection(mid)
            s["complete_native_controls"] = dict(plan="../wrong.plan.json", receipt="bad.receipt.json",
                                                  plan_sha256="a" * 64, receipt_sha256="b" * 64)
            with self.assertRaises(UsageError):
                rebind.validate_selection(s, "qingcheng", sandbox=False)

    def test_reviewed_sandbox_can_only_support_proven_operation(self):
        self.assertEqual(len(stage.verified_proof()), 64)
        self.assertEqual(len(native.registry_hash()), 64)

    def test_native_proof_is_never_a_production_apply(self):
        self.assertEqual(native.proof_input(native.TEST_SCOPE, "plan", "qingcheng", True), native.TEST_SCOPE)
        for mode, domain, sandbox in [("apply", "qingcheng", True), ("plan", "qingcheng", False),
                                      ("verify", "qingcheng", True), ("plan", "market_consultant", True)]:
            with self.assertRaises(UsageError):
                native.proof_input(native.TEST_SCOPE, mode, domain, sandbox)
        with self.assertRaises(UsageError):
            native.proof_input({**native.TEST_SCOPE, "dashboard_id": ops.DASHBOARD}, "plan", "qingcheng", True)

    def test_native_control_dimensions_and_preset(self):
        physical = native.proof_field("717733")
        original = deepcopy(physical)
        physical.update(filterUnitId="filter_1", parentFilterId="filter_relation_2")
        physical["format"]["preFilterValueList"] = ["old"]
        info = native.leaf_spec(physical)
        self.assertEqual(info, native.leaf_spec(original))
        self.assertEqual(info["unitDimensionList"][0]["format"]["filterValue"], ["私域"])
        obj = {**info, "unitId": "filter_3", "dashboardModel": {"dashboardId": native.TEST_ID}}
        native.check_object(obj, info, native.TEST_ID, "filter_3")
        with self.assertRaises(UsageError):
            native.check_object(obj, native.leaf_spec(native.proof_field("694575")), native.TEST_ID, "filter_3")
        with self.assertRaises(UsageError):
            native.leaf_spec({**physical, "fieldId": "408280"})
        pivot = dict(modelId=3761, modelName="普通线索转化数据_班课归因",
                     dashboardModel=dict(applicationModelId=3761, modelType=2, dashboardId=native.TEST_ID))
        g = native.group_spec(pivot, ["filter_4", "filter_5"])
        self.assertEqual(g["format"]["childrenUnitIdList"], ["filter_4", "filter_5"])
        with self.assertRaises(UsageError):
            native.group_spec(pivot, ["filter_4", "filter_4"])

    def test_literal_scope_and_explicit_opt_in(self):
        for mid in ops.PANELS:
            original = selection(mid)
            self.assertEqual(original, rebind.validate_selection(original, "qingcheng", sandbox=False))
            for k, val in (("domain", "market_consultant"), ("owner", "someone"),
                           ("dashboard_id", "dashboard_12"), ("dashboard_name", "青橙沙箱"),
                           ("target_model_list_key", "123"), ("target_model_id", 1234),
                           ("target_dataset_name", "同名副本"), ("source_subject_id", None),
                           ("rebind_profile", "open"), ("target_unit_ids", original["target_unit_ids"][:-1]),
                           ("verification_filters", [])):
                with self.subTest(k=k), self.assertRaises(UsageError):
                    rebind.validate_selection({**original, k: val}, "qingcheng", sandbox=False)
            with self.assertRaises(UsageError):
                rebind.validate_selection(original, "qingcheng", sandbox=True)

    def test_only_the_reviewed_dimension_can_change_name(self):
        panel = ops.PANELS[2460]
        source = {key: dict(title=name, org_param_type=2, data_type=2)
                  for key, name in zip(panel.source_channels, ("channel_1", "channel_map_2"))}
        detail = {name: dict(name_en=name, kind="dimension", org_param_type=2, field_id=key)
                  for key, name in zip(panel.target_channels, ops.NAMES)}
        actual = {key: dict(title=name, org_param_type=2, data_type=2)
                  for key, name in zip(panel.target_channels, ops.NAMES)}
        for other in (None, ops.PANELS[2064]):
            with self.assertRaisesRegex(UsageError, "missing required"):
                rebind.build_physical_field_map(set(source), source, detail, ops_panel=other)
        ops.validate_columns(panel, source, detail, [], set(source))
        mapped = rebind.build_physical_field_map(set(source), source, detail,
                                                 target_param_catalog_by_key=actual, ops_panel=panel)
        self.assertEqual("channel_1", mapped["408280"]["source_name"])
        self.assertEqual("717733", mapped["408280"]["new_field_id"])
        for key, value in (("data_type", 1), ("org_param_type", 1), ("title", "channel_1")):
            bad = deepcopy(actual)
            bad["717733"][key] = value
            with self.assertRaises(UsageError):
                rebind.build_physical_field_map(set(source), source, detail, target_param_catalog_by_key=bad,
                                                ops_panel=panel)
        for dirty in ({**detail, "channel_1": detail["channel_map_1"]}, {"channel_map_1": {}},
                      {**detail, "channel_map_1": {**detail["channel_map_1"], "field_id": "wrong"}}):
            with self.assertRaises(UsageError):
                ops.validate_columns(panel, source, dirty, [], set(source))
        for formula in (dict(formula="sum(${channel_1})", dependencyIndicators=[]),
                        dict(formula="sum(other)", dependencyIndicators=[dict(paramId="408280")])):
            with self.assertRaises(UsageError):
                ops.validate_columns(panel, source, detail, [formula], set(source))

    def test_nested_controls_course_widths_and_sibling_style(self):
        for panel in ops.PANELS.values():
            original = schema(panel)
            before = deepcopy(original)
            mapping = dict(zip(panel.source_channels, panel.target_channels))
            mapping.update(grp="group2", customized_23="customized_312")
            args = dict(target_unit_ids=panel.ids, ops_panel=panel)
            self.assertEqual({"grp", "customized_23", panel.source_channels[0]}
                             | ({panel.source_channels[1]} if ops.COURSE in panel.ids else set()),
                             rebind.extract_schema_filter_field_refs(original, **args))
            moved, changed = rebind.project_rebound_schema(original, field_id_map=mapping, **args)
            self.assertTrue(changed)
            self.assertEqual(before, original)
            self.assertEqual(before["componentsTree"][1], moved["componentsTree"][1])
            for old, new in zip(before["componentsTree"][0]["children"], moved["componentsTree"][0]["children"]):
                self.assertEqual(old["props"]["headerStyle"], new["props"]["headerStyle"])
                self.assertEqual({"group2": 97, "customized_312": 62}, new["props"]["colWidthsConfigPivot"])
                settings = new["props"]["settings"]
                uid = settings["unitId"]
                tree = settings["filterConfigList"]
                if uid == ops.COURSE:
                    self.assertEqual("渠道", tree[0]["format"]["displayFilterName"])
                    self.assertEqual("694575", tree[0]["fieldId"])
                    self.assertEqual(1, tree[0]["format"]["isSelectAll"])
                if uid in panel.channel_tabs:
                    cat, group = tree[0]["childrenList"]
                    self.assertEqual(panel.target_channels[0] + "-timestamp", cat["uniqueKeyWithTimeStamp"])
                    self.assertEqual("渠道大类", cat["format"]["displayFilterName"])
                    self.assertEqual("channel_map_1", cat["showName"])
                    self.assertEqual([ops.CATEGORIES[panel.channel_tabs.index(uid)]], cat["format"]["filterValue"])
                    self.assertEqual("group2", group["fieldId"])
            for bad in ({**mapping, "grp": "customized_312"}, {"grp": "only"}):
                with self.assertRaises(UsageError):
                    rebind.project_rebound_schema(original, field_id_map=bad, **args)
            duplicate = deepcopy(original)
            duplicate["componentsTree"][0]["children"].append(duplicate["componentsTree"][0]["children"][0])
            with self.assertRaises(UsageError):
                rebind.project_rebound_schema(duplicate, field_id_map=mapping, **args)

    def test_course_headers_and_native_period_results(self):
        panel = ops.PANELS[2460]
        dims = [dict(fieldId=k, showName=name)
                for k, name in zip(("p", *panel.target_channels, "g"), ("期次", "一级渠道", "二级渠道", "年级"))]
        local = filters(panel, ops.COURSE)
        local[0]["fieldId"] = panel.target_channels[1]
        unit = dict(unitId=ops.COURSE, unitType="u_pivot", modelId=3761, unitDimensionList=dims,
                    unitFilterList=local, unitMeasureList=[dict(fieldId="m", showName="线索量")])
        ops.set_unit_labels(panel, unit)
        self.assertEqual(["期次", "渠道大类", "渠道", "年级"], [d["showName"] for d in dims])
        titles = [dict(paramId=d["fieldId"], name=d["showName"]) for d in dims + unit["unitMeasureList"]]
        result = dict(unitId=ops.COURSE, title=titles, data=[dict(p="20261218期")])
        period = [{"fieldId": "p", "filterValue": ["20261218期"]}]
        ops.check_values(unit, result, period)
        for changes in (dict(data=[]), dict(data=[dict(p="other")]), dict(title=titles[::-1]), dict(error=True)):
            with self.assertRaises(UsageError):
                ops.check_values(unit, {**result, **changes}, period)
        sample = selection(2460)["verification_filters"][0]
        for current in ops.PANELS.values():
            for uid in current.ids:
                self.assertEqual(current.period_id, ops.unit_period(uid, sample)["filter_id"])
        self.assertEqual(panel.period_id, sample["filter_id"])

    def test_all_shared_copies_must_match(self):
        for mid, panel in ops.PANELS.items():
            relation = {"unitId": panel.relation_id}
            leaves = []
            for i, name in enumerate(panel.control_names):
                spec = dict(dashboardUnitList=sorted(panel.ids),
                            unitConfig=dict(unitDimensionList=[dict(fieldId=name, showName=name)]),
                            filterUnitParamList=[dict(fieldId=name, modelId=mid, subjectId=111,
                                                      unitIdList=sorted(panel.ids))])
                leaves.append(dict(unitId=panel.period_id if i == 0 else f"other_{i}",
                                   relationUnit=spec, format=deepcopy(spec)))
            ops.checked_controls(panel, relation, leaves, mid, 111)
            for item in ("dashboardUnitList", "filterUnitParamList", "unitConfig"):
                bad = deepcopy(leaves)
                bad[1]["format"][item] = []
                with self.assertRaises(UsageError):
                    ops.checked_controls(panel, relation, bad, mid, 111)
            for copy in ("relationUnit", "format"):
                leaves[0][copy]["filterUnitParamList"][0]["unitIdList"].pop()
            with self.assertRaises(UsageError):
                ops.checked_controls(panel, relation, leaves, mid, 111)
