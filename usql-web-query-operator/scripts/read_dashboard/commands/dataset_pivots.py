"""Create a bounded group of row pivots on a newly extracted SQL dataset.

Only allocate units in this attempt. An existing unit is never a write target.
"""
from __future__ import annotations

import copy
import json
import re
import time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity
from usql_web_query.data_center import DataCenterClient, select_dataset_for_replacement
from usql_web_query.data_center_creation import load_creation_plan
from usql_web_query.data_center_replacement import sql_sha256
from usql_web_query.data_center_schedule import parameter_values

from ..common import write_json
from ..dashboard_change import _core_api
from ..dashboard_write_adapters import (
    UPDATE_UNIT_API, _formula_item, _recorded_post, _write_dashboard_schema, _write_formula,
    _write_unit_detail, canonical_sha256 as sha, find_component_node,
)
from ..edit_profile import (
    EDIT_API_ROOT, build_edit_url, fetch_dataset_fields, fetch_edit_unit_detail, open_edit_page,
)
from ..pivot_rebind import FIELD_LIST_GROUPS
from ..profile import (
    default_unit_value_payload, fetch_dashboard_config, parse_dashboard_html, post_json,
)
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .append_pivot_draft import (
    _draft, _field_catalog, _fresh_field, _layout_at_bottom, _need, _read_profile, _snapshot_units,
    _unit_config, _unit_for_model, _units_sha256,
)
from .rebind_pivot_fields_sandbox import _formula_manifest_projection

OP = "append_new_dataset_pivots_to_draft"
PLAN = "NewDatasetPivotAppendPlan"
CUSTOM = "customized_"


def registry_hash():
    return draft_registry_hash(
        OP, cmd_dataset_pivots, creates_resources=True,
        endpoints=("config/save/dashboardHtml", "config/update/unit", "model/customized/column/saveAndUpdate",
                   "model/selected"),
        prerequisites=("create_pivot_component", "create_formula", "append_same_model_pivot_to_draft",
                       "sync_existing_pivot_fields_from_same_model_source"),
    )


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_selection(s, domain):
    keys = {"source_id", "source_name", "target_id", "target_name", "container_id", "pivots",
            "source_dataset_id", "source_sql_sha256", "period", "expected_leads", "lead_field", "period_field"}
    _need(isinstance(s, dict) and set(s) == keys and domain == "qingcheng",
          "Invalid dataset append selection.")
    _need(s["source_id"] != s["target_id"] and re.fullmatch(r"node_\w+", s["container_id"]),
          "Choose distinct dashboards and an exact target grid.")
    for did in (s["source_id"], s["target_id"]):
        reg, diag = _core_api().validate_dashboard_domain_registration(did, domain)
        _need(re.fullmatch(r"dashboard_\d+", did) and reg.get("status") == "registered" and not diag,
              "Unregistered dashboard or domain mismatch.")
    items = s["pivots"]
    _need(isinstance(items, list) and 1 <= len(items) <= 3, "Choose one to three pivots.")
    for item in items:
        _need(set(item) == {"unit", "name", "title"} and re.fullmatch(r"unit_\d+", item["unit"])
              and re.fullmatch(r"[^<>\x00-\x1f]{1,60}", item["title"]) and item["title"].strip(),
              "Invalid source unit or title.")
    for key in ("title", "unit"):
        _need(len({p[key] for p in items}) == len(items), "Duplicate selection.")
    _need(type(s["expected_leads"]) is int and s["expected_leads"] > 0 and s["period"]
          and re.fullmatch(r"menu_set_\d+", s["source_dataset_id"])
          and re.fullmatch(r"[0-9a-f]{64}", s["source_sql_sha256"]), "Missing reference checks.")


def datasets(page, args, s):
    creation = load_creation_plan(args.creation_plan)
    receipt = read(args.creation_receipt)
    wf = receipt["workflow"]
    created = wf["created_dataset"]
    run = wf["latest_run"]
    _need(creation.domain == args.domain and creation.sql_sha256 == receipt["sql_sha256"] and creation.status == "ready"
          and receipt["plan_sha256"] == creation.plan_sha256 and receipt["fully_verified"] is True
          and receipt["ok"] is True and wf["fully_verified"] is True and run["status"] == "SUCCESS"
          and created["id"] not in creation.baseline_dataset_ids
          and created["id"] != s["source_dataset_id"], "A matching successful creation and extraction are required.")
    client = DataCenterClient(page, args.state_path)
    menu = client.discover_datasets()
    def fetch(did, expected):
        ds = select_dataset_for_replacement(menu, domain=creation.domain, dataset_id=did)
        live = client.fetch_dataset_sql(ds)
        _need(sql_sha256(live.execute_sql) == expected and ds.parent_id == creation.folder["id"]
              and live.data_source_id == creation.data_source["id"], "Saved dataset identity or SQL changed.")
        return ds, live, parameter_values(live.detail_payload)
    src, _, src_fields = fetch(s["source_dataset_id"], s["source_sql_sha256"])
    dst, live, dst_fields = fetch(created["id"], creation.sql_sha256)
    _need(created["owner"] == dst.owner and dst.owner, "Missing dataset owner.")
    verify_query_identity(page, dst.owner)
    schedule = live.detail_payload["schedule"]
    _need(dst.name == created["name"] == creation.dataset_name and dst.file_value == created["fileValue"]
          and dst.subject_id == created["subjectId"] and dst.file_value != src.file_value
          and dst.subject_id != src.subject_id and schedule["taskStatus"] is True
          and schedule["isExpire"] is False and schedule["taskId"] == wf["schedule_task_id"]
          and any(str(row.id) == str(run["id"]) and row.status == "SUCCESS"
                  for row in client.fetch_schedule_runs(schedule["taskId"], page_size=50)),
          "The new dataset does not match its successful run.")
    info = dict(owner=dst.owner, model=int(dst.file_value), subject=int(dst.subject_id), name=dst.name, dataset_id=dst.id,
                source_model=int(src.file_value), source_name=src.name, sql_sha256=creation.sql_sha256,
                receipt_sha256=sha(receipt), creation_sha256=creation.plan_sha256,
                fields_sha256=sha([src_fields, dst_fields]), run_id=str(run["id"]))
    return info, src_fields, dst_fields


def physical_map(src_fields, dst_fields, catalog):
    def index(rows):
        pairs = {r["fieldName"]: r for r in rows}
        ids = {str(r["paramId"]) for r in rows}
        _need(len(rows) == len(pairs) == len(ids) and rows and all(x.isdigit() for x in ids),
              "Ambiguous physical field identity.")
        return pairs
    left, right = index(src_fields), index(dst_fields)
    _need(left.keys() == right.keys(), "The SQL outputs have different column names.")
    mapping = {}
    for name, src in left.items():
        target = right[name]
        key, dest = str(src["paramId"]), str(target["paramId"])
        _need(key in catalog and catalog[key]["title"] == name
              and src["orgParamType"] == target["orgParamType"] == catalog[key]["org_param_type"]
              and src["fieldType"] == target["fieldType"] in ("NUM", "TEXT")
              and key != dest, "Incompatible field: " + name)
        mapping[key] = dest
    _need(not set(mapping).intersection(mapping.values()), "The datasets share physical identities.")
    return mapping


def formula_spec(item, subject, catalog, mapping):
    f = _formula_manifest_projection(item)
    expr = f["formula"]
    tokens = re.findall(r"\$\{([a-zA-Z_]\w*)\}", expr)
    simple = re.sub(r"\s+", "", expr).lower()
    ratio = r"sum\(\$\{\w+\}\)/sum\(\$\{\w+\}\)"
    _need(item.get("subjectId") == subject and item["indicatorType"] == "CUSTOMIZED_MEASURE"
          and not f["globalFilterSpecialConfig"] and re.fullmatch(f"(?:{ratio}|ifnull\\({ratio},0\\))", simple),
          "Only local sum ratios with optional ifnull are supported.")
    f = copy.deepcopy(f)
    dependencies = f["dependencyIndicators"]
    _need(len(dependencies) == len(tokens) == 2, "Unexpected ratio dependencies.")
    for name, dep in zip(tokens, dependencies):
        old = str(dep["paramId"])
        _need(old in mapping and catalog[old]["title"] == name and dep["orgParamType"] == 1
              and not dep.get("needBoundaryValue"), "Formula order or physical dependency differs.")
        dep["paramId"] = mapping[old]
    f["columnKey"] = None
    return f


def mapped_field(field, mapping):
    old = str(field["fieldId"])
    _need(old in mapping, "Unmapped field: " + old)
    new = _fresh_field(field, mapping[old])
    for op in new["format"].get("definition") or []:
        _need(op.get("label") == "sum" and len(op["functionParams"]) == 1
              and str(op["functionParams"][0]["label"]) == old, "Unsupported physical aggregation.")
        op["functionParams"][0]["label"] = mapping[old]
    new.pop("filterUnitId", None)
    for key in ("preFilterTaskId", "preFilterValueList"):
        new["format"].pop(key, None)
    return new


def local_controls(unit, public, catalog, s):
    existing = {x["fieldId"]: copy.deepcopy(x) for x in unit["unitFilterList"]}
    _need(len(existing) == len(unit["unitFilterList"]), "Duplicate local filters.")
    for x in existing.values():
        fmt = x["format"]
        _need(fmt.get("isDisplayFilter") == 1 and fmt.get("condition") == "in" and not fmt.get("filterValue")
              and not fmt.get("defaultFilterValue") and not fmt.get("dynamicsFilter"), "Unexpected local filter.")
    controls = []
    for item in public:
        if unit["unitId"] not in item["config"]["target_unit_ids"]:
            continue
        key = item["field_id"]
        latest = item["field_name"] == s["period_field"]
        _need(catalog[key]["title"] == item["field_name"] and item["operator"] == "in"
              and catalog[key]["org_param_type"] == 2 and item["dynamic_default"] is latest
              and (item["dynamics_filter_value"] == "1" and item["values"] == [s["period"]]
                   if latest else not item["values"]), "Unsupported source public filter or default.")
        if key in existing:
            _need(not latest, "Period filter collision.")
            continue
        fmt = dict(dataType=2, definition=[], isDisplayFilter=1, displayFilterName=item["title"],
                   multipleFilter=1, condition="in", filterValue=[], isAggregation=False,
                   changeParamType=2, orgParamType=2, isSelectAll=0 if latest else 1, isShowName=1,
                   defaultFilterValue=[], filterType=["detailFilter"], dynamicsFilter=latest)
        field = dict(fieldId=key, fieldType=2, showName=item["field_name"], frontRender=1, format=fmt)
        if latest:
            field["sortValue"] = "desc"
            fmt["dynamicsFilterValue"] = "1"
        controls.append(field)
    controls += list(existing.values())
    for field in controls:
        label = {"channel_map_1": "一级渠道", "channel_map_2": "二级渠道"}.get(field["showName"])
        if label:
            field["format"]["displayFilterName"] = label
    _need(controls and len(controls) <= 10 and controls[0]["format"].get("dynamicsFilter")
          and len({f["fieldId"] for f in controls}) == len(controls), "One latest period control must lead.")
    return controls


def inspect(page, args, s, artifacts, registry):
    info, src_fields, dst_fields = datasets(page, args, s)
    did = s["target_id"]
    target = _draft(page, did, s["target_name"], require_edit=True)
    _need(info["owner"] in target["ownerList"], "The operator must own both the destination and the new dataset.")
    source = _draft(page, s["source_id"], s["source_name"])
    before = parse_dashboard_html(target)
    origin = parse_dashboard_html(source)
    published = parse_dashboard_html(fetch_dashboard_config(page, did))
    _need(origin == parse_dashboard_html(fetch_dashboard_config(page, s["source_id"])),
          "Source draft differs from the published layout.")
    rich, src = _read_profile(page, s["source_id"], args.domain, artifacts)
    _, dst = _read_profile(page, did, args.domain, artifacts)
    originals = _snapshot_units(page, before, did)
    _need(originals and all(str(u.get("modelId")) != str(info["model"]) for u in originals.values()),
          "Destination must be an existing draft without this model.")
    _need(not set(p["title"] for p in s["pivots"]).intersection(u["unitName"] for u in originals.values()),
          "A requested title already exists.")
    parts, formulas, seen = [], {}, []
    subject = None
    for index, p in enumerate(s["pivots"]):
        unit, node = _unit_for_model(page, origin, s["source_id"], p["unit"])
        model = unit["dashboardModel"]
        subject = subject or model["subjectId"]
        _need(unit["modelId"] == info["source_model"] and unit["modelName"] == info["source_name"]
              and model["subjectId"] == subject and unit["unitName"] == p["name"]
              and not unit["unitColumnDimensionList"] and not unit["unitAideMeasureList"]
              and unit["format"]["isTotal"] == 1 and unit["unitDimensionList"],
              "Unexpected source pivot or dataset.")
        catalog = _field_catalog(rich, model)
        mapping = physical_map(src_fields, dst_fields, catalog)
        controls = local_controls(unit, src["public_filters"], catalog, s)
        _need(all(f["fieldId"] in mapping for f in controls + unit["unitDimensionList"]),
              "Only physical dimensions are supported.")
        measures = unit["unitMeasureList"]
        _need(1 <= len(measures) <= 50 and measures[0]["fieldId"] in mapping
              and catalog[measures[0]["fieldId"]]["title"] == s["lead_field"]
              and unit["format"]["fieldMeasureNameSortList"] == [f["showName"] for f in measures],
              "Check the ordered visible measures and count field.")
        for field in measures:
            key = field["fieldId"]
            if key.startswith(CUSTOM):
                if key not in formulas:
                    item = _formula_item(page, key)
                    _need(item.get("columnKey") == key and item["columnName"] == catalog[key]["title"],
                          "Source formula identity mismatch.")
                    formulas[key] = formula_spec(item, subject, catalog, mapping)
            else:
                mapped_field(field, mapping)
        # Use a full-width grid slot, independent of source tab coordinates.
        grid = find_component_node(before, s["container_id"])
        width = max(slot["w"] for slot in grid["props"]["layout"])
        new_id = "node_" + sha([did, info["dataset_id"], unit["unitId"]])[:16]
        slot = _layout_at_bottom(before, {"x": 0, "y": 0, "w": width, "h": 50 if unit["format"]["pageSize"] >= 100 else 40,
                                         "minH": 5, "moved": False, "static": False}, s["container_id"], new_id)
        slot["y"] += sum(x["slot"]["h"] for x in parts)
        _need(new_id not in json.dumps(before) and new_id not in seen, "New layout node collision.")
        seen.append(new_id)
        parts.append(dict(unit=_unit_config(unit), node=node, slot=slot, controls=controls, title=p["title"]))
    _need(len({v["columnName"] for v in formulas.values()}) == len(formulas), "Ambiguous calculated names.")
    plan = dict(artifact_type=PLAN, schema_version="1.0.0", selection=s, domain=args.domain, version="draft",
                publish=False, registry_sha256=registry, source_profile=src["profile_sha256"],
                target_profile=dst["profile_sha256"], source_schema=sha(origin), target_schema=sha(before),
                target_units=_units_sha256(originals), published_schema=sha(published), dataset=info,
                mapping=mapping, formulas=formulas, field_names_sha256=sha({str(r["paramId"]): r["fieldName"] for r in dst_fields}),
                components=[dict(title=x["title"], source_sha256=sha(x), layout=x["slot"],
                                 dimensions=[f["showName"] for f in x["unit"]["unitDimensionList"]],
                                 measures=[f["showName"] for f in x["unit"]["unitMeasureList"]],
                                 filters=[f["format"]["displayFilterName"] for f in x["controls"]]) for x in parts])
    if getattr(args, "staged_plan_sha256", None):
        plan["staging"] = staged_bootstrap(page, plan, parts[0], args.staged_plan_sha256)
    plan["choice"] = {"key": str(info["subject"]), "modelType": 2, "dashboardId": did}
    return plan, before, originals, parts


def make_pivot(part, model_id, mapping, filters, *, physical_only=False):
    u = part["unit"]
    payload = dict(unitName=part["title"], unitType="u_pivot", modelId=model_id,
                   description=u.get("description") or "", format=copy.deepcopy(u["format"]))
    for group in FIELD_LIST_GROUPS:
        if group == "unitFilterList":
            payload[group] = filters
        else:
            payload[group] = [mapped_field(f, mapping) for f in u[group]
                              if not (physical_only and f["fieldId"].startswith(CUSTOM))]
    payload["format"]["fieldMeasureNameSortList"] = [f["showName"] for f in payload["unitMeasureList"]]
    return payload


def check_unit(unit, payload, ident, did, period, subject=None):
    model = unit.get("dashboardModel") or {}
    _need(unit["unitId"] == ident and model.get("dashboardId") == did and model.get("modelType") == 2
          and model.get("applicationModelId") == payload["modelId"] and model.get("subjectId")
          and (subject is None or model["subjectId"] == subject), "New subject identity mismatch.")
    check_fields(unit, payload, period)
    return model["subjectId"]


def check_fields(unit, payload, period):
    for key in ("unitName", "unitType", "modelId", "format"):
        _need(unit[key] == payload[key], f"Pivot readback differs: {key}")
    def project(f):
        result = copy.deepcopy(f)
        result.pop("uniqueKeyWithTimeStamp", None)
        fmt = result["format"]
        if fmt.get("dynamicsFilter"):
            for key in ("preFilterTaskId", "preFilterValueList", "options", "filterValue"):
                fmt.pop(key, None)
        return result
    for g in FIELD_LIST_GROUPS:
        _need([project(f) for f in unit[g]] == [project(f) for f in payload[g]],
              "Field order, binding or format mismatch: " + g)
    _need(unit["unitFilterList"][0]["format"]["filterValue"] == [period], "Unexpected latest period.")


def staged_bootstrap(page, plan, part, previous_hash):
    """Resolve only a known allocated first unit left outside a proven unchanged grid."""
    _need(re.fullmatch(r"[a-f0-9]{64}", previous_hash), "Invalid earlier plan hash.")
    s = plan["selection"]
    did = s["target_id"]
    root = RUNTIME_DIR / "dataset-pivot-attempts" / did / previous_hash
    prior = read(root / "backup.json")["plan"]
    receipt = read(root / "attempt.json")
    _need(sha(prior) == previous_hash == receipt["plan_sha256"] and receipt["dashboard_id"] == did
          and receipt.get("recovery") == "baseline_verified" and receipt["ok"] is False
          and receipt.get("error") == "New subject identity mismatch." and "expected_schema" not in receipt,
          "Only a confirmed pre-save allocation with missing subject can resume.")
    _need({k: v for k, v in prior.items() if k != "registry_sha256"} ==
          {k: v for k, v in plan.items() if k != "registry_sha256"}, "The previous reviewed inputs changed.")
    resources = receipt["resources"]
    _need([x["kind"] for x in resources] == ["filter"] * len(part["controls"]) + ["unit"]
          and all(x["status"] == "created" and re.fullmatch(x["kind"] + r"_\d+", x["id"]) for x in resources)
          and len(receipt["writes"]) == len(resources)
          and all(x["response_status"] == 200 and x["url_path"].endswith("/config/update/unit")
                  for x in receipt["writes"]), "Unknown or incomplete prior allocation.")
    uid = resources[-1]["id"]
    initial = read(root / (uid + ".initial.json"))
    current = fetch_edit_unit_detail(page, uid, did, "draft")
    expected_model = dict(dashboardId=did, applicationModelId=plan["dataset"]["model"], modelType=2)
    _need(current.get("dashboardModel") == expected_model and current["unitId"] == uid
          and _unit_config(current) == _unit_config(initial), "Staged pivot identity or fields changed.")
    filters = [{**mapped_field(raw, plan["mapping"]), "filterUnitId": item["id"]}
               for raw, item in zip(part["controls"], resources)]
    check_fields(current, make_pivot(part, plan["dataset"]["model"], plan["mapping"],
                                    filters, physical_only=True), s["period"])
    return dict(previous_plan=previous_hash, receipt_sha256=sha(receipt), unit=uid,
                filter_ids=[r["id"] for r in resources[:-1]], initial_sha256=sha(_unit_config(current)))


def allocate_subject(page, plan, originals, parts, writes):
    info, choice = plan["dataset"], plan["choice"]
    _need(choice == {"key": str(info["subject"]), "modelType": 2, "dashboardId": plan["selection"]["target_id"]},
          "The SQL selection must use the data-center subject and exact draft.")
    result = _recorded_post(page, EDIT_API_ROOT + "/model/selected", choice, writes)["data"]
    subject = result.get("subjectId")
    reserved = {(u.get("dashboardModel") or {}).get("subjectId") for u in originals.values()}
    reserved.update(p["unit"]["dashboardModel"]["subjectId"] for p in parts)
    _need(type(subject) is int and subject > 0 and subject not in reserved and subject != info["subject"]
          and str(result.get("modelId")) == str(info["model"]), "Unexpected selected SQL model or shared subject.")
    return subject


def append_schema(original, container_id, items):
    schema = copy.deepcopy(original)
    grid = find_component_node(schema, container_id)
    for part, detail in items:
        node = copy.deepcopy(part["node"])
        node["id"] = part["slot"]["i"].removeprefix(".$")
        slot = _layout_at_bottom(schema, part["slot"], container_id, node["id"])
        _need(slot == part["slot"], "Grid projection changed or overlaps.")
        settings = node["props"]["settings"]
        settings.update(unitId=detail["unitId"], componentName=part["title"], isShowComponentName=True,
                        refreshKey=f"{int(time.time() * 1000)}_{uuid4().hex[:9]}",
                        filterConfigList=copy.deepcopy(detail["unitFilterList"]))
        grid["children"].append(node)
        grid["props"]["layout"].append(slot)
    return schema


def values(page, unit, s):
    uid = unit["unitId"]
    f = unit["unitFilterList"][0]
    body = default_unit_value_payload(uid, 1000)
    body.update(isConfig=True, versionId="draft",
                filterList=[dict(paramId=f["fieldId"], filterUnitId=f["filterUnitId"],
                                 filterValue=[s["period"]], orgParamType=2, isSelectAll=0)])
    value = post_json(page, EDIT_API_ROOT + "/value/unit", body, timeout_ms=60000)["data"][uid]
    columns = unit["unitDimensionList"] + unit["unitMeasureList"]
    titles, rows, total = value["title"], value["data"], value["totalData"]
    _need(value["unitId"] == uid and rows and value.get("hasMore") is False and total
          and not value.get("error") and [x["name"] for x in titles] == [x["showName"] for x in columns],
          "The draft result is incomplete or its visible columns differ.")
    ids = [str(x["paramId"]) for x in titles]
    metrics = ids[len(unit["unitDimensionList"]):]
    _need(len(set(ids)) == len(ids) and all(set(ids) <= row.keys() for row in rows)
          and set(metrics) <= total.keys(), "Missing or ambiguous result cells.")
    lead = metrics[0]
    _need(Decimal(str(total[lead])) == sum(Decimal(str(r[lead])) for r in rows) == s["expected_leads"],
          "The filtered count differs from the independent reference.")
    _need(all(v is None or Decimal(str(v)).is_finite() for row in [*rows, total] for v in [row[i] for i in metrics]),
          "Invalid metric value.")
    return dict(period=s["period"], row_count=len(rows), column_count=len(ids), leads=s["expected_leads"],
                total_sha256=sha(total), rows_sha256=sha(sorted(rows, key=sha)))


def subject_fields(page, did, subject):
    result = fetch_dataset_fields(page, did, [subject], [2], [])
    _need(len(result) == 1 and result[0].get("fields"), "Cannot verify allocated subject fields.")
    return result[0]["fields"]


def verify_formula(page, subject, key, expected):
    raw = _formula_item(page, key)
    _need(raw.get("columnKey") == key and raw.get("subjectId") == subject
          and raw.get("indicatorType") == "CUSTOMIZED_MEASURE"
          and _formula_manifest_projection(raw) == {**expected, "columnKey": key},
          "Calculated column or ordered dependencies differ: " + expected["columnName"])


def apply_group(page, args, live, artifacts, receipt, journal):
    plan, before, originals, parts = live
    s = plan["selection"]
    did, name = s["target_id"], s["target_name"]
    mapping = dict(plan["mapping"])
    info = plan["dataset"]
    writes, resources = receipt["writes"], receipt["resources"]
    used = set(originals) | {p["unit"]["unitId"] for p in parts}
    staged = []
    subject = None

    def current():
        config = _draft(page, did, name, require_edit=True)
        _need(info["owner"] in config["ownerList"], "Dashboard ownership changed.")
        return config, sha(parse_dashboard_html(config))

    def baseline():
        for _ in range(2):
            cfg, check = current()
            _need(check == plan["target_schema"], "Target grid changed before write.")
        return cfg

    def existing():
        return _units_sha256(_snapshot_units(page, before, did)) == plan["target_units"]

    def published():
        return sha(parse_dashboard_html(fetch_dashboard_config(page, did))) == plan["published_schema"]

    def record(kind, label):
        item = {"kind": kind, "name": label, "status": "outcome_unknown"}
        resources.append(item)
        write_json(receipt, journal)
        return item

    def create(payload, kind):
        cfg = baseline()
        _need(not {"id", "unitId", "htmlId", "dashboardId", "dashboardModel"}.intersection(payload),
              "Only new resources can be allocated.")
        item = record(kind, payload["unitName"])
        result = _recorded_post(page, UPDATE_UNIT_API, {**payload, "clientType": 1, "htmlId": cfg["htmlId"]}, writes)
        uid = result.get("data")
        _need(isinstance(uid, str) and re.fullmatch(kind + r"_\d+", uid) and uid not in used,
              "No fresh resource identity.")
        used.add(uid)
        item.update(id=uid, status="created")
        write_json(receipt, journal)
        return uid

    def fetch(uid):
        return fetch_edit_unit_detail(page, uid, did, "draft")

    def formulas():
        fields = subject_fields(page, did, subject)
        physical = {str(f["key"]): f["title"] for f in fields if not str(f["key"]).startswith(CUSTOM)}
        _need(set(physical) == set(plan["mapping"].values()) and sha(physical) == plan["field_names_sha256"],
              "New SQL subject does not have the reviewed physical fields.")
        for old, spec in plan["formulas"].items():
            label = spec["columnName"]
            matches = [f for f in fields if f["title"] == label]
            if not matches:
                baseline()
                item = record("formula", label)
                _write_formula(page, {**spec, "subjectId": subject}, writes)
                item["status"] = "acknowledged"
                fields = subject_fields(page, did, subject)
                matches = [f for f in fields if f["title"] == label]
                _need(len(matches) == 1, "Formula creation has no unique readback: " + label)
                item.update(id=matches[0]["key"], status="created")
                write_json(receipt, journal)
            _need(len(matches) == 1 and str(matches[0]["key"]).startswith(CUSTOM), "Ambiguous formula: " + label)
            key = matches[0]["key"]
            verify_formula(page, subject, key, spec)
            mapping[old] = key

    def verify_staged():
        checks = []
        for part, earlier, expected in staged:
            ident = earlier["unitId"]
            detail = fetch(ident)
            check_unit(detail, expected, ident, did, s["period"], subject)
            checks.append(dict(unit=ident, title=part["title"], **values(page, detail, s)))
        for old, spec in plan["formulas"].items():
            verify_formula(page, subject, mapping[old], spec)
        _need(all(item["leads"] == s["expected_leads"] for item in checks), "Count drift.")
        return checks

    projection = None
    try:
        _need(existing() and published(), "Original components or published schema changed.")
        staging = plan.get("staging")
        if staging:
            previous = dict(plan)
            previous.pop("choice")
            previous.pop("staging")
            _need(staged_bootstrap(page, previous, parts[0], staging["previous_plan"]) == staging,
                  "Staged allocation drifted.")
            _need(staging["unit"] not in used, "Staged pivot is already referenced.")
            used.update([staging["unit"], *staging["filter_ids"]])
            receipt["reconciled_allocation"] = staging
        if parts:
            baseline()
            selected = record("subject", info["name"])
            subject = allocate_subject(page, plan, originals, parts, writes)
            selected.update(id=subject, status="selected")
            receipt.update(subject_id=subject)
            write_json(receipt, journal)
            formulas()
        for part in parts:
            bootstrap = bool(staging and not staged)
            filters = []
            for index, raw in enumerate(part["controls"]):
                field = mapped_field(raw, mapping)
                if bootstrap:
                    field["filterUnitId"] = staging["filter_ids"][index]
                else:
                    field["filterUnitId"] = create(dict(unitType="filter", unitName=field["format"]["displayFilterName"],
                                                         unitDimensionList=[copy.deepcopy(field)]), "filter")
                filters.append(field)
            payload = make_pivot(part, info["model"], mapping, filters, physical_only=bootstrap)
            uid = staging["unit"] if bootstrap else create(payload, "unit")
            detail = fetch(uid)
            write_json(detail, journal.with_name(uid + ".initial.json"))
            subject = check_unit(detail, payload, uid, did, s["period"], subject)
            _need(subject != info["subject"] and subject != part["unit"]["dashboardModel"]["subjectId"]
                  and subject not in {(u.get("dashboardModel") or {}).get("subjectId") for u in originals.values()},
                  "New dataset did not receive an isolated draft subject.")
            receipt.update(subject_id=subject)
            if bootstrap:
                # Complete the first unit previously allocated by this reviewed creation sequence.
                updated = make_pivot(part, info["model"], mapping, filters)
                baseline()
                for _ in range(2):
                    _need(uid not in originals and _unit_config(fetch(uid)) == _unit_config(detail),
                          "Allocated pivot changed during formula creation.")
                write_json(receipt, journal)
                _write_unit_detail(page, did, {**detail, **updated}, writes)
                payload = updated
                detail = fetch(uid)
                write_json(detail, journal.with_name(uid + ".complete.json"))
                check_unit(detail, payload, uid, did, s["period"], subject)
            staged.append((part, detail, payload))
            write_json(receipt, journal)
        receipt["before_save"] = verify_staged()
        schema = append_schema(before, s["container_id"], [(p, d) for p, d, _ in staged])
        _need(existing() and published() and datasets(page, args, s)[0] == info, "Pre-save drift.")
        _, latest_source = _read_profile(page, s["source_id"], args.domain, artifacts)
        _need(sha(parse_dashboard_html(_draft(page, s["source_id"], s["source_name"]))) == plan["source_schema"]
              and latest_source["profile_sha256"] == plan["source_profile"], "Source dashboard changed.")
        baseline()
        projection = sha(schema)
        receipt.update(expected_schema=projection, status="saving")
        write_json(receipt, journal)
        _write_dashboard_schema(page, did, name, schema, writes, expected_schema_sha256=plan["target_schema"])
        _need(current()[1] == projection, "Saved schema mismatch.")
        rich, post = _read_profile(page, did, args.domain, artifacts)
        for _, detail, _ in staged:
            _need(sum(c.get("unit_id") == detail["unitId"] for c in post["components"]) == 1,
                  "Missing or duplicate pivot after save.")
        receipt["after_save"] = verify_staged()
        _need(receipt["after_save"] == receipt["before_save"], "Saved pivot data changed.")
        _need(existing() and published() and current()[1] == projection, "Failed existing or published isolation.")
        write_json(rich, journal.with_name("verified-profile.json"))
        receipt.update(ok=True, status="saved_draft_verified", post_profile_sha256=post["profile_sha256"],
                       preserved_units=len(originals), published_schema_unchanged=True,
                       formula_count=len(plan["formulas"]), verified_schema=projection)
    except Exception as exc:
        receipt.update(status="failed", error=str(exc), manual_cleanup_required=bool(resources),
                       possible_orphan_resources=copy.deepcopy(resources))
        write_json(receipt, journal)
        try:
            observed = current()[1]
            if projection and observed == projection and existing() and published():
                _write_dashboard_schema(page, did, name, before, writes, expected_schema_sha256=projection)
            _, restored = _read_profile(page, did, args.domain, artifacts)
            receipt["recovery"] = ("baseline_verified" if current()[1] == plan["target_schema"]
                                   and restored["profile_sha256"] == plan["target_profile"]
                                   and existing() and published() else "manual_review_required")
        except Exception as recovery_error:
            receipt.update(recovery="manual_review_required", recovery_error=str(recovery_error))


def preflight(args, document, registry):
    if args.command == "plan-dataset-pivots":
        selection = document
    else:
        _need(args.command == "apply-dataset-pivots" and args.confirm_production_write
              and sha(document) == args.plan_sha256 and document.get("artifact_type") == PLAN
              and document.get("publish") is False and document.get("version") == "draft"
              and document.get("domain") == args.domain and document.get("registry_sha256") == registry,
              "Apply requires a confirmed, hash-bound draft-only plan.")
        selection = document["selection"]
    validate_selection(selection, args.domain)
    _need(selection["target_id"] == args.dashboard_id and selection["target_name"] == args.expected_dashboard_name,
          "Incorrect destination.")
    return selection


def cmd_dataset_pivots(args):
    registry = registry_hash()
    document = read(args.input)
    selection = preflight(args, document, registry)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            open_edit_page(page, args, context, build_edit_url(args.dashboard_id))
            live = inspect(page, args, selection, artifacts, registry)
            if args.command == "plan-dataset-pivots":
                write_json(live[0], args.output)
                print(json.dumps({"ok": True, "plan_sha256": sha(live[0]), "writes": 0}))
                return 0
            _need(live[0] == document, "Live dataset or dashboard drift. Prepare a new plan.")
            root = RUNTIME_DIR / "dataset-pivot-attempts" / args.dashboard_id / args.plan_sha256
            root.mkdir(parents=True, exist_ok=True)
            journal = root / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, args.dashboard_id, args.plan_sha256, registry):
                result = dict(artifact_type="NewDatasetPivotAppendReceipt", ok=False, published=False, writes=[],
                              plan_sha256=args.plan_sha256, dashboard_id=args.dashboard_id, resources=[],
                              status="starting", journal=str(journal))
                with journal.open("x", encoding="utf-8") as stream:
                    json.dump(result, stream)
                write_json(dict(schema=live[1], units=live[2], plan=document), root / "backup.json")
                apply_group(page, args, live, artifacts, result, journal)
                write_json(result, journal)
                write_json(result, args.output)
        finally:
            browser.close()
    print(json.dumps({k: result.get(k) for k in ("ok", "status", "error", "recovery", "after_save")}, ensure_ascii=False))
    return 0 if result["ok"] else 1
