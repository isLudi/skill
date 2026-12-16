"""Dedicated course-pivot transaction; sandbox evidence never promotes policy."""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import time
from typing import Any, TypedDict

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.data_center import DataCenterClient
from usql_web_query.query_auth import query_credentials, verify_query_identity
from ..constants import UNIT_VALUE_API
from ..dashboard_change import _core_api, canonical_sha256, require_complete_profile
from ..dashboard_write_adapters import _formula_item, _formula_projection, _recorded_post, _write_dashboard_schema, _write_formula
from ..edit_profile import (EDIT_API_ROOT, build_edit_url, extract_loaded_html_id, fetch_dataset_fields,
                            fetch_edit_dashboard_config, fetch_edit_unit_detail, open_edit_page, profile_edit_dashboard)
from ..filter_edit import EDIT_PUBLIC_FILTER_UPDATE_API, build_publish_payload, publish_dashboard, update_public_filter_detail
from ..profile import default_unit_value_payload, extract_component_units, fetch_dashboard_config, parse_dashboard_html, post_json
from ..qingcheng_course_pivot import (
    ADAPTER, ALLOWED_BOOTSTRAP_FOLDERS, BOARD, COLUMNS, CoursePivotScope, DIMENSIONS, FIELD_GROUPS, FILTERS, MEASURES, NEW_FORMULAS,
    NEW_RECEIVING, OLD_RECEIVING, OPERATION, ORIGINAL_TARGETS, OWNER, PHYSICAL, PLAN_TYPE, RECEIPT_TYPE,
    RECEIVING_ID, ROWS, SHARED, TITLE, append_filter_targets, append_schema, assert_formula, assert_pivot,
    bottom_layout, build_pivot, check_course_arithmetic, checked_id, dependencies, filter_leaves,
    formula_definition, numeric, receiving_definition, sandbox_name, target_arrays, validate_filters, validate_physical_fields,
)
from ..pivot_ratio_fields import require
from ..pivot_rebind import _cell_value
from ..write_capabilities import capability_by_operation, load_capability_registry
from .receiving_key_draft import VERSION_LIST_API, _sanitize_version_fields

SAVE_UNIT_API = f"{EDIT_API_ROOT}/config/update/unit"
CONFIG_KEYS = ("dashboardId", "dashboardName", "description", "ownerList", "haveEditPermission",
               "jsPackages", "clientInfo", "customHtmlFormat", "packageVersion", "dashboardLevel")


class QingchengOpsCoursePivotPlan(TypedDict):
    artifact_type: str
    schema_version: str
    operation: str
    status: str
    scope: dict
    baseline: dict
    draft_profile_sha256: str
    published: dict | None
    receiving_before: dict
    receiving_after: dict
    shared_formula_ids: dict
    reusable_formula_ids: dict
    targets: list[str]
    reference_node_id: str
    node_id: str
    layout: dict
    filter_checks: list[dict]
    plan_sha256: str


@dataclass
class LiveBoard:
    scope: CoursePivotScope
    version: str
    config: dict
    schema: dict
    units: dict[str, dict]
    catalogs: dict[int, list[dict]]
    formulas: dict[str, dict]
    profile: dict | None = None

    def body(self) -> dict:
        return {"config": {k: deepcopy(self.config.get(k)) for k in CONFIG_KEYS}, "schema": deepcopy(self.schema),
                "units": {uid: clean_unit(unit) for uid, unit in self.units.items()},
                "catalogs": {str(subject): sorted(deepcopy(rows), key=lambda x: x["key"]) for subject, rows in self.catalogs.items()},
                "formulas": deepcopy(self.formulas)}


def artifact_hash(body: dict, key: str) -> str:
    return canonical_sha256({k: v for k, v in body.items() if k != key})


def _read(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), "The artifact must be a JSON object.")
    return value


def _save(path: Path, value: dict, *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x" if exclusive else "w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=True, indent=2, allow_nan=False)
        handle.write("\n")
    require(_read(path) == value, "UTF-8 artifact readback failed.")


def clean_unit(value: Any, *, top: bool = True) -> Any:
    if isinstance(value, list):
        return [clean_unit(item, top=False) for item in value]
    if not isinstance(value, dict):
        return value
    # Only server-generated navigation/query/instance identities are excluded.
    ignored = {"htmlId", "versionId", "preFilterTaskId", "uniqueKeyWithTimeStamp"}
    if top:
        ignored.add("id")
    return {k: clean_unit(v, top=False) for k, v in value.items() if k not in ignored}


def read_board(page: Any, scope: CoursePivotScope, artifacts: Path, version: str = "draft", *, full: bool = False) -> LiveBoard:
    config = fetch_edit_dashboard_config(page, scope.dashboard_id, version)
    require(config.get("dashboardId") == scope.dashboard_id and config.get("dashboardName") == scope.dashboard_name,
            "Dashboard name or identity drifted.")
    if version == "draft":
        require(config.get("haveEditPermission") is True and OWNER in (config.get("ownerList") or []),
                "The live draft requires the exact owner and edit permission.")
    schema = parse_dashboard_html(config)
    components = extract_component_units(schema)
    require(components and len({x["unit_id"] for x in components}) == len(components), "Component identities are missing or ambiguous.")
    units, subjects = {}, {}
    for component in components:
        uid = component["unit_id"]
        unit = fetch_edit_unit_detail(page, uid, scope.dashboard_id, version)
        require(unit.get("unitId") == uid, "Native unit identity mismatch.")
        units[uid] = unit
        model = unit.get("dashboardModel") or {}
        if model.get("subjectId") is not None or unit.get("unitType") in ("u_pivot", "card", "u_bar", "u_pie"):
            subject = model.get("subjectId")
            require(type(subject) is int and model.get("modelType") == 2 and model.get("dashboardId") == scope.dashboard_id
                    and type(model.get("applicationModelId")) is int, "Unexpected dashboard-scoped SQL model binding.")
            require(subject not in subjects or subjects[subject] == model["applicationModelId"], "A subject maps to multiple models.")
            subjects[subject] = model["applicationModelId"]
    trees = fetch_dataset_fields(page, scope.dashboard_id, sorted(subjects), [2], [])
    require(len(trees) == len(subjects) and {x.get("subject_id") for x in trees} == set(subjects)
            and all(not x.get("error") and x.get("fields") for x in trees), "The complete subject catalogs are unavailable.")
    catalogs, formulas = {}, {}
    for tree in trees:
        rows = tree["fields"]
        require(len({checked_id(x.get("key")) for x in rows}) == len(rows), "Duplicate or numeric field identifiers.")
        catalogs[tree["subject_id"]] = rows
        for row in rows:
            key = row["key"]
            if key.startswith("customized_"):
                raw = _formula_item(page, key)
                require(raw.get("columnKey") == key and raw.get("subjectId") == tree["subject_id"]
                        and raw.get("columnName") == row["title"] and raw.get("indicatorType") == "CUSTOMIZED_MEASURE"
                        and raw.get("dataType") == 1, "Formula and field catalog identities differ.")
                require(all(isinstance(d.get("paramId"), str) for d in raw.get("dependencyIndicators", [])),
                        "Formula dependencies were transported as numeric identifiers.")
                formulas[key] = _formula_projection(raw)
    profile = None
    if full:
        rich = profile_edit_dashboard(page, scope.dashboard_id, None, build_edit_url(scope.dashboard_id), version,
                                      artifacts, False, True, scope.domain)
        profile = require_complete_profile(rich)
        require(not rich.get("errors") and not rich.get("binding_validation", {}).get("errors"),
                "A complete profile with no binding errors is mandatory.")
    confirmed = fetch_edit_dashboard_config(page, scope.dashboard_id, version)
    require(clean_unit({k: confirmed.get(k) for k in CONFIG_KEYS}) == clean_unit({k: config.get(k) for k in CONFIG_KEYS})
            and parse_dashboard_html(confirmed) == schema, "Dashboard drifted while reading its units and fields.")
    return LiveBoard(scope, version, config, schema, units, catalogs, formulas, profile)


def model_subject(state: LiveBoard) -> int:
    subjects = {u["dashboardModel"]["subjectId"] for u in state.units.values()
                if (u.get("dashboardModel") or {}).get("subjectId") is not None
                and (u.get("dashboardModel") or {}).get("applicationModelId") == 2460}
    require(len(subjects) == 1, "Model 2460 must resolve to one subject.")
    return next(iter(subjects))


def formula_by_name(state: LiveBoard, name: str) -> dict | None:
    subject = model_subject(state)
    matches = [x for x in state.formulas.values() if x["subjectId"] == subject and x["columnName"] == name]
    require(len(matches) <= 1, "A shared calculated-field name is ambiguous.")
    return matches[0] if matches else None


def semantic(state: LiveBoard) -> dict:
    subjects = {u["dashboardModel"]["subjectId"]: str(u["dashboardModel"]["applicationModelId"])
                for u in state.units.values() if (u.get("dashboardModel") or {}).get("subjectId") is not None}
    aliases = {key: f"formula:{subjects[item['subjectId']]}:{item['columnName']}" for key, item in state.formulas.items()}
    require(len(set(aliases.values())) == len(aliases), "Version-normalized formula names are ambiguous.")
    normalize = lambda x: _sanitize_version_fields(clean_unit(x), aliases, subjects)
    return {"schema": normalize(state.schema), "units": {uid: normalize(unit) for uid, unit in state.units.items()},
            "catalogs": {subjects[sub]: sorted((normalize(x) for x in rows), key=lambda x: x["key"]) for sub, rows in state.catalogs.items()},
            "formulas": {aliases[key]: normalize(item) for key, item in state.formulas.items()}}


def active_version(page: Any, scope: CoursePivotScope, *, allow_unpublished: bool = False) -> dict | None:
    rows = post_json(page, VERSION_LIST_API, {"id": scope.dashboard_id}).get("data")
    require(isinstance(rows, list), "The publish-version list is unavailable.")
    active = [x for x in rows if isinstance(x, dict) and x.get("versionStatus") == 1 and x.get("isGrayscale") == 0]
    if allow_unpublished and not active:
        return None
    require(len(active) == 1, "Exactly one active full-release version is required.")
    row = active[0]
    require(row.get("dashboardId") == scope.dashboard_id and row.get("dashboardName") == scope.dashboard_name
            and re.fullmatch(r"version_\d+", str(row.get("versionId") or "")), "Published identity mismatch.")
    return row


def read_published(page: Any, scope: CoursePivotScope, artifacts: Path) -> tuple[dict, LiveBoard] | None:
    row = active_version(page, scope, allow_unpublished=scope.sandbox)
    if row is None:
        return None
    state = read_board(page, scope, artifacts, row["versionId"], full=True)
    market = fetch_dashboard_config(page, scope.dashboard_id)
    require(market.get("dashboardId") == scope.dashboard_id and market.get("dashboardName") == scope.dashboard_name
            and parse_dashboard_html(market) == state.schema == parse_dashboard_html(row)
            and active_version(page, scope) == row, "Version list, published layout and editor revision disagree.")
    return row, state


def assert_public_baseline(page: Any, plan: dict, artifacts: Path) -> None:
    scope = CoursePivotScope(**plan["scope"])
    current = read_published(page, scope, artifacts)
    if plan["published"] is None:
        require(current is None, "The unpublished sandbox was published concurrently.")
    else:
        require(current is not None and current[0]["versionId"] == plan["published"]["version_id"]
                and canonical_sha256(semantic(current[1])) == plan["published"]["semantic_sha256"],
                "The original full-release version drifted.")


def validate_baseline(state: LiveBoard) -> tuple[dict, dict, list[str], str]:
    scope = state.scope
    scope.validate()
    require(model_subject(state) == scope.subject_id, "The draft subject differs from its hard-bound scope.")
    validate_physical_fields(state.catalogs[scope.subject_id])
    reference = state.units.get(scope.reference_unit_id) or {}
    require(reference.get("unitType") == "u_pivot" and reference.get("unitName") == "转化渠道汇总"
            and not reference.get("unitColumnDimensionList") and not reference.get("unitFilterList"), "Native reference pivot differs from the contract.")
    targets = [uid for uid, unit in state.units.items() if (unit.get("dashboardModel") or {}).get("applicationModelId") == 2460]
    expected = [scope.reference_unit_id] if scope.sandbox else list(ORIGINAL_TARGETS)
    require(set(targets) == set(expected) and len(targets) == len(expected)
            and all(state.units[uid].get("unitType") == "u_pivot" for uid in targets), "The complete receiving consumer scope differs.")
    validate_filters(state.units.get(scope.relation_id) or {}, scope, expected)
    require(not any(c.get("component_name") == TITLE for c in extract_component_units(state.schema)),
            "A course conversion component already exists.")
    receiving = formula_by_name(state, "接量人力")
    require(receiving is not None and (scope.sandbox or receiving["columnKey"] == RECEIVING_ID), "Receiving formula identity drift.")
    after = receiving_definition(receiving)
    shared = {"接量人力": receiving["columnKey"]}
    for name, expression, deps in (
        ("人效", "ifnull(sum(${promit})/${接量人力},0)", [*dependencies(("promit",)), {"paramId": receiving["columnKey"], "orgParamType": 4, "needBoundaryValue": False}]),
        ("退费率", "ifnull(sum(${refund})/sum(${income}),0)", dependencies(("refund", "income"))),
        ("综合单效", "ifnull(sum(${promit})/sum(${v_lead}),0)", dependencies(("promit", "v_lead"))),
    ):
        item = formula_by_name(state, name)
        require(item is not None and item["formula"] == expression and item["dependencyIndicators"] == deps
                and not item["globalFilterSpecialConfig"], "A required shared formula has different semantics or dependency order.")
        shared[name] = item["columnKey"]
    # Every existing 2460 pivot must use the shared headcount, directly or via productivity.
    consumers = {receiving["columnKey"]}
    for _ in state.formulas:
        expanded = consumers | {k for k, f in state.formulas.items() if any(d["paramId"] in consumers for d in f["dependencyIndicators"])}
        if expanded == consumers:
            break
        consumers = expanded
    for uid in targets:
        selected = {row.get("fieldId") for group in FIELD_GROUPS for row in state.units[uid].get(group, [])}
        require(selected & consumers, "An existing 2460 pivot does not consume the reviewed shared receiving metric.")
    require(all(state.formulas[key]["subjectId"] == scope.subject_id for key in consumers),
            "Receiving formula consumers extend outside the reviewed subject.")
    for uid, unit in state.units.items():
        selected = {row.get("fieldId") for group in FIELD_GROUPS for row in unit.get(group, [])}
        require(not selected.intersection(consumers) or uid in targets, "Receiving metric is shared with an unreviewed unit.")
    nodes = [x["node_id"] for x in extract_component_units(state.schema) if x["unit_id"] == scope.reference_unit_id]
    require(len(nodes) == 1, "The reference pivot has no unique canvas node.")
    return receiving, shared, expected, nodes[0]


def reusable_formulas(state: LiveBoard) -> dict[str, str | None]:
    result = {}
    for name in NEW_FORMULAS:
        current = formula_by_name(state, name)
        if current:
            assert_formula(current, formula_definition(name, model_subject(state)), current["columnKey"])
        result[name] = current["columnKey"] if current else None
    return result


METRIC_TOLERANCE = Decimal("0.000001")


def metrics_close(left: Decimal, right: Decimal) -> bool:
    return abs(left - right) <= METRIC_TOLERANCE


def query_values(page: Any, unit: dict, filters: list[dict], *, draft: bool, allow_empty: bool = False) -> dict:
    """Read complete pages, raw numeric cells and server totals; never export rows."""
    uid = unit["unitId"]
    dims = unit.get("unitDimensionList") or []
    measures = unit.get("unitMeasureList") or []
    expected = dims + measures
    ids = [checked_id(f["fieldId"]) for f in expected]
    require(len(ids) == len(set(ids)), "Value checks require unique selected field IDs.")
    rows, totals, seen, page_no = [], None, set(), 1
    while page_no <= 100:
        payload = default_unit_value_payload(uid, 200)
        payload["page"]["pageNo"] = page_no
        payload["publicFilterList"] = deepcopy(filters)
        payload.update(isConfig=draft, versionId="draft" if draft else None)
        if not draft:
            payload.pop("versionId")
        response = post_json(page, f"{EDIT_API_ROOT}/value/unit" if draft else UNIT_VALUE_API, payload, timeout_ms=45000)
        value = (response.get("data") or {}).get(uid)
        require(isinstance(value, dict) and value.get("unitId") == uid and value.get("errorCode") in (None, 0)
                and not value.get("error"), "The native pivot value request failed.")
        titles = value.get("title") or []
        require([checked_id(t.get("paramId")) for t in titles] == ids
                and [t.get("name") for t in titles] == [f["showName"] for f in expected], "Native value columns or aliases differ.")
        data = value.get("data")
        total = value.get("totalData")
        require(isinstance(data, list) and isinstance(total, dict) and set(ids[len(dims):]) <= total.keys(),
                "The native pivot lacks rows or server-calculated totals.")
        current_total = {key: numeric(total[key]) for key in ids[len(dims):]}
        require(totals is None or all(metrics_close(totals[k], current_total[k]) for k in current_total),
                "Server totals drifted during pagination.")
        totals = current_total
        for row in data:
            require(isinstance(row, dict) and set(ids) <= row.keys(), "A value row has missing cells.")
            key = canonical_sha256([_cell_value(row[field]) for field in ids[:len(dims)]])
            require(key not in seen, "Duplicate dimension rows or unstable pagination.")
            seen.add(key)
            rows.append({**{f: _cell_value(row[f]) for f in ids[:len(dims)]}, **{f: numeric(row[f]) for f in ids[len(dims):]}})
        more = value.get("hasMore")
        require(type(more) is bool, "Value pagination completeness is unknown.")
        if not more:
            require(rows or allow_empty, "A nonempty, fully paginated native result is required.")
            return {"rows": rows, "totals": totals, "dimension_ids": ids[:len(dims)]}
        require(data, "Pagination claims another page after an empty page.")
        page_no += 1
    raise UsageError("Native value read exceeded the bounded page budget.")


def shared_metric_ids(state: LiveBoard) -> list[str]:
    return [MEASURES[name] if name in MEASURES else formula_by_name(state, name)["columnKey"] for name in SHARED]


def filter_option_values(page: Any, leaf: dict) -> list[str]:
    response = post_json(page, f"{EDIT_API_ROOT}/value/filter",
                         {"id": leaf["unitId"], "displayDataList": [], "filterList": [], "isConfig": True, "versionId": "draft"},
                         timeout_ms=45000)
    data = response.get("data")
    value = data.get(leaf["unitId"]) if isinstance(data, dict) else None
    children = value.get("children") if isinstance(value, dict) else None
    require(isinstance(children, list) and all(isinstance(item, dict) for item in children),
            "The native public-filter option list is unavailable.")
    values = list(dict.fromkeys(item["value"] for item in children if isinstance(item.get("value"), str) and item["value"].strip()))
    require(values, "The required public filter has no observed nonempty candidate value.")
    return values


def choose_filter_checks(page: Any, state: LiveBoard) -> list[dict]:
    checks, cache = [], {}
    keys = shared_metric_ids(state)
    reference = state.units[state.scope.reference_unit_id]

    def unfiltered(unit):
        if unit["unitId"] not in cache:
            cache[unit["unitId"]] = query_values(page, unit, [], draft=True, allow_empty=True)
        return cache[unit["unitId"]]

    for leaf, (name, _) in zip(filter_leaves(state.units[state.scope.relation_id]), FILTERS):
        field_id = DIMENSIONS[name]
        check = {"field_name": name, "field_id": field_id, "filter_id": leaf["unitId"]}
        for uid in target_arrays(leaf)[0]:
            unit = state.units[uid]
            if (unit.get("unitType") != "u_pivot" or (unit.get("dashboardModel") or {}).get("subjectId") != state.scope.subject_id
                    or not any(x.get("fieldId") == field_id for x in unit.get("unitDimensionList", []))):
                continue
            values = sorted({str(row[field_id]) for row in unfiltered(unit)["rows"]
                             if row.get(field_id) is not None and str(row[field_id]).strip()})
            if values:
                check.update(value=values[-1] if name == "qici" else values[0], witness_unit_id=uid, witness_mode="dimension_rows")
                break
        else:
            baseline = unfiltered(reference)
            require(baseline["rows"], "A nonempty native reference is required for filter probes.")
            check.update(witness_unit_id=state.scope.reference_unit_id, witness_mode="filter_option_and_totals_delta")
            for value in filter_option_values(page, leaf):
                check["value"] = value
                observed = query_values(page, reference, [public_filter_payload(check)], draft=True, allow_empty=True)
                if observed["rows"] and any(not metrics_close(observed["totals"][key], baseline["totals"][key]) for key in keys):
                    break
            else:
                raise UsageError("No public-filter candidate produced nonempty rows and a shared-totals delta.")
        checks.append(check)
    return checks


def build_plan(page: Any, scope: CoursePivotScope, artifacts: Path) -> tuple[QingchengOpsCoursePivotPlan, LiveBoard]:
    scope.validate()
    first = read_board(page, scope, artifacts, full=True)
    draft = read_board(page, scope, artifacts, full=True)
    require(first.body() == draft.body() and first.profile["profile_sha256"] == draft.profile["profile_sha256"],
            "The double-read draft profile drifted.")
    before, shared, targets, reference_node_id = validate_baseline(draft)
    published = read_published(page, scope, artifacts)
    published_proof = None
    if published:
        row, online = published
        require(semantic(draft) == semantic(online), "Draft and active full release contain different semantics.")
        require(model_subject(online) != scope.subject_id
                and set(online.formulas).isdisjoint(draft.formulas), "Draft and published subjects/formulas must be isolated.")
        published_proof = {"version_id": row["versionId"], "semantic_sha256": canonical_sha256(semantic(online))}
    node_id = "node_qccourse_" + canonical_sha256(draft.body())[:16]
    plan: QingchengOpsCoursePivotPlan = {
        "artifact_type": PLAN_TYPE, "schema_version": "1.0.0", "operation": OPERATION, "status": "ready",
        "scope": asdict(scope), "baseline": draft.body(), "draft_profile_sha256": draft.profile["profile_sha256"],
        "published": published_proof, "receiving_before": before, "receiving_after": receiving_definition(before),
        "shared_formula_ids": shared, "reusable_formula_ids": reusable_formulas(draft), "targets": targets,
        "reference_node_id": reference_node_id, "node_id": node_id,
        "layout": bottom_layout(draft.schema, node_id, production=not scope.sandbox),
        "filter_checks": choose_filter_checks(page, draft), "plan_sha256": "",
    }
    plan["plan_sha256"] = artifact_hash(plan, "plan_sha256")
    return plan, draft


def checked_plan(path: Path, expected: str, *, production: bool = True) -> dict:
    plan = _read(path)
    require(plan.get("artifact_type") == PLAN_TYPE and plan.get("schema_version") == "1.0.0"
            and plan.get("operation") == OPERATION and plan.get("status") == "ready"
            and re.fullmatch(r"[a-f0-9]{64}", expected or "")
            and artifact_hash(plan, "plan_sha256") == expected == plan.get("plan_sha256"), "The exact typed Plan and reviewed SHA-256 are required.")
    scope = CoursePivotScope(**plan["scope"])
    scope.validate()
    require(not production or not scope.sandbox, "Sandbox plans cannot enter production Apply or Publish.")
    require(set(plan) == set(QingchengOpsCoursePivotPlan.__annotations__), "Typed Plan contains missing or unexpected properties.")
    baseline = plan["baseline"]
    require(set(baseline) == {"config", "schema", "units", "catalogs", "formulas"}
            and baseline["config"].get("dashboardId") == scope.dashboard_id
            and baseline["config"].get("dashboardName") == scope.dashboard_name, "Plan baseline identity is invalid.")
    state = LiveBoard(scope, "draft", baseline["config"], baseline["schema"], baseline["units"],
                      {int(k): v for k, v in baseline["catalogs"].items()}, baseline["formulas"])
    before, shared, targets, reference_node = validate_baseline(state)
    node_id = "node_qccourse_" + canonical_sha256(baseline)[:16]
    require(plan["receiving_before"] == before and plan["receiving_after"] == receiving_definition(before)
            and plan["shared_formula_ids"] == shared and plan["targets"] == targets
            and plan["reference_node_id"] == reference_node and plan["node_id"] == node_id
            and plan["layout"] == bottom_layout(state.schema, node_id, production=not scope.sandbox)
            and plan["reusable_formula_ids"] == reusable_formulas(state), "Plan deviates from the fixed course-pivot contract.")
    require(scope.sandbox or (isinstance(plan["published"], dict)
            and re.fullmatch(r"version_\d+", str(plan["published"].get("version_id") or ""))
            and re.fullmatch(r"[a-f0-9]{64}", str(plan["published"].get("semantic_sha256") or ""))),
            "A production Plan must bind the original full release.")
    require(isinstance(plan["filter_checks"], list) and len(plan["filter_checks"]) == 4,
            "All four public-filter verification cases are required.")
    for check, (name, _), leaf in zip(plan["filter_checks"], FILTERS, filter_leaves(state.units[scope.relation_id])):
        require(isinstance(check, dict) and set(check) == {"field_name", "field_id", "filter_id", "value", "witness_unit_id", "witness_mode"}
                and check["field_name"] == name and check["field_id"] == DIMENSIONS[name]
                and check["filter_id"] == leaf["unitId"] and isinstance(check["value"], str) and bool(check["value"].strip())
                and isinstance(check["witness_unit_id"], str) and check["witness_unit_id"] in targets
                and check["witness_mode"] in ("dimension_rows", "filter_option_and_totals_delta"),
                "Plan filter identity or native witness is outside the reviewed scope.")
        if check["witness_mode"] == "dimension_rows":
            require(any(x.get("fieldId") == check["field_id"] for x in state.units[check["witness_unit_id"]].get("unitDimensionList", [])),
                    "The dimension-row witness must contain the reviewed filter dimension.")
        else:
            require(check["witness_unit_id"] == scope.reference_unit_id, "The totals-delta witness must be the exact reference pivot.")
    return plan


def require_capability() -> None:
    cap = capability_by_operation(load_capability_registry(), OPERATION)
    require(cap.get("maturity") == "verified" and cap.get("write_policy") == "allowlisted"
            and cap.get("readback_coverage") == "full" and cap.get("adapter") == ADAPTER,
            "Course pivot production writes are blocked: the exact capability must be verified/allowlisted/full.")


@contextmanager
def attempt_lock(scope: CoursePivotScope, plan_hash: str, stage: str):
    root = RUNTIME_DIR / "qingcheng-course-pivot-attempts"
    root.mkdir(parents=True, exist_ok=True)
    lock = root / f"{scope.dashboard_id}.lock"
    try:
        with lock.open("x", encoding="utf-8") as handle:
            handle.write(plan_hash)
    except FileExistsError:
        raise UsageError("Another course-pivot transaction holds this dashboard lock.") from None
    try:
        claim = root / scope.dashboard_id / f"{plan_hash}-{stage}.json"
        try:
            _save(claim, {"stage": stage, "plan_sha256": plan_hash, "started_at": datetime.now(timezone.utc).isoformat()}, exclusive=True)
        except FileExistsError:
            raise UsageError("This exact Plan already attempted this phase; inspect its durable outcome before any retry.") from None
        yield
    finally:
        if lock.read_text(encoding="utf-8") == plan_hash:
            lock.unlink()


def public_filter_payload(check: dict) -> dict:
    return {"paramId": check["field_id"], "fieldId": check["field_id"], "filterUnitId": check["filter_id"],
            "filterValue": [check["value"]], "condition": "in", "orgParamType": 2, "isSelectAll": 0}


def verify_values(page: Any, plan: dict, state: LiveBoard, new_unit_id: str, *, draft: bool) -> list[dict]:
    scope = state.scope
    unit, reference = state.units[new_unit_id], state.units[scope.reference_unit_id]
    keys = shared_metric_ids(state)
    columns = {x["showName"]: x["fieldId"] for x in unit["unitMeasureList"]}
    cases = [("unfiltered", [])] + [(check["field_name"], [public_filter_payload(check)]) for check in plan["filter_checks"]]
    results, unfiltered_actual = [], None
    for label, filters in cases:
        actual = query_values(page, unit, filters, draft=draft)
        baseline = query_values(page, reference, filters, draft=draft)
        if not filters:
            unfiltered_actual = actual
        for row in [*actual["rows"], actual["totals"]]:
            check_course_arithmetic({name: row[field_id] for name, field_id in columns.items()})
        require(all(metrics_close(actual["totals"][key], baseline["totals"][key]) for key in keys),
                "The new and baseline pivots have different shared totals under the same filter.")
        row_equal = None
        if actual["dimension_ids"] == baseline["dimension_ids"]:
            def shared_rows(result):
                return {canonical_sha256([row[k] for k in result["dimension_ids"]]): [row[k] for k in keys] for row in result["rows"]}
            a_rows, b_rows = shared_rows(actual), shared_rows(baseline)
            row_equal = (a_rows.keys() == b_rows.keys()
                         and all(all(metrics_close(lv, rv) for lv, rv in zip(a_rows[rk], b_rows[rk])) for rk in a_rows))
            require(row_equal, "The new and baseline pivots disagree at the same row grain.")
        if filters:
            check = next(x for x in plan["filter_checks"] if x["field_name"] == label)
            if check["witness_mode"] == "dimension_rows":
                witness = state.units[check["witness_unit_id"]]
                observed = baseline if witness["unitId"] == reference["unitId"] else query_values(page, witness, filters, draft=draft)
                require(check["field_id"] in observed["dimension_ids"]
                        and all(str(row[check["field_id"]]) == check["value"] for row in observed["rows"]),
                        "The public filter did not constrain its independently observed dimension.")
            else:
                require(check["witness_mode"] == "filter_option_and_totals_delta" and check["witness_unit_id"] == scope.reference_unit_id,
                        "The public filter requires a reviewed reference totals-delta witness.")
                require(any(not metrics_close(actual["totals"][key], unfiltered_actual["totals"][key]) for key in keys),
                        "The public filter did not change the new pivot's six shared totals.")
        encoded = [{k: str(v) if isinstance(v, Decimal) else v for k, v in row.items()} for row in actual["rows"]]
        results.append({"case": label, "row_count": len(actual["rows"]), "rows_sha256": canonical_sha256(encoded),
                        "filter_sha256": canonical_sha256(filters), "arithmetic_verified": True,
                        "six_shared_totals_equal": True, "same_grain_rows_equal": row_equal, "filter_witness_verified": bool(filters)})
    return results


class CoursePivotTransaction:
    """A durable, single-attempt compensating transaction, including uncertain writes."""

    def __init__(self, page: Any, plan: dict, artifacts: Path, receipt_path: Path):
        self.page, self.plan, self.artifacts, self.receipt_path = page, plan, artifacts, receipt_path
        self.scope = CoursePivotScope(**plan["scope"])
        self.expected = deepcopy(plan["baseline"])
        self.receipt = {"artifact_type": RECEIPT_TYPE, "schema_version": "1.0.0", "operation": OPERATION,
                        "domain": "qingcheng", "dashboard_id": self.scope.dashboard_id, "plan_sha256": plan["plan_sha256"],
                        "ok": False, "saved_draft_verified": False, "published": False, "writes": [], "stages": [],
                        "retained_resources": [], "orphaned_resources": [], "automatic_delete_attempted": False,
                        "formula_ids": {**plan["shared_formula_ids"]}, "catalog_additions": [], "recovery": {"status": "not_needed"}}
        self.units_created: dict[str, dict] = {}
        self.applied: list[str] = []

    def persist(self) -> None:
        self.receipt["apply_receipt_sha256"] = artifact_hash(self.receipt, "apply_receipt_sha256")
        _save(self.receipt_path, self.receipt)

    def read(self, *, full: bool = False) -> LiveBoard:
        return read_board(self.page, self.scope, self.artifacts, full=full)

    def guard(self, expected: dict | None = None) -> LiveBoard:
        wanted = self.expected if expected is None else expected
        first = self.read()
        current = self.read()
        require(first.body() == current.body() == wanted, "Live state drift / third state; zero further writes are permitted.")
        for uid, detail in self.units_created.items():
            actual = fetch_edit_unit_detail(self.page, uid, self.scope.dashboard_id, "draft")
            require(clean_unit(actual) == clean_unit(detail), "A retained new pivot drifted / third state.")
        return current

    def stage(self, name: str, expected: dict, action) -> None:
        self.guard()
        before = deepcopy(self.expected)
        self.receipt["stages"].append({"stage": name, "status": "attempted", "before_sha256": canonical_sha256(before),
                                      "expected_after_sha256": canonical_sha256(expected)})
        self.persist()
        error = None
        try:
            action()
        except Exception as exc:
            error = exc
        try:
            actual = self.read().body()
        except Exception:
            self.receipt["recovery"] = {"status": "blocked_uncertain_readback", "stage": name}
            self.persist()
            raise
        if actual == expected:
            self.expected = expected
            self.applied.append(name)
            self.receipt["stages"][-1]["status"] = "observed_after"
        elif actual == before:
            self.receipt["stages"][-1]["status"] = "observed_before"
        else:
            self.receipt["recovery"] = {"status": "blocked_third_state", "stage": name}
            self.persist()
            raise UsageError("Write readback reached a third state; compensation must stop.")
        self.persist()
        if error is not None:
            raise error
        require(actual == expected, "The attempted write did not reach its exact target.")

    def ensure_formula(self, name: str) -> str:
        before = self.guard()
        definition = formula_definition(name, self.scope.subject_id)
        current = formula_by_name(before, name)
        if current:
            assert_formula(current, definition, current["columnKey"])
            self.receipt["retained_resources"].append({"type": "formula", "id": current["columnKey"], "name": name, "status": "reused"})
            return current["columnKey"]
        resource = {"type": "formula", "id": None, "name": name, "subject_id": self.scope.subject_id, "status": "outcome_unknown"}
        self.receipt["retained_resources"].append(resource)
        self.persist()
        error = None
        try:
            _write_formula(self.page, definition, self.receipt["writes"])
        except Exception as exc:
            error = exc
        after = self.read()
        added = formula_by_name(after, name)
        if added is None:
            require(after.body() == self.expected, "Formula creation left an unrecognized third state.")
            if error:
                raise error
            raise UsageError("The new formula did not appear in the subject field tree.")
        field_id = added["columnKey"]
        resource.update(id=field_id, status="created")
        self.persist()  # Record the actual ID even if its definition is unexpected.
        assert_formula(added, definition, field_id)
        added_rows = [x for x in after.catalogs[self.scope.subject_id] if x["key"] == field_id]
        require(len(added_rows) == 1 and added_rows[0].get("title") == name and added_rows[0].get("org_param_type") == 4
                and added_rows[0].get("change_param_type") == 4 and added_rows[0].get("data_type") == 1 and added_rows[0].get("is_choice") is True,
                "The newly created formula's catalog type is wrong.")
        reduced = after.body()
        reduced["formulas"].pop(field_id)
        reduced["catalogs"][str(self.scope.subject_id)] = [x for x in reduced["catalogs"][str(self.scope.subject_id)] if x["key"] != field_id]
        require(reduced == self.expected, "Unrelated state drifted during formula creation.")
        self.expected = after.body()
        self.receipt["catalog_additions"].extend(deepcopy(added_rows))
        self.receipt["formula_ids"][name] = field_id
        self.persist()
        if error:
            raise error
        return field_id

    def create_pivot(self, payload: dict) -> str:
        current = self.guard()
        resource = {"type": "u_pivot", "id": None, "name": TITLE, "status": "outcome_unknown"}
        self.receipt["retained_resources"].append(resource)
        self.persist()
        reply = _recorded_post(self.page, SAVE_UNIT_API,
                               {**payload, "dashboardId": self.scope.dashboard_id, "versionId": "draft", "clientType": 1,
                                "htmlId": current.config.get("htmlId")}, self.receipt["writes"])
        unit_id = reply.get("data")
        if isinstance(unit_id, dict):
            unit_id = unit_id.get("unitId")
        require(isinstance(unit_id, str) and re.fullmatch(r"unit_\d+", unit_id) and unit_id not in self.expected["units"],
                "config/update/unit did not return a fresh native unit ID.")
        resource.update(id=unit_id, status="created")
        self.persist()
        detail = fetch_edit_unit_detail(self.page, unit_id, self.scope.dashboard_id, "draft")
        assert_pivot(detail, payload, unit_id)
        self.units_created[unit_id] = detail
        self.guard()
        return unit_id

    def write_filters(self, detail: dict) -> None:
        config = fetch_edit_dashboard_config(self.page, self.scope.dashboard_id, "draft")
        self.receipt["writes"].append({"url_path": EDIT_PUBLIC_FILTER_UPDATE_API.removeprefix(EDIT_API_ROOT), "payload_sha256": canonical_sha256(detail),
                                       "request_sent": True})
        self.persist()
        update_public_filter_detail(self.page, self.scope.dashboard_id, config.get("htmlId"), detail)

    def recover(self) -> None:
        if self.receipt["recovery"]["status"].startswith("blocked"):
            self.receipt["orphaned_resources"] = [deepcopy(x) for x in self.receipt["retained_resources"] if x["status"] != "reused"]
            self.persist()
            return
        try:
            assert_public_baseline(self.page, self.plan, self.artifacts)
            self.guard()
            for name in ("filters", "schema", "receiving"):
                if name not in self.applied:
                    continue
                target = deepcopy(self.expected)
                if name == "filters":
                    target["units"][self.scope.relation_id] = deepcopy(self.plan["baseline"]["units"][self.scope.relation_id])
                    action = lambda: self.write_filters(target["units"][self.scope.relation_id])
                elif name == "schema":
                    target["schema"] = deepcopy(self.plan["baseline"]["schema"])
                    target["units"].pop(self.receipt["new_unit_id"])
                    action = lambda: _write_dashboard_schema(self.page, self.scope.dashboard_id, self.scope.dashboard_name,
                                                             target["schema"], self.receipt["writes"], canonical_sha256(self.expected["schema"]))
                else:
                    target["formulas"][self.plan["receiving_before"]["columnKey"]] = deepcopy(self.plan["receiving_before"])
                    action = lambda: _write_formula(self.page, self.plan["receiving_before"], self.receipt["writes"])
                self.stage("restore_" + name, target, action)
            restored = self.read(full=True)
            protected = restored.body()
            for row in self.receipt["catalog_additions"]:
                protected["formulas"].pop(row["key"])
                protected["catalogs"][str(self.scope.subject_id)] = [x for x in protected["catalogs"][str(self.scope.subject_id)] if x["key"] != row["key"]]
            require(protected == self.plan["baseline"], "The protected original units, layout, filters or formulas did not return to baseline.")
            assert_public_baseline(self.page, self.plan, self.artifacts)
            self.receipt["recovery"] = {"status": "restored", "baseline_sha256": canonical_sha256(self.plan["baseline"]),
                                        "restored_protected_sha256": canonical_sha256(protected),
                                        "restored_profile_sha256": restored.profile["profile_sha256"],
                                        "existing_units_sha256": canonical_sha256(protected["units"]),
                                        "retained_catalog_additions": len(self.receipt["catalog_additions"])}
        except Exception as exc:
            self.receipt["recovery"] = {"status": "blocked_third_state_or_readback_failure", "error_type": type(exc).__name__}
        finally:
            self.receipt["orphaned_resources"] = [deepcopy(x) for x in self.receipt["retained_resources"] if x["status"] != "reused"]
            self.persist()

    def run(self, *, sandbox_restore: bool = False) -> dict:
        backup = self.artifacts / f"{self.plan['plan_sha256']}-course-pivot-backup.json"
        _save(backup, {"plan": self.plan, "baseline": self.plan["baseline"]}, exclusive=True)
        self.receipt["backup_sha256"] = canonical_sha256(_read(backup))
        self.persist()
        try:
            assert_public_baseline(self.page, self.plan, self.artifacts)
            target = deepcopy(self.expected)
            target["formulas"][self.plan["receiving_after"]["columnKey"]] = deepcopy(self.plan["receiving_after"])
            self.stage("receiving", target, lambda: _write_formula(self.page, self.plan["receiving_after"], self.receipt["writes"]))
            for name in NEW_FORMULAS:
                self.receipt["formula_ids"][name] = self.ensure_formula(name)
            payload = build_pivot(self.expected["units"][self.scope.reference_unit_id], self.scope, self.receipt["formula_ids"])
            unit_id = self.create_pivot(payload)
            self.receipt["new_unit_id"] = unit_id
            target = deepcopy(self.expected)
            target["schema"] = append_schema(target["schema"], self.plan["reference_node_id"], self.plan["node_id"], unit_id, self.plan["layout"])
            target["units"][unit_id] = clean_unit(self.units_created[unit_id])
            self.stage("schema", target, lambda: _write_dashboard_schema(
                self.page, self.scope.dashboard_id, self.scope.dashboard_name, target["schema"], self.receipt["writes"],
                canonical_sha256(self.expected["schema"])))
            target = deepcopy(self.expected)
            target["units"][self.scope.relation_id] = append_filter_targets(
                target["units"][self.scope.relation_id], self.scope, self.plan["targets"], unit_id)
            self.stage("filters", target, lambda: self.write_filters(target["units"][self.scope.relation_id]))
            final = self.read(full=True)
            require(final.body() == self.expected, "Full post-write profile differs from the exact transaction target.")
            assert_pivot(final.units[unit_id], payload, unit_id)
            assert_formula(final.formulas[self.plan["receiving_after"]["columnKey"]], self.plan["receiving_after"], self.plan["receiving_after"]["columnKey"])
            validate_filters(final.units[self.scope.relation_id], self.scope, [*self.plan["targets"], unit_id])
            self.receipt["value_checks"] = verify_values(self.page, self.plan, final, unit_id, draft=True)
            self.guard()
            assert_public_baseline(self.page, self.plan, self.artifacts)
            self.receipt.update(ok=True, saved_draft_verified=True, post_state=self.expected,
                                post_state_sha256=canonical_sha256(self.expected), post_semantic_sha256=canonical_sha256(semantic(final)),
                                post_profile_sha256=final.profile["profile_sha256"])
            if sandbox_restore:
                wrong = deepcopy(self.expected)
                wrong["schema"]["deliberately_stale_reviewed_baseline"] = True
                try:
                    self.guard(wrong)
                except UsageError:
                    self.receipt["drift_probe"] = {"kind": "live_read_vs_stale_in_memory_baseline", "rejected": True, "write_calls": 0}
                else:
                    raise UsageError("The sandbox stale-baseline drift guard did not reject.")
                self.recover()
                require(self.receipt["recovery"]["status"] == "restored", "Sandbox restoration was not proven.")
                self.receipt["saved_draft_verified"] = False
                self.receipt["sandbox_verified_and_restored"] = True
        except Exception as exc:
            self.receipt.update(ok=False, saved_draft_verified=False, error_type=type(exc).__name__)
            self.recover()
        self.receipt["manual_cleanup_required"] = bool(self.receipt["orphaned_resources"])
        self.persist()
        return self.receipt


def checked_apply_receipt(path: Path, expected: str, plan: dict) -> dict:
    receipt = _read(path)
    require(receipt.get("artifact_type") == RECEIPT_TYPE and receipt.get("operation") == OPERATION
            and receipt.get("domain") == "qingcheng" and receipt.get("dashboard_id") == BOARD
            and receipt.get("ok") is True and receipt.get("saved_draft_verified") is True
            and receipt.get("published") is False and not receipt.get("sandbox_verified_and_restored")
            and receipt.get("automatic_delete_attempted") is False and receipt.get("plan_sha256") == plan["plan_sha256"]
            and artifact_hash(receipt, "apply_receipt_sha256") == expected == receipt.get("apply_receipt_sha256")
            and canonical_sha256(receipt.get("post_state")) == receipt.get("post_state_sha256"),
            "Publish requires the exact independently reviewed successful production Apply receipt.")
    validate_applied_body(plan, receipt)
    return receipt


def validate_applied_body(plan: dict, receipt: dict) -> None:
    """Prove the receipt's projected draft is exactly the six permitted changes."""
    scope = CoursePivotScope(**plan["scope"])
    after = deepcopy(receipt["post_state"])
    baseline = deepcopy(plan["baseline"])
    ids = receipt["formula_ids"]
    require(all(ids.get(name) == field_id for name, field_id in plan["shared_formula_ids"].items()),
            "Shared formula identities changed in the Apply receipt.")
    expected_new = {name: formula_definition(name, scope.subject_id) for name in NEW_FORMULAS}
    additions = {x["key"]: x for x in receipt["catalog_additions"]}
    require(len(additions) == len(receipt["catalog_additions"]), "Duplicate formula catalog additions.")
    for name, definition in expected_new.items():
        field_id = checked_id(ids[name])
        assert_formula(after["formulas"].get(field_id) or {}, definition, field_id)
        reusable = plan["reusable_formula_ids"][name]
        if reusable:
            require(field_id == reusable and field_id not in additions, "A reused formula was replaced.")
        else:
            require(field_id in additions and additions[field_id].get("title") == name, "A new formula catalog entry is missing.")
            after["formulas"].pop(field_id)
            after["catalogs"][str(scope.subject_id)] = [x for x in after["catalogs"][str(scope.subject_id)] if x["key"] != field_id]
    require(set(additions) == {ids[name] for name in NEW_FORMULAS if not plan["reusable_formula_ids"][name]},
            "The receipt contains unrelated catalog changes.")
    key = plan["receiving_after"]["columnKey"]
    assert_formula(after["formulas"].get(key) or {}, plan["receiving_after"], key)
    after["formulas"][key] = deepcopy(plan["receiving_before"])
    unit_id = receipt["new_unit_id"]
    expected_pivot = build_pivot(baseline["units"][scope.reference_unit_id], scope, ids)
    assert_pivot(after["units"].get(unit_id) or {}, expected_pivot, unit_id)
    after["units"].pop(unit_id)
    require(after["schema"] == append_schema(baseline["schema"], plan["reference_node_id"], plan["node_id"], unit_id, plan["layout"]),
            "The Apply receipt contains an unrelated canvas change.")
    after["schema"] = deepcopy(baseline["schema"])
    require(after["units"][scope.relation_id] == append_filter_targets(
        baseline["units"][scope.relation_id], scope, plan["targets"], unit_id), "The Apply receipt contains an unrelated public-filter change.")
    after["units"][scope.relation_id] = deepcopy(baseline["units"][scope.relation_id])
    require(after == baseline, "The Apply receipt's protected baseline differs outside the allowed transaction.")
    checks = receipt.get("value_checks") or []
    require([x.get("case") for x in checks] == ["unfiltered", *(x[0] for x in FILTERS)]
            and all(x.get("arithmetic_verified") is True and x.get("six_shared_totals_equal") is True for x in checks)
            and all(x.get("filter_witness_verified") is True for x in checks[1:]), "The Apply receipt lacks complete native value/filter verification.")


def publish_once(page: Any, plan: dict, applied: dict, description: str, artifacts: Path, receipt_path: Path) -> dict:
    scope = CoursePivotScope(**plan["scope"])
    receipt = {"artifact_type": "QingchengOpsCoursePivotPublishReceipt", "schema_version": "1.0.0", "operation": OPERATION,
               "plan_sha256": plan["plan_sha256"], "apply_receipt_sha256": applied["apply_receipt_sha256"],
               "dashboard_id": scope.dashboard_id, "ok": False, "fully_verified": False, "publish_submitted": False}
    def save():
        receipt["publish_receipt_sha256"] = artifact_hash(receipt, "publish_receipt_sha256")
        _save(receipt_path, receipt)
    try:
        validate_applied_body(plan, applied)
        assert_public_baseline(page, plan, artifacts)
        first = read_board(page, scope, artifacts, full=True)
        confirmed = read_board(page, scope, artifacts, full=True)
        require(first.body() == confirmed.body() == applied["post_state"]
                and first.profile["profile_sha256"] == confirmed.profile["profile_sha256"] == applied["post_profile_sha256"]
                and canonical_sha256(semantic(confirmed)) == applied["post_semantic_sha256"], "The verified draft drifted before Publish.")
        html_id = extract_loaded_html_id(page.url)
        require(isinstance(html_id, str) and re.fullmatch(r"html_\d+", html_id), "Publish must pin the editor-loaded htmlId.")
        body_hash = canonical_sha256(build_publish_payload(first.config, description, html_id))
        require(canonical_sha256(build_publish_payload(confirmed.config, description, html_id)) == body_hash,
                "The publish payload drifted between immediate readbacks.")
        assert_public_baseline(page, plan, artifacts)
        receipt.update(publish_submitted=True, publish_payload_sha256=body_hash)
        save()  # Persist before the only publish request, including uncertain outcomes.
        response = publish_dashboard(page, confirmed.config, description, html_id)
        require(response.get("publish_status") in (None, "success") and response.get("publish_error_code") in (None, 0),
                "Publish returned an error; no automatic retry is allowed.")
        receipt["response"] = response
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            current = active_version(page, scope)
            if current["versionId"] != plan["published"]["version_id"]:
                require(current.get("versionDescription") == description, "Another publication took the active version.")
                observed = read_published(page, scope, artifacts)
                require(observed is not None and observed[0] == current
                        and canonical_sha256(semantic(observed[1])) == applied["post_semantic_sha256"],
                        "The new full-release version lacks the exact applied semantics.")
                online = observed[1]
                receiving = formula_by_name(online, "接量人力")
                require(receiving is not None and receiving["formula"] == NEW_RECEIVING
                        and receiving["dependencyIndicators"] == dependencies(("receiving_advisor_period_key",), 2),
                        "Published receiving formula readback failed.")
                for name in NEW_FORMULAS:
                    item = formula_by_name(online, name)
                    require(item is not None, "A new published formula is missing.")
                    assert_formula(item, formula_definition(name, model_subject(online)), item["columnKey"])
                online_scope = replace(scope, subject_id=model_subject(online))
                validate_filters(online.units[scope.relation_id], online_scope, [*plan["targets"], applied["new_unit_id"]])
                ids = {name: formula_by_name(online, name)["columnKey"] for name in (*NEW_FORMULAS, "人效", "退费率", "综合单效")}
                # Production identity validation applies to draft only; the native
                # published subject is a distinct platform-owned version clone.
                expected_unit = build_pivot(applied["post_state"]["units"][scope.reference_unit_id], scope, applied["formula_ids"])
                expected_unit["dashboardModel"]["subjectId"] = model_subject(online)
                for field, (name, _, _, _) in zip(expected_unit["unitMeasureList"], COLUMNS):
                    if name in ids:
                        field["fieldId"] = ids[name]
                assert_pivot(online.units[applied["new_unit_id"]], expected_unit, applied["new_unit_id"])
                receipt["value_checks"] = verify_values(page, plan, online, applied["new_unit_id"], draft=False)
                require(active_version(page, scope) == current, "The active version changed during online value verification.")
                receipt.update(ok=True, fully_verified=True, published_version=current["versionId"],
                               published_semantic_sha256=canonical_sha256(semantic(online)),
                               published_formula_sha256=canonical_sha256(online.formulas))
                break
            page.wait_for_timeout(1000)
        require(receipt["fully_verified"], "Publish was submitted but the new full release could not be verified.")
    except Exception as exc:
        receipt["error_type"] = type(exc).__name__
    save()
    return receipt


def sandbox_evidence(plan: dict, receipt: dict, bootstrap: list[dict] | None = None) -> dict:
    """Explicit allowlist: never serialize runtime configs, cells, selectors or errors."""
    evidence = {"artifact_type": "QingchengOpsCoursePivotSandboxEvidence", "schema_version": "1.0.0", "operation": OPERATION,
                "domain": "qingcheng", "sandbox_dashboard_id": plan["scope"]["dashboard_id"],
                "plan_sha256": plan["plan_sha256"], "apply_receipt_sha256": receipt["apply_receipt_sha256"],
                "ok": receipt.get("ok") is True and receipt.get("sandbox_verified_and_restored") is True,
                "native_write_exercised": bool(receipt.get("writes")), "published": False,
                "automatic_delete_attempted": False, "registry_promoted": False,
                "baseline_sha256": canonical_sha256(plan["baseline"]), "post_state_sha256": receipt.get("post_state_sha256"),
                "post_profile_sha256": receipt.get("post_profile_sha256"), "recovery": receipt.get("recovery"),
                "drift_probe": receipt.get("drift_probe"), "value_checks": receipt.get("value_checks", []),
                "retained_resources": receipt.get("retained_resources", []), "orphaned_resources": receipt.get("orphaned_resources", []),
                "bootstrap_retained_resources": bootstrap or [],
                "observations": [{k: row[k] for k in ("method", "host", "url_path", "payload_bytes", "request_key_paths", "payload_sha256", "response_status") if k in row}
                                 for row in receipt.get("writes", [])],
                "maturity": "unverified", "write_policy": "blocked"}
    evidence["evidence_sha256"] = artifact_hash(evidence, "evidence_sha256")
    return evidence


def preflight(args: Any) -> tuple[dict | None, dict | None]:
    require(args.domain == "qingcheng", "This command requires --domain qingcheng.")
    mode = args.course_mode
    if mode in ("apply", "publish"):
        require_capability()  # Before files, credentials, Playwright or any remote call.
        plan = checked_plan(args.plan, args.plan_sha256)
        if mode == "apply":
            require(args.confirm_production_write, "Apply requires --confirm-production-write.")
            return plan, None
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        require(cap.get("write_policy") == "separate_confirmation" and args.confirm_publish
                and args.version_description.strip(), "Publish needs independent --confirm-publish and a version description.")
        return plan, checked_apply_receipt(args.apply_receipt, args.apply_receipt_sha256, plan)
    if mode == "verify":
        require(args.confirm_sandbox_write, "Verification requires --confirm-sandbox-write.")
        direct = bool(args.sandbox_dashboard_id or args.expected_dashboard_name)
        bootstrap = bool(args.bootstrap_in_folder_id or args.bootstrap_dashboard_name)
        require(direct != bootstrap, "Choose either an existing sandbox or folder bootstrap, never both.")
        if direct:
            require(isinstance(args.sandbox_dashboard_id, str) and re.fullmatch(r"dashboard_\d+", args.sandbox_dashboard_id)
                    and args.sandbox_dashboard_id != BOARD and sandbox_name(args.expected_dashboard_name), "An exact explicitly named sandbox is required.")
        else:
            require(args.bootstrap_in_folder_id in ALLOWED_BOOTSTRAP_FOLDERS and sandbox_name(args.bootstrap_dashboard_name) and args.headed,
                    "Bootstrap requires an allowlisted Qingcheng folder, a unique sandbox name and --headed.")
    return None, None


def cmd_qingcheng_course_pivot(args: Any) -> int:
    plan, applied = preflight(args)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    output_dir = safe_artifact_dir(args.output.parent)
    require(args.state_path.is_file() and not args.output.exists(), "An isolated owner session and a new output path are required.")
    artifacts.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.course_mode != "verify":
        _core_api()
        from text2sql_core.dashboard_domains import validate_dashboard_domain_registration
        resolved, problems = validate_dashboard_domain_registration(BOARD, "qingcheng")
        require(resolved.get("status") == "registered" and not problems, "The production dashboard domain registration is invalid.")
    with import_playwright()() as playwright:
        browser, context = launch_context(playwright, args.state_path, args.headed, args.browser_channel, None)
        try:
            page = context.new_page()
            username, password = query_credentials(args.env_file)
            require(username == OWNER, "The configured identity differs from the hard-bound owner.")
            DataCenterClient(page, args.state_path).ensure_authenticated(username, password)
            verify_query_identity(page, OWNER)
            args.username, args.password, args.wait_ms = username, password, 1500
            bootstrap_resources = []
            if args.course_mode == "verify":
                if args.bootstrap_in_folder_id:
                    from .qingcheng_course_pivot_bootstrap import bootstrap_sandbox
                    scope, bootstrap_resources = bootstrap_sandbox(page, args, artifacts)
                else:
                    open_edit_page(page, args, context, build_edit_url(args.sandbox_dashboard_id))
                    config = fetch_edit_dashboard_config(page, args.sandbox_dashboard_id, "draft")
                    require(config.get("dashboardName") == args.expected_dashboard_name and sandbox_name(config.get("dashboardName")),
                            "The realtime sandbox name differs from the explicitly confirmed name.")
                    schema = parse_dashboard_html(config)
                    components = extract_component_units(schema)
                    pivots = [x for x in components if x.get("component_type") == "u_pivot"]
                    relations = [x for x in components if str(x.get("unit_id")).startswith("public_filter_relation_")]
                    require(len(pivots) == len(relations) == 1, "Use a clean sandbox with one baseline pivot and one four-leaf filter group.")
                    detail = fetch_edit_unit_detail(page, pivots[0]["unit_id"], args.sandbox_dashboard_id, "draft")
                    scope = CoursePivotScope(args.sandbox_dashboard_id, args.expected_dashboard_name, relations[0]["unit_id"],
                                             pivots[0]["unit_id"], detail["dashboardModel"]["subjectId"], sandbox=True)
                scope.validate()
                # Read the production board to prove sandbox subject isolation.
                production = read_board(page, CoursePivotScope(), artifacts)
                require(scope.subject_id not in production.catalogs, "Sandbox subject is shared with the production board.")
                plan, _ = build_plan(page, scope, artifacts)
                _save(artifacts / f"{plan['plan_sha256']}-sandbox-plan.json", plan, exclusive=True)
                runtime_receipt = artifacts / f"{plan['plan_sha256']}-sandbox-transaction.json"
                with attempt_lock(scope, plan["plan_sha256"], "sandbox"):
                    fresh, _ = build_plan(page, scope, artifacts)
                    require(fresh == plan, "The sandbox drifted before its transaction.")
                    transaction = CoursePivotTransaction(page, plan, artifacts, runtime_receipt)
                    receipt = transaction.run(sandbox_restore=True)
                require(read_board(page, CoursePivotScope(), artifacts).body() == production.body(), "Production changed during the sandbox exercise.")
                result = sandbox_evidence(plan, receipt, bootstrap_resources)
            else:
                scope = CoursePivotScope()
                open_edit_page(page, args, context, build_edit_url(scope.dashboard_id))
                if args.course_mode == "plan":
                    result, _ = build_plan(page, scope, artifacts)
                else:
                    with attempt_lock(scope, plan["plan_sha256"], args.course_mode):
                        if args.course_mode == "apply":
                            fresh, _ = build_plan(page, scope, artifacts)
                            require(fresh == plan, "The complete realtime Plan drifted; no write was attempted.")
                            result = CoursePivotTransaction(page, plan, artifacts, args.output).run()
                        else:
                            result = publish_once(page, plan, applied, args.version_description.strip(), artifacts, args.output)
            _save(args.output, result)
            print(json.dumps({"ok": result.get("ok", True), "artifact_type": result["artifact_type"],
                              "plan_sha256": result.get("plan_sha256"), "output": str(args.output),
                              "write_calls": 0 if args.course_mode == "plan" else len(result.get("writes", result.get("observations", [])))}, ensure_ascii=True))
            return 0 if result.get("ok", True) else 1
        finally:
            context.close()
            browser.close()
