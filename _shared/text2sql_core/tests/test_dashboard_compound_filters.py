from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

CORE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CORE_ROOT))

from text2sql_core.dashboard_change import (  # noqa: E402
    build_dashboard_design_spec,
    diff_dashboard,
    normalize_dashboard_profile,
    validate_dashboard_change_plan,
    artifact_sha256,
)
from test_p3_dashboard_change import dataset_spec  # noqa: E402


def leaf(field_id: str = "channel", filter_id: str = "filter_channel") -> dict:
    return {
        "node_type": "leaf", "field_id": field_id, "filter_unit_id": filter_id,
        "show_name": field_id, "business_name": field_id,
        "condition": "in", "filter_value": ["private"], "filter_type": ["detailFilter"],
        "field_type": 2, "org_param_type": 2, "change_param_type": 2, "data_type": 2,
        "default_filter_value": [], "dynamics_filter": False, "is_display_filter": 0,
        "is_exclude": False, "parent_filter_id": "group_1",
    }


def group() -> dict:
    return {
        "unit_id": "unit_1", "node_type": "group", "filter_unit_id": "group_1",
        "show_name": "Compound filter", "relation_type": "and",
        "children": [leaf(), leaf("team", "filter_team")],
    }


def profile_with(nodes: list[dict]) -> dict:
    return {
        "domain": "qingcheng", "dashboard_id": "dashboard_4019042032853901313",
        "version_id": "draft", "components": [], "data_units": [], "layout": [],
        "formulas": [], "public_filters": [], "component_filters": nodes,
        "datasets": [], "theme": {},
    }


class CompoundFilterCoreTests(unittest.TestCase):
    def assert_schema(self, profile: dict) -> None:
        schema = json.loads((CORE_ROOT / "schemas/dashboard_profile.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator(schema).validate(profile)

    def test_recursive_tree_preserves_metadata_and_is_idempotent(self) -> None:
        root = group()
        root["relation_type"] = "AND"
        nested = group()
        nested.pop("unit_id")
        nested["filter_unit_id"] = "nested"
        nested["relation_type"] = "OR"
        nested["parent_filter_id"] = "group_1"
        nested["children"] = [leaf("nested_field", "nested_leaf")]
        root["children"].append(nested)
        profile = normalize_dashboard_profile(profile_with([root]))
        normalized = profile["component_filters"][0]
        self.assertEqual("unit_1::group::group_1", normalized["component_filter_key"])
        self.assertIsNone(normalized["field_id"])
        self.assertEqual("and", normalized["relation_type"])
        self.assertEqual("or", normalized["children"][2]["relation_type"])
        self.assertEqual("blocked_unsupported", normalized["write_status"])
        self.assertEqual(leaf()["filter_value"], normalized["children"][0]["filter_value"])
        self.assertTrue(normalized["children"][0]["is_nested"])
        self.assertEqual(profile, normalize_dashboard_profile(profile))
        self.assert_schema(profile)

    def test_every_condition_tree_change_changes_profile_hash(self) -> None:
        original = profile_with([group()])
        baseline = normalize_dashboard_profile(original)["profile_sha256"]
        edits = [
            lambda g: g.update(relation_type="or"),
            lambda g: g["children"][0].update(filter_value=["public"]),
            lambda g: g["children"].reverse(),
            lambda g: g["children"][0].update(condition="not_in"),
            lambda g: g["children"][0].update(field_id="other"),
            lambda g: g["children"][0].update(filter_unit_id="other_filter"),
            lambda g: g["children"][0].update(default_filter_value=["default"]),
            lambda g: g["children"][0].update(is_exclude=True),
        ]
        for index, edit in enumerate(edits):
            with self.subTest(edit=index):
                candidate = copy.deepcopy(original)
                edit(candidate["component_filters"][0])
                self.assertNotEqual(baseline, normalize_dashboard_profile(candidate)["profile_sha256"])

    def test_anonymous_groups_and_children_get_unique_deterministic_paths(self) -> None:
        roots = [group(), group()]
        for root in roots:
            root.pop("filter_unit_id")
            for child in root["children"]:
                child.pop("filter_unit_id")
        profile = normalize_dashboard_profile(profile_with(roots))
        keys = [node["component_filter_key"] for root in profile["component_filters"]
                for node in [root, *root["children"]]]
        self.assertEqual(6, len(set(keys)))
        self.assertEqual(profile, normalize_dashboard_profile(profile))

    def test_duplicate_filter_identity_is_rejected_across_nested_branches(self) -> None:
        root = group()
        root["children"][1]["filter_unit_id"] = root["children"][0]["filter_unit_id"]
        with self.assertRaisesRegex(ValueError, "duplicate component filter"):
            normalize_dashboard_profile(profile_with([root]))

    def test_legacy_and_explicit_leaves_still_require_real_field_ids(self) -> None:
        for node_type in (None, "leaf"):
            for bad in (None, "", "   "):
                with self.subTest(node_type=node_type, field_id=bad):
                    node = {"unit_id": "unit_1", "field_id": bad}
                    if node_type:
                        node["node_type"] = node_type
                    with self.assertRaisesRegex(ValueError, "component_filter.field_id is required"):
                        normalize_dashboard_profile(profile_with([node]))
        legacy = normalize_dashboard_profile(profile_with([{"unit_id": "unit_1", "field_id": "channel"}]))
        self.assertEqual("unit_1::channel", legacy["component_filters"][0]["component_filter_key"])
        self.assert_schema(legacy)

    def test_invalid_groups_and_unknown_structures_are_rejected(self) -> None:
        for patch in ({"relation_type": "xor"}, {"children": []}, {"children": {}},
                      {"field_id": "forged"}, {"node_type": "unknown"}):
            with self.subTest(patch=patch):
                root = group()
                root.update(patch)
                with self.assertRaises(ValueError):
                    normalize_dashboard_profile(profile_with([root]))
        for node in ({"unit_id": "unit_1", "children": []},
                     {"unit_id": "unit_1", "field_id": "channel", "children": []}):
            with self.assertRaises(ValueError):
                normalize_dashboard_profile(profile_with([node]))

    def test_schema_rejects_group_placeholder_and_empty_leaf(self) -> None:
        normalized = normalize_dashboard_profile(profile_with([group()]))
        for edit in (lambda n: n.update(field_id="placeholder"), lambda n: n.update(children=[]),
                     lambda n: n["children"][0].update(field_id="")):
            candidate = copy.deepcopy(normalized)
            edit(candidate["component_filters"][0])
            with self.assertRaises(Exception):
                self.assert_schema(candidate)

    def test_group_and_nested_leaf_labels_cannot_generate_supported_writes(self) -> None:
        roots = [group()]
        nested_leaf = copy.deepcopy(normalize_dashboard_profile(profile_with(roots))["component_filters"][0]["children"][0])
        for root in (group(), nested_leaf):
            with self.subTest(node_type=root["node_type"]):
                baseline = normalize_dashboard_profile(profile_with([root]))
                desired = copy.deepcopy(baseline["component_filters"])
                desired[0]["business_name"] = "New label"
                design = build_dashboard_design_spec(dataset_spec(), baseline, desired_component_filters=desired)
                plan = diff_dashboard(baseline, design)
                self.assertEqual("blocked_unsupported", plan["operations"][0]["write_status"])
                self.assertIn("top-level leaf", " ".join(plan["operations"][0]["blocked_reasons"]))

    def test_child_condition_changes_are_diff_only(self) -> None:
        baseline = normalize_dashboard_profile(profile_with([group()]))
        desired = copy.deepcopy(baseline["component_filters"])
        desired[0]["children"][0]["filter_value"] = ["public"]
        design = build_dashboard_design_spec(dataset_spec(), baseline, desired_component_filters=desired)
        operation = diff_dashboard(baseline, design)["operations"][0]
        self.assertEqual("update_component_filter", operation["type"])
        self.assertEqual("blocked_unsupported", operation["write_status"])


if __name__ == "__main__":
    unittest.main()
