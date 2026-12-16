"""Group a verified Qingcheng pivot append in native tabs, with no unit writes."""
from __future__ import annotations

import copy
import json
import re

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity

from ..common import write_json
from ..dashboard_write_adapters import _write_dashboard_schema, canonical_sha256 as sha
from ..edit_profile import build_edit_url, extract_design_components, fetch_edit_unit_detail, open_edit_page
from ..native_pivot_tabs import grid, pivot_slots, template, verify_pivot_tabs
from ..profile import fetch_dashboard_config, parse_dashboard_html
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .append_pivot_draft import _draft, _need, _read_profile, _snapshot_units, _unit_config, _units_sha256
from .dataset_pivots import read, validate_selection, values

OP = "group_appended_pivots_in_tabs_draft"
TYPE = "AppendedPivotsTabPlan"


def checked_registry():
    return draft_registry_hash(
        OP, cmd_pivot_tabs, endpoints=("config/save/dashboardHtml",),
        prerequisites=("update_layout", "update_tab_label", "append_new_dataset_pivots_to_draft"),
    )


def previous(args):
    """Read the original allocation journal, never a caller-supplied component payload."""
    key = args.append_plan_sha256
    _need(args.domain == "qingcheng" and re.fullmatch(r"dashboard_\d+", args.dashboard_id)
          and re.fullmatch(r"[0-9a-f]{64}", key), "Invalid append identity.")
    root = RUNTIME_DIR / "dataset-pivot-attempts" / args.dashboard_id / key
    receipt, origin = read(root / "attempt.json"), read(root / "backup.json")["plan"]
    s = origin["selection"]
    validate_selection(s, args.domain)
    _need(receipt["artifact_type"] == "NewDatasetPivotAppendReceipt" and receipt["ok"] is True
          and receipt["status"] == "saved_draft_verified" and receipt["published"] is False
          and receipt["plan_sha256"] == key == sha(origin) and origin["domain"] == args.domain
          and origin["artifact_type"] == "NewDatasetPivotAppendPlan"
          and receipt["dashboard_id"] == args.dashboard_id == s["target_id"]
          and args.expected_dashboard_name == s["target_name"], "Not a verified matching append.")
    units = [v["unit"] for v in receipt["after_save"]]
    _need(len(units) == len(set(units)) == len(s["pivots"]) == 3
          and all(re.fullmatch(r"unit_\d+", uid) for uid in units)
          and [v["title"] for v in receipt["after_save"]] == [p["title"] for p in s["pivots"]],
          "Expected exactly three distinct reviewed units in the original order.")
    return origin, receipt, units, root


def tab_node(source, dest, tab_id, name, children, labels, seed):
    example = template(source, tab_id, expected_slots=3)
    target_map = dest["componentsMap"]
    packages = [x for x in source["componentsMap"] if x["componentName"] == "SingleTabs"]
    _need(len(packages) == 1 and packages[0]["exportName"] == "SingleTabs"
          and packages[0]["package"] == "taitan-components-pc", "Unknown tab package.")
    package = packages[0]
    _need(any(row.get("componentName") == "PivotTable" and row.get("package") == package["package"]
              and row.get("version") == package["version"] for row in target_map), "Pivot package version mismatch.")
    existing = [row for row in target_map if row["componentName"] == "SingleTabs"]
    _need(existing in ([], packages), "Conflicting tab package.")
    if not existing:
        target_map.append(copy.deepcopy(package))
    ident = "node_" + seed[:16]
    _need(ident not in json.dumps(dest), "Tab container identity collision.")
    result = dict(componentName="SingleTabs", id=ident, hidden=False, title="", isLocked=False,
                  condition=True, conditionGroup="")
    _need(len(children) == 3, "Expected the three reviewed pivots.")
    slot_keys = [sha([seed, index])[:10] for index in range(len(children))]
    slots = pivot_slots(children, labels, slot_keys, height=9)
    occupied = json.dumps(dest)
    for item in slots:
        slot = item["children"]
        _need(slot["id"] not in occupied and slot["name"] not in occupied, "Tab slot identity collision.")
    result["props"] = dict(list=slots, componentName=name, componentDesc="", hideTab=False, tabPosition="left",
                           componentOtherConfig=dict(componentPaddingType="wide", titleBottomMargin=14,
                               componentPadding={"padding" + side: "20px" for side in ("Top", "Bottom", "Left", "Right")}),
                           contentMargin=dict(componentMarginType="wide", componentMargin=16))
    _need(all(result["props"][k] == example["props"][k] for k in ("contentMargin", "componentOtherConfig")),
          "Reference container style drifted.")
    return result


def project(before, source, origin, units, details, reference_id, title):
    """Use the live position of the block. Preserve all unrelated nodes and relative geometry."""
    dest = copy.deepcopy(before)
    s = origin["selection"]
    root = grid(dest, s["container_id"])
    _need(not any(n["componentName"] == "SingleTabs" for n in root["children"]), "Grid already has tabs.")
    children = root["children"]
    by_unit = {n["props"].get("settings", {}).get("unitId"): n for n in children if n["componentName"] == "PivotTable"}
    present = [uid for uid in units if uid in by_unit]
    _need(present in (units, units[1:]), "Only a detached first pivot can be restored.")
    ordered = []
    for i, uid in enumerate(units):
        unit = details[uid]
        label = s["pivots"][i]["title"]
        node_id = origin["components"][i]["layout"]["i"].removeprefix(".$")
        node = by_unit.get(uid)
        if node is None:
            _need(i == 0 and node_id not in json.dumps(before) and uid not in json.dumps(before),
                  "Missing pivot already referenced elsewhere.")
            # Reuse the target's styling. No source dashboard field, filter or unit IDs are copied.
            node = copy.deepcopy(by_unit[units[1]])
            node["id"] = node_id
            node["props"]["settings"].update(unitId=uid, componentName=label, pageSize=unit["format"]["pageSize"],
                refreshKey=uid.removeprefix("unit_")[:13] + "_" + sha(uid)[:9],
                filterConfigList=_unit_config(unit)["unitFilterList"])
        settings = node["props"]["settings"]
        _need(not node["hidden"] and not node["isLocked"] and node["id"] == node_id
              and settings["componentType"] == "u_pivot" and settings["componentName"] == label == unit["unitName"]
              and settings["unitId"] == uid and settings["pageSize"] == unit["format"]["pageSize"]
              and [v["filterUnitId"] for v in settings["filterConfigList"]] ==
                  [v["filterUnitId"] for v in unit["unitFilterList"]], "Pivot or filter identity mismatch.")
        ordered.append(node)
    selected = {n["id"] for n in ordered}
    slots = root["props"]["layout"]
    block = [l for l in slots if l["i"].removeprefix(".$") in selected]
    start = min(l["y"] for l in block)
    end = max(l["y"] + l["h"] for l in block)
    _need(len(block) == len(present) and end - start == sum(l["h"] for l in block), "Pivots are not adjacent.")
    keys = [v["title"] for v in s["pivots"]]
    tab = tab_node(source, dest, reference_id, title, ordered, keys, sha([s["target_id"], units]))
    first = min(i for i, n in enumerate(children) if n["id"] in selected)
    children[:] = [n for n in children if n["id"] not in selected]
    children.insert(first, tab)
    first_slot = min(slots.index(l) for l in block)
    slots[:] = [l for l in slots if l not in block]
    height = 47
    for slot in slots:
        if slot["y"] >= end:
            slot["y"] += height - (end - start)
    slots.insert(first_slot, dict(i=".$" + tab["id"], x=0, y=start, w=20, h=height, minH=5, moved=False, static=False))
    grid(dest, s["container_id"])
    rows = extract_design_components(dest)
    for uid, slot in zip(units, tab["props"]["list"], strict=True):
        found = [r for r in rows if r.get("unit_id") == uid]
        _need(len(found) == 1 and found[0]["tab_id"] == slot["key"] and found[0]["container_id"] == tab["id"],
              "The projected native slot cannot resolve its pivot.")
    return dest, tab["id"]


def configuration(page, args):
    return parse_dashboard_html(_draft(page, args.dashboard_id, args.expected_dashboard_name, require_edit=True))


def published_hash(page, args):
    live = fetch_dashboard_config(page, args.dashboard_id)
    _need(live["dashboardId"] == args.dashboard_id and live["dashboardName"] == args.expected_dashboard_name,
          "Published dashboard identity mismatch.")
    return sha(parse_dashboard_html(live))


def read_units(page, args, schema, uids):
    result = _snapshot_units(page, schema, args.dashboard_id)
    for uid in uids:
        if uid not in result:
            result[uid] = fetch_edit_unit_detail(page, uid, args.dashboard_id, "draft")
    return result


def checked_values(page, details, uids, args):
    check = dict(period=args.check_period, expected_leads=args.expected_leads)
    return {uid: values(page, details[uid], check) for uid in uids}


def inspect_live(page, args, artifacts, registry):
    origin, receipt, uids, root = previous(args)
    s, model = origin["selection"], origin["dataset"]
    verify_query_identity(page, model["owner"])
    config = _draft(page, args.dashboard_id, args.expected_dashboard_name, require_edit=True)
    _need(model["owner"] in config["ownerList"], "Expected the dashboard and dataset owner.")
    baseline = parse_dashboard_html(config)
    published = published_hash(page, args)
    _, profile = _read_profile(page, args.dashboard_id, args.domain, artifacts)
    source = parse_dashboard_html(_draft(page, s["source_id"], s["source_name"]))
    _need(source == parse_dashboard_html(fetch_dashboard_config(page, s["source_id"]))
          and sha(source) == origin["source_schema"], "Source tab reference drifted.")
    data = read_units(page, args, baseline, uids)
    for uid in uids:
        item = data[uid]
        completed = root / (uid + ".complete.json")
        verified = read(completed if completed.exists() else root / (uid + ".initial.json"))
        _need(item["unitId"] == uid and item["unitType"] == "u_pivot" and item["dashboardModel"] == {
            "dashboardId": args.dashboard_id, "applicationModelId": model["model"],
            "subjectId": receipt["subject_id"], "modelType": 2,
        } and _unit_config(verified) == _unit_config(item), "A pivot changed after allocation: " + uid)
    projected, tab_id = project(baseline, source, origin, uids, data, args.reference_tab_id, args.title)
    plan = dict(artifact_type=TYPE, schema_version="1.0.0", version="draft", publish=False, domain=args.domain,
                registry_sha256=registry, dashboard_id=args.dashboard_id, dashboard_name=args.expected_dashboard_name,
                append_plan_sha256=args.append_plan_sha256, append_receipt_sha256=sha(receipt),
                profile_sha256=profile["profile_sha256"], baseline_sha256=sha(baseline),
                published_sha256=published, expected_sha256=sha(projected), units_sha256=_units_sha256(data),
                reference_tab_id=args.reference_tab_id, reference_sha256=sha(source),
                title=args.title, tab_id=tab_id, uids=uids, labels=[data[uid]["unitName"] for uid in uids],
                check_period=args.check_period, expected_leads=args.expected_leads,
                values=checked_values(page, data, uids, args))
    _need(sha(configuration(page, args)) == plan["baseline_sha256"], "Concurrent layout edit.")
    return plan, baseline, projected, data


def apply_layout(page, args, live, artifacts, receipt, journal):
    plan, before, after, units = live
    target = args.dashboard_id
    before_hash, after_hash = plan["baseline_sha256"], plan["expected_sha256"]

    def stable():
        current = read_units(page, args, configuration(page, args), plan["uids"])
        return _units_sha256(current) == plan["units_sha256"] and published_hash(page, args) == plan["published_sha256"]

    def save(layout, expected):
        _write_dashboard_schema(page, target, args.expected_dashboard_name, layout, receipt["writes"],
                                expected_schema_sha256=expected)

    _need(sha(before) == before_hash and sha(after) == after_hash and stable(), "Pre-save state mismatch.")
    write_json({"schema": before, "units": units, "plan": plan}, journal.with_name("backup.json"))
    receipt.update(status="saving")
    write_json(receipt, journal)
    try:
        save(after, before_hash)
        _need(sha(configuration(page, args)) == after_hash, "Saved layout differs from the projection.")
        rich, profile = _read_profile(page, target, args.domain, artifacts)
        verify_pivot_tabs(profile, container_id=plan["tab_id"], title=plan["title"],
                          labels=plan["labels"], unit_ids=plan["uids"])
        details = _snapshot_units(page, after, target)
        _need(_units_sha256(details) == plan["units_sha256"], "Unit or local filter drift.")
        checks = checked_values(page, details, plan["uids"], args)
        _need(checks == plan["values"] and stable() and sha(configuration(page, args)) == after_hash,
              "Value mismatch or concurrent edit.")
        write_json(rich, journal.with_name("verified-profile.json"))
        receipt.update(ok=True, status="saved_draft_verified", published_unchanged=True, values=checks,
                       post_profile_sha256=profile["profile_sha256"], preserved_units=len(details),
                       post_schema_sha256=after_hash, tab_id=plan["tab_id"], labels=plan["labels"])
    except Exception as exc:
        receipt.update(error=str(exc), status="failed", recovery="manual_review_required")
        write_json(receipt, journal)
        try:
            if sha(configuration(page, args)) == after_hash and stable():
                save(before, after_hash)
            _, restored = _read_profile(page, target, args.domain, artifacts)
            if (sha(configuration(page, args)) == before_hash and stable()
                    and restored["profile_sha256"] == plan["profile_sha256"]):
                receipt.update(recovery="baseline_verified")
        except Exception as recovery:
            receipt["recovery_error"] = str(recovery)


def preflight(args, registry):
    _need(re.fullmatch(r"node_\w+", args.reference_tab_id) and args.title.strip()
          and re.fullmatch(r"[^<>\x00-\x1f]{1,60}", args.title)
          and args.check_period.strip() and args.expected_leads > 0, "Invalid reference, title or check.")
    if args.command == "plan-pivot-tabs":
        return None
    plan = read(args.plan)
    _need(args.command == "apply-pivot-tabs" and args.confirm_production_write and plan["artifact_type"] == TYPE
          and plan["registry_sha256"] == registry and sha(plan) == args.plan_sha256
          and plan["publish"] is False and plan["version"] == "draft" and plan["domain"] == args.domain
          and plan["dashboard_id"] == args.dashboard_id and plan["dashboard_name"] == args.expected_dashboard_name
          and plan["append_plan_sha256"] == args.append_plan_sha256, "A confirmed exact draft-only plan is required.")
    return plan


def cmd_pivot_tabs(args):
    registry = checked_registry()
    requested = preflight(args, registry)
    previous(args)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            open_edit_page(page, args, context, build_edit_url(args.dashboard_id))
            live = inspect_live(page, args, artifacts, registry)
            if requested is None:
                write_json(live[0], args.output)
                print(json.dumps(dict(ok=True, writes=0, plan_sha256=sha(live[0]))))
                return 0
            _need(requested == live[0], "The draft, published version, bindings or check period drifted.")
            folder = RUNTIME_DIR / "pivot-tab-attempts" / args.dashboard_id / args.plan_sha256
            folder.mkdir(parents=True, exist_ok=True)
            journal = folder / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, args.dashboard_id, args.plan_sha256, registry):
                result = dict(artifact_type="AppendedPivotsTabReceipt", ok=False, published=False, writes=[],
                              plan_sha256=args.plan_sha256, dashboard_id=args.dashboard_id, journal=str(journal))
                with journal.open("x", encoding="utf-8") as f:
                    json.dump(result, f)
                try:
                    apply_layout(page, args, live, artifacts, result, journal)
                except Exception as exc:
                    result.update(error=str(exc), status="pre_write_failed")
                write_json(result, journal)
                write_json(result, args.output)
        finally:
            browser.close()
    print(json.dumps({key: result.get(key) for key in ("ok", "status", "error", "recovery", "labels")}, ensure_ascii=False))
    return 0 if result["ok"] else 1
