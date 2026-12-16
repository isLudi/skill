from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from _shared.errors import UsageError  # noqa: E402
from read_dashboard.dashboard_change import normalize_profile, require_complete_profile  # noqa: E402
from read_dashboard.dashboard_write_adapters import ADAPTERS, planned_operation_target  # noqa: E402
from read_dashboard.edit_profile import (  # noqa: E402
    MODEL_DETAIL_DIM_API, MODEL_SUBJECT_PARAM_LIST_API, profile_edit_dashboard,
    selected_field_payload, walk_component_filters,
)

FIXTURE = SKILL_ROOT / "tests/fixtures/dashboard_4019_compound_filters.json"
FIELD_IDS = {"275417", "275420", "408280", "388420"}


class CompoundFilterProfileTests(unittest.TestCase):
    def native_units(self) -> dict:
        return json.loads(FIXTURE.read_text(encoding="utf-8"))["combo_units_native"]

    def replay(self, units: dict | None = None, *, missing_dataset_field: str | None = None,
               include_dataset_fields: bool = True) -> tuple[dict, Mock]:
        # Only unitFilterList/title/IDs are captured production evidence. The
        # surrounding canvas, dataset bindings, field details and tree are mocks.
        units = copy.deepcopy(units if units is not None else self.native_units())
        children = []
        for index, (unit_id, unit) in enumerate(units.items()):
            unit.update({"unitId": unit_id, "unitType": "u_pivot", "modelId": "fixture_model",
                         "dashboardModel": {"modelType": 2, "subjectId": index + 1,
                                            "applicationModelId": "fixture_model"}})
            children.append({
                "id": f"node_{index}", "componentName": "PivotTable",
                "props": {"settings": {"unitId": unit_id, "componentType": "u_pivot",
                                       "componentName": unit["unitName"]}},
            })
        config = {"dashboardName": "Compound filter replay", "htmlId": "fixture_html",
                  "dashboardHtmlJson": json.dumps({"componentsTree": [
                      {"id": "root", "componentName": "Page", "props": {}, "children": children}
                  ]})}

        def read(_page, endpoint, payload):
            if endpoint == MODEL_DETAIL_DIM_API:
                self.assertIn(payload["id"], FIELD_IDS | {"unresolved"})
                return {"data": {"nameEn": payload["id"], "nameCn": payload["id"]}}
            if endpoint == MODEL_SUBJECT_PARAM_LIST_API:
                return {"data": {"children": [
                    {"key": field_id, "title": field_id, "isLeaf": True}
                    for field_id in sorted(FIELD_IDS - {missing_dataset_field})
                ]}}
            self.fail(f"Unexpected read endpoint: {endpoint}")

        page = SimpleNamespace(url="https://example.invalid/?dashboardId=dashboard_4019042032853901313")
        with tempfile.TemporaryDirectory() as temp_dir, patch(
            "read_dashboard.edit_profile.fetch_edit_dashboard_config", return_value=config,
        ), patch(
            "read_dashboard.edit_profile.fetch_edit_unit_detail",
            side_effect=lambda _page, unit_id, *_args: units[unit_id],
        ), patch("read_dashboard.edit_profile.post_json", side_effect=read) as reads:
            profile = profile_edit_dashboard(
                page=page, dashboard_id="dashboard_4019042032853901313", html_id="fixture_html",
                edit_url=page.url, version_id="draft", artifacts_dir=Path(temp_dir),
                debug_artifacts=False, include_dataset_fields=include_dataset_fields, domain="qingcheng",
            )
        return profile, reads

    def first_group(self, units: dict) -> dict:
        return next(iter(units.values()))["unitFilterList"][0]

    def test_all_eight_captured_and_groups_are_complete_and_normalizable(self) -> None:
        units = self.native_units()
        self.assertEqual(8, len(units))
        self.assertEqual("filter_4020643086500487171",
                         units["unit_4020643086500487181"]["unitFilterList"][0]["filterUnitId"])
        profile, reads = self.replay(units)
        self.assertEqual([], profile["errors"])
        self.assertEqual("complete", profile["completeness"]["status"])
        normalized = normalize_profile(profile)
        self.assertEqual("complete", normalized["completeness"]["status"])
        self.assertEqual(8, len(normalized["component_filters"]))
        self.assertEqual(8, profile["binding_validation"]["validated_data_component_count"])
        raw_by_unit = {unit_id: unit["unitFilterList"][0] for unit_id, unit in units.items()}
        for root in normalized["component_filters"]:
            self.assertEqual("group", root["node_type"])
            self.assertIsNone(root["field_id"])
            self.assertEqual("and", root["relation_type"])
            self.assertEqual("blocked_unsupported", root["write_status"])
            native = raw_by_unit[root["unit_id"]]
            self.assertEqual(native["filterUnitId"], root["filter_unit_id"])
            for actual, expected in zip(root["children"], native["childrenList"], strict=True):
                self.assertEqual("leaf", actual["node_type"])
                self.assertEqual(expected["fieldId"], actual["field_id"])
                self.assertEqual(expected["filterUnitId"], actual["filter_unit_id"])
                self.assertEqual(expected["parentFilterId"], actual["parent_filter_id"])
                self.assertEqual(expected["showName"], actual["show_name"])
                self.assertEqual(expected["fieldType"], actual["field_type"])
                for name, native_name in (
                    ("org_param_type", "orgParamType"), ("change_param_type", "changeParamType"),
                    ("data_type", "dataType"), ("filter_type", "filterType"), ("condition", "condition"),
                    ("filter_value", "filterValue"), ("default_filter_value", "defaultFilterValue"),
                    ("dynamics_filter", "dynamicsFilter"), ("is_display_filter", "isDisplayFilter"),
                ):
                    self.assertEqual(expected["format"].get(native_name), actual[name])
        detail_ids = {call.args[2]["id"] for call in reads.call_args_list
                      if call.args[1] == MODEL_DETAIL_DIM_API}
        self.assertEqual(FIELD_IDS, detail_ids)
        for call in reads.call_args_list:
            if call.args[1] == MODEL_SUBJECT_PARAM_LIST_API:
                self.assertEqual(FIELD_IDS, {field["key"] for field in call.args[2]["selected"]})
        for unit in profile["data_units"]:
            self.assertEqual(2, len(unit["fields"]))
            self.assertEqual(2, len(selected_field_payload(unit["fields"])))

    def test_or_and_multilevel_groups_preserve_order_and_leaf_inventory(self) -> None:
        units = self.native_units()
        root = self.first_group(units)
        nested_leaf = root["childrenList"].pop()
        nested_leaf["parentFilterId"] = "nested_group"
        root["relationType"] = "OR"
        root["childrenList"].append({
            "filterUnitId": "nested_group", "relationType": "AND",
            "parentFilterId": root["filterUnitId"], "childrenList": [nested_leaf],
        })
        profile, _ = self.replay(units)
        self.assertEqual([], profile["errors"])
        normalized = normalize_profile(profile)
        tree = next(node for node in normalized["component_filters"]
                    if node["filter_unit_id"] == root["filterUnitId"])
        self.assertEqual("or", tree["relation_type"])
        self.assertEqual("and", tree["children"][1]["relation_type"])
        self.assertEqual(nested_leaf["fieldId"], tree["children"][1]["children"][0]["field_id"])

    def test_broken_leaf_ids_remain_incomplete(self) -> None:
        for field_id in ("", "unresolved"):
            with self.subTest(field_id=field_id):
                units = self.native_units()
                self.first_group(units)["childrenList"][0]["fieldId"] = field_id
                profile, _ = self.replay(units)
                self.assertEqual("incomplete", profile["completeness"]["status"])
                self.assertIn("PIVOT_SELECTED_FIELD_ID_UNRESOLVED", {e.get("code") for e in profile["errors"]})
                with self.assertRaises(UsageError):
                    require_complete_profile(profile)

    def test_resolved_leaf_detail_cannot_substitute_for_dataset_membership(self) -> None:
        profile, _ = self.replay(missing_dataset_field="275420")
        self.assertEqual("incomplete", profile["completeness"]["status"])
        self.assertIn("PIVOT_SELECTED_FIELD_ID_UNRESOLVED", {e.get("code") for e in profile["errors"]})

    def test_invalid_or_unknown_compound_structures_remain_incomplete(self) -> None:
        for changes in ({"childrenList": []}, {"childrenList": {}}, {"relationType": "xor"},
                        {"fieldId": "275417"}, {"childrenList": [None]}):
            with self.subTest(changes=changes):
                units = self.native_units()
                self.first_group(units).update(changes)
                profile, _ = self.replay(units)
                self.assertEqual("incomplete", profile["completeness"]["status"])
                self.assertIn("PIVOT_COMPONENT_FILTER_STRUCTURE_INVALID", {e.get("code") for e in profile["errors"]})
                with self.assertRaises(UsageError):
                    require_complete_profile(profile)
        units = self.native_units()
        root = self.first_group(units)
        root["children"] = root.pop("childrenList")
        root.pop("relationType")
        profile, _ = self.replay(units)
        self.assertEqual("incomplete", profile["completeness"]["status"])

    def test_condition_tree_changes_alter_raw_and_normalized_profile_hashes(self) -> None:
        baseline, _ = self.replay()
        baseline_hash = normalize_profile(baseline)["profile_sha256"]
        for edit in (lambda g: g.update(relationType="or"),
                     lambda g: g["childrenList"][0]["format"].update(filterValue=["changed"]),
                     lambda g: g["childrenList"].reverse()):
            units = self.native_units()
            edit(self.first_group(units))
            candidate, _ = self.replay(units)
            self.assertEqual([], candidate["errors"])
            self.assertNotEqual(baseline["profile_sha256"], candidate["profile_sha256"])
            self.assertNotEqual(baseline_hash, normalize_profile(candidate)["profile_sha256"])

    def test_leaf_exclusion_and_empty_values_are_preserved(self) -> None:
        units = self.native_units()
        self.first_group(units)["childrenList"][0]["format"].update(isExclude=True, filterValue=[])
        profile, _ = self.replay(units)
        leaves = [node for node in walk_component_filters(profile["component_filters"])
                  if node.get("node_type") == "leaf"]
        self.assertTrue(leaves[0]["is_exclude"])
        self.assertEqual([], leaves[0]["filter_value"])


class CompoundFilterAdapterBoundaryTests(unittest.TestCase):
    def test_both_component_adapters_reject_groups_and_child_targets(self) -> None:
        native = json.loads(FIXTURE.read_text(encoding="utf-8"))["combo_units_native"]
        root = next(iter(native.values()))["unitFilterList"][0]
        for operation in ("update_component_filter_label", "update_component_fields"):
            adapter = ADAPTERS[operation]
            for node in (root, root["childrenList"][0], {**root, "fieldId": "275417"}):
                target = {"unit_id": "unit_fixture", "field_group": "unitFilterList",
                          "field_id": str(node.get("fieldId") or ""), "probe_show_name": "Forbidden"}
                for method in (adapter.project, adapter.mutate):
                    with self.subTest(operation=operation, method=method.__name__):
                        raw = {"unitId": "unit_fixture", "unitFilterList": [copy.deepcopy(node)]}
                        before = copy.deepcopy(raw)
                        with self.assertRaises(UsageError):
                            method(raw, target)
                        self.assertEqual(before, raw)
            target = {"unit_id": "unit_fixture", "field_group": "unitFilterList",
                      "field_id": "275417", "probe_show_name": "Forbidden"}
            with self.assertRaises(UsageError):
                adapter.mutate({"unitFilterList": [copy.deepcopy(root)]}, target)

    def test_planned_label_target_explicitly_rejects_compound_nodes(self) -> None:
        for metadata in ({"node_type": "group"}, {"is_nested": True}, {"parent_filter_id": "group_1"}):
            with self.subTest(metadata=metadata), self.assertRaises(UsageError):
                planned_operation_target({
                    "type": "update_component_filter_label",
                    "target": {"unit_id": "unit_fixture", "field_id": "275417", "field_group": "unitFilterList"},
                    "before": metadata, "after": {**metadata, "business_name": "Forbidden"},
                })


if __name__ == "__main__":
    unittest.main()
