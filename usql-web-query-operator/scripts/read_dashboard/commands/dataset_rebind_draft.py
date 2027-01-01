"""Governed draft dataset rebinding for Taitan SQL dashboards; never publishes."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Mapping
from uuid import uuid4

from _shared.browser import import_playwright, launch_context
from _shared.config import DEFAULT_ARTIFACTS, RUNTIME_DIR
from _shared.env import load_env_file
from _shared.errors import UsageError
from _shared.fs_utils import ensure_runtime, safe_artifact_dir

from ..common import write_json
from .. import qingcheng_ops_rebind as qc_ops
from ..dashboard_change import _core_api, canonical_sha256, require_complete_profile
from ..dashboard_dataset_rebind import (
    ADAPTER,
    OPERATION,
    PLAN_TYPE,
    RECEIPT_TYPE,
    SANDBOX_EVIDENCE_TYPE,
    SUPPORTED_UNIT_TYPES,
    _iter_public_filter_leaves,
    build_physical_field_map,
    collect_formula_closure,
    extract_public_filter_field_refs,
    extract_schema_filter_field_refs,
    extract_unit_field_refs,
    match_existing_target_formula,
    parse_subject_detail_catalog,
    project_rebound_public_filter_relation,
    project_rebound_schema,
    project_rebound_unit,
    remap_formula_payload,
    require,
    resolve_model_list_leaf,
    stable_unit,
    untouched_profile_projection,
    validate_selection,
)
from ..dashboard_write_adapters import (
    _formula_item,
    _formula_projection,
    _recorded_post,
    _write_dashboard_schema,
    _write_filter_detail,
    _write_formula,
    _write_unit_detail,
)
from ..edit_profile import (
    EDIT_API_ROOT,
    build_public_filter_snapshot,
    build_edit_url,
    fetch_dataset_fields,
    fetch_edit_dashboard_config,
    fetch_edit_unit_detail,
    open_edit_page,
    profile_edit_dashboard,
)
from ..profile import (
    default_unit_value_payload,
    extract_component_units,
    fetch_dashboard_config,
    parse_dashboard_html,
    post_json,
    summarize_unit_value,
)
from ..write_capabilities import DEFAULT_REGISTRY, capability_by_operation, load_capability_registry
from .receiving_key_draft import VERSION_LIST_API
from . import ops_native_filters as native
from . import ops_rebind_stage as ops_stage


MODEL_LIST_API = f"{EDIT_API_ROOT}/model/list"
MODEL_SELECTED_API = f"{EDIT_API_ROOT}/model/selected"
MODEL_SUBJECT_DETAIL_API = f"{EDIT_API_ROOT}/model/subject/detail"
UNIT_VALUE_API = f"{EDIT_API_ROOT}/value/unit"


@dataclass
class LiveRebindContext:
    selection: dict[str, Any]
    sandbox: bool
    config: dict[str, Any]
    schema: dict[str, Any]
    units: dict[str, dict[str, Any]]
    source_subject_id: int
    existing_target_subject_id: int | None
    existing_target_model_id: int | None
    target_leaf: dict[str, Any]
    target_detail_by_name: dict[str, dict[str, Any]]
    source_catalog_by_key: dict[str, dict[str, Any]]
    source_formulas_by_key: dict[str, dict[str, Any]]
    existing_target_catalog_by_key: dict[str, dict[str, Any]] | None
    existing_target_formulas_by_key: dict[str, dict[str, Any]]
    target_unit_ids: list[str]
    already_target_unit_ids: list[str]
    affected_relation_ids: list[str]
    formula_closure: list[dict[str, Any]]
    physical_field_map: dict[str, dict[str, Any]]
    profile: dict[str, Any]
    plan: dict[str, Any]
    remaining_source_unit_ids: list[str] = field(default_factory=list)
    sibling_model_unit_ids: list[str] = field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UsageError(f"Unable to read JSON artifact {path}: {exc}") from exc
    require(isinstance(value, dict), f"Artifact must be a JSON object: {path}")
    return value


def _artifact_hash(payload: Mapping[str, Any], key: str) -> str:
    return canonical_sha256({k: v for k, v in payload.items() if k != key})


def _require_current_plan(reviewed: Mapping[str, Any], current: Mapping[str, Any], expected_sha256: str) -> None:
    """The shared real Apply gate, also exercised by the zero-write stale probe."""
    require(
        reviewed.get("plan_sha256") == expected_sha256 == _artifact_hash(reviewed, "plan_sha256")
        and current.get("plan_sha256") == _artifact_hash(current, "plan_sha256")
        and reviewed == current,
        "Live draft or target catalog drifted from the reviewed Plan; no write was attempted.",
    )


def require_allowlisted_capability(registry_path: Path = DEFAULT_REGISTRY) -> dict[str, Any]:
    registry = load_capability_registry(registry_path)
    capability = capability_by_operation(registry, OPERATION)
    require(
        capability.get("maturity") == "verified"
        and capability.get("write_policy") == "allowlisted"
        and capability.get("readback_coverage") == "full"
        and capability.get("adapter") == ADAPTER,
        f"Capability {OPERATION} is not allowlisted with verified full-readback adapter.",
    )
    return capability


def _checked_config(page: Any, selection: Mapping[str, Any]) -> dict[str, Any]:
    config = fetch_edit_dashboard_config(page, selection["dashboard_id"], "draft")
    require(
        config.get("dashboardId") == selection["dashboard_id"]
        and config.get("dashboardName") == selection["dashboard_name"]
        and config.get("haveEditPermission") is True
        and selection["owner"] in (config.get("ownerList") or []),
        "Live draft dashboard identity, owner, or edit permission failed verification.",
    )
    return config


def _read_published_baseline(page: Any, selection: Mapping[str, Any]) -> dict[str, Any] | None:
    rows = post_json(page, VERSION_LIST_API, {"id": selection["dashboard_id"]}).get("data")
    require(isinstance(rows, list), "Published version list is unavailable.")
    active = [
        item for item in rows
        if isinstance(item, dict) and item.get("versionStatus") == 1 and item.get("isGrayscale") == 0
    ]
    if not active:
        return None
    require(len(active) == 1, "Expected at most one active full-release version.")
    version_id = str(active[0].get("versionId") or "")
    require(re.fullmatch(r"version_\d+", version_id) is not None, f"Invalid active versionId: {version_id!r}")
    public = fetch_dashboard_config(page, selection["dashboard_id"])
    require(
        public.get("dashboardId") == selection["dashboard_id"]
        and public.get("dashboardName") == selection["dashboard_name"],
        "Published dashboard identity mismatch.",
    )
    return {
        "version_id": version_id,
        "schema_sha256": canonical_sha256(parse_dashboard_html(public)),
    }


def _read_subject_catalog_and_formulas(
    page: Any,
    dashboard_id: str,
    subject_id: int,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    trees = fetch_dataset_fields(page, dashboard_id, [int(subject_id)], [2], [])
    require(
        len(trees) == 1 and trees[0].get("subject_id") == int(subject_id) and not trees[0].get("error"),
        f"Subject {subject_id} field catalog readback failed.",
    )
    rows = trees[0].get("fields") or []
    require(bool(rows), f"Subject {subject_id} field catalog is empty.")
    by_key: dict[str, dict[str, Any]] = {}
    formulas: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(row.get("key") or "")
        require(bool(key) and key not in by_key, f"Duplicate or missing field key in subject {subject_id}: {key!r}")
        by_key[key] = dict(row)
        if key.startswith("customized_"):
            raw = _formula_item(page, key)
            require(
                raw.get("columnKey") == key
                and raw.get("subjectId") == int(subject_id)
                and raw.get("columnName") == row.get("title")
                and raw.get("indicatorType") == "CUSTOMIZED_MEASURE"
                and raw.get("dataType") == 1,
                f"Formula catalog consistency check failed for {key}.",
            )
            require(
                all(isinstance(dep.get("paramId"), str) for dep in raw.get("dependencyIndicators") or []),
                f"Formula {key} dependency paramId must be a literal string.",
            )
            formulas[key] = _formula_projection(raw)
    return by_key, formulas


def _load_live_context(
    page: Any,
    selection: dict[str, Any],
    artifacts: Path,
    *,
    sandbox: bool,
) -> LiveRebindContext:
    panel = qc_ops.validate_scope(selection, sandbox=sandbox) if selection.get("rebind_profile") else None
    if panel:
        require(selection.get("channel_tab_policy") == "remove_public_and_filter_douyin_by_channel"
                and (selection["source_model_id"] == 2064 or selection.get("complete_native_controls")),
                "Use the reviewed channel tab policy and the exact conversion predecessor.")
    config = _checked_config(page, selection)
    schema = parse_dashboard_html(config)
    components = extract_component_units(schema)
    require(bool(components), "Dashboard has no extractable component units.")
    units: dict[str, dict[str, Any]] = {}
    for comp in components:
        uid = str(comp.get("unit_id") or "")
        if uid and uid not in units:
            detail = fetch_edit_unit_detail(page, uid, selection["dashboard_id"], "draft")
            require(detail.get("unitId") == uid, f"Unit detail identity mismatch: {uid}")
            units[uid] = detail
    if panel and selection.get("complete_native_controls"):
        return ops_stage.completion_context(page, selection, config, schema, units, artifacts)

    source_model_id = int(selection["source_model_id"])
    source_subjects = sorted(
        {
            int(u["dashboardModel"]["subjectId"])
            for u in units.values()
            if isinstance(u.get("dashboardModel"), Mapping)
            and u["dashboardModel"].get("applicationModelId") == source_model_id
            and u["dashboardModel"].get("modelType") == 2
            and type(u["dashboardModel"].get("subjectId")) is int
        }
    )
    if selection["source_subject_id"] is not None:
        source_subject_id = int(selection["source_subject_id"])
        require(source_subject_id in source_subjects, f"source_subject_id {source_subject_id} not bound on live draft.")
    else:
        require(
            len(source_subjects) == 1,
            f"Expected exactly one subject for source_model_id {source_model_id}; found {source_subjects}.",
        )
        source_subject_id = source_subjects[0]

    # Resolve target SQL dataset via read-only model/list + model/subject/detail (0 writes!)
    model_list = post_json(page, MODEL_LIST_API, {})
    target_leaf = resolve_model_list_leaf(
        model_list,
        target_dataset_name=selection["target_dataset_name"],
        target_model_list_key=selection["target_model_list_key"],
    )
    target_detail = post_json(
        page,
        MODEL_SUBJECT_DETAIL_API,
        {"modelType": 2, "dashboardId": selection["dashboard_id"], "key": target_leaf["key"]},
    )
    target_detail_by_name = parse_subject_detail_catalog(target_detail)
    if panel:
        require(target_leaf["parent_id"] == qc_ops.FOLDER, "Unexpected Qingcheng dataset folder.")

    # Check if dashboard already has a subject bound to the target dataset name / model_id
    existing_target_pairs = sorted(
        {
            (int(u["dashboardModel"]["applicationModelId"]), int(u["dashboardModel"]["subjectId"]))
            for u in units.values()
            if isinstance(u.get("dashboardModel"), Mapping)
            and u["dashboardModel"].get("modelType") == 2
            and type(u["dashboardModel"].get("applicationModelId")) is int
            and type(u["dashboardModel"].get("subjectId")) is int
            and (
                (selection["target_model_id"] is not None and u["dashboardModel"]["applicationModelId"] == selection["target_model_id"])
                or str(u.get("modelName") or "").strip() == target_leaf["name"]
            )
        }
    )
    require(len(existing_target_pairs) <= 1, f"Ambiguous existing target dataset bindings on draft: {existing_target_pairs}")
    existing_target_model_id = existing_target_pairs[0][0] if existing_target_pairs else selection["target_model_id"]
    existing_target_subject_id = existing_target_pairs[0][1] if existing_target_pairs else None
    if existing_target_model_id is not None:
        require(existing_target_model_id != source_model_id, "Target dataset resolves to source_model_id.")

    # Resolve target_unit_ids on source_model_id / source_subject_id
    eligible_source_units = sorted(
        uid
        for uid, u in units.items()
        if isinstance(u.get("dashboardModel"), Mapping)
        and u["dashboardModel"].get("applicationModelId") == source_model_id
        and u["dashboardModel"].get("subjectId") == source_subject_id
        and u.get("unitType") in SUPPORTED_UNIT_TYPES
    )
    if selection["target_unit_ids"] is not None:
        target_unit_ids = list(selection["target_unit_ids"])
        for uid in target_unit_ids:
            require(
                uid in eligible_source_units,
                f"Requested target unit {uid} is not an eligible unit on model {source_model_id} / subject {source_subject_id}.",
            )
    else:
        target_unit_ids = eligible_source_units
    require(bool(target_unit_ids), f"No eligible data units found on model {source_model_id} / subject {source_subject_id}.")

    already_target_unit_ids = sorted(
        uid
        for uid, u in units.items()
        if existing_target_subject_id is not None
        and isinstance(u.get("dashboardModel"), Mapping)
        and u["dashboardModel"].get("applicationModelId") == existing_target_model_id
        and u["dashboardModel"].get("subjectId") == existing_target_subject_id
        and u.get("unitType") in SUPPORTED_UNIT_TYPES
    )
    remaining_source_unit_ids = sorted(set(eligible_source_units) - set(target_unit_ids))
    sibling_model_unit_ids = sorted(
        uid for uid, unit in units.items()
        if unit.get("unitType") in SUPPORTED_UNIT_TYPES
        and uid not in set(eligible_source_units) | set(already_target_unit_ids)
    )
    for uid in sibling_model_unit_ids:
        model = units[uid].get("dashboardModel") or {}
        require(
            model.get("modelType") == 2 and type(model.get("subjectId")) is int
            and type(model.get("applicationModelId")) is int
            and model["applicationModelId"] not in {source_model_id, existing_target_model_id},
            f"Sibling data unit {uid} must have an unrelated, resolved SQL model/subject.",
        )

    source_catalog_by_key, source_formulas_by_key = _read_subject_catalog_and_formulas(
        page, selection["dashboard_id"], source_subject_id
    )
    existing_target_catalog_by_key: dict[str, dict[str, Any]] | None = None
    existing_target_formulas_by_key: dict[str, dict[str, Any]] = {}
    if existing_target_subject_id is not None:
        existing_target_catalog_by_key, existing_target_formulas_by_key = _read_subject_catalog_and_formulas(
            page, selection["dashboard_id"], existing_target_subject_id
        )

    # Collect all referenced field IDs across target units, schema filterConfigList, and affected public filters
    target_unit_set = set(target_unit_ids)
    already_target_set = set(already_target_unit_ids)
    referenced_ids: set[str] = set()
    for uid in target_unit_ids:
        referenced_ids |= extract_unit_field_refs(units[uid])
    referenced_ids |= extract_schema_filter_field_refs(schema, target_unit_ids=target_unit_set, ops_panel=panel)

    affected_relation_ids: list[str] = []
    for uid, u in sorted(units.items()):
        if u.get("unitType") != "public_filter_relation":
            continue
        pf_refs = extract_public_filter_field_refs(
            u,
            target_unit_ids=target_unit_set,
            already_target_unit_ids=already_target_set,
            source_model_id=source_model_id,
            source_subject_id=source_subject_id,
        )
        if pf_refs:
            affected_relation_ids.append(uid)
            referenced_ids |= pf_refs

    # Compute formula closure & verify 100% physical column compatibility
    formula_closure, required_physical_ids = collect_formula_closure(referenced_ids, source_formulas_by_key)
    if panel:
        require(not remaining_source_unit_ids and not already_target_unit_ids
                and affected_relation_ids == [panel.relation_id]
                and all(units[uid].get("modelName") == panel.source_name for uid in panel.ids)
                and set(sibling_model_unit_ids) == qc_ops.PANELS[2460].retained().ids,
                "Expected the original complete operations panel and its exact sibling.")
        relation = units[panel.relation_id]
        qc_ops.checked_controls(panel, relation, _iter_public_filter_leaves(relation), source_model_id, source_subject_id)
        qc_ops.validate_columns(panel, source_catalog_by_key, target_detail_by_name, formula_closure, required_physical_ids)
    physical_field_map = build_physical_field_map(
        required_physical_ids,
        source_catalog_by_key,
        target_detail_by_name,
        target_param_catalog_by_key=existing_target_catalog_by_key,
        ops_panel=panel,
    )

    # Validate verification_filters reference real columns in target dataset
    for vf in selection["verification_filters"]:
        require(
            vf["field_name"] in target_detail_by_name
            and target_detail_by_name[vf["field_name"]]["org_param_type"] == 2,
            f"verification_filter field {vf['field_name']!r} is not a dimension in target dataset.",
        )

    # Pre-check formula compatibility if target_subject_id already exists on draft
    formula_plan_items: list[dict[str, Any]] = []
    sim_field_map = {old_id: info["new_field_id"] for old_id, info in physical_field_map.items()}
    for formula in formula_closure:
        old_key = str(formula["columnKey"])
        if existing_target_subject_id is not None:
            desired = remap_formula_payload(
                formula,
                target_subject_id=existing_target_subject_id,
                field_id_map=sim_field_map,
            )
            reusable = match_existing_target_formula(desired, existing_target_formulas_by_key)
            sim_field_map[old_key] = reusable or f"<new:{formula['columnName']}>"
            status_hint = "reuse_existing" if reusable else "create_new"
        else:
            reusable = None
            sim_field_map[old_key] = f"<new:{formula['columnName']}>"
            status_hint = "create_new"
        formula_plan_items.append(
            {
                "source_column_key": old_key,
                "column_name": str(formula["columnName"]),
                "formula": str(formula["formula"]),
                "data_type": int(formula.get("dataType") or 1),
                "reusable_target_key": reusable,
                "planned_action": status_hint,
            }
        )

    # Full edit profile readback (zero writes!)
    raw_profile = profile_edit_dashboard(
        page=page,
        dashboard_id=selection["dashboard_id"],
        html_id=None,
        edit_url=build_edit_url(selection["dashboard_id"]),
        version_id="draft",
        artifacts_dir=artifacts,
        debug_artifacts=False,
        include_dataset_fields=True,
        domain=selection["domain"],
    )
    profile = require_complete_profile(raw_profile, "Live draft DashboardProfile")
    require(
        not raw_profile.get("errors") and not (raw_profile.get("binding_validation") or {}).get("errors"),
        "Draft DashboardProfile must have zero errors and zero binding_validation errors.",
    )

    published_baseline = None if sandbox else _read_published_baseline(page, selection)

    # Re-verify draft config did not drift during read
    confirmed = _checked_config(page, selection)
    require(parse_dashboard_html(confirmed) == schema, "Draft schema drifted during planning read.")

    # New dashboard-scoped subject IDs do not exist during a zero-write Plan.
    # Use a local sentinel only for projection; report it as null, never as a real ID.
    filter_projection: dict[str, Any] = {}
    for rid in affected_relation_ids:
        projected, _ = project_rebound_public_filter_relation(
            units[rid], target_unit_ids=target_unit_set, already_target_unit_ids=already_target_set,
            source_model_id=source_model_id, source_subject_id=source_subject_id,
            target_model_id=existing_target_model_id or -1,
            target_subject_id=existing_target_subject_id or -1,
            field_id_map={old: info["new_field_id"] for old, info in physical_field_map.items()},
        )
        filter_projection[rid] = projected
        if panel:
            qc_ops.checked_controls(panel, projected, _iter_public_filter_leaves(projected),
                                    panel.target_model, existing_target_subject_id or -1)
    projected_filters = build_public_filter_snapshot(filter_projection)
    for row in projected_filters:
        for key in ("value_source_model_id", "value_source_subject_id"):
            if row.get(key) == -1:
                row[key] = None
        for binding in row.get("model_bindings") or []:
            for key in ("model_id", "subject_id"):
                if binding.get(key) == -1:
                    binding[key] = None

    plan: dict[str, Any] = {
        "artifact_type": PLAN_TYPE,
        "schema_version": "1.0.0",
        "operation": OPERATION,
        "sandbox": sandbox,
        "selection": selection,
        "source": {
            "model_id": source_model_id,
            "subject_id": source_subject_id,
            "unit_ids": target_unit_ids,
        },
        "target": {
            "dataset_name": target_leaf["name"],
            "model_list_key": target_leaf["key"],
            "model_type": 2,
            "existing_model_id": existing_target_model_id,
            "existing_subject_id": existing_target_subject_id,
            "already_target_unit_ids": already_target_unit_ids,
            "catalog_sha256": canonical_sha256(target_detail_by_name),
        },
        "affected_relation_ids": affected_relation_ids,
        "remaining_source_unit_ids": remaining_source_unit_ids,
        "sibling_model_unit_ids": sibling_model_unit_ids,
        "public_filter_projection": projected_filters,
        "preserved_units_sha256": {
            uid: canonical_sha256(stable_unit(units[uid]))
            for uid in remaining_source_unit_ids + already_target_unit_ids + sibling_model_unit_ids
        },
        "physical_field_map": physical_field_map,
        "formula_migration_plan": formula_plan_items,
        "base_profile_sha256": profile["profile_sha256"],
        "schema_sha256": canonical_sha256(schema),
        "untouched_profile_sha256": canonical_sha256(
            untouched_profile_projection(
                profile,
                target_unit_ids=target_unit_set,
                affected_relation_ids=set(affected_relation_ids),
            )
        ),
        "before_units_sha256": {uid: canonical_sha256(stable_unit(units[uid])) for uid in target_unit_ids},
        "before_relations_sha256": {
            rid: canonical_sha256(stable_unit(units[rid])) for rid in affected_relation_ids
        },
        "published_baseline": published_baseline,
        "plan_sha256": "",
    }
    if panel:
        # Exercise the entire schema and each unit before model/selected can allocate anything.
        require(published_baseline is not None, "The operations dashboard must have an active baseline.")
        dry_schema, _ = project_rebound_schema(
            schema, target_unit_ids=target_unit_set, field_id_map=sim_field_map, ops_panel=panel,
        )
        unit_preview = {}
        dry_units = {}
        for uid in target_unit_ids:
            preview = project_rebound_unit(
                units[uid], dashboard_id=selection["dashboard_id"], source_model_id=source_model_id,
                source_subject_id=source_subject_id, target_model_id=panel.target_model,
                target_subject_id=existing_target_subject_id or -1, target_dataset_name=panel.target_name,
                field_id_map=sim_field_map, ops_panel=panel,
            )
            dry_units[uid] = preview
            unit_preview[uid] = {
                "dimensions": [v["showName"] for v in preview["unitDimensionList"]],
                "measures_in_order": [v["showName"] for v in preview["unitMeasureList"]],
                "local_filters_sha256": canonical_sha256(stable_unit({"tree": preview["unitFilterList"]})),
            }
        plan["native_controls"] = ops_stage.inspect_sources(page, selection, schema, units, dry_units, dry_schema)
        plan["operations_panel"] = {
            "capability_sha256": canonical_sha256(require_allowlisted_capability()),
            "channel_labels": dict(zip(qc_ops.NAMES, qc_ops.HEADERS)),
            "course_dropdown": qc_ops.HEADERS[1] if qc_ops.COURSE in panel.ids else None,
            "units": unit_preview, "schema_preview_with_symbolic_formula_ids_sha256": canonical_sha256(dry_schema),
            "formulas_with_ordered_dependencies_sha256": canonical_sha256(formula_closure),
            "public_filter_links": sum(len(row["target_unit_ids"]) for row in projected_filters),
        }
    plan["plan_sha256"] = _artifact_hash(plan, "plan_sha256")

    return LiveRebindContext(
        selection=selection,
        sandbox=sandbox,
        config=config,
        schema=schema,
        units=units,
        source_subject_id=source_subject_id,
        existing_target_subject_id=existing_target_subject_id,
        existing_target_model_id=existing_target_model_id,
        target_leaf=target_leaf,
        target_detail_by_name=target_detail_by_name,
        source_catalog_by_key=source_catalog_by_key,
        source_formulas_by_key=source_formulas_by_key,
        existing_target_catalog_by_key=existing_target_catalog_by_key,
        existing_target_formulas_by_key=existing_target_formulas_by_key,
        target_unit_ids=target_unit_ids,
        already_target_unit_ids=already_target_unit_ids,
        remaining_source_unit_ids=remaining_source_unit_ids,
        sibling_model_unit_ids=sibling_model_unit_ids,
        affected_relation_ids=affected_relation_ids,
        formula_closure=formula_closure,
        physical_field_map=physical_field_map,
        profile=profile,
        plan=plan,
    )


def _snapshot_unit_hash(page: Any, dashboard_id: str, unit_id: str) -> str:
    return canonical_sha256(stable_unit(fetch_edit_unit_detail(page, unit_id, dashboard_id, "draft")))


def _run_value_checks(
    page: Any,
    live: LiveRebindContext,
    *,
    target_detail_by_name: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    # Read actual post-write details, including source and third-model siblings.
    # The target catalog alone cannot resolve field IDs on other models.
    did = live.selection["dashboard_id"]
    current = {
        uid: fetch_edit_unit_detail(page, uid, did, "draft")
        for uid, unit in live.units.items()
        if unit.get("unitType") in SUPPORTED_UNIT_TYPES | {"public_filter_relation"}
    }
    filters = build_public_filter_snapshot({
        uid: unit for uid, unit in current.items() if unit.get("unitType") == "public_filter_relation"
    })
    outcomes: list[dict[str, Any]] = []
    for uid, unit in sorted(current.items()):
        unit_type = str(unit.get("unitType") or "")
        if unit_type not in SUPPORTED_UNIT_TYPES:
            continue
        model = unit.get("dashboardModel") or {}
        expected_columns = sum(len(unit.get(k) or []) for k in (
            "unitDimensionList", "unitColumnDimensionList", "unitMeasureList"
        ))
        require(expected_columns > 0, f"Data unit {uid} has no configured dimensions or measures.")
        # These public-filter cases verify the saved tree by exact readback. They
        # do not prove local predicate behavior without an explicit filterList.
        local_filters = deepcopy(unit.get("unitFilterList") or [])
        cases: list[tuple[str, list[dict[str, Any]]]] = [("unfiltered", [])]
        explicit_filters: list[dict[str, Any]] = []
        for vf in live.selection["verification_filters"]:
            if live.selection.get("rebind_profile") == qc_ops.PROFILE:
                vf = qc_ops.unit_period(uid, vf)
            matches = {
                str(binding["field_id"])
                for leaf in filters if leaf.get("filter_id") == vf["filter_id"]
                for binding in leaf.get("model_bindings") or []
                if binding.get("model_id") == model.get("applicationModelId")
                and binding.get("subject_id") == model.get("subjectId")
                and uid in binding.get("unit_ids", []) and binding.get("field_id")
            }
            require(len(matches) == 1, f"Public filter {vf['filter_id']} has no unique model/subject mapping for {uid}.")
            fid = next(iter(matches))
            public_filter = {
                "paramId": fid, "fieldId": fid, "filterUnitId": vf["filter_id"],
                "filterValue": list(vf["values"]), "condition": "in", "orgParamType": 2, "isSelectAll": 0,
            }
            explicit_filters.append(public_filter)
            cases.append((f"filter:{vf['field_name']}", [public_filter]))
        if len(explicit_filters) > 1:
            cases.append(("combined_filters", explicit_filters))
        for case_name, public_filters in cases:
            payload = default_unit_value_payload(uid, 50)
            payload.update(isConfig=True, versionId="draft", publicFilterList=deepcopy(public_filters))
            result = post_json(page, UNIT_VALUE_API, payload, timeout_ms=60_000)
            raw = (result.get("data") or {}).get(uid) or {}
            require(
                result.get("errorCode") in (None, 0, "0") and raw.get("errorCode") in (None, 0, "0")
                and result.get("status") not in {"error", "failed", "fail"}
                and raw.get("status") not in {"error", "failed", "fail"}
                and not result.get("errorMessage") and not raw.get("errorMessage"),
                f"Draft value request reported an error for {uid} ({case_name}).",
            )
            summary = summarize_unit_value(uid, result, unit_type)
            if live.selection.get("rebind_profile") == qc_ops.PROFILE:
                qc_ops.check_values(unit, raw, public_filters)
            # Only an explicit ready response can turn an otherwise loaded_empty
            # summary into a verified zero-row result. Pending/unknown stays blocked.
            status = raw.get("status", summary.get("status"))
            title_count = len(summary.get("title_fields") or [])
            require(
                status == "data_ready" and title_count == expected_columns,
                f"Draft value check failed for {uid} ({case_name}): status={status}, columns={title_count}/{expected_columns}.",
            )
            outcomes.append(
                {
                    "unit_id": uid, "unit_type": unit_type, "case": case_name,
                    "model_id": model.get("applicationModelId"), "subject_id": model.get("subjectId"),
                    "public_filters": public_filters, "status": status,
                    "rows": summary.get("data_row_count") or summary.get("x_axis_count") or 0,
                    "title_field_count": title_count, "expected_field_count": expected_columns,
                    "task_ids": summary.get("task_ids") or [],
                    "local_filter_verification": "server_draft_config_and_exact_readback",
                    "unit_filter_list": local_filters,
                    "unit_filter_sha256": canonical_sha256(local_filters),
                }
            )
        confirmed = fetch_edit_unit_detail(page, uid, did, "draft")
        require(stable_unit(confirmed) == stable_unit(unit), f"Data unit {uid} drifted during value verification.")
    return outcomes


def _compensating_restore(
    page: Any,
    live: LiveRebindContext,
    *,
    touched_units: list[tuple[str, str]],
    touched_relations: list[tuple[str, str]],
    schema_after_sha256: str | None,
    observations: list[dict[str, Any]],
    artifacts: Path,
) -> dict[str, Any]:
    """Restore schema, public filters, and units strictly from verified attempted states; stop on third state."""
    did = live.selection["dashboard_id"]
    dname = live.selection["dashboard_name"]
    before_schema_sha = live.plan["schema_sha256"]
    stages: list[dict[str, Any]] = []

    # 1. Restore schema if touched
    if schema_after_sha256 is not None:
        current_schema = parse_dashboard_html(_checked_config(page, live.selection))
        current_sha = canonical_sha256(current_schema)
        if current_sha == before_schema_sha:
            stages.append({"stage": "restore_schema", "status": "already_restored"})
        else:
            require(
                current_sha == schema_after_sha256,
                "Draft schema entered a third state; compensating restore stopped.",
            )
            _write_dashboard_schema(
                page, did, dname, live.schema, observations, expected_schema_sha256=schema_after_sha256
            )
            restored_sha = canonical_sha256(parse_dashboard_html(_checked_config(page, live.selection)))
            require(restored_sha == before_schema_sha, "Draft schema restore readback mismatch.")
            stages.append({"stage": "restore_schema", "status": "restored"})

    # 2. Restore public filter relations in reverse order
    for rid, expected_after_sha in reversed(touched_relations):
        before_sha = live.plan["before_relations_sha256"][rid]
        current_sha = _snapshot_unit_hash(page, did, rid)
        if current_sha == before_sha:
            stages.append({"stage": f"restore_relation:{rid}", "status": "already_restored"})
            continue
        require(
            current_sha == expected_after_sha and _snapshot_unit_hash(page, did, rid) == current_sha,
            f"Public filter relation {rid} entered a third state; compensating restore stopped.",
        )
        _checked_config(page, live.selection)
        _write_filter_detail(page, did, live.units[rid], observations)
        require(_snapshot_unit_hash(page, did, rid) == before_sha, f"Restore readback failed for relation {rid}.")
        stages.append({"stage": f"restore_relation:{rid}", "status": "restored"})

    # 3. Restore units in reverse order
    for uid, expected_after_sha in reversed(touched_units):
        before_sha = live.plan["before_units_sha256"][uid]
        current_sha = _snapshot_unit_hash(page, did, uid)
        if current_sha == before_sha:
            stages.append({"stage": f"restore_unit:{uid}", "status": "already_restored"})
            continue
        require(
            current_sha == expected_after_sha and _snapshot_unit_hash(page, did, uid) == current_sha,
            f"Unit {uid} entered a third state; compensating restore stopped.",
        )
        _checked_config(page, live.selection)
        _write_unit_detail(page, did, live.units[uid], observations)
        require(_snapshot_unit_hash(page, did, uid) == before_sha, f"Restore readback failed for unit {uid}.")
        stages.append({"stage": f"restore_unit:{uid}", "status": "restored"})

    # 4. Final draft save back to exact baseline schema
    current_schema_sha = canonical_sha256(parse_dashboard_html(_checked_config(page, live.selection)))
    require(current_schema_sha == before_schema_sha, "Final restore schema drifted from baseline.")
    _write_dashboard_schema(
        page, did, dname, live.schema, observations, expected_schema_sha256=before_schema_sha
    )
    # The same complete verification is mandatory for successful rehearsal and
    # failure compensation, including untouched/sibling components.
    restored_raw = profile_edit_dashboard(
        page=page, dashboard_id=did, html_id=None, edit_url=build_edit_url(did),
        version_id="draft", artifacts_dir=artifacts, debug_artifacts=False,
        include_dataset_fields=True, domain=live.selection["domain"],
    )
    restored = require_complete_profile(restored_raw, "Restored draft DashboardProfile")
    require(
        not restored_raw.get("errors") and not (restored_raw.get("binding_validation") or {}).get("errors")
        and restored["profile_sha256"] == live.plan["base_profile_sha256"],
        "Restored full DashboardProfile hash does not match baseline or has binding errors.",
    )
    require(
        canonical_sha256(parse_dashboard_html(_checked_config(page, live.selection))) == before_schema_sha
        and all(_snapshot_unit_hash(page, did, uid) == sha
                for uid, sha in live.plan["before_units_sha256"].items())
        and all(_snapshot_unit_hash(page, did, rid) == sha
                for rid, sha in live.plan["before_relations_sha256"].items())
        and all(_snapshot_unit_hash(page, did, uid) == sha
                for uid, sha in live.plan.get("preserved_units_sha256", {}).items()),
        "Restored schema, unit, public filter or sibling hashes mismatch.",
    )
    return {
        "status": "restored", "stages": stages,
        "restored_profile_sha256": restored["profile_sha256"],
        "restored_schema_sha256": before_schema_sha, "baseline_profile_matched": True,
    }


def _prepare_dataset_projection(page, live, panel, outcome):
    """Resolve the subject, migrate the formula closure and build the lossless projections."""
    did = live.selection["dashboard_id"]
    observations = outcome["observations"]
    retained_resources = outcome["retained_resources"]
    sel_resp = _recorded_post(
        page,
        MODEL_SELECTED_API,
        {"key": live.target_leaf["key"], "dashboardId": did, "modelType": 2},
        observations,
    )
    sel_data = sel_resp.get("data") if isinstance(sel_resp.get("data"), Mapping) else {}
    target_model_id = sel_data.get("modelId")
    target_subject_id = sel_data.get("subjectId")
    require(
        type(target_model_id) is int and type(target_subject_id) is int and target_model_id > 0 and target_subject_id > 0,
        f"model/selected did not return valid integer modelId/subjectId: {sel_data}",
    )
    if live.existing_target_model_id is not None:
        require(
            target_model_id == live.existing_target_model_id,
            f"model/selected modelId {target_model_id} != expected {live.existing_target_model_id}.",
        )
    if live.existing_target_subject_id is not None:
        require(
            target_subject_id == live.existing_target_subject_id,
            f"model/selected subjectId {target_subject_id} != existing {live.existing_target_subject_id}.",
        )
    else:
        retained_resources.append(
            {
                "type": "subject",
                "id": str(target_subject_id),
                "model_id": target_model_id,
                "name": live.target_leaf["name"],
                "status": "allocated",
            }
        )
    require(
        target_model_id != live.selection["source_model_id"] and target_subject_id != live.source_subject_id,
        "Target model/subject must differ from source model/subject.",
    )

    # Verify target subject's live paramList matches source data types 100%
    target_param_catalog, target_existing_formulas = _read_subject_catalog_and_formulas(
        page, did, target_subject_id
    )
    verified_phys_map = build_physical_field_map(
        set(live.physical_field_map.keys()),
        live.source_catalog_by_key,
        live.target_detail_by_name,
        target_param_catalog_by_key=target_param_catalog,
        ops_panel=panel,
    )
    require(
        canonical_sha256(verified_phys_map) == canonical_sha256(live.physical_field_map),
        "Live target paramList diverged from planned physical_field_map.",
    )

    field_id_map: dict[str, str] = {
        old_id: info["new_field_id"] for old_id, info in verified_phys_map.items()
    }

    # Step 2: Migrate custom formulas in exact topological order (reuse identical, fail on conflict)
    for formula in live.formula_closure:
        old_key = str(formula["columnKey"])
        desired = remap_formula_payload(
            formula,
            target_subject_id=target_subject_id,
            field_id_map=field_id_map,
        )
        reusable_key = match_existing_target_formula(desired, target_existing_formulas)
        if reusable_key is not None:
            field_id_map[old_key] = reusable_key
            outcome["migrated_formulas"].append(
                {
                    "source_key": old_key,
                    "target_key": reusable_key,
                    "column_name": desired["columnName"],
                    "status": "reused",
                }
            )
            continue
        _write_formula(page, desired, observations)
        _, refreshed_formulas = _read_subject_catalog_and_formulas(page, did, target_subject_id)
        created_key = match_existing_target_formula(desired, refreshed_formulas)
        require(
            created_key is not None,
            f"Created formula {desired['columnName']!r} not found or mismatched on target subject {target_subject_id}.",
        )
        target_existing_formulas = refreshed_formulas
        field_id_map[old_key] = created_key
        retained_resources.append(
            {
                "type": "formula",
                "id": created_key,
                "name": desired["columnName"],
                "subject_id": target_subject_id,
                "status": "created",
            }
        )
        outcome["migrated_formulas"].append(
            {
                "source_key": old_key,
                "target_key": created_key,
                "column_name": desired["columnName"],
                "status": "created",
            }
        )

    # Step 3: Build & verify ALL projections before touching a single unit/filter/schema!
    projected_units: dict[str, tuple[dict[str, Any], str]] = {}
    for uid in live.target_unit_ids:
        proj = project_rebound_unit(
            live.units[uid],
            dashboard_id=did,
            source_model_id=live.selection["source_model_id"],
            source_subject_id=live.source_subject_id,
            target_model_id=target_model_id,
            target_subject_id=target_subject_id,
            target_dataset_name=live.target_leaf["name"],
            field_id_map=field_id_map,
            ops_panel=panel,
        )
        projected_units[uid] = (proj, canonical_sha256(stable_unit(proj)))

    projected_relations: dict[str, tuple[dict[str, Any], str]] = {}
    for rid in live.affected_relation_ids:
        proj_rel, rel_changed = project_rebound_public_filter_relation(
            live.units[rid],
            target_unit_ids=set(live.target_unit_ids),
            already_target_unit_ids=set(live.already_target_unit_ids),
            source_model_id=live.selection["source_model_id"],
            source_subject_id=live.source_subject_id,
            target_model_id=target_model_id,
            target_subject_id=target_subject_id,
            field_id_map=field_id_map,
        )
        require(rel_changed, f"Expected public filter relation {rid} to change.")
        if panel:
            qc_ops.checked_controls(panel, proj_rel, _iter_public_filter_leaves(proj_rel),
                                    target_model_id, target_subject_id)
        projected_relations[rid] = (proj_rel, canonical_sha256(stable_unit(proj_rel)))

    projected_schema, _ = project_rebound_schema(
        live.schema,
        target_unit_ids=set(live.target_unit_ids),
        field_id_map=field_id_map,
        ops_panel=panel,
    )
    return target_model_id, target_subject_id, projected_units, projected_relations, projected_schema


def _execute_rebind_transaction(
    page: Any,
    live: LiveRebindContext,
    artifacts: Path,
    *,
    restore_after_verify: bool,
) -> dict[str, Any]:
    did = live.selection["dashboard_id"]
    dname = live.selection["dashboard_name"]
    panel = qc_ops.validate_scope(live.selection, sandbox=live.sandbox) if live.selection.get("rebind_profile") else None
    observations: list[dict[str, Any]] = []
    retained_resources: list[dict[str, Any]] = []
    touched_units: list[tuple[str, str]] = []
    touched_relations: list[tuple[str, str]] = []
    schema_after_sha: str | None = None
    outcome: dict[str, Any] = {
        "ok": False,
        "published": False,
        "automatic_delete_attempted": False,
        "observations": observations,
        "retained_resources": retained_resources,
        "orphaned_resources": [],
        "migrated_formulas": [],
        "rebound_units": [],
        "rebound_relations": [],
        "value_checks": [],
        "recovery": None,
    }

    try:
        # Step 1: Allocate/resolve dashboard-scoped target subjectId via /model/selected
        if panel:
            require(live.plan["operations_panel"]["capability_sha256"] ==
                    canonical_sha256(require_allowlisted_capability()), "Rebind capability changed after planning.")
            require(_read_published_baseline(page, live.selection) == live.plan["published_baseline"],
                    "Operations release changed before draft allocation.")
        if panel and live.selection.get("complete_native_controls"):
            # The successful prior receipt and exact live state were checked by completion_context.
            # Only the five parent trees still backed by the previous native controls may change.
            require(live.plan.get("stage") == "complete_native_controls" and not live.sandbox,
                    "Not a verified control-completion plan.")
            target_model_id, target_subject_id = live.existing_target_model_id, live.existing_target_subject_id
            projected_units = {uid: (deepcopy(live.units[uid]), live.plan["before_units_sha256"][uid])
                               for uid in live.target_unit_ids}
            projected_relations, projected_schema = {}, deepcopy(live.schema)
        else:
            target_model_id, target_subject_id, projected_units, projected_relations, projected_schema = (
                _prepare_dataset_projection(page, live, panel, outcome)
            )
        if panel:
            ops_stage.mount(page, live, projected_units, projected_schema, outcome, artifacts)
        expected_post_schema_sha = canonical_sha256(projected_schema)

        # Step 4: Write units with pre-write double-read & immediate post-write readback
        for uid in live.target_unit_ids:
            before_sha = live.plan["before_units_sha256"][uid]
            require(
                _snapshot_unit_hash(page, did, uid) == before_sha
                and _snapshot_unit_hash(page, did, uid) == before_sha,
                f"Unit {uid} drifted during pre-write double-read.",
            )
            proj, after_sha = projected_units[uid]
            touched_units.append((uid, after_sha))
            _checked_config(page, live.selection)
            _write_unit_detail(page, did, proj, observations)
            require(
                _snapshot_unit_hash(page, did, uid) == after_sha,
                f"Rebound unit {uid} readback did not match reviewed projection.",
            )
            outcome["rebound_units"].append(
                {
                    "unit_id": uid,
                    "before_sha256": before_sha,
                    "after_sha256": after_sha,
                    "target_model_id": target_model_id,
                    "target_subject_id": target_subject_id,
                }
            )

        # Step 5: Write affected public filter relations with pre-write double-read & post-write readback
        for rid in live.affected_relation_ids:
            before_sha = live.plan["before_relations_sha256"][rid]
            require(
                _snapshot_unit_hash(page, did, rid) == before_sha
                and _snapshot_unit_hash(page, did, rid) == before_sha,
                f"Public filter relation {rid} drifted during pre-write double-read.",
            )
            proj_rel, after_sha = projected_relations[rid]
            touched_relations.append((rid, after_sha))
            _checked_config(page, live.selection)
            _write_filter_detail(page, did, proj_rel, observations)
            require(
                _snapshot_unit_hash(page, did, rid) == after_sha,
                f"Rebound public filter relation {rid} readback did not match reviewed projection.",
            )
            outcome["rebound_relations"].append(
                {"relation_id": rid, "before_sha256": before_sha, "after_sha256": after_sha}
            )

        # Step 6: Save draft schema (updates filterConfigList if changed, persists draft state)
        # Record intent BEFORE the request: the server may commit then disconnect.
        schema_after_sha = expected_post_schema_sha
        outcome["schema_recovery_target"] = {
            "baseline_schema_sha256": live.plan["schema_sha256"],
            "attempted_schema_sha256": expected_post_schema_sha,
            "baseline_profile_sha256": live.plan["base_profile_sha256"],
        }
        recovery_path = (artifacts / "dataset-rebind-recovery" / did
                         / f"schema-{live.plan['plan_sha256'][:12]}-{uuid4().hex[:8]}.json")
        write_json({
            **outcome["schema_recovery_target"], "dashboard_id": did,
            "plan_sha256": live.plan["plan_sha256"],
            "baseline_schema": live.schema, "attempted_schema": projected_schema,
        }, recovery_path)
        outcome["schema_recovery_target"]["intent_path"] = str(recovery_path)
        _write_dashboard_schema(
            page,
            did,
            dname,
            projected_schema,
            observations,
            expected_schema_sha256=live.plan["schema_sha256"],
        )
        saved_schema_sha = canonical_sha256(parse_dashboard_html(_checked_config(page, live.selection)))
        require(saved_schema_sha == expected_post_schema_sha, "Saved draft schema readback mismatch.")

        # Step 7: Full post-write DashboardProfile + untouched invariant + live /value/unit checks
        post_raw = profile_edit_dashboard(
            page=page,
            dashboard_id=did,
            html_id=None,
            edit_url=build_edit_url(did),
            version_id="draft",
            artifacts_dir=artifacts,
            debug_artifacts=False,
            include_dataset_fields=True,
            domain=live.selection["domain"],
        )
        post_profile = require_complete_profile(post_raw, "Post-rebind draft DashboardProfile")
        require(
            not post_raw.get("errors") and not (post_raw.get("binding_validation") or {}).get("errors"),
            f"Post-rebind DashboardProfile reported errors: {post_raw.get('errors') or post_raw.get('binding_validation')}",
        )
        post_untouched_sha = canonical_sha256(
            untouched_profile_projection(
                post_profile,
                target_unit_ids=set(live.target_unit_ids),
                affected_relation_ids=set(live.affected_relation_ids),
            )
        )
        require(
            post_untouched_sha == live.plan["untouched_profile_sha256"],
            "Out-of-scope dashboard layout, theme, text, or components changed during dataset rebind.",
        )
        for uid, expected_sha in live.plan.get("preserved_units_sha256", {}).items():
            require(_snapshot_unit_hash(page, did, uid) == expected_sha,
                    f"Preserved source/target/sibling unit {uid} changed during rebind.")
        outcome["public_filter_projection"] = build_public_filter_snapshot({
            rid: proj[0] for rid, proj in projected_relations.items()
        })
        if panel:
            # The saved schema may persist per-pivot widths and nested filters separately from the unit.
            for uid, (_, expected_sha) in {**projected_units, **projected_relations}.items():
                require(_snapshot_unit_hash(page, did, uid) == expected_sha,
                        f"Operations unit or filter {uid} changed after the draft schema save.")
            outcome["operations_panel"] = live.plan["operations_panel"]
            ops_stage.verify_mounted(page, live, projected_units, outcome)
            if live.selection.get("complete_native_controls"):
                _, saved_formulas = _read_subject_catalog_and_formulas(page, did, target_subject_id)
                require(canonical_sha256(saved_formulas) == live.plan["preserved_formulas_sha256"],
                        "A pre-existing conversion formula changed during control completion.")

        # Verify live /value/unit across every rebound unit
        outcome["value_checks"] = _run_value_checks(
            page, live, target_detail_by_name=live.target_detail_by_name
        )

        # Verify published baseline untouched (non-sandbox)
        if not live.sandbox:
            post_pub = _read_published_baseline(page, live.selection)
            require(
                post_pub == live.plan["published_baseline"],
                "Published dashboard version drifted during draft dataset rebind.",
            )
            outcome["published_baseline_verified"] = True

        outcome["target_model_id"] = target_model_id
        outcome["target_subject_id"] = target_subject_id
        outcome["post_profile_sha256"] = post_profile["profile_sha256"]
        outcome["post_schema_sha256"] = saved_schema_sha
        outcome["saved_draft_verified"] = True
        if panel:
            outcome["stage"] = live.plan.get("stage", "rebind_with_native_controls")
        outcome["ok"] = True

    except Exception as exc:
        outcome["error"] = str(exc)
        outcome["ok"] = False
        if touched_units or touched_relations or schema_after_sha is not None:
            try:
                outcome["recovery"] = _compensating_restore(
                    page,
                    live,
                    touched_units=touched_units,
                    touched_relations=touched_relations,
                    schema_after_sha256=schema_after_sha,
                    observations=observations,
                    artifacts=artifacts,
                )
            except Exception as rec_exc:
                outcome["recovery"] = {"status": "failed", "error": str(rec_exc)}
            outcome["orphaned_resources"] = list(retained_resources)
        else:
            outcome["orphaned_resources"] = list(retained_resources)
        return outcome

    if restore_after_verify:
        try:
            outcome["recovery"] = _compensating_restore(
                page, live, touched_units=touched_units, touched_relations=touched_relations,
                schema_after_sha256=schema_after_sha, observations=observations, artifacts=artifacts,
            )
        except Exception as exc:
            outcome["ok"] = False
            outcome["error"] = str(exc)
            outcome["recovery"] = {"status": "failed", "error": str(exc)}
            outcome["orphaned_resources"] = list(retained_resources)

    return outcome


def _save_backup(live: LiveRebindContext, artifacts: Path) -> dict[str, Any]:
    backup = {
        "schema_version": "1.0.0",
        "artifact_type": "DashboardFullConfigBackup",
        "domain": live.selection["domain"],
        "dashboard_id": live.selection["dashboard_id"],
        "dashboard_name": live.selection["dashboard_name"],
        "plan_sha256": live.plan["plan_sha256"],
        "captured_at": _now(),
        "config": live.config,
        "schema": live.schema,
        "units": live.units,
        "backup_sha256": "",
    }
    backup["backup_sha256"] = _artifact_hash(backup, "backup_sha256")
    path = (
        artifacts
        / "dataset-rebind-backups"
        / live.selection["dashboard_id"]
        / f"baseline-{live.plan['plan_sha256'][:12]}-{uuid4().hex[:8]}.json"
    )
    write_json(backup, path)
    return {"output_path": str(path), "backup_sha256": backup["backup_sha256"]}


def _validate_domain_registration(dashboard_id: str, domain: str) -> None:
    _core_api()
    from text2sql_core.dashboard_domains import validate_dashboard_domain_registration

    registered, diagnostics = validate_dashboard_domain_registration(dashboard_id, domain)
    require(
        registered.get("status") == "registered",
        f"Dashboard {dashboard_id} failed domain registration for {domain}: {diagnostics}",
    )


def _attempt_marker_path(dashboard_id: str, plan_sha256: str) -> Path:
    return RUNTIME_DIR / "dataset-rebind-attempts" / dashboard_id / f"{plan_sha256}.attempt"


def _lock_path(dashboard_id: str) -> Path:
    lock_dir = DEFAULT_ARTIFACTS.parent / "dataset-rebind-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    return lock_dir / f"{dashboard_id}.lock"


def cmd_dataset_rebind_draft(args: Any) -> int:
    mode = str(args.rebind_mode)
    require(mode in {"plan", "verify", "apply"}, f"Unsupported rebind mode: {mode}")
    sandbox = True if mode == "verify" else bool(getattr(args, "sandbox", False))

    # Pre-browser validation & authorization gates
    from . import ops_channel_tabs
    candidate = _read_json(args.plan if mode == "apply" else args.input)
    if (candidate.get("rebind_profile") == ops_channel_tabs.PROFILE
            or candidate.get("artifact_type") == ops_channel_tabs.TYPE):
        return ops_channel_tabs.cmd_ops_channel_tabs(args, candidate)
    if mode == "plan":
        raw_input = candidate
        if raw_input.get("rebind_profile") == native.PROOF:
            selection = native.proof_input(raw_input, mode, args.domain, sandbox)
        else:
            selection = validate_selection(raw_input, args.domain, sandbox=sandbox)
        plan_input = None
        if not sandbox:
            _validate_domain_registration(selection["dashboard_id"], args.domain)
    elif mode == "verify":
        require(
            bool(getattr(args, "confirm_sandbox_write", False))
            and not bool(getattr(args, "confirm_production_write", False)),
            "Sandbox verification requires --confirm-sandbox-write and forbids --confirm-production-write.",
        )
        raw_input = candidate
        if raw_input.get("artifact_type") == "QingchengOpsControlProofPlan":
            selection = native.proof_input(raw_input, mode, args.domain, sandbox)
        else:
            selection = validate_selection(raw_input, args.domain, sandbox=True)
        plan_input = None
    else:  # apply
        plan_input = candidate
        observed_sha = _artifact_hash(plan_input, "plan_sha256")
        require(
            plan_input.get("artifact_type") == PLAN_TYPE
            and plan_input.get("schema_version") == "1.0.0"
            and plan_input.get("operation") == OPERATION
            and plan_input.get("sandbox") is sandbox
            and observed_sha == plan_input.get("plan_sha256") == args.plan_sha256,
            "Apply requires an untampered DashboardDatasetRebindPlan matching --plan-sha256 and --sandbox mode.",
        )
        selection = validate_selection(plan_input.get("selection") or {}, args.domain, sandbox=sandbox)
        if sandbox:
            require(
                bool(getattr(args, "confirm_sandbox_write", False))
                and not bool(getattr(args, "confirm_production_write", False)),
                "Sandbox Apply requires --confirm-sandbox-write and forbids --confirm-production-write.",
            )
        else:
            require(
                bool(getattr(args, "confirm_production_write", False))
                and not bool(getattr(args, "confirm_sandbox_write", False)),
                "Draft Apply requires --confirm-production-write and forbids --confirm-sandbox-write.",
            )
            _validate_domain_registration(selection["dashboard_id"], args.domain)
        # Capability registry gate BEFORE browser launch
        require_allowlisted_capability(getattr(args, "registry", DEFAULT_REGISTRY))

    load_env_file(args.env_file)
    ensure_runtime([args.artifacts_dir, args.state_path.parent, args.output.parent])
    artifacts = safe_artifact_dir(args.artifacts_dir)

    with import_playwright()() as playwright:
        browser, context = launch_context(
            playwright, args.state_path, args.headed, args.browser_channel, args.executable_path
        )
        page = context.new_page()
        try:
            open_edit_page(page, args, context=context, edit_url=build_edit_url(selection["dashboard_id"]))
            if selection.get("rebind_profile") == native.PROOF:
                return native.proof_command(page, mode, raw_input, artifacts, args.output)
            live = _load_live_context(page, selection, artifacts, sandbox=sandbox)

            if mode == "plan":
                write_json(live.plan, args.output)
                print(
                    json.dumps(
                        {
                            "ok": True,
                            "artifact_type": PLAN_TYPE,
                            "operation": OPERATION,
                            "dashboard_id": selection["dashboard_id"],
                            "source_model_id": live.plan["source"]["model_id"],
                            "source_subject_id": live.plan["source"]["subject_id"],
                            "target_dataset_name": live.plan["target"]["dataset_name"],
                            "target_unit_count": len(live.target_unit_ids),
                            "affected_relation_count": len(live.affected_relation_ids),
                            "formula_count": len(live.formula_closure),
                            "plan_sha256": live.plan["plan_sha256"],
                            "writes": 0,
                            "output_path": str(args.output),
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 0

            if mode == "verify":
                started_at = _now()
                backup_info = _save_backup(live, artifacts)
                # Zero-write stale-plan drift check
                stale_plan = deepcopy(live.plan)
                stale_plan["base_profile_sha256"] = "0" * 64
                stale_plan["plan_sha256"] = _artifact_hash(stale_plan, "plan_sha256")
                drift_rejected = False
                try:
                    _require_current_plan(stale_plan, live.plan, stale_plan["plan_sha256"])
                except UsageError:
                    drift_rejected = True
                require(drift_rejected, "Stale baseline drift probe unexpectedly matched live plan.")

                lock_file = _lock_path(selection["dashboard_id"])
                with lock_file.open("x", encoding="utf-8") as handle:
                    handle.write(f"verify:{live.plan['plan_sha256']}\n")
                try:
                    tx = _execute_rebind_transaction(
                        page, live, artifacts, restore_after_verify=True
                    )
                finally:
                    if lock_file.exists():
                        lock_file.unlink()

                evidence: dict[str, Any] = {
                    "artifact_type": SANDBOX_EVIDENCE_TYPE,
                    "schema_version": "1.0.0",
                    "operation": OPERATION,
                    "domain": selection["domain"],
                    "sandbox_dashboard_id": selection["dashboard_id"],
                    "sandbox_dashboard_name": selection["dashboard_name"],
                    "started_at": started_at,
                    "completed_at": _now(),
                    "ok": bool(tx["ok"]),
                    "error": tx.get("error"),
                    "published": False,
                    "automatic_delete_attempted": False,
                    "registry_promoted": False,
                    "plan_sha256": live.plan["plan_sha256"],
                    "backup": backup_info,
                    "baseline_profile_sha256": live.plan["base_profile_sha256"],
                    "post_profile_sha256": tx.get("post_profile_sha256"),
                    "source": live.plan["source"],
                    "target": {
                        "dataset_name": live.plan["target"]["dataset_name"],
                        "model_list_key": live.plan["target"]["model_list_key"],
                        "model_id": tx.get("target_model_id"),
                        "subject_id": tx.get("target_subject_id"),
                    },
                    "drift_probe": {
                        "kind": "real_apply_gate_vs_stale_hash_bound_plan",
                        "rejected": True,
                        "write_calls": 0,
                    },
                    "migrated_formulas": tx["migrated_formulas"],
                    "rebound_units": tx["rebound_units"],
                    "rebound_relations": tx["rebound_relations"],
                    "value_checks": tx["value_checks"],
                    "retained_resources": tx["retained_resources"],
                    "orphaned_resources": tx.get("orphaned_resources") or [],
                    "recovery": tx["recovery"],
                    "write_observation_count": len(tx["observations"]),
                    "observations": tx["observations"],
                    "evidence_sha256": "",
                }
                evidence["evidence_sha256"] = _artifact_hash(evidence, "evidence_sha256")
                write_json(evidence, args.output)
                print(
                    json.dumps(
                        {
                            "ok": evidence["ok"],
                            "artifact_type": SANDBOX_EVIDENCE_TYPE,
                            "operation": OPERATION,
                            "sandbox_dashboard_id": selection["dashboard_id"],
                            "plan_sha256": evidence["plan_sha256"],
                            "evidence_sha256": evidence["evidence_sha256"],
                            "write_observation_count": evidence["write_observation_count"],
                            "value_check_count": len(evidence["value_checks"]),
                            "baseline_profile_restored": bool(
                                (evidence.get("recovery") or {}).get("baseline_profile_matched")
                            ),
                            "registry_promoted": False,
                            "output_path": str(args.output),
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 0 if evidence["ok"] else 1

            # mode == "apply"
            _require_current_plan(plan_input, live.plan, args.plan_sha256)
            lock_file = _lock_path(selection["dashboard_id"])
            with lock_file.open("x", encoding="utf-8") as handle:
                handle.write(f"apply:{args.plan_sha256}\n")
            receipt: dict[str, Any] = {
                "artifact_type": RECEIPT_TYPE,
                "schema_version": "1.0.0",
                "operation": OPERATION,
                "domain": selection["domain"],
                "dashboard_id": selection["dashboard_id"],
                "dashboard_name": selection["dashboard_name"],
                "sandbox": sandbox,
                "plan_sha256": args.plan_sha256,
                "started_at": _now(),
                "completed_at": "",
                "ok": False,
                "published": False,
                "automatic_delete_attempted": False,
                "baseline_profile_sha256": live.plan["base_profile_sha256"],
            }
            try:
                attempt = _attempt_marker_path(selection["dashboard_id"], args.plan_sha256)
                attempt.parent.mkdir(parents=True, exist_ok=True)
                require(
                    not attempt.exists(),
                    f"An attempt already exists for this exact Plan ({attempt}); review before retrying.",
                )
                backup_info = _save_backup(live, artifacts)
                with attempt.open("x", encoding="utf-8") as marker:
                    marker.write(f"{args.plan_sha256}\n")
                receipt["backup"] = backup_info
                receipt["attempt_marker"] = str(attempt)
                if live.plan.get("native_controls"):
                    with native.dashboard_write_lock(
                        RUNTIME_DIR, selection["dashboard_id"], args.plan_sha256,
                        live.plan["native_controls"]["registry_sha256"],
                    ):
                        tx = _execute_rebind_transaction(page, live, artifacts, restore_after_verify=False)
                else:
                    tx = _execute_rebind_transaction(page, live, artifacts, restore_after_verify=False)
                receipt.update(tx)
            finally:
                if lock_file.exists():
                    lock_file.unlink()

            receipt["completed_at"] = _now()
            receipt["receipt_sha256"] = _artifact_hash(receipt, "receipt_sha256")
            write_json(receipt, args.output)
            print(
                json.dumps(
                    {
                        "ok": receipt["ok"],
                        "artifact_type": RECEIPT_TYPE,
                        "operation": OPERATION,
                        "dashboard_id": selection["dashboard_id"],
                        "plan_sha256": receipt["plan_sha256"],
                        "receipt_sha256": receipt["receipt_sha256"],
                        "post_profile_sha256": receipt.get("post_profile_sha256"),
                        "rebound_unit_count": len(receipt.get("rebound_units") or []),
                        "rebound_relation_count": len(receipt.get("rebound_relations") or []),
                        "migrated_formula_count": len(receipt.get("migrated_formulas") or []),
                        "value_check_count": len(receipt.get("value_checks") or []),
                        "published": False,
                        "error": receipt.get("error"),
                        "output_path": str(args.output),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0 if receipt["ok"] else 1
        finally:
            browser.close()
