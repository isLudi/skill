"""Native filter objects for the Qingcheng operations dataset switch.

The two copies of filter settings do not own the dropdown's field binding.
Allocate fresh controls, read them by their own IDs, and keep unmounted IDs
in the transaction journal. No delete, release or general-purpose writes.
"""
from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from ..common import write_json
from ..dashboard_change import canonical_sha256 as sha, require_complete_profile
from ..dashboard_dataset_rebind import FILTER_RUNTIME_KEYS, OPERATION, require, stable_unit
from ..dashboard_write_adapters import UPDATE_UNIT_API, _recorded_post, _write_dashboard_schema, _write_unit_detail
from ..draft_guard import dashboard_write_lock, require_verified
from ..edit_profile import build_edit_url, fetch_edit_unit_detail, profile_edit_dashboard
from ..profile import _walk_dicts, default_unit_value_payload, parse_dashboard_html, post_json
from ..write_capabilities import load_capability_registry, capability_by_operation
from .qingcheng_ops_course_pivot import filter_option_values
from .receiving_key_draft import VERSION_LIST_API

PROOF = "qingcheng_ops_native_filters_sandbox"
TEST_ID = "dashboard_4229304119657082881"
TEST_NAME = "青橙转化模块对齐验证沙箱_20261227_v2"
TEST_PIVOT = "unit_4229306084628459520"
TEST_SCOPE = dict(domain="qingcheng", dashboard_id=TEST_ID, dashboard_name=TEST_NAME,
                  owner="lvshuai01", rebind_profile=PROOF)
TEST_PROFILE = "3efa79198d02cf602f701106ec6e979061b4a9850ab5e70b3510925c8939bf55"
TEST_UNIT = "912c998f869a86b3ebebbcedc63e3e37c4ed0a257387eb4cbd7be87067020ac9"
TEST_SCHEMA = "5509197d6639e4d2efd42481db086c70afe220c45ad757c48b01a09ef004d342"
PRIOR_RECEIPT = "3cc1dbcc87afb27a0ede6ffa6ada46f9cb43315cca2c041cf62784f0eb45a3de"
TEST_LEAVES = {
    "filter_4229352663450963968": "727e2b0ccb679d5f1d768791adfee4e11e45456188a69aa4d9f28a6f0274ab5d",
    "filter_4229352674793435136": "2c579fad3ced24bc4384716c58bede2087888ff87e8c2a65d44a2c26caa7cd7e",
    "filter_4229352683717840896": "58a49304e3d9ffc129559b0789e9eb0447169f67c0c397d055c7ee70af2ac275",
}
FILTERS = {
    "717733": ("channel_map_1", "渠道大类"), "694583": ("xiaozu", "小组"), "694575": ("channel_map_2", "渠道"),
    "695195": ("channel_map_1", "渠道大类"), "695200": ("xiaozu", "小组"), "695196": ("channel_map_2", "渠道"),
}


def registry_hash():
    from .dataset_rebind_draft import require_allowlisted_capability
    reg = load_capability_registry()
    cap = require_allowlisted_capability()
    require_verified(reg, [OPERATION, "create_pivot_component", "update_component_fields", "update_layout"])
    require(cap["phase"] == "draft" and cap["recovery_policy"] == "compensating_restore"
            and {"config/update/unit", "config/save/dashboardHtml"} <= set(cap["write_endpoints"])
            and capability_by_operation(reg, "update_component_filter")["write_policy"] == "blocked"
            and capability_by_operation(reg, "bind_dataset")["write_policy"] == "blocked",
            "Unexpected dataset rebind capabilities.")
    return reg["registry_sha256"]


def proof_input(raw, mode, domain, sandbox):
    require(domain == "qingcheng" and sandbox and mode in {"plan", "verify"},
            "Native filter proof is sandbox-only.")
    if mode == "plan":
        require(raw == TEST_SCOPE, "Only the reviewed V2 verification dashboard can be used.")
    else:
        require(raw.get("artifact_type") == "QingchengOpsControlProofPlan"
                and raw.get("selection") == TEST_SCOPE and raw.get("sandbox") is True
                and raw.get("plan_sha256") == sha({k: v for k, v in raw.items() if k != "plan_sha256"})
                and raw["registry_sha256"] == registry_hash(), "A reviewed filter proof plan is required.")
    return dict(TEST_SCOPE)


def settings(schema, uid):
    blocks = [obj for obj in _walk_dicts(schema["componentsTree"])
              if obj.get("unitId") == uid and obj.get("componentType") == "u_pivot"]
    require(len(blocks) == 1, "Non-unique pivot in layout.")
    return blocks[0]


def native_dimension(field):
    """Preserve user selections, visibility and multiplicity. Never copy old IDs or cached choices."""
    dim = deepcopy(field)
    for k in ("parentFilterId", "filterUnitId", "uniqueKeyWithTimeStamp"):
        dim.pop(k, None)
    fmt = dim["format"]
    for k in FILTER_RUNTIME_KEYS:
        fmt.pop(k, None)
    require(FILTERS.get(dim.get("fieldId")) == (dim.get("showName"), fmt.get("displayFilterName"))
            and dim["fieldType"] == fmt.get("dataType") == fmt.get("orgParamType") == 2
            and fmt.get("condition") == "in" and not fmt.get("definition") and not fmt.get("dynamicsFilter"),
            "Unreviewed filter dimension or condition.")
    dim["sortValue"] = "asc"
    fmt["dimensionType"] = "row"
    return dim


def leaf_spec(field):
    d = native_dimension(field)
    return dict(unitType="filter", unitName=d["format"]["displayFilterName"], unitDimensionList=[d], clientType=1)


def group_spec(pivot, child_ids):
    model = pivot["dashboardModel"]
    require(len(child_ids) == len(set(child_ids)) and len(child_ids) in (2, 3)
            and all(re.fullmatch(r"filter_\d+", k) for k in child_ids)
            and model["modelType"] == 2 and model["applicationModelId"] == pivot["modelId"]
            and pivot["modelId"] in (3761, 3764), "Invalid native AND group.")
    return dict(unitType="filter_relation", unitName="组合筛选", clientType=0, mergeSwitch=1,
                modelId=pivot["modelId"], modelName=pivot["modelName"], dashboardModel=deepcopy(model),
                format=dict(relationType="and", displaySettingType="dimension_measure_check",
                            childrenUnitIdList=list(child_ids)))


def check_object(obj, spec, did, key):
    require(obj.get("unitId") == key and obj.get("unitType") == spec["unitType"]
            and obj.get("unitName") == spec["unitName"] and (obj.get("dashboardModel") or {}).get("dashboardId") == did,
            f"Native filter identity mismatch: {key}.")
    if spec["unitType"] == "filter":
        require(stable_unit(obj)["unitDimensionList"] == spec["unitDimensionList"],
                f"Native filter dimension differs: {key}.")
    else:
        require(obj.get("format") == spec["format"] and obj.get("dashboardModel") == spec["dashboardModel"]
                and obj.get("modelId") == spec["modelId"], f"Native group bindings differ: {key}.")


def allocate(page, did, spec, expected_schema, guard, journal, record):
    cfg = guard()
    cfg = guard()
    require(sha(parse_dashboard_html(cfg)) == sha(expected_schema), "Layout drift before control allocation.")
    entry = dict(kind=spec["unitType"], spec_sha256=sha(spec), id=None, status="outcome_unknown")
    journal["allocated"].append(entry)
    record()
    reply = _recorded_post(page, UPDATE_UNIT_API, {**spec, "htmlId": cfg["htmlId"]}, journal["observations"])
    data = reply.get("data")
    key = data.get("unitId") if isinstance(data, dict) else data
    # Keep the returned opaque object identity before testing its type. The
    # unit detail, parent board and children are the authoritative type checks.
    valid = isinstance(key, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,48}_\d{1,24}", key)
    entry.update(reply_type=type(data).__name__, response_sha256=sha(reply))
    if valid:
        entry.update(returned_id=key)
    record()
    require(valid and re.fullmatch(r"unit_\d+" if spec["unitType"] == "filter_relation" else r"filter_\d+", key)
            and key not in json.dumps(expected_schema) and key not in TEST_LEAVES
            and all(k["id"] != key for k in journal["allocated"]), "Filter allocation did not return a fresh ID.")
    entry.update(id=key, status="allocated")
    record()
    obj = fetch_edit_unit_detail(page, key, did, "draft")
    check_object(obj, spec, did, key)
    entry.update(status="read_back", unit_sha256=sha(stable_unit(obj)))
    record()
    return key


def lookup(page, did, key, spec):
    obj = fetch_edit_unit_detail(page, key, did, "draft")
    check_object(obj, spec, did, key)
    if spec["unitType"] == "filter_relation":
        return dict(id=key, group=True, children=obj["format"]["childrenUnitIdList"])
    choices = filter_option_values(page, {"unitId": key})
    dim = spec["unitDimensionList"][0]
    require(set(dim["format"].get("filterValue") or []) <= set(choices), "Preset is absent from the new dropdown.")
    return dict(id=key, group=False, field=dim["fieldId"], label=spec["unitName"],
                count=len(choices), choices_sha256=sha(sorted(choices)))


def proof_field(fid):
    name, title = FILTERS[fid]
    fixed = fid == "717733"
    return dict(fieldId=fid, fieldType=2, showName=name, frontRender=1,
                format=dict(dataType=2, definition=[], isDisplayFilter=int(not fixed), displayFilterName=title,
                            multipleFilter=1, condition="in", filterValue=["私域"] if fixed else [],
                            isAggregation=False, changeParamType=2, orgParamType=2, isSelectAll=int(not fixed),
                            isShowName=1, defaultFilterValue=[], filterType=["detailFilter"], dynamicsFilter=False))


def proof_snapshot(page, folder):
    from .dataset_rebind_draft import _checked_config
    config = _checked_config(page, TEST_SCOPE)
    schema = parse_dashboard_html(config)
    require(post_json(page, VERSION_LIST_API, {"id": TEST_ID}).get("data") == [], "Sandbox must be unpublished.")
    unit = fetch_edit_unit_detail(page, TEST_PIVOT, TEST_ID, "draft")
    raw = profile_edit_dashboard(page=page, dashboard_id=TEST_ID, html_id=None, edit_url=build_edit_url(TEST_ID),
                                 version_id="draft", artifacts_dir=folder, debug_artifacts=False,
                                 include_dataset_fields=True, domain="qingcheng")
    p = require_complete_profile(raw, "Verification dashboard")
    require(not raw["errors"] and not raw["binding_validation"]["errors"] and len(raw["data_units"]) == 1
            and unit["unitId"] == TEST_PIVOT and unit["unitType"] == "u_pivot"
            and unit["dashboardModel"] == {"applicationModelId": 3761, "dashboardId": TEST_ID,
                                          "modelType": 2, "subjectId": 226104}
            and {f["key"]: f["title"] for f in raw["dataset_fields"][0]["fields"]
                 if f["key"] in FILTERS and f["org_param_type"] == 2}
            == {k: FILTERS[k][0] for k in ("694575", "717733", "694583")}, "Sandbox subject mismatch.")
    return schema, unit, p["profile_sha256"]


def make_proof(page, folder):
    schema, unit, profile_hash = proof_snapshot(page, folder)
    require(profile_hash == TEST_PROFILE and sha(schema) == TEST_SCHEMA and sha(stable_unit(unit)) == TEST_UNIT
            and not unit["unitFilterList"] and not settings(schema, TEST_PIVOT)["filterConfigList"],
            "The approved empty-filter sandbox baseline has changed.")
    plan = dict(artifact_type="QingchengOpsControlProofPlan", selection=TEST_SCOPE, sandbox=True,
                operation=OPERATION, registry_sha256=registry_hash(), source_profile=profile_hash,
                source_unit_sha256=TEST_UNIT, schema_sha256=TEST_SCHEMA, unit_id=TEST_PIVOT, writes=0,
                leaves=[leaf_spec(proof_field(fid)) for fid in ("717733", "694583", "694575")],
                reuse_sha256=TEST_LEAVES, prior_receipt_sha256=PRIOR_RECEIPT,
                group_template=group_spec(unit, list(TEST_LEAVES)[:2]))
    for key, spec in zip(TEST_LEAVES, plan["leaves"]):
        obj = fetch_edit_unit_detail(page, key, TEST_ID, "draft")
        check_object(obj, spec, TEST_ID, key)
        require(sha(stable_unit(obj)) == TEST_LEAVES[key] and key not in json.dumps(schema),
                "Unverified or already-mounted test filter.")
    plan["plan_sha256"] = sha(plan)
    return plan, schema, unit


def write_journal(path: Path, receipt: dict):
    temp = path.with_suffix(".tmp")
    write_json(receipt, temp)
    temp.replace(path)
    require(json.loads(path.read_text(encoding="utf-8")) == receipt, "Control journal failed readback.")


def guard_unit(page, scope, schema, expected):
    from .dataset_rebind_draft import _checked_config
    cfg = _checked_config(page, scope)
    require(sha(parse_dashboard_html(cfg)) == sha(schema), "Native control schema drift.")
    raw = fetch_edit_unit_detail(page, expected["unitId"], scope["dashboard_id"], "draft")
    require(stable_unit(raw) == stable_unit(expected), "Native control parent drift.")
    return cfg


def proof_values(page, fields, allow_empty=False):
    from .dataset_rebind_draft import UNIT_VALUE_API
    req = default_unit_value_payload(TEST_PIVOT, 500)
    req.update(isConfig=True, versionId="draft", filterList=fields)
    raw = post_json(page, UNIT_VALUE_API, req, timeout_ms=45000)["data"][TEST_PIVOT]
    require(raw["unitId"] == TEST_PIVOT and not raw.get("error") and raw.get("errorCode") in (None, 0)
            and isinstance(raw.get("data"), list) and not raw.get("hasMore"), "Sandbox values incomplete.")
    if allow_empty and not raw["data"]:
        return None
    require(raw["data"] and raw.get("totalData"), "Sandbox values are empty.")
    return dict(count=len(raw["data"]), rows_sha256=sha(sorted(raw["data"], key=str)), total_sha256=sha(raw["totalData"]))


def run_proof(page, plan, schema, unit, folder, output):
    from .dataset_rebind_draft import _attempt_marker_path, _lock_path
    key = plan["plan_sha256"]
    marker = _attempt_marker_path(TEST_ID, key)
    marker.parent.mkdir(exist_ok=True, parents=True)
    require(not output.exists(), "Use a fresh path for the sandbox receipt.")
    receipt = dict(artifact_type="QingchengOpsControlProofReceipt", operation=OPERATION,
                   sandbox=True, dashboard_id=TEST_ID, plan_sha256=key, registry_sha256=plan["registry_sha256"],
                   ok=False, published=False, registry_promoted=False, automatic_delete_attempted=False,
                   allocated=[], observations=[], recovery="not_started", source_profile=TEST_PROFILE)
    journal = folder / "native-filter-proof-journal.json"

    def record():
        write_journal(journal, receipt)

    def original():
        return guard_unit(page, TEST_SCOPE, schema, unit)

    def unchanged():
        require(post_json(page, VERSION_LIST_API, {"id": TEST_ID}).get("data") == []
                and registry_hash() == plan["registry_sha256"], "Sandbox version or capability drift.")

    with dashboard_write_lock(RUNTIME_DIR, TEST_ID, key, plan["registry_sha256"]):
        lock = _lock_path(TEST_ID)
        with lock.open("x", encoding="utf-8") as handle:
            handle.write("verify:" + key)
        try:
            with marker.open("x", encoding="utf-8") as handle:
                handle.write(key)
            write_json(dict(schema=schema, unit=unit, plan=plan), folder / "control-proof-backup.json")
            record()
            projected, desired = deepcopy(unit), deepcopy(schema)
            mounted = saved = False
            try:
                unchanged()
                try:
                    guard_unit(page, TEST_SCOPE, schema, {**unit, "unitName": "stale"})
                except UsageError as e:
                    require("parent drift" in str(e) and not receipt["observations"], "Stale read inconclusive.")
                    receipt["zero_write_drift_rejected"] = True
                else:
                    raise UsageError("Stale projection accepted.")
                receipt["before"] = proof_values(page, [])
                leaves = []
                receipt.update(reused=TEST_LEAVES, prior_receipt_sha256=PRIOR_RECEIPT)
                for new, spec in zip(TEST_LEAVES, plan["leaves"]):
                    obj = fetch_edit_unit_detail(page, new, TEST_ID, "draft")
                    check_object(obj, spec, TEST_ID, new)
                    require(sha(stable_unit(obj)) == plan["reuse_sha256"][new], "Test filter drifted.")
                    field = proof_field(spec["unitDimensionList"][0]["fieldId"])
                    leaves.append({**field, "filterUnitId": new})
                group = group_spec(unit, [x["filterUnitId"] for x in leaves[:2]])
                require(group == plan["group_template"], "Reviewed group differs.")
                gid = allocate(page, TEST_ID, group, schema, original, receipt, record)
                children = [{**v, "parentFilterId": gid} for v in leaves[:2]]
                tree = [dict(filterUnitId=gid, showName="组合筛选", relationType="and", childrenList=children), leaves[2]]
                projected["unitFilterList"] = deepcopy(tree)
                settings(desired, TEST_PIVOT)["filterConfigList"] = deepcopy(tree)
                receipt.update(after_unit_sha256=sha(stable_unit(projected)), after_schema_sha256=sha(desired))
                write_json(dict(unit=projected, schema=desired), folder / "control-proof-attempt.json")
                record()
                unchanged()
                original()
                original()
                mounted = True
                _write_unit_detail(page, TEST_ID, projected, receipt["observations"])
                guard_unit(page, TEST_SCOPE, schema, projected)
                saved = True
                _write_dashboard_schema(page, TEST_ID, TEST_NAME, desired, receipt["observations"], TEST_SCHEMA)
                guard_unit(page, TEST_SCOPE, desired, projected)
                actual_schema, actual_unit, after_hash = proof_snapshot(page, folder)
                require(actual_schema == desired and stable_unit(actual_unit) == stable_unit(projected),
                        "Temporary tree readback mismatch.")
                receipt["after_profile"] = after_hash
                checks = [lookup(page, TEST_ID, leaf["filterUnitId"], spec)
                          for leaf, spec in zip(leaves, plan["leaves"])]
                checks.append(lookup(page, TEST_ID, gid, group))
                receipt["native_readback"] = checks
                selected = dict(paramId="717733", fieldId="717733", filterUnitId=leaves[0]["filterUnitId"],
                                filterValue=["私域"], condition="in", orgParamType=2, isSelectAll=0)
                receipt["filtered"] = proof_values(page, [selected])
                require(receipt["filtered"]["total_sha256"] != receipt["before"]["total_sha256"],
                        "Applying the native channel did not change totals.")
                for value in filter_option_values(page, {"unitId": leaves[1]["filterUnitId"]}):
                    group_value = dict(paramId="694583", fieldId="694583", filterUnitId=leaves[1]["filterUnitId"],
                                       filterValue=[value], condition="in", orgParamType=2, isSelectAll=0)
                    combo = proof_values(page, [selected, group_value], allow_empty=True)
                    if combo and combo["total_sha256"] != receipt["filtered"]["total_sha256"]:
                        receipt["combination"] = combo
                        break
                require("combination" in receipt and proof_values(page, []) == receipt["before"],
                        "Combined filter or clearing failed.")
                receipt["tested"] = True
                record()
            except Exception as exc:
                receipt["error"] = str(exc)[:200] if isinstance(exc, UsageError) and "://" not in str(exc) else type(exc).__name__
            finally:
                record()
                try:
                    unchanged()
                    from .dataset_rebind_draft import _checked_config
                    current = parse_dashboard_html(_checked_config(page, TEST_SCOPE))
                    if saved and current == desired:
                        guard_unit(page, TEST_SCOPE, desired, projected)
                        _write_dashboard_schema(page, TEST_ID, TEST_NAME, schema, receipt["observations"], sha(desired))
                    else:
                        require(current == schema, "Third-party schema detected; stopped.")
                    observed = fetch_edit_unit_detail(page, TEST_PIVOT, TEST_ID, "draft")
                    if mounted and stable_unit(observed) == stable_unit(projected):
                        guard_unit(page, TEST_SCOPE, schema, projected)
                        guard_unit(page, TEST_SCOPE, schema, projected)
                        _write_unit_detail(page, TEST_ID, unit, receipt["observations"])
                        original()
                        _write_dashboard_schema(page, TEST_ID, TEST_NAME, schema, receipt["observations"], TEST_SCHEMA)
                    else:
                        require(stable_unit(observed) == stable_unit(unit), "Third-party pivot state detected; stopped.")
                    final_schema, final_unit, final_hash = proof_snapshot(page, folder)
                    require(final_schema == schema and stable_unit(final_unit) == stable_unit(unit)
                            and final_hash == TEST_PROFILE
                            and ("before" not in receipt or proof_values(page, []) == receipt["before"]),
                            "Full sandbox restoration not verified.")
                    receipt.update(restored_profile=final_hash, recovery="restored", ok=bool(receipt.get("tested")))
                except Exception as err:
                    receipt.update(recovery="failed", recovery_error=type(err).__name__)
                receipt["receipt_sha256"] = sha(receipt)
                record()
                write_json(receipt, output)
        finally:
            lock.unlink()
    return receipt


def proof_command(page, mode, raw, folder, output):
    plan, schema, unit = make_proof(page, folder)
    if mode == "plan":
        require(not output.exists(), "Choose a fresh sandbox plan path.")
        write_json(plan, output)
        print(json.dumps(dict(ok=True, writes=0, sandbox=TEST_ID, plan_sha256=plan["plan_sha256"])))
        return 0
    require(mode == "verify" and raw == plan, "Live sandbox plan drifted; zero writes.")
    result = run_proof(page, plan, schema, unit, folder, output)
    print(json.dumps({k: result.get(k) for k in ("ok", "error", "receipt_sha256", "recovery", "published")}))
    return 0 if result["ok"] else 1
