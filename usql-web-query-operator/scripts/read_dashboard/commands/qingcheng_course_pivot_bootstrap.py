"""Unpublished P4C bootstrap for the dedicated course-pivot sandbox exercise.

Only the two allowlisted Qingcheng folders are writable. Existing P4C UI helpers
allocate the dashboard, its isolated subject and public-filter shells. No copy
of a production subject, publication, resource deletion or policy promotion.
"""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from typing import Any
from pathlib import Path

from ..dashboard_build_adapters import TaitanDashboardBuildV1Adapter
from ..dashboard_build_evidence import menu_folder_snapshot
from ..dashboard_change import canonical_sha256
from ..dashboard_write_adapters import _write_dashboard_schema, _write_formula, _write_unit_detail
from ..edit_profile import build_edit_url, fetch_edit_dashboard_config, fetch_edit_unit_detail, open_edit_page
from ..menu import fetch_dashboard_menu
from ..profile import extract_component_units, parse_dashboard_html
from ..qingcheng_course_pivot import (ALLOWED_BOOTSTRAP_FOLDERS, CoursePivotScope, DIMENSIONS, FILTERS,
                                      MEASURES, OLD_RECEIVING, OWNER, ROWS, assert_formula, dependencies,
                                      filter_leaves, root_grid, sandbox_name, validate_filters, validate_physical_fields)
from ..pivot_ratio_fields import require
from ..write_capabilities import capability_by_operation, load_capability_registry
from .capture_dashboard_build_evidence import _automate_dashboard_component_creation
from .qingcheng_ops_course_pivot import (CONFIG_KEYS, _save, active_version, formula_by_name, model_subject,
                                         read_board, validate_baseline)


def _field(name: str, *, label: str | None = None) -> dict:
    return {"field_id": (DIMENSIONS | MEASURES)[name], "field_name": label or name, "physical_name": name}


def _formula(page: Any, scope: CoursePivotScope, artifacts: Path, definition: dict, receipt: dict, persist) -> str:
    current = read_board(page, scope, artifacts)
    require(formula_by_name(current, definition["columnName"]) is None, "A clean bootstrap subject already contains a conflicting formula.")
    resource = {"type": "formula", "id": None, "name": definition["columnName"], "status": "outcome_unknown"}
    receipt["retained_resources"].append(resource)
    persist()
    _write_formula(page, definition, receipt["writes"])
    observed = read_board(page, scope, artifacts)
    item = formula_by_name(observed, definition["columnName"])
    require(item is not None, "Bootstrap formula did not appear in its isolated subject catalog.")
    resource.update(id=item["columnKey"], status="created")
    persist()
    assert_formula(item, definition, item["columnKey"])
    return item["columnKey"]


def bootstrap_sandbox(page: Any, args: Any, artifacts: Path) -> tuple[CoursePivotScope, list[dict]]:
    require(args.bootstrap_in_folder_id in ALLOWED_BOOTSTRAP_FOLDERS and sandbox_name(args.bootstrap_dashboard_name)
            and args.confirm_sandbox_write and args.headed and args.domain == "qingcheng", "Exact visible sandbox-bootstrap authorization is required.")
    folder_id = args.bootstrap_in_folder_id
    folder_name, folder_path = ALLOWED_BOOTSTRAP_FOLDERS[folder_id]
    registry = load_capability_registry()
    for operation in ("create_dashboard", "create_pivot_component", "create_formula", "create_public_filter", "assemble_new_dashboard"):
        cap = capability_by_operation(registry, operation)
        require(cap.get("maturity") == "verified" and cap.get("write_policy") == "allowlisted"
                and cap.get("readback_coverage") == "full", "A required P4C bootstrap capability is unavailable.")
    source = read_board(page, CoursePivotScope(), artifacts, full=True)
    validate_baseline(source)
    snapshot = menu_folder_snapshot(fetch_dashboard_menu(page), folder_id=folder_id, folder_path=folder_path, folder_name=folder_name)
    require(not any(x["dashboard_name"] == args.bootstrap_dashboard_name for x in snapshot["dashboards"]), "The bootstrap dashboard name is already occupied.")
    receipt = {"artifact_type": "QingchengCoursePivotBootstrapReceipt", "ok": False, "published": False,
               "automatic_delete_attempted": False, "retained_resources": [], "orphaned_resources": [], "writes": [],
               "folder_snapshot_sha256": snapshot["snapshot_sha256"]}
    receipt_path = artifacts / (canonical_sha256([snapshot["snapshot_sha256"], args.bootstrap_dashboard_name]) + "-bootstrap.json")
    require(not receipt_path.exists(), "This exact bootstrap already has a receipt; do not repeat an uncertain create.")
    def persist():
        receipt["bootstrap_receipt_sha256"] = canonical_sha256({k: v for k, v in receipt.items() if k != "bootstrap_receipt_sha256"})
        _save(receipt_path, receipt)
    _save(receipt_path, receipt, exclusive=True)
    persist()
    try:
        shell_plan = {"dashboard_name": args.bootstrap_dashboard_name,
                      "target_folder": {"folder_id": folder_id, "folder_path": folder_path, "folder_name": folder_name}}
        shell = {"type": "dashboard", "id": None, "status": "outcome_unknown"}
        receipt["retained_resources"].append(shell)
        persist()
        adapter = TaitanDashboardBuildV1Adapter(page=page, args=args)
        created = adapter.ensure_dashboard_shell(shell_plan, {})["resource"]
        dashboard_id = created["dashboard_id"]
        shell.update(id=dashboard_id, status="created")
        persist()
        config = fetch_edit_dashboard_config(page, dashboard_id, "draft")
        require(config.get("haveEditPermission") is True and OWNER in config.get("ownerList", [])
                and config.get("dashboardName") == args.bootstrap_dashboard_name
                and not extract_component_units(parse_dashboard_html(config)), "P4C did not create a clean owner-controlled dashboard shell.")
        manifest = {"dataset": {"dataset_name": "转化数据", "application_model_id": 2460, "model_type": 2,
                                 "reuse_existing_dataset_for_sandbox": True},
                    "component_name": "转化渠道汇总",
                    "dimensions": [_field(name) for name, _ in (*ROWS, ("xiaozu", "小组"), ("dazu", "大组"))],
                    "measures": [_field(name) for name in ("income", "refund", "promit")], "local_filters": []}
        pending_pivot = {"type": "u_pivot", "id": None, "status": "outcome_unknown"}
        receipt["retained_resources"].append(pending_pivot)
        persist()
        _automate_dashboard_component_creation(page, SimpleNamespace(operation="create_pivot_component", sandbox_dashboard_id=dashboard_id,
                                                                     expected_dashboard_name=args.bootstrap_dashboard_name), manifest, artifacts)
        config = fetch_edit_dashboard_config(page, dashboard_id, "draft")
        components = extract_component_units(parse_dashboard_html(config))
        require(len(components) == 1 and components[0]["component_type"] == "u_pivot", "Bootstrap must allocate exactly one physical baseline pivot.")
        pivot_id = components[0]["unit_id"]
        pivot = fetch_edit_unit_detail(page, pivot_id, dashboard_id, "draft")
        pending_pivot.update(id=pivot_id, status="created")
        persist()
        subject = pivot.get("dashboardModel", {}).get("subjectId")
        require(type(subject) is int and subject not in source.catalogs and pivot.get("modelId") == 2460
                and pivot["dashboardModel"].get("dashboardId") == dashboard_id, "P4C failed to allocate an isolated model 2460 subject.")
        # The relation identity is filled after the native public-filter shells exist.
        scope = CoursePivotScope(dashboard_id, args.bootstrap_dashboard_name, "public_filter_relation_1", pivot_id, subject, sandbox=True)
        fields = read_board(page, scope, artifacts).catalogs[subject]
        validate_physical_fields(fields)
        definitions = [
            ("接量人力", OLD_RECEIVING, dependencies(("legacy_receiving_key",), 2)),
            ("退费率", "ifnull(sum(${refund})/sum(${income}),0)", dependencies(("refund", "income"))),
            ("综合单效", "ifnull(sum(${promit})/sum(${v_lead}),0)", dependencies(("promit", "v_lead"))),
        ]
        ids = {}
        for name, expression, deps in definitions:
            ids[name] = _formula(page, scope, artifacts, {"subjectId": subject, "columnKey": None, "columnName": name,
                                                        "columnDesc": "", "dataType": 1, "formula": expression,
                                                        "dependencyIndicators": deps, "globalFilterSpecialConfig": []}, receipt, persist)
        ids["人效"] = _formula(page, scope, artifacts, {"subjectId": subject, "columnKey": None, "columnName": "人效", "columnDesc": "", "dataType": 1,
                                                      "formula": "ifnull(sum(${promit})/${接量人力},0)",
                                                      "dependencyIndicators": [*dependencies(("promit",)), {"paramId": ids["接量人力"], "orgParamType": 4, "needBoundaryValue": False}],
                                                      "globalFilterSpecialConfig": []}, receipt, persist)
        for index, field in enumerate(pivot["unitDimensionList"]):
            field["showName"] = [*ROWS, ("xiaozu", "小组"), ("dazu", "大组")][index][1]
            field["sortValue"] = "desc" if index == 0 else ""
        for name in ("接量人力", "人效", "退费率", "综合单效"):
            pivot["unitMeasureList"].append({"fieldId": ids[name], "fieldType": 1, "showName": name, "frontRender": 0,
                                            "format": {"measureType": "main", "dataType": 1, "numberType": 2 if name == "退费率" else 1,
                                                       "decimalPlaces": 2, "isAggregation": False, "changeParamType": 4, "orgParamType": 4,
                                                       "filterType": ["aggregationFilter"]}})
        pivot["format"].update(isTotal=1, isOpen=1, fieldMeasureNameSortList=[x["showName"] for x in pivot["unitMeasureList"]])
        _write_unit_detail(page, dashboard_id, pivot, receipt["writes"])
        relation_ids = []
        for name, title in FILTERS:
            before_components = extract_component_units(parse_dashboard_html(fetch_edit_dashboard_config(page, dashboard_id, "draft")))
            before_ids = {x["unit_id"] for x in before_components}
            pending = {"type": "public_filter_relation", "id": None, "status": "outcome_unknown"}
            receipt["retained_resources"].append(pending)
            persist()
            _automate_dashboard_component_creation(page, SimpleNamespace(operation="create_public_filter", sandbox_dashboard_id=dashboard_id,
                                                                         expected_dashboard_name=args.bootstrap_dashboard_name),
                                                  {"field": _field(name), "filter_name": title,
                                                   "target_component_names": ["转化渠道汇总"],
                                                   "target_components": [{"name": "转化渠道汇总", "component_id": components[0]["node_id"], "unit_id": pivot_id}]}, artifacts)
            after_components = extract_component_units(parse_dashboard_html(fetch_edit_dashboard_config(page, dashboard_id, "draft")))
            added = [x["unit_id"] for x in after_components if x["unit_id"] not in before_ids]
            require(len(added) == 1 and added[0].startswith("public_filter_relation_"), "P4C filter creation did not return one new relation.")
            relation_ids.extend(added)
            pending.update(id=added[0], status="created")
            persist()
        relations = [fetch_edit_unit_detail(page, rid, dashboard_id, "draft") for rid in relation_ids]
        combined = deepcopy(relations[0])
        combined["unitList"] = []
        for detail, (_, title) in zip(relations, FILTERS):
            wrappers = detail.get("unitList") or []
            require(len(wrappers) == 1 and len(wrappers[0].get("unitList", [])) == 1, "P4C returned an unsupported filter wrapper shape.")
            wrapper = deepcopy(wrappers[0])
            leaf = wrapper["unitList"][0]
            leaf["unitName"] = title
            for copy in (leaf.get("relationUnit") or {}, leaf.get("format") or {}):
                for field in copy.get("unitConfig", {}).get("unitDimensionList", []):
                    field["format"]["displayFilterName"] = title
            combined["unitList"].append(wrapper)
        scope = CoursePivotScope(dashboard_id, args.bootstrap_dashboard_name, relation_ids[0], pivot_id, subject, sandbox=True)
        validate_filters(combined, scope, [pivot_id])
        from ..filter_edit import update_public_filter_detail
        config = fetch_edit_dashboard_config(page, dashboard_id, "draft")
        update_public_filter_detail(page, dashboard_id, config.get("htmlId"), combined)
        schema = parse_dashboard_html(config)
        grid = root_grid(schema)
        unit_to_node = {x["unit_id"]: x["node_id"] for x in extract_component_units(schema)}
        keep = [unit_to_node[relation_ids[0]], unit_to_node[pivot_id]]
        grid["children"] = [next(x for x in grid["children"] if x["id"] == node_id) for node_id in keep]
        grid["props"]["layout"] = [{"i": ".$" + node, "x": 0, "y": y, "w": 20, "h": h, "minH": 5, "static": False}
                                     for node, y, h in ((keep[0], 0, 8), (keep[1], 8, 36))]
        _write_dashboard_schema(page, dashboard_id, args.bootstrap_dashboard_name, schema, receipt["writes"], canonical_sha256(parse_dashboard_html(config)))
        final = read_board(page, scope, artifacts, full=True)
        validate_baseline(final)
        require(active_version(page, scope, allow_unpublished=True) is None, "Bootstrap must remain unpublished.")
        require(read_board(page, CoursePivotScope(), artifacts).body() == source.body(), "Production changed during P4C bootstrap.")
        receipt.update(ok=True, scope=scope.__dict__, baseline_sha256=canonical_sha256(final.body()),
                       baseline_profile_sha256=final.profile["profile_sha256"])
        receipt["orphaned_resources"] = [{"type": "public_filter_relation", "id": rid, "status": "detached_root_retained"} for rid in relation_ids[1:]]
        persist()
        return scope, receipt["retained_resources"]
    except Exception as exc:
        # A fresh inventory can resolve a shell creation whose response was lost.
        try:
            after = menu_folder_snapshot(fetch_dashboard_menu(page), folder_id=folder_id, folder_path=folder_path, folder_name=folder_name)
            known = {x["dashboard_id"] for x in snapshot["dashboards"]}
            receipt["observed_new_dashboards"] = [{"type": "dashboard", "id": x["dashboard_id"]} for x in after["dashboards"]
                                                   if x["dashboard_id"] not in known and x["dashboard_name"] == args.bootstrap_dashboard_name]
        except Exception:
            receipt["inventory_unresolved"] = True
        receipt.update(error_type=type(exc).__name__, orphaned_resources=deepcopy(receipt["retained_resources"]), manual_cleanup_required=True)
        persist()
        raise
