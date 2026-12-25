"""Narrow, reversible rebuild of the four Qingcheng partner dropdowns."""
from __future__ import annotations

import json
import re
import hashlib
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from . import qingcheng_rates as q
from ..dashboard_write_adapters import UPDATE_UNIT_API, _recorded_post, _write_unit_detail, _write_dashboard_schema
from ..draft_guard import require_verified
from ..profile import _walk_dicts
from ..write_capabilities import load_capability_registry, capability_by_operation
from ..dashboard_change import canonical_sha256 as sha, artifact_sha256
from ..pivot_ratio_fields import require
from ..menu import fetch_dashboard_menu
from ..dashboard_build_evidence import menu_folder_snapshot

OP = "rebuild_qingcheng_partner_filters_draft"
PROD = q.Target(OP, "process", "dashboard_4198763863865757697", "过程数据", ())
PIVOT = "unit_4224989433841659906"
FIELDS = {"695197": "grade_1", "695200": "xiaozu", "695201": "employee_email_name", "695196": "channel_map_2"}
NAMES = ["年级", "小组", "顾问", "渠道"]
OLD = ["275418", "275420", "275421", "694560"]
ORIGINAL = ["filter_4224989433841659915", "filter_4224989433841659914",
            "filter_4224989433841659916", "filter_4224989433841659908"]
LEADS = "9937952622602241"
FOLDER = dict(folder_id="menu_dashboard_3733927286941265921",
              folder_path="通用/H业务线/市场部/市场顾问部/青橙项目部", folder_name="青橙项目部")
ENDPOINTS = ("config/update/unit", "config/save/dashboardHtml")
DEPENDENCIES = ("create_pivot_component", "update_component_fields", "update_layout")
BASE_VERSION = "version_4226233625989427200"
BASE_HASH = "2a50e86ecec5978988741c6290fbe25ba695ecd09cf0c7e7157720ac9a89bc37"

SANDBOX = q.Target(OP, "sandbox", "dashboard_4226284458952712193", "青橙伙伴筛选验证沙箱_20261225", ())
BUILD = "2f7150f4b615f396028c175ea18b1cab2ddbe0b1ec507d1082bbe55a96f5709d"


def read_leaves(page, target, board, uid):
    leaves = {}
    for field in board.units[uid]["unitFilterList"]:
        key = field["filterUnitId"]
        obj = q.fetch_edit_unit_detail(page, key, target.dashboard_id, board.version)
        require(obj["unitId"] == key and obj["unitType"] == "filter" and len(obj["unitDimensionList"]) == 1
                and obj["dashboardModel"]["dashboardId"] == target.dashboard_id, "Ambiguous dropdown identity.")
        leaves[key] = obj
    require(len(leaves) == 4, "Expected four distinct controls.")
    return leaves


def options(page, key, draft):
    body = dict(id=key, displayDataList=[], isConfig=draft)
    if draft:
        body["versionId"] = "draft"
    base = q.EDIT_API_ROOT + "/value" if draft else q.UNIT_VALUE_API.rsplit("/", 1)[0]
    item = q.post_json(page, base + "/filter", body, timeout_ms=20000)["data"][key]
    values = {x["value"] for x in item["children"] if isinstance(x.get("value"), str) and x["value"].strip()}
    require(bool(values), "A repaired control returned no options.")
    return values


def checks(page, board, uid, *, repaired, sandbox):
    unit = board.units[uid]
    component = next(c for c in board.profile["components"] if c.get("unit_id") == uid)
    consumer = SimpleNamespace(unit_id=uid, component_id=component["component_id"])
    draft = board.version == "draft"
    payload = q.native_payload(board, consumer, unit, {})
    if sandbox:
        payload["filterList"] = []
    payload["page"]["pageSize"] = 1000
    api = q.EDIT_API_ROOT + "/value/unit" if draft else q.UNIT_VALUE_API
    filters = unit["unitFilterList"]
    if not sandbox:
        require(any(str(f["paramId"]) == "695192" and f["filterValue"] for f in payload["publicFilterList"]),
                "No live period binding to partner pivot.")
    dims = list(FIELDS)

    def read(selected):
        req = deepcopy(payload)
        req["filterList"] = [dict(paramId=f["fieldId"], fieldId=f["fieldId"], filterUnitId=f["filterUnitId"],
                                  condition="in", filterValue=[selected[f["fieldId"]]], orgParamType=2, isSelectAll=0)
                             for f in filters if f["fieldId"] in selected]
        val = q.post_json(page, api, req, timeout_ms=30000)["data"][uid]
        titles = val["title"]
        ids = [str(t["paramId"]) for t in titles]
        require(not val.get("error") and set(ids[:4]) == set(FIELDS) and LEADS in ids
                and val.get("data") and len(ids) == len(set(ids)), "Invalid pivot result.")
        require(sandbox or not val.get("hasMore"), "Partner period comparison would be partial.")
        rows = val["data"]
        require(all(set(ids) <= r.keys() for r in rows), "Incomplete cell set.")
        total = sum(Decimal(str(r[LEADS])) for r in rows)
        if not sandbox:
            require(total == Decimal(str(val["totalData"][LEADS])), "Lead total differs.")
        return rows, dict(rows=len(rows), leads=str(total), columns=len(ids),
                          row_keys_sha256=sha(sorted(sha([r[k] for k in dims] + [r[LEADS]]) for r in rows)))

    rows, original = read({})
    if not repaired:
        return original
    choices = {f["fieldId"]: options(page, f["filterUnitId"], draft) for f in filters}
    candidate = next((r for r in rows if all(r[k] in choices[k] for k in dims)), None)
    require(candidate is not None, "No common test row for the four native dropdowns.")
    if not sandbox:
        require(all(not r[k] or r[k] in choices[k] for r in rows for k in dims),
                "A nonempty table value is missing from dropdown options.")
    results = {}
    for group in [[k] for k in dims] + [dims, []]:
        selected = {k: candidate[k] for k in group}
        actual, summary = read(selected)
        require(all(all(r[k] == v for k, v in selected.items()) for r in actual), "Filter condition not applied.")
        if not sandbox:
            want = [r for r in rows if all(r[k] == v for k, v in selected.items())]
            def bag(records):
                return Counter(tuple(str(r[k]) for k in dims + [LEADS]) for r in records)
            require(bag(actual) == bag(want), "Filtered pivot grain or leads changed.")
        results[",".join(group) or "reset"] = summary
    require(results["reset"] == original, "Clearing the filters failed.")
    return dict(baseline=original, option_counts={k: len(v) for k, v in choices.items()}, checks=results)


def block(schema, uid):
    matches = [obj for obj in _walk_dicts(schema["componentsTree"])
               if obj.get("unitId") == uid and obj.get("componentType") == "u_pivot"]
    require(len(matches) == 1, "Expected one partner pivot in this schema.")
    return matches[0]


def pivot(board, target):
    ids = [uid for uid, u in board.units.items() if u.get("unitName") == "伙伴数据"]
    require(len(ids) == 1 and (ids == [PIVOT] if target == PROD else len(board.units) == 1),
            "Unreviewed pivot set.")
    uid = ids[0]
    unit = board.units[uid]
    require(unit["unitType"] == "u_pivot" and unit["modelId"] == 3764
            and unit["dashboardModel"]["applicationModelId"] == 3764 and unit["dashboardModel"]["modelType"] == 2
            and unit["dashboardModel"]["dashboardId"] == target.dashboard_id
            and [f["fieldId"] for f in unit["unitDimensionList"]] == ["695201", "695200", "695196", "695197"]
            and unit["unitMeasureList"][0]["fieldId"] == LEADS, "Pivot grain or model changed.")
    catalog = board.catalogs[unit["dashboardModel"]["subjectId"]]
    require({f["key"]: f["title"] for f in catalog if f["key"] in FIELDS and f["org_param_type"] == 2}
            == FIELDS, "The current subject does not provide the reviewed physical dimensions.")
    return uid


def verify_controls(board, target, uid, leaves, *, before):
    fs = board.units[uid]["unitFilterList"]
    layout = block(board.schema, uid)["filterConfigList"]
    keys = [f["filterUnitId"] for f in fs]
    require([f["fieldId"] for f in fs] == list(FIELDS) == [f["fieldId"] for f in layout]
            and keys == [f["filterUnitId"] for f in layout] == list(leaves) and len(set(keys)) == 4,
            "Layout and pivot filter identities disagree.")
    if target == PROD:
        require([f["format"]["displayFilterName"] for f in fs] == NAMES
                and all(f["format"]["isDisplayFilter"] == 1 and not f["format"].get("filterValue")
                        and not f["format"].get("defaultFilterValue") and f["format"]["multipleFilter"] == 1
                        and f["format"]["condition"] == "in" and not f["format"].get("dynamicsFilter")
                        for f in fs), "Unexpected production filter settings.")
        if before:
            require(keys == ORIGINAL, "The control identifiers changed since review.")
    for i, f in enumerate(fs):
        key = keys[i]
        wanted = OLD[i] if before and target == PROD else f["fieldId"]
        require(leaves[key]["unitDimensionList"][0]["fieldId"] == wanted, "Unexpected leaf dimension.")
        require(sum(1 for obj in _walk_dicts(board.schema) if obj.get("filterUnitId") == key) == 1
                and all(key not in json.dumps(item) for other, item in board.units.items() if other != uid),
                "A local filter could be shared.")


def leaf_config(field):
    result = deepcopy(field)
    result.pop("filterUnitId")
    result.pop("uniqueKeyWithTimeStamp", None)
    result["sortValue"] = "asc"
    result["format"]["dimensionType"] = "row"
    require(result["fieldId"] in FIELDS and result["fieldType"] == 2
            and result["showName"] == FIELDS[result["fieldId"]]
            and result["format"]["orgParamType"] == 2 and not result["format"].get("definition"),
            "Unexpected filter source.")
    return result


def project(board, uid, ids):
    require(len(ids) == len(set(ids)) == 4 and all(re.fullmatch(r"filter_\d+", k)
            and k not in json.dumps(board.schema) for k in ids), "New IDs must be fresh.")
    desired = deepcopy(board)
    for fields in (desired.units[uid]["unitFilterList"], block(desired.schema, uid)["filterConfigList"]):
        require([f["fieldId"] for f in fields] == list(FIELDS), "Field set drifted.")
        for f, key in zip(fields, ids):
            f["filterUnitId"] = key
    desired.config["dashboardHtmlJson"] = json.dumps(desired.schema, ensure_ascii=False, separators=(",", ":"))
    return desired


def protected_state(board):
    return dict(config=sha(q.config_state(board.config)), units=q.unit_hashes(board.units),
                catalog=sha(board.catalogs), formulas=sha(board.formulas))


def leaf_hash(leaves):
    return {k: sha(q.stable_unit(v)) for k, v in leaves.items()}


def get_public(page, target, folder):
    if target == SANDBOX:
        versions = q.post_json(page, q.VERSION_LIST_API, {"id": target.dashboard_id})["data"]
        require(versions == [], "Sandbox must be unpublished.")
        return None
    public = q.capture_public(page, target, folder)
    public_leaves = read_leaves(page, target, public, pivot(public, target))
    verify_controls(public, target, PIVOT, public_leaves, before=True)
    return dict(snapshot=q.fingerprints(public), leaves=leaf_hash(public_leaves))


def plan_state(page, target, folder, registry, build_proof):
    board = q.capture(page, target, "draft", folder)
    uid = pivot(board, target)
    leaves = read_leaves(page, target, board, uid)
    verify_controls(board, target, uid, leaves, before=True)
    public = get_public(page, target, folder)
    baseline = q.fingerprints(board)
    if target == PROD:
        require(public["snapshot"]["version"] == BASE_VERSION
                and public["snapshot"]["semantic_sha256"] == baseline["semantic_sha256"] == BASE_HASH
                and board.units[uid]["dashboardModel"]["subjectId"] == 225634, "Production baseline drifted.")
    specs = [leaf_config(f) for f in board.units[uid]["unitFilterList"]]
    plan = dict(artifact_type="PartnerFilterPlan", domain="qingcheng", dashboard_id=target.dashboard_id,
                name=target.dashboard_name, unit_id=uid, source=leaf_hash(leaves), baseline=baseline, public=public,
                sandbox_build=build_proof, registry_sha256=registry, adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                operation=OP, replace_only="filterUnitId in pivot and its layout; four new native dropdowns",
                allocate=[dict(field=f["fieldId"], title=f["format"]["displayFilterName"], dimension_sha256=sha(f))
                          for f in specs], writes=0)
    plan["plan_sha256"] = sha(plan)
    return plan, board, leaves


def assert_version(page, target, public):
    if target == SANDBOX:
        get_public(page, target, None)
    else:
        expect = public["snapshot"]
        require(q.active_version(page, target) == {k: expect[k] for k in ("version", "schema_sha256")},
                "Active version drift.")


def guard(page, target, expected, plan):
    require(load_capability_registry()["registry_sha256"] == plan["registry_sha256"], "Registry changed.")
    assert_version(page, target, plan["public"])
    cfg = q.checked_config(page, target, "draft")
    require(q.config_state(cfg) == q.config_state(expected.config), "Draft schema drift.")
    units = q.read_units(page, target, "draft", expected.schema)
    require(q.unit_hashes(units) == q.unit_hashes(expected.units), "Draft unit drift.")
    q.equal_unit(page, target, expected.units[plan["unit_id"]])
    return cfg


def restore(page, target, plan, before, desired, folder, receipt, journal):
    uid = plan["unit_id"]
    obs = receipt["writes"]
    assert_version(page, target, plan["public"])
    cfg = q.checked_config(page, target, "draft")
    now = q.config_state(cfg)
    if desired is not None and now == q.config_state(desired.config):
        guard(page, target, desired, plan)
        _write_dashboard_schema(page, target.dashboard_id, target.dashboard_name, before.schema, obs,
                                expected_schema_sha256=sha(desired.schema))
        q.record(receipt, journal)
    else:
        require(now == q.config_state(before.config), "Unrecognized layout during recovery.")
    live = q.fetch_edit_unit_detail(page, uid, target.dashboard_id, "draft")
    if q.stable_unit(live) != q.stable_unit(before.units[uid]):
        require(desired is not None and q.stable_unit(live) == q.stable_unit(desired.units[uid]),
                "Unrecognized unit during recovery.")
        partial = deepcopy(before)
        partial.units[uid] = desired.units[uid]
        guard(page, target, partial, plan)
        _write_unit_detail(page, target.dashboard_id, before.units[uid], obs)
        q.record(receipt, journal)
    restored = q.capture(page, target, "draft", folder)
    require(q.fingerprints(restored) == plan["baseline"] and
            leaf_hash(read_leaves(page, target, restored, uid)) == plan["source"]
            and get_public(page, target, folder) == plan["public"], "Baseline did not fully recover.")
    receipt.update(recovery="restored", restored_sha256=q.fingerprints(restored)["profile_sha256"],
                   retained_unmounted=receipt["allocated"])


def apply(page, target, plan, before, folder, receipt, journal):
    uid = plan["unit_id"]
    sb = target == SANDBOX
    allocations = receipt["allocated"]
    obs = receipt["writes"]
    desired = None
    success = False
    try:
        if sb:
            stale = deepcopy(before)
            stale.units[uid]["unitName"] += "_stale"
            try:
                guard(page, target, stale, plan)
            except q.UsageError as e:
                require(str(e) == "Draft unit drift." and not obs, "Drift check was inconclusive.")
                receipt["drift_rejected_without_write"] = True
            else:
                raise q.UsageError("Drift not rejected.")
        receipt["before_values"] = checks(page, before, uid, repaired=False, sandbox=sb)
        new_leaves = {}
        for i, field in enumerate(before.units[uid]["unitFilterList"]):
            cfg = guard(page, target, before, plan)
            require(leaf_hash(read_leaves(page, target, before, uid)) == plan["source"], "Old controls drifted.")
            dimension = leaf_config(field)
            require(sha(dimension) == plan["allocate"][i]["dimension_sha256"], "Allocation payload differs.")
            name = field["format"]["displayFilterName"]
            receipt.update(stage="allocate", pending_field=field["fieldId"])
            q.record(receipt, journal)
            response = _recorded_post(page, UPDATE_UNIT_API,
                                      dict(unitType="filter", unitName=name, unitDimensionList=[dimension],
                                           clientType=1, htmlId=cfg["htmlId"]), obs)
            fresh = response.get("data")
            require(isinstance(fresh, str) and re.fullmatch(r"filter_\d+", fresh) and fresh not in allocations
                    and fresh not in json.dumps(before.schema), "No fresh native filter ID.")
            allocations.append(fresh)
            receipt.pop("pending_field")
            q.record(receipt, journal)
            obj = q.fetch_edit_unit_detail(page, fresh, target.dashboard_id, "draft")
            require(obj["unitId"] == fresh and obj["unitType"] == "filter" and obj["unitName"] == name
                    and obj["dashboardModel"]["dashboardId"] == target.dashboard_id
                    and q.stable_unit(obj)["unitDimensionList"] == [dimension], "Allocated filter config mismatch.")
            new_leaves[fresh] = obj
        desired = project(before, uid, allocations)
        receipt.update(stage="link", projection=protected_state(desired), leaves=leaf_hash(new_leaves))
        q.record(receipt, journal)
        guard(page, target, before, plan)
        _write_unit_detail(page, target.dashboard_id, desired.units[uid], obs)
        q.equal_unit(page, target, desired.units[uid])
        receipt["stage"] = "save_layout"
        q.record(receipt, journal)
        partial = deepcopy(before)
        partial.units[uid] = desired.units[uid]
        guard(page, target, partial, plan)
        _write_dashboard_schema(page, target.dashboard_id, target.dashboard_name, desired.schema, obs,
                                expected_schema_sha256=sha(before.schema))
        receipt["stage"] = "validate"
        q.record(receipt, journal)
        after = q.capture(page, target, "draft", folder)
        require(protected_state(after) == protected_state(desired), "An unrelated configuration changed.")
        leaves = read_leaves(page, target, after, uid)
        require(leaf_hash(leaves) == receipt["leaves"], "Leaf content changed.")
        verify_controls(after, target, uid, leaves, before=False)
        receipt["result"] = q.fingerprints(after)
        q.record(receipt, journal)
        values = checks(page, after, uid, repaired=True, sandbox=sb)
        require(values["baseline"] == receipt["before_values"], "Unfiltered table changed.")
        require(get_public(page, target, folder) == plan["public"], "Published baseline changed during repair.")
        receipt.update(values=values, published_unchanged=True, stage="checked")
        success = True
    except Exception as exc:
        receipt["error"] = str(exc)[:180] if isinstance(exc, q.UsageError) and "://" not in str(exc) else type(exc).__name__
        receipt["failed_line"] = exc.__traceback__.tb_lineno
        receipt["status"] = "failed"
    if sb or not success:
        receipt.update(recovery="unverified")
        q.record(receipt, journal)
        restore(page, target, plan, before, desired, folder, receipt, journal)
    if success:
        receipt.update(ok=True, status="sandbox_verified_restored" if sb else "draft_verified")
    q.record(receipt, journal)


BUILD_RECEIPT = "dbbf97125e9bc8634263c3fddf8295dc40f7c4d1ca40c8310ddf740280359fc1"


def sandbox_proof(args):
    from ..dashboard_build import _diagnostic_errors, _core_api
    build = q.read_json_artifact(args.build_plan, "Sandbox build plan")
    receipt = q.read_json_artifact(args.build_receipt, "Sandbox build receipt")
    require(artifact_sha256(build, "dashboard_build_plan_sha256") == build["dashboard_build_plan_sha256"] == BUILD
            and artifact_sha256(receipt, "dashboard_build_receipt_sha256") == receipt["dashboard_build_receipt_sha256"] == BUILD_RECEIPT
            and not _diagnostic_errors(_core_api().validate_dashboard_build_receipt(receipt, build))
            and receipt["domain"] == "qingcheng" and receipt["ok"] and receipt["status"] == "applied"
            and receipt["dashboard_id"] == SANDBOX.dashboard_id and receipt["dashboard_name"] == SANDBOX.dashboard_name
            and receipt["target_folder"] == FOLDER, "Sandbox must be the exact verified build.")
    return dict(build=BUILD, receipt=BUILD_RECEIPT, profile=receipt["post_profile_sha256"])


def registry_for(target):
    reg = load_capability_registry()
    require_verified(reg, DEPENDENCIES)
    require(capability_by_operation(reg, "update_component_filter")["write_policy"] == "blocked",
            "The generic component-filter boundary changed.")
    if target == SANDBOX:
        return reg["registry_sha256"]
    return q.draft_registry_hash(OP, cmd_partner_filters, endpoints=ENDPOINTS, prerequisites=DEPENDENCIES)


def preflight(args, target, registry):
    require(args.domain == "qingcheng" and args.dashboard_id == target.dashboard_id
            and args.expected_dashboard_name == target.dashboard_name, "Wrong board, name or domain.")
    if target == PROD:
        reg, issues = q._core_api().validate_dashboard_domain_registration(target.dashboard_id, "qingcheng")
        require(reg["status"] == "registered" and not issues, "Unregistered Qingcheng dashboard.")
    if args.mode == "plan":
        return None, None
    plan = q.read_json_artifact(args.plan, "Partner filter plan")
    require(artifact_sha256(plan, "plan_sha256") == plan["plan_sha256"] == args.plan_sha256
            and plan["domain"] == "qingcheng" and plan["operation"] == OP and plan["registry_sha256"] == registry
            and plan["dashboard_id"] == target.dashboard_id and plan["name"] == target.dashboard_name
            and plan["adapter_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "Plan digest, target, registry or code differs.")
    if target == SANDBOX:
        require(args.mode == "test" and args.headed and args.confirm_sandbox_write, "Sandbox approval required.")
        return plan, None
    if args.mode == "apply":
        require(args.confirm_production_write, "Draft approval required.")
        return plan, None
    applied = q.read_json_artifact(args.apply_receipt, "Draft receipt")
    require(args.mode in ("publish", "verify") and args.release_registry_sha256 == registry
            and applied["receipt_sha256"] == args.receipt_sha256 == artifact_sha256(applied, "receipt_sha256")
            and applied["plan_sha256"] == plan["plan_sha256"] and applied["registry_sha256"] == registry
            and applied["status"] == "draft_verified" and applied["ok"] and applied["published_unchanged"]
            and not applied["published"] and applied["recovery"] == "not_needed"
            and len(applied["allocated"]) == 4 and len(applied["values"]["checks"]) == 6,
            "An exact successful draft receipt is required.")
    if args.mode == "publish":
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        require(args.confirm_publish and cap["phase"] == "publish" and cap["write_policy"] == "separate_confirmation"
                and cap["adapter"] == "read_dashboard.filter_edit.publish_dashboard", "Publish is not confirmed.")
    return plan, applied


def verify_online(page, plan, applied, folder, receipt):
    require(receipt["result"]["publish_status"] == "success" and receipt["apply_sha256"] == applied["receipt_sha256"]
            and receipt["plan_sha256"] == plan["plan_sha256"], "Unacknowledged release.")
    active = q.capture_public(page, PROD, folder)
    require(active.version != BASE_VERSION and q.semantic_sha256(active) == applied["result"]["semantic_sha256"],
            "Active version does not match the reviewed draft.")
    controls = read_leaves(page, PROD, active, pivot(active, PROD))
    require(list(controls) == applied["allocated"], "New version points to different dropdowns.")
    verify_controls(active, PROD, PIVOT, controls, before=False)
    public_values = checks(page, active, PIVOT, repaired=True, sandbox=False)
    require(q.active_version(page, PROD)["version"] == active.version, "Version changed during verification.")
    receipt.update(ok=True, status="published_verified", published=True, fully_verified=True, online=q.fingerprints(active),
                   online_leaves=leaf_hash(controls), values=public_values, version=active.version)


def release(page, args, plan, applied, folder, root):
    require(q.read_json_artifact(root / "apply.json", "Original journal") == applied, "Unrecognized receipt.")
    path = root / "release.json"
    if args.mode == "publish":
        draft = q.capture(page, PROD, "draft", folder)
        require(q.fingerprints(draft) == applied["result"] and get_public(page, PROD, folder) == plan["public"],
                "Draft or active version changed.")
        require(leaf_hash(read_leaves(page, PROD, draft, PIVOT)) == applied["leaves"], "Controls drifted.")
        checks(page, draft, PIVOT, repaired=True, sandbox=False)
        require(q.fingerprints(q.capture(page, PROD, "draft", folder)) == applied["result"]
                and get_public(page, PROD, folder) == plan["public"], "Release projection drifted.")
        guard(page, PROD, draft, plan)
        editor = q.parse_edit_url(page.url)
        html = editor["html_id"]
        require(editor["dashboard_id"] == PROD.dashboard_id and re.fullmatch(r"html_\d+", html or ""),
                "Wrong loaded editor.")
        cfg = q.checked_config(page, PROD, "draft")
        digest = q.publish_config_sha256(cfg, html)
        require(leaf_hash(read_leaves(page, PROD, draft, PIVOT)) == applied["leaves"], "Final filter drift.")
        fresh = q.checked_config(page, PROD, "draft")
        require(q.config_state(fresh) == q.config_state(draft.config) and q.publish_config_sha256(fresh, html) == digest
                and editor == q.parse_edit_url(page.url) and registry_for(PROD) == plan["registry_sha256"],
                "Final payload changed.")
        receipt = dict(artifact_type="PartnerReleaseReceipt", ok=False, published=False, fully_verified=False,
                       status="publish_requested_unverified", plan_sha256=plan["plan_sha256"],
                       apply_sha256=applied["receipt_sha256"], payload_sha256=digest, registry_sha256=plan["registry_sha256"])
        q.mark(path, receipt)
        q.write_json(receipt, args.output)
        receipt["result"] = q.publish_dashboard(page, fresh, "修复伙伴数据的年级、小组、顾问和渠道局部筛选器", html)
        q.record(receipt, path)
    else:
        receipt = q.read_json_artifact(path, "Original publication attempt")
        require(receipt["receipt_sha256"] == artifact_sha256(receipt, "receipt_sha256"), "Journal drifted.")
    verify_online(page, plan, applied, folder, receipt)
    q.record(receipt, path)
    return receipt


def execute(page, args, target, registry, folder, root, plan, applied, proof):
    menu = menu_folder_snapshot(fetch_dashboard_menu(page), **FOLDER)
    require([x["dashboard_id"] for x in menu["dashboards"] if x["dashboard_name"] == target.dashboard_name]
            == [target.dashboard_id], "Folder or board drift.")
    if args.mode in ("publish", "verify"):
        return release(page, args, plan, applied, folder, root)
    fresh, before, leaves = plan_state(page, target, folder, registry, proof)
    if target == SANDBOX:
        require(fresh["baseline"]["profile_sha256"] == proof["profile"], "Sandbox drift since creation.")
    if args.mode == "plan":
        return fresh
    require(plan == fresh, "Reviewed plan differs from the live baseline.")
    journal = root / "apply.json"
    receipt = dict(artifact_type="PartnerFilterReceipt", ok=False, published=False, registry_promoted=False,
                   status="starting", recovery="not_needed", writes=[], allocated=[], registry_sha256=registry,
                   plan_sha256=plan["plan_sha256"], baseline=plan["baseline"]["profile_sha256"])
    q.mark(journal, receipt)
    backup = dict(plan=plan, schema=before.schema, units=before.units, formulas=before.formulas,
                  catalogs=before.catalogs, profile=before.profile, leaves=leaves)
    path = root / "baseline.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(backup, stream, ensure_ascii=False)
    require(sha(q.read_json_artifact(path, "backup")) == sha(backup), "Backup mismatch.")
    receipt["backup_sha256"] = sha(backup)
    q.record(receipt, journal)
    try:
        apply(page, target, plan, before, folder, receipt, journal)
    finally:
        q.record(receipt, journal)
        q.write_json(receipt, args.output)
    return receipt


def cmd_partner_filters(args):
    target = SANDBOX if args.sandbox else PROD
    registry = registry_for(target)
    plan, applied = preflight(args, target, registry)
    proof = sandbox_proof(args) if target == SANDBOX else None
    digest = plan["plan_sha256"] if plan else "plan"
    root = q.RUNTIME_DIR / "partner-filter-attempts" / target.dashboard_id / digest
    require(not args.output.exists() and not args.output.resolve().is_relative_to(root.resolve()), "Choose an unused output.")
    folder = q.safe_artifact_dir(args.artifacts_dir)
    args.username, args.password = q.query_credentials(args.env_file)
    writing = args.mode in ("test", "apply", "publish")
    lock = q.dashboard_write_lock(q.RUNTIME_DIR, target.dashboard_id, digest, registry) if writing else nullcontext()
    with lock, q.import_playwright()() as pw:
        if writing:
            root.mkdir(exist_ok=True, parents=True)
            require(registry_for(target) == registry, "Registry changed while acquiring lock.")
        browser, ctx = q.launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            q.open_edit_page(page, args, ctx, q.build_edit_url(target.dashboard_id))
            q.verify_query_identity(page, q.OWNER)
            require(q.parse_edit_url(page.url)["dashboard_id"] == target.dashboard_id, "Wrong editor identity.")
            result = execute(page, args, target, registry, folder, root, plan, applied, proof)
            q.write_json(result, args.output)
            require(q.read_json_artifact(args.output, "output") == result, "Output mismatch.")
            print(json.dumps({k: result[k] for k in ("ok", "status", "plan_sha256", "receipt_sha256",
                  "registry_sha256", "version", "recovery", "error", "failed_line") if k in result}))
            return 0 if result.get("ok", True) else 1
        finally:
            browser.close()
