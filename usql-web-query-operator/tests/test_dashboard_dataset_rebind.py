"""Offline regression tests for governed draft SQL dataset rebinding.

These unit and mocked-transaction tests verify contracts, projections,
authorization gates, drift refusal, and compensating recovery. Offline tests
are not live sandbox evidence and cannot promote the capability registry.
"""

from __future__ import annotations

from copy import deepcopy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from _shared.errors import UsageError  # noqa: E402
from read_dashboard import dashboard_dataset_rebind as contract  # noqa: E402
from read_dashboard.commands import dataset_rebind_draft as cmd  # noqa: E402
from read_dashboard.dashboard_change import canonical_sha256  # noqa: E402
from read_dashboard import edit_profile  # noqa: E402


def _sample_model_list() -> dict:
    return {
        "status": "success",
        "data": [
            {
                "modelType": 2,
                "modelName": "SQL数据集",
                "modelKey": "SQL_MODEL",
                "modelList": [
                    {
                        "key": "folder_1",
                        "name": "青橙项目部",
                        "isLeaf": False,
                        "children": [
                            {
                                "key": "2054",
                                "name": "青橙-过程数据",
                                "parentId": "menu_set_1",
                                "modelType": 2,
                                "isLeaf": True,
                                "modelResourceType": "DATA_SET",
                            },
                            {
                                "key": "3746",
                                "name": "青橙-过程数据_归因3A沙箱_20261206",
                                "parentId": "menu_set_1",
                                "modelType": 2,
                                "isLeaf": True,
                                "modelResourceType": "DATA_SET",
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _sample_subject_detail(*, drop_col: str | None = None, swap_type: bool = False) -> dict:
    dims = [
        {"id": 694556, "nameEn": "qici", "nameCn": "qici"},
        {"id": 694558, "nameEn": "channel_map_1", "nameCn": "channel_map_1"},
        {"id": 694559, "nameEn": "channel_map_2", "nameCn": "channel_map_2"},
    ]
    metrics = [
        {"id": "9931028984719361", "metricId": "9931028984719361", "nameEn": "v_lead", "nameCn": "v_lead"},
        {"id": "9931028984719362", "metricId": "9931028984719362", "nameEn": "is_friend_lead", "nameCn": "is_friend_lead"},
        {"id": "9931028984719363", "metricId": "9931028984719363", "nameEn": "daoke1", "nameCn": "daoke1"},
    ]
    if drop_col:
        dims = [d for d in dims if d["nameEn"] != drop_col]
        metrics = [m for m in metrics if m["nameEn"] != drop_col]
    if swap_type:
        # Move v_lead from metric to dim
        metrics = [m for m in metrics if m["nameEn"] != "v_lead"]
        dims.append({"id": 694999, "nameEn": "v_lead", "nameCn": "v_lead"})
    return {
        "status": "success",
        "data": {
            "id": 3746,
            "name": "青橙-过程数据_归因3A沙箱_20261206(menu_set_1)",
            "themeType": "SQL",
            "dimList": dims,
            "metricList": metrics,
        },
    }


def _sample_source_catalog() -> dict[str, dict]:
    return {
        "275415": {"key": "275415", "title": "qici", "org_param_type": 2, "data_type": 2},
        "275417": {"key": "275417", "title": "channel_map_1", "org_param_type": 2, "data_type": 2},
        "281834": {"key": "281834", "title": "channel_map_2", "org_param_type": 2, "data_type": 2},
        "8376585136465920": {"key": "8376585136465920", "title": "v_lead", "org_param_type": 1, "data_type": 1},
        "8183691126073344": {"key": "8183691126073344", "title": "is_friend_lead", "org_param_type": 1, "data_type": 1},
        "8376585136465921": {"key": "8376585136465921", "title": "daoke1", "org_param_type": 1, "data_type": 1},
        "9999999999999999": {"key": "9999999999999999", "title": "unused_cost_lead", "org_param_type": 1, "data_type": 1},
    }


def _sample_source_formulas() -> dict[str, dict]:
    return {
        "customized_base": {
            "subjectId": 220106,
            "columnKey": "customized_base",
            "columnName": "好友率",
            "columnDesc": "",
            "dataType": 1,
            "formula": "sum(${is_friend_lead})/sum(${v_lead})",
            "dependencyIndicators": [
                {"paramId": "8183691126073344", "orgParamType": 1, "needBoundaryValue": False},
                {"paramId": "8376585136465920", "orgParamType": 1, "needBoundaryValue": False},
            ],
            "globalFilterSpecialConfig": [],
        },
        "customized_derived": {
            "subjectId": 220106,
            "columnKey": "customized_derived",
            "columnName": "双倍好友率",
            "columnDesc": "derived",
            "dataType": 1,
            "formula": "${好友率} * 2",
            "dependencyIndicators": [
                {"paramId": "customized_base", "orgParamType": 4, "needBoundaryValue": False},
            ],
            "globalFilterSpecialConfig": [],
        },
        "customized_unused_roi": {
            "subjectId": 220106,
            "columnKey": "customized_unused_roi",
            "columnName": "废弃ROI",
            "columnDesc": "",
            "dataType": 1,
            "formula": "sum(${unused_cost_lead})",
            "dependencyIndicators": [
                {"paramId": "9999999999999999", "orgParamType": 1, "needBoundaryValue": False},
            ],
            "globalFilterSpecialConfig": [],
        },
    }


def _sample_unit(unit_id: str = "unit_100") -> dict:
    return {
        "id": 1001,
        "unitId": unit_id,
        "unitName": "渠道-主管",
        "unitType": "u_pivot",
        "modelId": 2064,
        "modelName": "青橙-过程数据",
        "dashboardModel": {
            "applicationModelId": 2064,
            "dashboardId": "dashboard_4198763863865757697",
            "subjectId": 220106,
            "modelType": 2,
        },
        "unitDimensionList": [
            {
                "fieldId": "275417",
                "fieldType": 2,
                "showName": "渠道",
                "uniqueKeyWithTimeStamp": "275417-1790401-abc-1",
                "format": {"dimensionType": "row", "dataType": 2, "definition": [], "orgParamType": 2},
            }
        ],
        "unitColumnDimensionList": [],
        "unitMeasureList": [
            {
                "fieldId": "8376585136465920",
                "fieldType": 1,
                "showName": "线索量",
                "uniqueKeyWithTimeStamp": "8376585136465920-1790401-abc-2",
                "format": {
                    "measureType": "main",
                    "dataType": 1,
                    "orgParamType": 1,
                    "definition": [
                        {"label": "sum", "type": 3, "functionParams": [{"label": "8376585136465920", "type": 1}]}
                    ],
                },
            },
            {
                "fieldId": "customized_derived",
                "fieldType": 1,
                "showName": "双倍好友率",
                "format": {
                    "measureType": "main",
                    "dataType": 1,
                    "orgParamType": 4,
                    "conditionFormat": {
                        "thresholdRuleFormatList": [
                            {
                                "ruleList": [
                                    {"filterParam": {"paramId": "customized_derived", "orgParamType": 4}}
                                ]
                            }
                        ]
                    },
                },
            },
        ],
        "unitAideMeasureList": [],
        "unitFilterList": [
            {
                "fieldId": "281834",
                "fieldType": 2,
                "filterUnitId": "filter_1",
                "showName": "channel_map_2",
                "uniqueKeyWithTimeStamp": "281834-1790401-abc-3",
                "format": {"dataType": 2, "orgParamType": 2, "condition": "in", "filterValue": ["APP"]},
            }
        ],
        "format": {"pageSize": 50, "isTotal": 1, "fieldMeasureNameSortList": ["线索量", "双倍好友率"]},
    }


def _sample_relation(unit_ids: list[str]) -> dict:
    leaf_body = {
        "dashboardUnitList": list(unit_ids),
        "filterUnitParamList": [
            {
                "unitIdList": list(unit_ids),
                "modelId": 2064,
                "subjectId": 220106,
                "fieldId": "275415",
                "fieldType": 2,
                "showName": "qici",
                "format": {"dataType": 2, "orgParamType": 2, "definition": []},
            }
        ],
        "unitConfig": {
            "unitDimensionList": [
                {
                    "fieldId": "275415",
                    "fieldType": 2,
                    "filterUnitId": "public_filter_1",
                    "showName": "qici",
                    "format": {
                        "dataType": 2,
                        "orgParamType": 2,
                        "dynamicsFilter": True,
                        "dynamicsFilterValue": "1",
                        "filterValue": ["20261211期"],
                        "preFilterTaskId": "task_old",
                        "preFilterValueList": ["20261211期"],
                    },
                }
            ]
        },
    }
    return {
        "unitId": "public_filter_relation_1",
        "unitName": "全局筛选器",
        "unitType": "public_filter_relation",
        "unitList": [
            {
                "unitId": "public_filter_relation_inner",
                "unitList": [
                    {
                        "unitId": "public_filter_1",
                        "unitName": "期次",
                        "relationUnit": deepcopy(leaf_body),
                        "format": deepcopy(leaf_body),
                    }
                ],
            }
        ],
    }


def _sample_schema(unit_id: str = "unit_100") -> dict:
    return {
        "componentsTree": [
            {
                "id": "page_1",
                "componentName": "Page",
                "children": [
                    {
                        "id": "node_pivot_1",
                        "componentName": "PivotTable",
                        "props": {
                            "settings": {
                                "unitId": unit_id,
                                "componentType": "u_pivot",
                                "filterConfigList": [
                                    {
                                        "fieldId": "281834",
                                        "uniqueKeyWithTimeStamp": "281834-1790401-abc-3",
                                        "filterUnitId": "filter_1",
                                    }
                                ],
                            }
                        },
                    }
                ],
            }
        ]
    }


def _sample_selection(*, sandbox: bool = True) -> dict:
    return {
        "domain": "qingcheng",
        "dashboard_id": "dashboard_4198763863865757697",
        "dashboard_name": "过程数据报表-青橙_归因沙箱" if sandbox else "过程数据报表-青橙",
        "owner": "lvshuai01",
        "source_model_id": 2064,
        "source_subject_id": 220106,
        "target_dataset_name": "青橙-过程数据_归因3A沙箱_20261206",
        "target_model_list_key": "3746",
        "target_model_id": 3760,
        "verification_filters": [
            {"filter_id": "public_filter_1", "field_name": "qici", "values": ["20260925期"]}
        ],
    }


class DashboardDatasetRebindContractTests(unittest.TestCase):
    def test_selection_validation_guards_domain_sandbox_and_identities(self) -> None:
        valid = contract.validate_selection(_sample_selection(sandbox=True), "qingcheng", sandbox=True)
        self.assertEqual(2064, valid["source_model_id"])
        # Cross-domain rejected
        with self.assertRaisesRegex(UsageError, "domain"):
            contract.validate_selection(_sample_selection(sandbox=True), "market_consultant", sandbox=True)
        # Business name rejected in sandbox mode
        with self.assertRaisesRegex(UsageError, "Sandbox dataset rebind"):
            contract.validate_selection(_sample_selection(sandbox=False), "qingcheng", sandbox=True)
        # Same source/target model rejected
        bad = {**_sample_selection(sandbox=True), "target_model_id": 2064}
        with self.assertRaisesRegex(UsageError, "differ"):
            contract.validate_selection(bad, "qingcheng", sandbox=True)
        # Bad dashboard ID rejected
        bad_id = {**_sample_selection(sandbox=True), "dashboard_id": "bad_123"}
        with self.assertRaisesRegex(UsageError, "dashboard_id"):
            contract.validate_selection(bad_id, "qingcheng", sandbox=True)

    def test_model_list_resolution_requires_unique_match(self) -> None:
        leaf = contract.resolve_model_list_leaf(
            _sample_model_list(),
            target_dataset_name="青橙-过程数据_归因3A沙箱_20261206",
            target_model_list_key="3746",
        )
        self.assertEqual("3746", leaf["key"])
        with self.assertRaisesRegex(UsageError, "resolve exactly once"):
            contract.resolve_model_list_leaf(
                _sample_model_list(),
                target_dataset_name="不存在的数据集",
            )
        # Duplicate leaf name rejected
        dup = _sample_model_list()
        dup["data"][0]["modelList"][0]["children"].append(
            deepcopy(dup["data"][0]["modelList"][0]["children"][1])
        )
        with self.assertRaisesRegex(UsageError, "found 2"):
            contract.resolve_model_list_leaf(
                dup, target_dataset_name="青橙-过程数据_归因3A沙箱_20261206"
            )

    def test_formula_closure_orders_dependencies_and_ignores_unused_dropped_columns(self) -> None:
        unit = _sample_unit()
        refs = contract.extract_unit_field_refs(unit)
        closure, phys = contract.collect_formula_closure(refs, _sample_source_formulas())
        # Base formula must precede derived formula; unused ROI referencing dropped column is excluded!
        self.assertEqual(["customized_base", "customized_derived"], [f["columnKey"] for f in closure])
        self.assertNotIn("9999999999999999", phys)

        detail_by_name = contract.parse_subject_detail_catalog(_sample_subject_detail())
        phys_map = contract.build_physical_field_map(phys, _sample_source_catalog(), detail_by_name)
        self.assertEqual("9931028984719361", phys_map["8376585136465920"]["new_field_id"])

        # Missing required column fails hard
        missing_detail = contract.parse_subject_detail_catalog(_sample_subject_detail(drop_col="is_friend_lead"))
        with self.assertRaisesRegex(UsageError, "missing required referenced columns"):
            contract.build_physical_field_map(phys, _sample_source_catalog(), missing_detail)

        # Dim vs metric type mismatch fails hard
        swapped_detail = contract.parse_subject_detail_catalog(_sample_subject_detail(swap_type=True))
        with self.assertRaisesRegex(UsageError, "incompatible column types"):
            contract.build_physical_field_map(phys, _sample_source_catalog(), swapped_detail)

    def test_formula_reuse_and_conflict_rejection(self) -> None:
        fmap = {"8183691126073344": "9931028984719362", "8376585136465920": "9931028984719361"}
        desired = contract.remap_formula_payload(
            _sample_source_formulas()["customized_base"],
            target_subject_id=220107,
            field_id_map=fmap,
        )
        existing_same = {
            "customized_new_1": {
                "subjectId": 220107,
                "columnKey": "customized_new_1",
                "columnName": "好友率",
                "columnDesc": "",
                "dataType": 1,
                "formula": "sum(${is_friend_lead})/sum(${v_lead})",
                "dependencyIndicators": [
                    {"paramId": "9931028984719362", "orgParamType": 1, "needBoundaryValue": False},
                    {"paramId": "9931028984719361", "orgParamType": 1, "needBoundaryValue": False},
                ],
                "globalFilterSpecialConfig": [],
            }
        }
        self.assertEqual(
            "customized_new_1", contract.match_existing_target_formula(desired, existing_same)
        )
        existing_conflict = deepcopy(existing_same)
        existing_conflict["customized_new_1"]["formula"] = "sum(${is_friend_lead})/sum(${daoke1})"
        with self.assertRaisesRegex(UsageError, "conflicting formula"):
            contract.match_existing_target_formula(desired, existing_conflict)

    def test_unit_projection_remaps_all_paths_and_blocks_residual_source_refs(self) -> None:
        fmap = {
            "275417": "694558",
            "281834": "694559",
            "8376585136465920": "9931028984719361",
            "customized_derived": "customized_target_derived",
        }
        projected = contract.project_rebound_unit(
            _sample_unit(),
            dashboard_id="dashboard_4198763863865757697",
            source_model_id=2064,
            source_subject_id=220106,
            target_model_id=3760,
            target_subject_id=220107,
            target_dataset_name="青橙-过程数据_归因3A沙箱_20261206",
            field_id_map=fmap,
        )
        self.assertEqual(3760, projected["modelId"])
        self.assertEqual(220107, projected["dashboardModel"]["subjectId"])
        self.assertEqual("694558", projected["unitDimensionList"][0]["fieldId"])
        self.assertEqual("694558-1790401-abc-1", projected["unitDimensionList"][0]["uniqueKeyWithTimeStamp"])
        self.assertEqual(
            "9931028984719361",
            projected["unitMeasureList"][0]["format"]["definition"][0]["functionParams"][0]["label"],
        )
        self.assertEqual(
            "customized_target_derived",
            projected["unitMeasureList"][1]["format"]["conditionFormat"]["thresholdRuleFormatList"][0]["ruleList"][0]["filterParam"]["paramId"],
        )
        self.assertEqual("694559", projected["unitFilterList"][0]["fieldId"])
        self.assertEqual(["APP"], projected["unitFilterList"][0]["format"]["filterValue"])

    def test_public_filter_projection_supports_full_and_partial_rebind(self) -> None:
        fmap = {"275415": "694556"}
        # Full rebind including one unit already on target subject
        full_rel, changed = contract.project_rebound_public_filter_relation(
            _sample_relation(["unit_100", "unit_101"]),
            target_unit_ids={"unit_100"},
            already_target_unit_ids={"unit_101"},
            source_model_id=2064,
            source_subject_id=220106,
            target_model_id=3760,
            target_subject_id=220107,
            field_id_map=fmap,
        )
        self.assertTrue(changed)
        leaf = full_rel["unitList"][0]["unitList"][0]
        for key in ("relationUnit", "format"):
            params = leaf[key]["filterUnitParamList"]
            self.assertEqual(1, len(params))
            self.assertEqual((3760, 220107, "694556"), (params[0]["modelId"], params[0]["subjectId"], params[0]["fieldId"]))
            dim = leaf[key]["unitConfig"]["unitDimensionList"][0]
            self.assertEqual("694556", dim["fieldId"])
            self.assertEqual([], dim["format"]["filterValue"])
            self.assertNotIn("preFilterTaskId", dim["format"])

        # Partial rebind splits filterUnitParamList cleanly and keeps source primary dim
        part_rel, part_changed = contract.project_rebound_public_filter_relation(
            _sample_relation(["unit_100", "unit_200"]),
            target_unit_ids={"unit_100"},
            already_target_unit_ids=set(),
            source_model_id=2064,
            source_subject_id=220106,
            target_model_id=3760,
            target_subject_id=220107,
            field_id_map=fmap,
        )
        self.assertTrue(part_changed)
        part_params = part_rel["unitList"][0]["unitList"][0]["relationUnit"]["filterUnitParamList"]
        self.assertEqual(2, len(part_params))
        self.assertEqual(["unit_200"], part_params[0]["unitIdList"])
        self.assertEqual(2064, part_params[0]["modelId"])
        self.assertEqual(["unit_100"], part_params[1]["unitIdList"])
        self.assertEqual(3760, part_params[1]["modelId"])

    def test_schema_projection_remaps_only_target_unit_filter_config_list(self) -> None:
        proj, changed = contract.project_rebound_schema(
            _sample_schema("unit_100"),
            target_unit_ids={"unit_100"},
            field_id_map={"281834": "694559"},
        )
        self.assertTrue(changed)
        item = proj["componentsTree"][0]["children"][0]["props"]["settings"]["filterConfigList"][0]
        self.assertEqual("694559", item["fieldId"])
        self.assertEqual("694559-1790401-abc-3", item["uniqueKeyWithTimeStamp"])

    def test_apply_blocks_before_browser_when_capability_not_allowlisted_or_hash_mismatched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / "plan.json"
            plan = {
                "artifact_type": contract.PLAN_TYPE,
                "schema_version": "1.0.0",
                "operation": contract.OPERATION,
                "sandbox": True,
                "selection": _sample_selection(sandbox=True),
                "plan_sha256": "",
            }
            plan["plan_sha256"] = cmd._artifact_hash(plan, "plan_sha256")
            plan_path.write_text(json.dumps(plan), encoding="utf-8")

            bad_args = SimpleNamespace(
                rebind_mode="apply",
                domain="qingcheng",
                sandbox=True,
                plan=plan_path,
                plan_sha256="0" * 64,
                confirm_sandbox_write=True,
                confirm_production_write=False,
                output=Path(tmp) / "out.json",
                registry=SKILL_ROOT / "references" / "dashboard_write_capabilities.json",
            )
            with patch.object(cmd, "import_playwright") as browser_import:
                with self.assertRaisesRegex(UsageError, "plan-sha256"):
                    cmd.cmd_dataset_rebind_draft(bad_args)
                browser_import.assert_not_called()

            good_hash_args = SimpleNamespace(**{**bad_args.__dict__, "plan_sha256": plan["plan_sha256"]})
            with patch.object(cmd, "import_playwright") as browser_import, patch.object(
                cmd, "load_capability_registry", return_value={}
            ), patch.object(
                cmd,
                "capability_by_operation",
                return_value={
                    "operation": contract.OPERATION,
                    "maturity": "sandbox_verified",
                    "write_policy": "sandbox_only",
                    "readback_coverage": "full",
                    "adapter": contract.ADAPTER,
                },
            ):
                with self.assertRaisesRegex(UsageError, "not allowlisted"):
                    cmd.cmd_dataset_rebind_draft(good_hash_args)
                browser_import.assert_not_called()

    def test_mocked_transaction_forward_restore_and_failure_compensation(self) -> None:
        unit = _sample_unit("unit_100")
        rel = _sample_relation(["unit_100"])
        schema = _sample_schema("unit_100")
        state = {
            "schema": deepcopy(schema),
            "units": {"unit_100": deepcopy(unit), "public_filter_relation_1": deepcopy(rel)},
            "target_formulas": {},
            "next_formula_idx": 1,
            "fail_on_filter_write": False,
        }
        profile_before = {
            "layout": {"page": []},
            "theme": {"bg": "#fff"},
            "text_notes": [],
            "components": [],
            "data_units": [{"unit_id": "unit_100", "model_id": 2064}],
            "public_filters": [{"relation_id": "public_filter_relation_1"}],
            "profile_sha256": canonical_sha256({"v": "before"}),
        }
        selection = contract.validate_selection(_sample_selection(sandbox=True), "qingcheng", sandbox=True)
        target_detail_by_name = contract.parse_subject_detail_catalog(_sample_subject_detail())
        source_catalog = _sample_source_catalog()
        source_formulas = _sample_source_formulas()
        closure, phys = contract.collect_formula_closure(
            contract.extract_unit_field_refs(unit) | {"275415", "281834"}, source_formulas
        )
        phys_map = contract.build_physical_field_map(phys, source_catalog, target_detail_by_name)
        plan = {
            "artifact_type": contract.PLAN_TYPE,
            "schema_version": "1.0.0",
            "operation": contract.OPERATION,
            "sandbox": True,
            "selection": selection,
            "source": {"model_id": 2064, "subject_id": 220106, "unit_ids": ["unit_100"]},
            "target": {"dataset_name": selection["target_dataset_name"], "model_list_key": "3746", "model_type": 2},
            "affected_relation_ids": ["public_filter_relation_1"],
            "physical_field_map": phys_map,
            "base_profile_sha256": profile_before["profile_sha256"],
            "schema_sha256": canonical_sha256(schema),
            "untouched_profile_sha256": canonical_sha256(
                contract.untouched_profile_projection(
                    profile_before,
                    target_unit_ids={"unit_100"},
                    affected_relation_ids={"public_filter_relation_1"},
                )
            ),
            "before_units_sha256": {"unit_100": canonical_sha256(contract.stable_unit(unit))},
            "before_relations_sha256": {
                "public_filter_relation_1": canonical_sha256(contract.stable_unit(rel))
            },
            "published_baseline": None,
            "plan_sha256": "a" * 64,
        }
        live = cmd.LiveRebindContext(
            selection=selection,
            sandbox=True,
            config={"dashboardId": selection["dashboard_id"], "dashboardName": selection["dashboard_name"]},
            schema=deepcopy(schema),
            units={"unit_100": deepcopy(unit), "public_filter_relation_1": deepcopy(rel)},
            source_subject_id=220106,
            existing_target_subject_id=220107,
            existing_target_model_id=3760,
            target_leaf={"key": "3746", "name": selection["target_dataset_name"], "model_type": 2},
            target_detail_by_name=target_detail_by_name,
            source_catalog_by_key=source_catalog,
            source_formulas_by_key=source_formulas,
            existing_target_catalog_by_key=None,
            existing_target_formulas_by_key={},
            target_unit_ids=["unit_100"],
            already_target_unit_ids=[],
            affected_relation_ids=["public_filter_relation_1"],
            formula_closure=closure,
            physical_field_map=phys_map,
            profile=profile_before,
            plan=plan,
        )

        target_param_catalog = {
            info["field_id"]: {
                "key": info["field_id"],
                "title": name,
                "org_param_type": info["org_param_type"],
                "data_type": 2 if info["org_param_type"] == 2 else 1,
            }
            for name, info in target_detail_by_name.items()
        }

        def fake_recorded_post(_page, url, payload, observations):
            observations.append({"method": "POST", "url_path": url, "response_status": 200})
            if url == cmd.MODEL_SELECTED_API:
                return {"status": "success", "data": {"modelId": 3760, "subjectId": 220107}}
            raise AssertionError(f"Unexpected _recorded_post URL: {url}")

        def fake_write_formula(_page, item, observations):
            key = f"customized_new_{state['next_formula_idx']}"
            state["next_formula_idx"] += 1
            observations.append({"method": "POST", "url_path": "/model/customized/column/saveAndUpdate", "response_status": 200})
            state["target_formulas"][key] = {
                "subjectId": item["subjectId"],
                "columnKey": key,
                "columnName": item["columnName"],
                "columnDesc": item["columnDesc"],
                "dataType": item["dataType"],
                "formula": item["formula"],
                "dependencyIndicators": deepcopy(item["dependency"]),
                "globalFilterSpecialConfig": deepcopy(item["globalFilterSpecialConfig"]),
            }
            return {"status": "success"}

        def fake_write_unit(_page, _did, detail, observations):
            observations.append({"method": "POST", "url_path": "/config/update/unit", "response_status": 200})
            state["units"][detail["unitId"]] = deepcopy(detail)
            return {"status": "success"}

        def fake_write_filter(_page, _did, detail, observations):
            observations.append({"method": "POST", "url_path": "/config/update/public/relation/unit", "response_status": 200})
            if state["fail_on_filter_write"]:
                raise UsageError("Injected public filter write failure")
            state["units"][detail["unitId"]] = deepcopy(detail)
            return {"status": "success"}

        def fake_write_schema(_page, _did, _dname, new_schema, observations, expected_schema_sha256=None):
            if expected_schema_sha256 is not None:
                self.assertEqual(expected_schema_sha256, canonical_sha256(state["schema"]))
            if new_schema != schema:
                intents = list((Path(tmp) / "dataset-rebind-recovery" / _did).glob("schema-*.json"))
                self.assertTrue(intents, "A durable recovery intent must exist before dashboardHtml is sent")
                intent = json.loads(intents[-1].read_text(encoding="utf-8"))
                self.assertEqual(schema, intent["baseline_schema"])
                self.assertEqual(canonical_sha256(new_schema), intent["attempted_schema_sha256"])
            observations.append({"method": "POST", "url_path": "/config/save/dashboardHtml", "response_status": 200})
            state["schema"] = deepcopy(new_schema)
            return {"status": "success"}

        def fake_profile(**_kwargs):
            rebound = state["units"]["unit_100"]["modelId"] == 3760
            return {
                "completeness": {"status": "complete"},
                "errors": [],
                "binding_validation": {"errors": []},
                "layout": {"page": []},
                "theme": {"bg": "#fff"},
                "text_notes": [],
                "components": [],
                "data_units": [{"unit_id": "unit_100", "model_id": 3760 if rebound else 2064}],
                "public_filters": [{"relation_id": "public_filter_relation_1"}],
                "profile_sha256": canonical_sha256({"v": "after" if rebound else "before"}),
            }

        def fake_post_json(_page, url, payload, **_kwargs):
            if url == cmd.UNIT_VALUE_API:
                return {
                    "data": {
                        "unit_100": {
                            "unitId": "unit_100",
                            "errorCode": 0,
                            "title": [{"paramId": "694558", "name": "渠道"}, {"paramId": "9931028984719361", "name": "线索量"},
                                      {"paramId": "customized_new_2", "name": "双倍好友率"}],
                            "data": [{"694558": "私域", "9931028984719361": 100}],
                            "hasMore": False,
                        }
                    }
                }
            raise AssertionError(f"Unexpected post_json URL: {url}")

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            cmd, "_recorded_post", side_effect=fake_recorded_post
        ), patch.object(
            cmd, "_read_subject_catalog_and_formulas", side_effect=lambda _p, _d, _s: (target_param_catalog, deepcopy(state["target_formulas"]))
        ), patch.object(
            cmd, "_write_formula", side_effect=fake_write_formula
        ), patch.object(
            cmd, "_write_unit_detail", side_effect=fake_write_unit
        ), patch.object(
            cmd, "_write_filter_detail", side_effect=fake_write_filter
        ), patch.object(
            cmd, "_write_dashboard_schema", side_effect=fake_write_schema
        ), patch.object(
            cmd, "fetch_edit_unit_detail", side_effect=lambda _p, uid, _d, _v: deepcopy(state["units"][uid])
        ), patch.object(
            cmd, "_checked_config", side_effect=lambda _p, _s: {"dashboardHtmlJson": json.dumps(state["schema"])}
        ), patch.object(
            cmd, "profile_edit_dashboard", side_effect=fake_profile
        ), patch.object(
            cmd, "require_complete_profile", side_effect=lambda raw, _lbl="": raw
        ), patch.object(
            cmd, "post_json", side_effect=fake_post_json
        ):
            # 1. Full forward + reverse restore verification succeeds & restores exact baseline
            tx = cmd._execute_rebind_transaction(None, live, Path(tmp), restore_after_verify=True)
            self.assertTrue(tx["ok"])
            self.assertFalse(tx["published"])
            self.assertFalse(tx["automatic_delete_attempted"])
            self.assertEqual(2, len(tx["migrated_formulas"]))
            self.assertEqual(2, len(tx["value_checks"]))
            self.assertTrue(tx["recovery"]["baseline_profile_matched"])
            self.assertEqual(2064, state["units"]["unit_100"]["modelId"])
            self.assertEqual(2, len(tx["retained_resources"]))

            # 2. Failure mid-transaction compensates unit back to 2064 and preserves retained formulas
            state["fail_on_filter_write"] = True
            failed = cmd._execute_rebind_transaction(None, live, Path(tmp), restore_after_verify=False)
            self.assertFalse(failed["ok"])
            self.assertEqual("restored", failed["recovery"]["status"])
            self.assertEqual(2064, state["units"]["unit_100"]["modelId"])
            self.assertEqual(2, len(failed["migrated_formulas"]))
            self.assertTrue(all(f["status"] == "reused" for f in failed["migrated_formulas"]))
            self.assertTrue(failed["recovery"]["baseline_profile_matched"])

            # 3. Server commits dashboardHtml, then the client loses its response.
            state["fail_on_filter_write"] = False
            def commit_then_disconnect(*args, **kwargs):
                fake_write_schema(*args, **kwargs)
                if state["schema"] != schema:
                    raise UsageError("Injected post-commit disconnect")
            with patch.object(cmd, "_write_dashboard_schema", side_effect=commit_then_disconnect):
                failed = cmd._execute_rebind_transaction(None, live, Path(tmp), restore_after_verify=False)
            self.assertFalse(failed["ok"])
            self.assertTrue(failed["recovery"]["baseline_profile_matched"])
            self.assertEqual(canonical_sha256(schema), failed["schema_recovery_target"]["baseline_schema_sha256"])
            self.assertEqual(schema, state["schema"])

            # 4. A third schema state must stop compensation without overwriting it.
            third = {"componentsTree": [], "unrelated_edit": True}
            def commit_third_state(*args, **kwargs):
                state["schema"] = deepcopy(third)
                raise UsageError("Injected concurrent schema edit")
            with patch.object(cmd, "_write_dashboard_schema", side_effect=commit_third_state):
                failed = cmd._execute_rebind_transaction(None, live, Path(tmp), restore_after_verify=False)
            self.assertEqual("failed", failed["recovery"]["status"])
            self.assertIn("third state", failed["recovery"]["error"])
            self.assertEqual(third, state["schema"])
            state["schema"] = deepcopy(schema)
            state["units"] = {"unit_100": deepcopy(unit), "public_filter_relation_1": deepcopy(rel)}

            # 5. Even apparently restored individual objects cannot hide a
            # different complete profile, on either recovery path.
            def profile_drift(**kwargs):
                result = fake_profile(**kwargs)
                if state["units"]["unit_100"]["modelId"] == 2064:
                    result["profile_sha256"] = "f" * 64
                return result
            for fail_filter in (False, True):
                state["fail_on_filter_write"] = fail_filter
                with patch.object(cmd, "profile_edit_dashboard", side_effect=profile_drift):
                    failed = cmd._execute_rebind_transaction(None, live, Path(tmp), restore_after_verify=True)
                self.assertFalse(failed["ok"])
                self.assertEqual("failed", failed["recovery"]["status"])
                self.assertIn("full DashboardProfile", failed["recovery"]["error"])

    def test_live_capability_registry_allowlists_dataset_rebind_and_keeps_generic_bind_blocked(self) -> None:
        cap = cmd.require_allowlisted_capability()
        self.assertEqual(contract.OPERATION, cap["operation"])
        self.assertEqual("verified", cap["maturity"])
        self.assertEqual("allowlisted", cap["write_policy"])
        self.assertEqual("full", cap["readback_coverage"])
        registry = cmd.load_capability_registry()
        generic = cmd.capability_by_operation(registry, "bind_dataset")
        self.assertEqual("blocked", generic["write_policy"])


class MultiDatasetRebindTests(unittest.TestCase):
    """Five-table sandbox shape, using synthetic field/catalog identities."""

    def fixture(self, *, sec_partner=False):
        ids = ["unit_4198763889635561490", "unit_4198763889635561491", "unit_4198763889635561492",
               "unit_4198763889635561481", "unit_4198896412384608261"]
        if sec_partner:
            ids.append("unit_600")
        units = {}
        for uid in ids:
            unit = _sample_unit(uid)
            unit["modelId"] = unit["dashboardModel"]["applicationModelId"] = 3760
            unit["dashboardModel"]["subjectId"] = 220134
            unit["unitMeasureList"] = unit["unitMeasureList"][:1]
            unit["unitFilterList"] = []
            if uid in ids[4:]:
                unit["unitFilterList"] = [{
                    "fieldId": "dept_2", "filterUnitId": "filter_4198904467273482241", "fieldType": 2,
                    "format": {"condition": "in", "filterValue": ["SEC"], "dataType": 2, "orgParamType": 2},
                }]
            units[uid] = unit
        relation = _sample_relation(ids)
        template = relation["unitList"][0]["unitList"][0]
        leaves = []
        for index, name in enumerate(("qici", "channel_map_1", "grade_1", "dept_2"), 1):
            leaf = deepcopy(template)
            leaf["unitId"] = f"public_filter_{index}"
            leaf["unitName"] = name
            for key in ("relationUnit", "format"):
                param = leaf[key]["filterUnitParamList"][0]
                param.update(modelId=3760, subjectId=220134, fieldId=name)
                dim = leaf[key]["unitConfig"]["unitDimensionList"][0]
                dim.update(fieldId=name, showName=name)
                dim["format"].update(preFilterTaskId="old_lookup", preFilterSuccess=True, preFilterValueList=["old"])
            leaves.append(leaf)
        relation["unitList"][0]["unitList"] = leaves
        units[relation["unitId"]] = relation
        return ids, units, relation

    def move(self, units, relation, selected, model, subject, prefix):
        refs = set().union(*(contract.extract_unit_field_refs(units[uid]) for uid in selected))
        refs |= {"qici", "channel_map_1", "grade_1", "dept_2"}
        fmap = {fid: prefix + fid for fid in refs}
        projected, changed = contract.project_rebound_public_filter_relation(
            relation, target_unit_ids=set(selected), already_target_unit_ids=set(),
            source_model_id=3760, source_subject_id=220134, target_model_id=model,
            target_subject_id=subject, field_id_map=fmap,
        )
        self.assertTrue(changed)
        for uid in selected:
            units[uid] = contract.project_rebound_unit(
                units[uid], dashboard_id="dashboard_4198763863865757697",
                source_model_id=3760, source_subject_id=220134, target_model_id=model,
                target_subject_id=subject, target_dataset_name=prefix, field_id_map=fmap,
            )
        units[relation["unitId"]] = projected
        return projected

    def test_partial_and_two_consecutive_switches_keep_siblings_and_clear_caches(self):
        for with_partner in (False, True):
            ids, units, relation = self.fixture(sec_partner=with_partner)
            before = deepcopy(relation)
            step1 = self.move(units, relation, ids[4:], 5000, 250000, "tmk_")
            self.assertEqual(relation, before)
            for leaf in contract._iter_public_filter_leaves(step1):
                for key in ("relationUnit", "format"):
                    params = leaf[key]["filterUnitParamList"]
                    self.assertEqual([4, len(ids) - 4], [len(p["unitIdList"]) for p in params])
                    dim = leaf[key]["unitConfig"]["unitDimensionList"][0]
                    self.assertFalse(contract.FILTER_RUNTIME_KEYS & dim["format"].keys())
                    self.assertEqual([], dim["format"]["filterValue"])
                    self.assertFalse(dim["fieldId"].startswith("tmk_"))
            sibling_units = {uid: deepcopy(units[uid]) for uid in ids[4:]}
            step2 = self.move(units, step1, ids[:4], 6000, 260000, "normal_")
            for first, second in zip(contract._iter_public_filter_leaves(step1), contract._iter_public_filter_leaves(step2)):
                for key in ("relationUnit", "format"):
                    old_sibling = first[key]["filterUnitParamList"][1]
                    new_sibling = next(p for p in second[key]["filterUnitParamList"] if p["modelId"] == 5000)
                    self.assertEqual(old_sibling, new_sibling)
                    self.assertTrue(second[key]["unitConfig"]["unitDimensionList"][0]["fieldId"].startswith("normal_"))
            self.assertEqual(sibling_units, {uid: units[uid] for uid in ids[4:]})
            local = units[ids[4]]["unitFilterList"][0]
            self.assertEqual("filter_4198904467273482241", local["filterUnitId"])
            self.assertEqual(["SEC"], local["format"]["filterValue"])
            rows = edit_profile.build_public_filter_snapshot({relation["unitId"]: step2})
            self.assertEqual(4, len(rows))
            for row in rows:
                self.assertEqual(set(ids), set(row["target_unit_ids"]))
                self.assertEqual(6000, row["value_source_model_id"])
                self.assertEqual(2, len(row["model_bindings"]))

    def test_partial_legacy_value_source_copy_without_params_stays_on_source(self):
        ids, units, relation = self.fixture()
        for leaf in contract._iter_public_filter_leaves(relation):
            leaf["format"].pop("filterUnitParamList")
        projected = self.move(units, relation, ids[4:], 5000, 250000, "tmk_")
        for leaf in contract._iter_public_filter_leaves(projected):
            fields = [leaf[key]["unitConfig"]["unitDimensionList"][0] for key in ("format", "relationUnit")]
            self.assertEqual(fields[0]["fieldId"], fields[1]["fieldId"])
            self.assertFalse(fields[0]["fieldId"].startswith("tmk_"))
            self.assertTrue(all(not contract.FILTER_RUNTIME_KEYS & f["format"].keys() for f in fields))

    def test_sibling_duplicate_entries_and_extra_metadata_are_lossless(self):
        ids, units, relation = self.fixture()
        first = self.move(units, relation, ids[4:], 5000, 250000, "tmk_")
        for leaf in contract._iter_public_filter_leaves(first):
            for key in ("format", "relationUnit"):
                duplicate = deepcopy(leaf[key]["filterUnitParamList"][1])
                duplicate["sibling_extension"] = {"opaque": ["keep", 42]}
                leaf[key]["filterUnitParamList"].append(duplicate)
        second = self.move(units, first, ids[:4], 6000, 260000, "normal_")
        for before, after in zip(contract._iter_public_filter_leaves(first), contract._iter_public_filter_leaves(second)):
            for key in ("format", "relationUnit"):
                self.assertEqual([p for p in before[key]["filterUnitParamList"] if p["modelId"] == 5000],
                                 [p for p in after[key]["filterUnitParamList"] if p["modelId"] == 5000])

    def test_value_checks_all_five_models_empty_errors_headers_and_local_filters(self):
        ids, units, relation = self.fixture()
        relation = self.move(units, relation, ids[4:], 5000, 250000, "tmk_")
        relation = self.move(units, relation, ids[3:4], 6000, 260000, "normal_")
        live = SimpleNamespace(units=units, target_unit_ids=ids[3:4], selection={
            "dashboard_id": "dashboard_4198763863865757697", "verification_filters": [
                {"filter_id": "public_filter_1", "field_name": "qici", "values": ["20261016期"]},
                {"filter_id": "public_filter_4", "field_name": "dept_2", "values": ["SEC"]},
            ],
        })
        mode = ["ready"]
        def respond(_page, _url, payload, **kwargs):
            uid = payload["id"]
            data = {"status": "data_ready", "title": [{"paramId": "dim"}, {"paramId": "metric"}],
                    "data": [], "hasMore": False, "errorCode": 0}
            if mode[0] == "error":
                data.update(errorCode=500, errorMessage="broken")
            elif mode[0] == "pending":
                data["status"] = "pending"
            elif mode[0] == "headers":
                data["title"] = data["title"][:1]
            for item in payload["publicFilterList"]:
                expected = "qici" if item["filterUnitId"] == "public_filter_1" else "dept_2"
                prefix = {3760: "", 5000: "tmk_", 6000: "normal_"}[units[uid]["modelId"]]
                self.assertEqual(prefix + expected, item["fieldId"])
            return {"data": {uid: data}}
        with patch.object(cmd, "fetch_edit_unit_detail", side_effect=lambda _p, uid, *_a: deepcopy(units[uid])), \
                patch.object(cmd, "post_json", side_effect=respond):
            outcomes = cmd._run_value_checks(None, live, target_detail_by_name={})
            self.assertEqual(20, len(outcomes))
            self.assertEqual(set(ids), {r["unit_id"] for r in outcomes})
            self.assertTrue(all(r["rows"] == 0 for r in outcomes))
            self.assertEqual(["SEC"], next(r for r in outcomes if r["unit_id"] == ids[4])["unit_filter_list"][0]["format"]["filterValue"])
            for value in ("error", "pending", "headers"):
                mode[0] = value
                with self.assertRaises(UsageError):
                    cmd._run_value_checks(None, live, target_detail_by_name={})
            mode[0] = "ready"
            for leaf in contract._iter_public_filter_leaves(relation):
                for key in ("relationUnit", "format"):
                    leaf[key]["filterUnitParamList"] = [p for p in leaf[key]["filterUnitParamList"] if p["modelId"] != 5000]
            with self.assertRaisesRegex(UsageError, "mapping"):
                cmd._run_value_checks(None, live, target_detail_by_name={})

    def test_real_apply_gate_rejects_stale_rehashed_plan_without_writes(self):
        current = {"base_profile_sha256": "1" * 64}
        current["plan_sha256"] = cmd._artifact_hash(current, "plan_sha256")
        stale = {"base_profile_sha256": "0" * 64}
        stale["plan_sha256"] = cmd._artifact_hash(stale, "plan_sha256")
        with patch.object(cmd, "_recorded_post") as writes:
            with self.assertRaisesRegex(UsageError, "drifted"):
                cmd._require_current_plan(stale, current, stale["plan_sha256"])
            with self.assertRaises(UsageError):
                cmd._require_current_plan(current, current, "0" * 64)
            cmd._require_current_plan(current, current, current["plan_sha256"])
            writes.assert_not_called()

    def test_live_plan_classifies_remaining_existing_target_and_third_model(self):
        units = {"unit_100": _sample_unit("unit_100"), "unit_101": _sample_unit("unit_101"),
                 "unit_102": _sample_unit("unit_102"), "unit_103": _sample_unit("unit_103")}
        units["unit_102"].update(modelId=3760, modelName="青橙-过程数据_归因3A沙箱_20261206")
        units["unit_102"]["dashboardModel"].update(applicationModelId=3760, subjectId=220107)
        units["unit_103"].update(modelId=5000, modelName="TMK sibling")
        units["unit_103"]["dashboardModel"].update(applicationModelId=5000, subjectId=250000)
        relation = _sample_relation(["unit_100", "unit_101"])
        units[relation["unitId"]] = relation
        selection = contract.validate_selection({**_sample_selection(sandbox=True), "target_unit_ids": ["unit_100"]}, "qingcheng", sandbox=True)
        config = {"dashboardHtmlJson": json.dumps({"componentsTree": []})}
        profile = {"profile_sha256": "a" * 64, "errors": [], "binding_validation": {"errors": []}}
        catalog = _sample_source_catalog()
        target_catalog = {str(v["id"]): {"key": str(v["id"]), "title": v["nameEn"],
                          "org_param_type": 2 if v["nameEn"] in {"qici", "channel_map_1", "channel_map_2"} else 1,
                          "data_type": 2 if v["nameEn"] in {"qici", "channel_map_1", "channel_map_2"} else 1}
                          for v in _sample_subject_detail()["data"]["dimList"] + _sample_subject_detail()["data"]["metricList"]}
        def read_catalog(_p, _did, subject):
            return (catalog, _sample_source_formulas()) if subject == 220106 else (target_catalog, {})
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(cmd, "_checked_config", return_value=config), \
                patch.object(cmd, "extract_component_units", return_value=[{"unit_id": uid} for uid in units]), \
                patch.object(cmd, "fetch_edit_unit_detail", side_effect=lambda _p, uid, *_a: deepcopy(units[uid])), \
                patch.object(cmd, "post_json", side_effect=[_sample_model_list(), _sample_subject_detail()]), \
                patch.object(cmd, "_read_subject_catalog_and_formulas", side_effect=read_catalog), \
                patch.object(cmd, "profile_edit_dashboard", return_value=profile), \
                patch.object(cmd, "require_complete_profile", return_value=profile):
            context = cmd._load_live_context(None, selection, Path(tmp), sandbox=True)
        self.assertEqual(["unit_100"], context.target_unit_ids)
        self.assertEqual(["unit_101"], context.remaining_source_unit_ids)
        self.assertEqual(["unit_102"], context.already_target_unit_ids)
        self.assertEqual(["unit_103"], context.sibling_model_unit_ids)
        self.assertEqual({"unit_101", "unit_102", "unit_103"}, set(context.plan["preserved_units_sha256"]))
        self.assertEqual(2064, context.plan["public_filter_projection"][0]["value_source_model_id"])
        self.assertEqual(2, len(context.plan["public_filter_projection"][0]["model_bindings"]))

    def test_profile_checks_each_models_field_catalog_and_both_mapping_copies(self):
        ids, units, relation = self.fixture()
        relation = self.move(units, relation, ids[4:], 5000, 250000, "tmk_")
        components = [{"unit_id": uid, "component_id": "node_" + uid, "component_type": "u_pivot"} for uid in ids]
        data_units = [{"unit_id": uid, "unit_type": "u_pivot", "dashboard_model": units[uid]["dashboardModel"],
                       "fields": [], "component": comp} for uid, comp in zip(ids, components)]
        # Minimal normalized component snapshot for the binding validator.
        datasets = edit_profile.build_dataset_snapshot(data_units)
        snapshot = {"components": [dict(comp, dataset_id=f"subject_{units[comp['unit_id']]['dashboardModel']['subjectId']}")
                                    for comp in components], "datasets": datasets, "formulas": [], "component_filters": []}
        trees = [{"subject_id": subject, "fields": [{"key": prefix + fid} for fid in ("qici", "channel_map_1", "grade_1", "dept_2")]}
                 for subject, prefix in ((220134, ""), (250000, "tmk_"))]
        def validate():
            snapshot["public_filters"] = edit_profile.build_public_filter_snapshot({relation["unitId"]: relation})
            return edit_profile.validate_data_component_bindings(
                component_units=[], data_units=data_units, snapshot=snapshot,
                dataset_fields=trees, include_dataset_fields=True)
        self.assertEqual([], validate()["errors"])
        trees[1]["fields"].pop()
        self.assertIn("PUBLIC_FILTER_DATASET_FIELD_UNRESOLVED", {e["code"] for e in validate()["errors"]})
        trees[1]["fields"].append({"key": "tmk_dept_2"})
        leaf = contract._iter_public_filter_leaves(relation)[0]
        leaf["format"]["filterUnitParamList"][1]["subjectId"] = 999999
        codes = {e["code"] for e in validate()["errors"]}
        self.assertTrue({"PUBLIC_FILTER_BINDING_COPIES_MISMATCH", "PUBLIC_FILTER_UNIT_MODEL_MISMATCH"} <= codes)
        snapshot.pop("public_filters")
        # Older normalized snapshots, without the new optional bindings, still work.
        legacy = edit_profile.validate_data_component_bindings(
            component_units=[], data_units=data_units, snapshot=snapshot,
            dataset_fields=trees, include_dataset_fields=True)
        self.assertEqual([], legacy["errors"])


if __name__ == "__main__":
    unittest.main()
