"""Pure contract, catalog mapping, and lossless projection for Taitan dataset rebinding."""

from __future__ import annotations

from copy import deepcopy
import re
from typing import Any, Mapping, Sequence

from _shared.errors import UsageError
from . import qingcheng_ops_rebind as qc_ops


OPERATION = "rebind_dashboard_dataset_draft"
ADAPTER = "read_dashboard.commands.dataset_rebind_draft.cmd_dataset_rebind_draft"
PLAN_TYPE = "DashboardDatasetRebindPlan"
RECEIPT_TYPE = "DashboardDatasetRebindReceipt"
SANDBOX_EVIDENCE_TYPE = "DashboardDatasetRebindSandboxEvidence"

SUPPORTED_DOMAINS = frozenset({"market_consultant", "qingcheng"})
SUPPORTED_UNIT_TYPES = frozenset({"u_pivot", "card", "u_bar", "u_pie", "u_line"})
FIELD_LIST_GROUPS = (
    "unitDimensionList",
    "unitColumnDimensionList",
    "unitMeasureList",
    "unitAideMeasureList",
    "unitFilterList",
)
FILTER_RUNTIME_KEYS = frozenset({"preFilterTaskId", "preFilterValueList", "preFilterSuccess"})
SANDBOX_MARKERS = ("p4a", "sandbox", "test", "沙箱", "测试")


def require(condition: Any, message: str) -> None:
    if not condition:
        raise UsageError(message)


def _is_id(value: Any, prefix: str) -> bool:
    return isinstance(value, str) and re.fullmatch(prefix + r"_\d+", value) is not None


def _is_plain_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and not re.search(r"[<>\x00-\x1f]", value)


def _checked_field_id(value: Any, label: str = "field_id") -> str:
    require(isinstance(value, str) and bool(value.strip()), f"Expected a literal string {label}.")
    return value


def validate_selection(selection: Mapping[str, Any], domain: str, *, sandbox: bool) -> dict[str, Any]:
    require(isinstance(selection, Mapping), "Dataset rebind selection must be a JSON object.")
    require(domain in SUPPORTED_DOMAINS, "Dataset rebind requires a resolved market_consultant or qingcheng domain.")
    require(selection.get("domain") == domain, "Selection domain does not match CLI --domain.")
    require(_is_id(selection.get("dashboard_id"), "dashboard"), "Expected stable dashboard_<digits> dashboard_id.")
    dashboard_name = selection.get("dashboard_name")
    require(_is_plain_text(dashboard_name), "Expected plain-text dashboard_name.")
    if sandbox:
        lowered = str(dashboard_name).casefold()
        require(
            any(marker in lowered for marker in SANDBOX_MARKERS),
            "Sandbox dataset rebind requires dashboard_name containing P4A, sandbox, test, 沙箱, or 测试.",
        )
    owner = selection.get("owner")
    require(_is_plain_text(owner), "Expected plain-text owner.")
    source_model_id = selection.get("source_model_id")
    require(type(source_model_id) is int and source_model_id > 0, "Expected positive integer source_model_id.")
    source_subject_id = selection.get("source_subject_id")
    if source_subject_id is not None:
        require(type(source_subject_id) is int and source_subject_id > 0, "Expected positive integer source_subject_id.")
    target_dataset_name = selection.get("target_dataset_name")
    require(_is_plain_text(target_dataset_name), "Expected plain-text target_dataset_name.")
    target_model_list_key = selection.get("target_model_list_key")
    if target_model_list_key is not None:
        require(
            isinstance(target_model_list_key, str) and target_model_list_key.isdigit(),
            "Expected numeric string target_model_list_key.",
        )
    target_model_id = selection.get("target_model_id")
    if target_model_id is not None:
        require(type(target_model_id) is int and target_model_id > 0, "Expected positive integer target_model_id.")
        require(target_model_id != source_model_id, "target_model_id must differ from source_model_id.")
    target_unit_ids = selection.get("target_unit_ids")
    normalized_units: list[str] | None = None
    if target_unit_ids is not None:
        require(isinstance(target_unit_ids, list) and bool(target_unit_ids), "target_unit_ids must be a non-empty list when supplied.")
        require(all(_is_id(uid, "unit") for uid in target_unit_ids), "Every target_unit_id must use unit_<digits>.")
        require(len(set(target_unit_ids)) == len(target_unit_ids), "Duplicate unit_id in target_unit_ids.")
        normalized_units = list(target_unit_ids)
    verification_filters = selection.get("verification_filters") or []
    require(isinstance(verification_filters, list) and len(verification_filters) <= 3, "Provide at most 3 verification_filters.")
    normalized_filters: list[dict[str, Any]] = []
    for item in verification_filters:
        require(isinstance(item, Mapping), "Each verification_filter must be a JSON object.")
        require(_is_id(item.get("filter_id"), "public_filter"), "verification_filter requires public_filter_<digits> filter_id.")
        require(_is_plain_text(item.get("field_name")), "verification_filter requires plain-text field_name.")
        values = item.get("values")
        require(
            isinstance(values, list) and 1 <= len(values) <= 5 and all(_is_plain_text(v) for v in values),
            "verification_filter requires 1..5 plain-text values.",
        )
        normalized_filters.append(
            {
                "filter_id": str(item["filter_id"]),
                "field_name": str(item["field_name"]).strip(),
                "values": [str(v) for v in values],
            }
        )
    normalized = {
        "domain": domain,
        "dashboard_id": str(selection["dashboard_id"]),
        "dashboard_name": str(dashboard_name),
        "owner": str(owner),
        "source_model_id": source_model_id,
        "source_subject_id": source_subject_id,
        "target_dataset_name": str(target_dataset_name).strip(),
        "target_model_list_key": str(target_model_list_key) if target_model_list_key is not None else None,
        "target_model_id": target_model_id,
        "target_unit_ids": normalized_units,
        "verification_filters": normalized_filters,
    }
    if "rebind_profile" in selection:
        normalized["rebind_profile"] = selection["rebind_profile"]
        if "channel_tab_policy" in selection:
            normalized["channel_tab_policy"] = selection["channel_tab_policy"]
        qc_ops.validate_scope(normalized, sandbox=sandbox)
    if "complete_native_controls" in selection:
        require(normalized.get("rebind_profile") == qc_ops.PROFILE and not sandbox
                and normalized["source_model_id"] == 2460, "Native completion requires the conversion panel.")
        normalized["complete_native_controls"] = deepcopy(selection["complete_native_controls"])
        from .commands.ops_rebind_stage import predecessor
        predecessor(normalized)
    return normalized


def resolve_model_list_leaf(
    model_list_payload: Mapping[str, Any],
    *,
    target_dataset_name: str,
    target_model_list_key: str | None = None,
) -> dict[str, Any]:
    """Resolve one exact SQL dataset leaf from /uanalysis-intelligence/model/list."""
    groups = model_list_payload.get("data") if isinstance(model_list_payload, Mapping) else None
    require(isinstance(groups, list), "model/list response data must be a list.")
    matches: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, Mapping):
            return
        if (
            node.get("isLeaf") is True
            and node.get("modelType") == 2
            and node.get("modelResourceType") == "DATA_SET"
            and str(node.get("name") or "").strip() == target_dataset_name
        ):
            key = str(node.get("key") or "")
            if target_model_list_key is None or key == target_model_list_key:
                matches.append(
                    {
                        "key": key,
                        "name": str(node.get("name") or "").strip(),
                        "model_type": int(node["modelType"]),
                        "parent_id": str(node.get("parentId") or ""),
                        "model_resource_type": str(node.get("modelResourceType") or ""),
                    }
                )
        for child in node.get("children") or []:
            walk(child)

    for group in groups:
        if isinstance(group, Mapping) and group.get("modelType") == 2:
            walk(group.get("modelList") or [])
    require(
        len(matches) == 1,
        f"Target SQL dataset {target_dataset_name!r} (key={target_model_list_key!r}) must resolve exactly once in model/list; found {len(matches)}.",
    )
    require(matches[0]["key"].isdigit(), f"Unexpected non-numeric SQL dataset leaf key: {matches[0]['key']!r}.")
    return matches[0]


def parse_subject_detail_catalog(detail_payload: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Parse read-only /model/subject/detail dimList + metricList into name_en -> field spec."""
    data = detail_payload.get("data") if "data" in detail_payload and isinstance(detail_payload.get("data"), Mapping) else detail_payload
    require(isinstance(data, Mapping), "model/subject/detail response must be an object.")
    require(str(data.get("themeType") or "").upper() == "SQL", "Target dataset themeType must be SQL.")
    dims = data.get("dimList")
    metrics = data.get("metricList")
    require(isinstance(dims, list) and isinstance(metrics, list), "model/subject/detail requires dimList and metricList.")
    by_name: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()
    for kind, org_param_type, rows in (("dimension", 2, dims), ("metric", 1, metrics)):
        for row in rows:
            require(isinstance(row, Mapping), f"Invalid {kind} row in model/subject/detail.")
            name_en = str(row.get("nameEn") or "").strip()
            raw_id = row.get("metricId") if kind == "metric" and row.get("metricId") not in (None, "") else row.get("id")
            require(name_en and raw_id not in (None, ""), f"Incomplete {kind} metadata in model/subject/detail.")
            field_id = str(raw_id)
            require(field_id not in seen_ids, f"Duplicate target field_id in model/subject/detail: {field_id}")
            require(name_en not in by_name, f"Duplicate target column name in model/subject/detail: {name_en}")
            seen_ids.add(field_id)
            by_name[name_en] = {
                "field_id": field_id,
                "name_en": name_en,
                "name_cn": str(row.get("nameCn") or name_en),
                "org_param_type": org_param_type,
                "kind": kind,
            }
    require(bool(by_name), "Target dataset catalog from model/subject/detail is empty.")
    return by_name


def stable_unit(unit: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize server-generated instance/navigation/dynamic-filter lookup keys for exact readback."""

    def visit(value: Any, *, top: bool = False) -> Any:
        if isinstance(value, list):
            return [visit(item, top=False) for item in value]
        if not isinstance(value, Mapping):
            return value
        ignored = set(FILTER_RUNTIME_KEYS) | {"htmlId", "versionId", "uniqueKeyWithTimeStamp"}
        if top:
            ignored.add("id")
        if value.get("dynamicsFilter") is True:
            ignored.add("filterValue")
        return {str(k): visit(v, top=False) for k, v in value.items() if k not in ignored}

    return visit(dict(unit), top=True)


def _walk_definition_field_ids(definition: Any, out: set[str]) -> None:
    if isinstance(definition, list):
        for item in definition:
            _walk_definition_field_ids(item, out)
    elif isinstance(definition, Mapping):
        if definition.get("type") == 1 and isinstance(definition.get("label"), str) and definition["label"]:
            out.add(definition["label"])
        for child in definition.get("functionParams") or []:
            _walk_definition_field_ids(child, out)


def _walk_condition_format_field_ids(node: Any, out: set[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_condition_format_field_ids(item, out)
    elif isinstance(node, Mapping):
        for key in ("paramId", "fieldId"):
            val = node.get(key)
            if isinstance(val, str) and val:
                out.add(val)
        for child in node.values():
            if isinstance(child, (Mapping, list)):
                _walk_condition_format_field_ids(child, out)


def _walk_field_entries(items: Any, out: set[str]) -> None:
    if not isinstance(items, list):
        return
    for item in items:
        if not isinstance(item, Mapping):
            continue
        fid = item.get("fieldId")
        if isinstance(fid, str) and fid:
            out.add(fid)
        fmt = item.get("format")
        if isinstance(fmt, Mapping):
            _walk_definition_field_ids(fmt.get("definition"), out)
            if "conditionFormat" in fmt:
                _walk_condition_format_field_ids(fmt.get("conditionFormat"), out)
        for child_key in ("childrenList", "children", "filters"):
            if child_key in item:
                _walk_field_entries(item.get(child_key), out)


def extract_unit_field_refs(unit: Mapping[str, Any]) -> set[str]:
    """Return every field_id / formula_id referenced inside a data unit."""
    refs: set[str] = set()
    for group in FIELD_LIST_GROUPS:
        _walk_field_entries(unit.get(group), refs)
    return refs


def collect_formula_closure(
    referenced_ids: set[str],
    source_formulas_by_key: Mapping[str, Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], set[str]]:
    """Return topologically ordered custom formulas and all physical field IDs they depend on."""
    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()
    visiting: set[str] = set()
    physical_deps: set[str] = set()

    def dfs(fid: str) -> None:
        if fid in visited:
            return
        require(fid not in visiting, f"Cycle detected in custom formula dependencies: {fid}")
        if not fid.startswith("customized_"):
            physical_deps.add(fid)
            return
        formula = source_formulas_by_key.get(fid)
        require(formula is not None, f"Referenced custom formula is missing from source subject catalog: {fid}")
        visiting.add(fid)
        deps = formula.get("dependencyIndicators") or []
        require(isinstance(deps, list), f"Formula dependencyIndicators must be a list: {fid}")
        for dep in deps:
            require(isinstance(dep, Mapping), f"Invalid dependency item in formula {fid}.")
            param_id = _checked_field_id(dep.get("paramId"), f"dependency paramId in {fid}")
            dfs(param_id)
        visiting.remove(fid)
        visited.add(fid)
        ordered.append(deepcopy(dict(formula)))

    for fid in sorted(referenced_ids):
        if fid.startswith("customized_"):
            dfs(fid)
        else:
            physical_deps.add(fid)
    return ordered, physical_deps


def build_physical_field_map(
    required_physical_ids: set[str],
    source_catalog_by_key: Mapping[str, Mapping[str, Any]],
    target_detail_by_name: Mapping[str, Mapping[str, Any]],
    *,
    target_param_catalog_by_key: Mapping[str, Mapping[str, Any]] | None = None,
    ops_panel: qc_ops.Panel | None = None,
) -> dict[str, dict[str, Any]]:
    """Exact name and type, with one ID-pinned Qingcheng channel dimension rename."""
    mapping: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    type_mismatches: list[str] = []
    for old_id in sorted(required_physical_ids):
        src = source_catalog_by_key.get(old_id)
        require(src is not None, f"Referenced source physical field is missing from source paramList: {old_id}")
        col_name = str(src.get("title") or "").strip()
        require(col_name, f"Source field {old_id} has no column title.")
        original_name = col_name
        if ops_panel == qc_ops.PANELS[2460] and old_id == "408280":
            require(col_name == "channel_1" and src.get("org_param_type") == 2
                    and "channel_1" not in target_detail_by_name
                    and (target_detail_by_name.get("channel_map_1") or {}).get("field_id") == "717733",
                    "Qingcheng channel rename identity mismatch.")
            col_name = "channel_map_1"
        dst = target_detail_by_name.get(col_name)
        if dst is None:
            missing.append(f"{col_name} ({old_id})")
            continue
        src_org = int(src.get("org_param_type") or 0)
        dst_org = int(dst.get("org_param_type") or 0)
        if src_org != dst_org:
            type_mismatches.append(f"{col_name}: org_param_type {src_org} != {dst_org}")
            continue
        new_id = _checked_field_id(dst.get("field_id"), f"target field_id for {col_name}")
        if target_param_catalog_by_key is not None:
            param_row = target_param_catalog_by_key.get(new_id)
            require(param_row is not None, f"Target field {col_name} ({new_id}) missing from target paramList.")
            if ops_panel:
                require(param_row.get("title") == col_name, f"Target paramList name drift: {col_name}")
            if int(param_row.get("org_param_type") or 0) != src_org:
                type_mismatches.append(f"{col_name}: live paramList org_param_type mismatch")
                continue
            if int(param_row.get("data_type") or 0) != int(src.get("data_type") or 0):
                type_mismatches.append(
                    f"{col_name}: data_type {src.get('data_type')} != {param_row.get('data_type')}"
                )
                continue
        mapping[old_id] = {
            "name": col_name,
            **({"source_name": original_name} if original_name != col_name else {}),
            "new_field_id": new_id,
            "org_param_type": src_org,
            "data_type": src.get("data_type"),
        }
    if ops_panel:
        require(len({v["new_field_id"] for v in mapping.values()}) == len(mapping), "Non-unique target mapping.")
    require(not missing, "Target dataset is missing required referenced columns: " + ", ".join(missing))
    require(not type_mismatches, "Target dataset has incompatible column types: " + ", ".join(type_mismatches))
    return mapping


def _normalized_dependency_list(deps: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in deps:
        entry: dict[str, Any] = {
            "paramId": _checked_field_id(item.get("paramId"), "dependency paramId"),
            "orgParamType": int(item["orgParamType"]),
        }
        if "needBoundaryValue" in item:
            entry["needBoundaryValue"] = bool(item["needBoundaryValue"])
        result.append(entry)
    return result


def remap_formula_payload(
    source_formula: Mapping[str, Any],
    *,
    target_subject_id: int,
    field_id_map: Mapping[str, str],
) -> dict[str, Any]:
    """Build exact remapped /model/customized/column/saveAndUpdate payload for target subject."""
    deps_raw = source_formula.get("dependencyIndicators") or []
    remapped_deps: list[dict[str, Any]] = []
    for item in deps_raw:
        old_param = _checked_field_id(item.get("paramId"), "formula dependency paramId")
        require(old_param in field_id_map, f"Unmapped formula dependency paramId: {old_param}")
        new_entry: dict[str, Any] = {
            "paramId": field_id_map[old_param],
            "orgParamType": int(item["orgParamType"]),
        }
        if "needBoundaryValue" in item:
            new_entry["needBoundaryValue"] = bool(item["needBoundaryValue"])
        remapped_deps.append(new_entry)
    return {
        "subjectId": int(target_subject_id),
        "columnKey": None,
        "columnName": str(source_formula["columnName"]),
        "columnDesc": str(source_formula.get("columnDesc") or ""),
        "dataType": int(source_formula.get("dataType") or 1),
        "formula": str(source_formula["formula"]),
        "dependency": remapped_deps,
        "globalFilterSpecialConfig": deepcopy(source_formula.get("globalFilterSpecialConfig") or []),
    }


def match_existing_target_formula(
    desired_payload: Mapping[str, Any],
    existing_target_formulas: Mapping[str, Mapping[str, Any]],
) -> str | None:
    """Return reusable columnKey if target subject has an identical formula, else None; fail on conflict."""
    name = str(desired_payload["columnName"])
    matches = [
        item for item in existing_target_formulas.values()
        if str(item.get("columnName") or "") == name
    ]
    if not matches:
        return None
    require(len(matches) == 1, f"Ambiguous duplicate formula name on target subject: {name}")
    existing = matches[0]
    same = (
        str(existing.get("formula") or "") == str(desired_payload["formula"])
        and int(existing.get("dataType") or 1) == int(desired_payload["dataType"])
        and str(existing.get("columnDesc") or "") == str(desired_payload.get("columnDesc") or "")
        and (existing.get("globalFilterSpecialConfig") or []) == (desired_payload.get("globalFilterSpecialConfig") or [])
        and _normalized_dependency_list(existing.get("dependencyIndicators") or [])
        == _normalized_dependency_list(desired_payload.get("dependency") or [])
    )
    require(
        same,
        f"Target subject already has a conflicting formula named {name!r}; refusing to overwrite.",
    )
    return _checked_field_id(existing.get("columnKey"), f"reusable columnKey for {name}")


def _remap_unique_key(value: Any, old_id: str, new_id: str) -> Any:
    if isinstance(value, str) and value.startswith(old_id + "-"):
        return new_id + value[len(old_id):]
    return value


def _remap_definition(definition: Any, field_id_map: Mapping[str, str]) -> None:
    if isinstance(definition, list):
        for item in definition:
            _remap_definition(item, field_id_map)
    elif isinstance(definition, dict):
        if definition.get("type") == 1 and isinstance(definition.get("label"), str):
            old_label = definition["label"]
            require(old_label in field_id_map, f"Unmapped field in format.definition: {old_label}")
            definition["label"] = field_id_map[old_label]
        for child in definition.get("functionParams") or []:
            _remap_definition(child, field_id_map)


def _remap_condition_format(node: Any, field_id_map: Mapping[str, str]) -> None:
    if isinstance(node, list):
        for item in node:
            _remap_condition_format(item, field_id_map)
    elif isinstance(node, dict):
        for key in ("paramId", "fieldId"):
            val = node.get(key)
            if isinstance(val, str) and val in field_id_map:
                node[key] = field_id_map[val]
        for child in node.values():
            if isinstance(child, (dict, list)):
                _remap_condition_format(child, field_id_map)


def _remap_field_entries(items: Any, field_id_map: Mapping[str, str]) -> None:
    if not isinstance(items, list):
        return
    for item in items:
        if not isinstance(item, dict):
            continue
        old_id = item.get("fieldId")
        if isinstance(old_id, str) and old_id:
            require(old_id in field_id_map, f"Unmapped unit fieldId: {old_id}")
            new_id = field_id_map[old_id]
            item["fieldId"] = new_id
            if "uniqueKeyWithTimeStamp" in item:
                item["uniqueKeyWithTimeStamp"] = _remap_unique_key(
                    item["uniqueKeyWithTimeStamp"], old_id, new_id
                )
        fmt = item.get("format")
        if isinstance(fmt, dict):
            _remap_definition(fmt.get("definition"), field_id_map)
            if "conditionFormat" in fmt:
                _remap_condition_format(fmt.get("conditionFormat"), field_id_map)
        for child_key in ("childrenList", "children", "filters"):
            if child_key in item:
                _remap_field_entries(item.get(child_key), field_id_map)


def _assert_no_residual_old_refs(
    value: Any,
    *,
    source_model_id: int,
    source_subject_id: int,
    old_field_ids: set[str],
    label: str,
) -> None:
    """Fail hard if any old model/subject/field ID leaks into a rebound projection."""
    leaks: list[str] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                p = f"{path}.{k}" if path else str(k)
                if k in {"modelId", "applicationModelId"} and v == source_model_id:
                    leaks.append(f"{p}={v}")
                elif k == "subjectId" and v == source_subject_id:
                    leaks.append(f"{p}={v}")
                elif k in {"fieldId", "paramId"} and isinstance(v, str) and v in old_field_ids:
                    leaks.append(f"{p}={v}")
                elif k == "label" and isinstance(v, str) and v in old_field_ids:
                    leaks.append(f"{p}={v}")
                elif k == "uniqueKeyWithTimeStamp" and isinstance(v, str):
                    prefix = v.split("-", 1)[0]
                    if prefix in old_field_ids:
                        leaks.append(f"{p}={v}")
                walk(v, p)
        elif isinstance(node, list):
            for idx, v in enumerate(node):
                walk(v, f"{path}[{idx}]")

    walk(value, label)
    require(not leaks, f"Residual source references remained after projection of {label}: {', '.join(leaks[:8])}")


def project_rebound_unit(
    unit: Mapping[str, Any],
    *,
    dashboard_id: str,
    source_model_id: int,
    source_subject_id: int,
    target_model_id: int,
    target_subject_id: int,
    target_dataset_name: str,
    field_id_map: Mapping[str, str],
    ops_panel: qc_ops.Panel | None = None,
) -> dict[str, Any]:
    """Losslessly rebind one data unit to the target SQL model/subject and remapped field IDs."""
    unit_id = str(unit.get("unitId") or "")
    unit_type = str(unit.get("unitType") or "")
    require(unit_type in SUPPORTED_UNIT_TYPES, f"Unsupported unit type for dataset rebind: {unit_type} ({unit_id})")
    model = unit.get("dashboardModel") or {}
    require(
        model.get("dashboardId") == dashboard_id
        and model.get("applicationModelId") == source_model_id
        and model.get("subjectId") == source_subject_id
        and model.get("modelType") == 2
        and unit.get("modelId") == source_model_id,
        f"Source unit model/subject identity drifted for {unit_id}.",
    )
    projected = deepcopy(dict(unit))
    projected["modelId"] = int(target_model_id)
    projected["modelName"] = str(target_dataset_name)
    projected["dashboardModel"] = {
        **dict(projected.get("dashboardModel") or {}),
        "applicationModelId": int(target_model_id),
        "dashboardId": dashboard_id,
        "subjectId": int(target_subject_id),
        "modelType": 2,
    }
    for group in FIELD_LIST_GROUPS:
        _remap_field_entries(projected.get(group), field_id_map)
    if ops_panel:
        qc_ops.set_unit_labels(ops_panel, projected)
    old_only_ids = {old_id for old_id, new_id in field_id_map.items() if old_id != new_id}
    _assert_no_residual_old_refs(
        projected,
        source_model_id=source_model_id,
        source_subject_id=source_subject_id,
        old_field_ids=old_only_ids,
        label=unit_id,
    )
    return projected


def _iter_public_filter_leaves(node: Any) -> list[dict[str, Any]]:
    leaves: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if isinstance(node.get("relationUnit"), dict) or isinstance(node.get("format"), dict):
            if "relationUnit" in node:
                leaves.append(node)
        for child in node.get("unitList") or []:
            leaves.extend(_iter_public_filter_leaves(child))
    return leaves


def _unit_id_list_values(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    if isinstance(raw, str):
        return [x for x in raw.split() if x]
    return []


def project_rebound_public_filter_relation(
    relation: Mapping[str, Any],
    *,
    target_unit_ids: set[str],
    already_target_unit_ids: set[str],
    source_model_id: int,
    source_subject_id: int,
    target_model_id: int,
    target_subject_id: int,
    field_id_map: Mapping[str, str],
) -> tuple[dict[str, Any], bool]:
    """Rebind public filter relation entries for switched units (supports full & partial rebinds)."""
    projected = deepcopy(dict(relation))
    changed = False
    moved_or_target = target_unit_ids | already_target_unit_ids

    for leaf in _iter_public_filter_leaves(projected):
        leaf_changed = False
        for container_key in ("relationUnit", "format"):
            container = leaf.get(container_key)
            if not isinstance(container, dict):
                continue
            params = container.get("filterUnitParamList")
            if not isinstance(params, list):
                continue
            container_changed = False
            new_params: list[dict[str, Any]] = []
            for entry in params:
                if not isinstance(entry, dict):
                    new_params.append(entry)
                    continue
                if entry.get("modelId") == source_model_id and entry.get("subjectId") == source_subject_id:
                    uids = _unit_id_list_values(entry.get("unitIdList"))
                    old_fid = _checked_field_id(entry.get("fieldId"), "public filter param fieldId")
                    affected = [u for u in uids if u in moved_or_target]
                    remaining = [u for u in uids if u not in moved_or_target]
                    if not affected:
                        new_params.append(entry)
                        continue
                    require(old_fid in field_id_map, f"Unmapped public filter fieldId: {old_fid}")
                    new_fid = field_id_map[old_fid]
                    container_changed = True
                    leaf_changed = True
                    if remaining:
                        kept = deepcopy(entry)
                        kept["unitIdList"] = remaining
                        new_params.append(kept)
                    moved = deepcopy(entry)
                    moved["unitIdList"] = affected
                    moved["modelId"] = int(target_model_id)
                    moved["subjectId"] = int(target_subject_id)
                    moved["fieldId"] = new_fid
                    new_params.append(moved)
                else:
                    new_params.append(entry)
            if not container_changed:
                continue
            # Merge any duplicate entries sharing (modelId, subjectId, fieldId)
            merged_params: list[dict[str, Any]] = []
            by_key: dict[tuple[Any, Any, Any], dict[str, Any]] = {}
            for entry in new_params:
                if not isinstance(entry, dict):
                    merged_params.append(entry)
                    continue
                mkey = (entry.get("modelId"), entry.get("subjectId"), entry.get("fieldId"))
                # Sibling entries are opaque: do not merge or normalize them.
                if mkey[:2] != (target_model_id, target_subject_id):
                    merged_params.append(entry)
                    continue
                if mkey in by_key:
                    existing = by_key[mkey]
                    require(
                        {k: v for k, v in existing.items() if k != "unitIdList"}
                        == {k: v for k, v in entry.items() if k != "unitIdList"},
                        "Conflicting public-filter entries for the same target model/subject/field.",
                    )
                    existing_uids = _unit_id_list_values(existing.get("unitIdList"))
                    for uid in _unit_id_list_values(entry.get("unitIdList")):
                        if uid not in existing_uids:
                            existing_uids.append(uid)
                    existing["unitIdList"] = existing_uids
                else:
                    by_key[mkey] = entry
                    merged_params.append(entry)
            container["filterUnitParamList"] = merged_params
        if leaf_changed:
            # Both copies of the value-source configuration must shed cached
            # lookups, even if this step leaves source or sibling units behind.
            source_remaining_any = any(
                isinstance(p, dict) and p.get("modelId") == source_model_id
                and p.get("subjectId") == source_subject_id
                and bool(_unit_id_list_values(p.get("unitIdList")))
                for key in ("relationUnit", "format")
                if isinstance(leaf.get(key), dict)
                for p in leaf[key].get("filterUnitParamList") or []
            )
            for container_key in ("relationUnit", "format"):
                container = leaf.get(container_key)
                if not isinstance(container, dict):
                    continue
                unit_config = container.get("unitConfig")
                if not isinstance(unit_config, dict):
                    continue
                for dim in unit_config.get("unitDimensionList") or []:
                    if not isinstance(dim, dict):
                        continue
                    old_dim_fid = str(dim.get("fieldId") or "")
                    if not source_remaining_any and old_dim_fid in field_id_map:
                        dim["fieldId"] = field_id_map[old_dim_fid]
                        if "uniqueKeyWithTimeStamp" in dim:
                            dim["uniqueKeyWithTimeStamp"] = _remap_unique_key(
                                dim["uniqueKeyWithTimeStamp"], old_dim_fid, dim["fieldId"]
                            )
                    fmt = dim.get("format")
                    if isinstance(fmt, dict):
                        for runtime_key in FILTER_RUNTIME_KEYS:
                            fmt.pop(runtime_key, None)
                        if fmt.get("dynamicsFilter") is True:
                            fmt["filterValue"] = []
            changed = True
    return projected, changed


def extract_public_filter_field_refs(
    relation: Mapping[str, Any],
    *,
    target_unit_ids: set[str],
    already_target_unit_ids: set[str],
    source_model_id: int,
    source_subject_id: int,
) -> set[str]:
    """Return every source field_id in a public filter relation touched by target_unit_ids."""
    refs: set[str] = set()
    moved_or_target = target_unit_ids | already_target_unit_ids
    for leaf in _iter_public_filter_leaves(relation):
        for container_key in ("relationUnit", "format"):
            container = leaf.get(container_key)
            if not isinstance(container, Mapping):
                continue
            for entry in container.get("filterUnitParamList") or []:
                if (
                    isinstance(entry, Mapping)
                    and entry.get("modelId") == source_model_id
                    and entry.get("subjectId") == source_subject_id
                ):
                    uids = set(_unit_id_list_values(entry.get("unitIdList")))
                    if uids & moved_or_target:
                        fid = entry.get("fieldId")
                        if isinstance(fid, str) and fid:
                            refs.add(fid)
    return refs


def project_rebound_schema(
    schema: Mapping[str, Any],
    *,
    target_unit_ids: set[str],
    field_id_map: Mapping[str, str],
    ops_panel: qc_ops.Panel | None = None,
) -> tuple[dict[str, Any], bool]:
    """Remap embedded filterConfigList field IDs inside dashboardHtmlJson for rebound units only."""
    projected = deepcopy(dict(schema))
    changed = False
    seen: set[str] = set()

    def walk(node: Any) -> None:
        nonlocal changed
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        props = node.get("props")
        settings = props.get("settings") if isinstance(props, dict) else None
        if isinstance(settings, dict) and str(settings.get("unitId") or "") in target_unit_ids:
            fcl = settings.get("filterConfigList")
            if ops_panel:
                uid = settings["unitId"]
                require(uid not in seen and uid in ops_panel.ids, f"Duplicate or unrelated pivot: {uid}")
                seen.add(uid)
                require(fcl is None or isinstance(fcl, list), f"Unexpected filter tree: {uid}")
                _remap_field_entries(fcl, field_id_map)
                qc_ops.set_filter_labels(ops_panel, uid, fcl or [], embedded=True)
                widths = props.get("colWidthsConfigPivot")
                if widths is not None:
                    require(isinstance(widths, dict) and set(widths) <= field_id_map.keys(),
                            f"Unresolved pivot column width: {uid}")
                    moved = {field_id_map[key]: value for key, value in widths.items()}
                    require(len(moved) == len(widths), f"Duplicate pivot width target: {uid}")
                    props["colWidthsConfigPivot"] = moved
            elif isinstance(fcl, list):
                for item in fcl:
                    if not isinstance(item, dict):
                        continue
                    old_fid = item.get("fieldId")
                    if isinstance(old_fid, str) and old_fid in field_id_map:
                        new_fid = field_id_map[old_fid]
                        if item["fieldId"] != new_fid:
                            item["fieldId"] = new_fid
                            changed = True
                        if "uniqueKeyWithTimeStamp" in item:
                            updated_key = _remap_unique_key(item["uniqueKeyWithTimeStamp"], old_fid, new_fid)
                            if updated_key != item["uniqueKeyWithTimeStamp"]:
                                item["uniqueKeyWithTimeStamp"] = updated_key
                                changed = True
        for child in node.values():
            if isinstance(child, (dict, list)):
                walk(child)

    walk(projected.get("componentsTree") or [])
    if ops_panel:
        require(seen == target_unit_ids == ops_panel.ids, "Incomplete operations panel in schema.")
        changed = projected != schema
    return projected, changed


def extract_schema_filter_field_refs(
    schema: Mapping[str, Any], *, target_unit_ids: set[str], ops_panel: qc_ops.Panel | None = None,
) -> set[str]:
    """Return all fieldIds stored in dashboardHtmlJson filterConfigList for target_unit_ids."""
    refs: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, Mapping):
            return
        props = node.get("props")
        settings = props.get("settings") if isinstance(props, Mapping) else None
        if isinstance(settings, Mapping) and str(settings.get("unitId") or "") in target_unit_ids:
            if ops_panel:
                _walk_field_entries(settings.get("filterConfigList"), refs)
                widths = props.get("colWidthsConfigPivot") or {}
                require(isinstance(widths, Mapping), "Malformed pivot column widths.")
                refs.update(widths)
            for item in settings.get("filterConfigList") or []:
                if isinstance(item, Mapping):
                    fid = item.get("fieldId")
                    if isinstance(fid, str) and fid:
                        refs.add(fid)
        for child in node.values():
            if isinstance(child, (Mapping, list)):
                walk(child)

    walk(schema.get("componentsTree") or [])
    return refs


def untouched_profile_projection(
    profile: Mapping[str, Any],
    *,
    target_unit_ids: set[str],
    affected_relation_ids: set[str],
) -> dict[str, Any]:
    """Project all dashboard parts that must remain strictly invariant during dataset rebinding."""
    return {
        "layout": deepcopy(profile.get("layout")),
        "theme": deepcopy(profile.get("theme")),
        "text_notes": deepcopy(profile.get("text_notes")),
        "components": [
            deepcopy(c)
            for c in profile.get("components") or []
            if isinstance(c, Mapping) and c.get("unit_id") not in target_unit_ids and c.get("unit_id") not in affected_relation_ids
        ],
        "data_units": [
            deepcopy(u)
            for u in profile.get("data_units") or []
            if isinstance(u, Mapping) and u.get("unit_id") not in target_unit_ids
        ],
        "public_filters": [
            deepcopy(f)
            for f in profile.get("public_filters") or []
            if isinstance(f, Mapping) and f.get("relation_id") not in affected_relation_ids
        ],
    }
