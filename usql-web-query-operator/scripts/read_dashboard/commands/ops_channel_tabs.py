"""Retire only the two Qingcheng operations 公域 slots and their shared-target edges."""
from __future__ import annotations

from contextlib import nullcontext
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import re

from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from .. import qingcheng_ops_rebind as qc
from ..common import write_json
from ..dashboard_change import canonical_sha256 as sha, require_complete_profile
from ..dashboard_dataset_rebind import _iter_public_filter_leaves, require, stable_unit
from ..dashboard_write_adapters import (
    PUBLIC_FILTER_UPDATE_API, UPDATE_UNIT_API, _recorded_post, _write_dashboard_schema, _write_filter_detail,
)
from ..draft_guard import dashboard_write_lock, draft_registry_hash, require_verified
from ..edit_profile import build_edit_url, fetch_edit_unit_detail, profile_edit_dashboard
from ..native_pivot_tabs import pivot_slots
from ..profile import _walk_dicts, default_unit_value_payload, extract_component_units, parse_dashboard_html, post_json
from ..write_capabilities import load_capability_registry, capability_by_operation
from . import ops_native_filters as nf
from . import qingcheng_rates as q

OP = "retire_qingcheng_ops_public_tabs_draft"
TYPE = "QingchengOpsPublicTabPlan"
PROFILE = "qingcheng_ops_public_tabs"
SCOPE = dict(rebind_profile=PROFILE, domain="qingcheng", dashboard_id=qc.DASHBOARD,
             dashboard_name="青橙运营侧看板", owner="lvshuai01")
SB = {**SCOPE, "dashboard_id": nf.TEST_ID, "dashboard_name": nf.TEST_NAME}
LABELS = ["渠道汇总", "私域", "公域", "APP", "抖音私信"]
# Immutable membership of the original slots, including internal names different from visible labels.
TARGETS = (
    ("node_ocml28zcv2f", "分渠道过程数据", "hqd2", "node_ocmseoswis5", 2064),
    ("node_ocmsengva63", "分渠道转化数据", "b8fr", "node_ocmsengva61", 2460),
)
SB_TAB = "node_qc_ops_tab_probe"
SB_PUBLIC = "node_qc_ops_gone"
SB_DY = "node_qc_ops_dy"
PREREQUISITES = ("rebind_dashboard_dataset_draft", "update_layout", "create_pivot_component",
                 "create_public_filter", "create_tab_container", "assemble_tab_slots")
ENDPOINTS = ("config/update/public/relation/unit", "config/save/dashboardHtml")


def registry(sandbox):
    reg = load_capability_registry()
    require_verified(reg, PREREQUISITES)
    require(all(capability_by_operation(reg, k)["write_policy"] == "blocked"
                for k in ("update_component_filter", "bind_dataset")), "Generic capability policy differs.")
    if sandbox:
        return reg["registry_sha256"]
    return draft_registry_hash(OP, cmd_ops_channel_tabs, endpoints=ENDPOINTS, prerequisites=PREREQUISITES)


def tab(schema, node_id):
    matches = [v for v in _walk_dicts(schema["componentsTree"]) if v.get("id") == node_id]
    require(len(matches) == 1 and matches[0]["componentName"] == "SingleTabs", "Missing or duplicate container.")
    return matches[0]["props"]


def slot_unit(slot):
    children = slot.get("children") or {}
    nodes, layouts = children.get("value", []), slot.get("layouts", [])
    require(children.get("type") == "JSSlot" and len(nodes) == len(layouts) == 1
            and nodes[0].get("componentName") == "PivotTable" and layouts[0]["i"] == ".$" + nodes[0]["id"],
            "Mixed or ambiguous pivot slot.")
    return nodes[0]["props"]["settings"]["unitId"]


def without_slot(schema, node_id, title, labels, key, child_id, uid, expected):
    out = deepcopy(schema)
    container = tab(out, node_id)
    slots = container["list"]
    require(container["componentName"] == title and [x["label"] for x in slots] == labels
            and [slot_unit(s) for s in slots] == list(expected) and labels.count("公域") == 1
            and len({s["key"] for s in slots}) == len(slots), "Tab identity, order or membership drift.")
    index = labels.index("公域")
    lost = slots[index]
    require(lost["key"] == key and slot_unit(lost) == uid
            and lost["children"]["value"][0]["id"] == child_id, "Public slot or pivot identity drift.")
    slots.pop(index)
    require(uid not in json.dumps(out) and child_id not in json.dumps(out), "Detached pivot is referenced elsewhere.")
    return out


def unlink(relation, expected, removed, count):
    output = deepcopy(relation)
    leaves = _iter_public_filter_leaves(output)
    require(len(leaves) == count and removed in expected and len(expected) > 1, "Invalid filter topology.")
    for leaf in leaves:
        for copy in ("relationUnit", "format"):
            cfg = leaf[copy]
            params = cfg["filterUnitParamList"]
            require(len(params) == 1 and len(cfg["unitConfig"]["unitDimensionList"]) == 1
                    and cfg["unitConfig"]["unitDimensionList"][0]["fieldId"] == params[0]["fieldId"],
                    "Expected a single verified value source.")
            for obj, name in ((cfg, "dashboardUnitList"), (params[0], "unitIdList")):
                require(sorted(obj[name]) == sorted(expected) and obj[name].count(removed) == 1,
                        "Shared filter range drift.")
                obj[name] = [uid for uid in obj[name] if uid != removed]
    require(removed not in json.dumps(output), "The retired pivot is still a filter target.")
    return output


def snapshot(page, scope, folder):
    from .dataset_rebind_draft import _checked_config, _read_published_baseline
    did = scope["dashboard_id"]
    cfg = _checked_config(page, scope)
    require(cfg["ownerList"] == [scope["owner"]], "Owner drift.")
    schema = parse_dashboard_html(cfg)
    units = {}
    for c in extract_component_units(schema):
        uid = c.get("unit_id")
        if uid and uid not in units:
            units[uid] = fetch_edit_unit_detail(page, uid, did, "draft")
            require(units[uid].get("unitId") == uid, "Unit identity mismatch.")
    raw = profile_edit_dashboard(page=page, dashboard_id=did, html_id=None, edit_url=build_edit_url(did),
                                 version_id="draft", artifacts_dir=folder, debug_artifacts=False,
                                 include_dataset_fields=True, domain="qingcheng")
    p = require_complete_profile(raw, "Active operations dashboard")
    require(not raw["errors"] and not raw["binding_validation"]["errors"]
            and parse_dashboard_html(_checked_config(page, scope)) == schema, "Profile errors or schema drift.")
    if scope == SB:
        require(post_json(page, q.VERSION_LIST_API, {"id": did}).get("data") == [], "Sandbox must be unpublished.")
        public = None
    else:
        public = _read_published_baseline(page, scope)
        require(public and public["version_id"] == "version_4216400567902240768", "Unexpected active version.")
    return schema, units, p, public


def hashes(units):
    return {uid: sha(stable_unit(v)) for uid, v in units.items()}


def relation_guard(page, scope, ref):
    obj = fetch_edit_unit_detail(page, ref["unitId"], scope["dashboard_id"], "draft")
    require(stable_unit(obj) == stable_unit(ref), "Unexpected live shared-filter state.")


def change_relation(page, scope, old, new, log):
    require(old["unitId"] == new["unitId"], "Relationship ID changed.")
    relation_guard(page, scope, old)
    relation_guard(page, scope, old)
    _write_filter_detail(page, scope["dashboard_id"], new, log)
    relation_guard(page, scope, new)


def guard_schema(page, scope, expected):
    from .dataset_rebind_draft import _checked_config
    cc = _checked_config(page, scope)
    require(parse_dashboard_html(cc) == expected, "Unexpected live layout.")
    return cc


def save(page, scope, old, new, log):
    guard_schema(page, scope, old)
    _write_dashboard_schema(page, scope["dashboard_id"], scope["dashboard_name"], new, log, sha(old))
    guard_schema(page, scope, new)


def sb_call(page, schema, payload, is_relation, receipt, record):
    prefix = "public_filter_relation" if is_relation else "unit"
    require(payload["unitType"] == ("public_filter_relation" if is_relation else "u_pivot"),
            "Unexpected temporary unit kind.")
    nf.guard_unit(page, SB, schema, receipt["_baseline_unit"])
    cc = nf.guard_unit(page, SB, schema, receipt["_baseline_unit"])
    entry = dict(kind=payload["unitType"], id=None, status="outcome_unknown", spec_sha256=sha(payload))
    receipt["allocated"].append(entry)
    record()
    result = _recorded_post(page, PUBLIC_FILTER_UPDATE_API if is_relation else UPDATE_UNIT_API,
                            {**payload, "htmlId": cc["htmlId"]}, receipt["observations"])
    data = result.get("data")
    key = data.get("unitId") if isinstance(data, dict) else data
    if isinstance(key, str) and re.fullmatch(r"[a-zA-Z][\w]{1,48}_\d+", key):
        entry.update(returned_id=key)
    entry["response_sha256"] = sha(result)
    record()
    require(isinstance(key, str) and re.fullmatch(prefix + r"_\d+", key)
            and key not in json.dumps(schema) and not any(e["id"] == key for e in receipt["allocated"]),
            "Unconfirmed test allocation.")
    entry.update(id=key, status="allocated")
    record()
    detail = fetch_edit_unit_detail(page, key, nf.TEST_ID, "draft")
    require(detail["unitType"] == payload["unitType"] and detail["unitId"] == key
            and detail["unitName"] == payload["unitName"], "Test unit readback differs.")
    if not is_relation:
        require(detail["dashboardModel"] == payload["dashboardModel"]
                and all(stable_unit(detail)[k] == stable_unit(payload)[k] for k in (
                    "unitMeasureList", "unitColumnDimensionList", "unitDimensionList", "unitFilterList")),
                "Unexpected test pivot field binding.")
    entry.update(status="read_back", unit_sha256=sha(stable_unit(detail)))
    record()
    return detail


def sandbox_unit(original, name, tree):
    clone = deepcopy(original)
    for k in ("unitId", "id", "modelName"):
        clone.pop(k, None)
    clone.update(unitName=name, unitFilterList=deepcopy(tree), clientType=1)
    for o in _walk_dicts(clone):
        o.pop("uniqueKeyWithTimeStamp", None)
    return clone


def sandbox_shared(ids):
    common = dict(dataType=2, definition=[], isAggregation=False, changeParamType=2, orgParamType=2,
                  filterType=["detailFilter"])
    param = dict(fieldId="694574", fieldType=2, showName="qici", modelId=3761, subjectId=226104,
                 format=common, unitIdList=list(ids))
    fmt = dict(common, isDisplayFilter=1, displayFilterName="期次", multipleFilter=1, condition="in",
               filterValue=[], isSelectAll=0, isShowName=1, isNotNull=0, isNotNullStr=0, isExclude=0,
               defaultFilterValue=[], dynamicsFilter=False, autoSearchDefaultValue=False, sortValue="desc", options=[])
    field = dict(fieldId="694574", fieldType=2, sortValue="desc", showName="qici", format=fmt)
    leaf = dict(unitName="期次", isEditName=True, format=dict(isDisplayFilter=1, dashboardUnitList=list(ids)),
                relationUnit=dict(filterUnitParamList=[param], unitConfig=dict(unitDimensionList=[field])))
    return dict(unitName="全局筛选器", unitType="public_filter_relation", relationType="public",
                unitList=[dict(relationType="and", unitList=[leaf])], clientType=1)


def sandbox_layout(source, gone, dy, relation):
    result = deepcopy(source)
    grid = result["componentsTree"][0]["children"][0]
    main, = grid["children"]
    children = [main]
    for ident, item in ((SB_PUBLIC, gone), (SB_DY, dy)):
        other = deepcopy(main)
        other["id"] = ident
        other["props"]["settings"].update(unitId=item["unitId"], componentName=item["unitName"],
            filterConfigList=deepcopy(item["unitFilterList"]), refreshKey=sha(item["unitId"])[:14])
        children.append(other)
    slots = pivot_slots(children, ["渠道汇总", "公域", "抖音私信"], ["qc_all", "qc_public", "qc_dy"], height=8)
    node = dict(componentName="SingleTabs", id=SB_TAB, hidden=False, title="", isLocked=False, condition=True,
                conditionGroup="", props=dict(list=slots, componentName="渠道验证", componentDesc="",
                hideTab=False, tabPosition="right", componentOtherConfig=dict(componentPaddingType="narrow",
                titleBottomMargin=14, componentPadding={"padding"+k: "10px" for k in ("Top","Bottom","Left","Right")}),
                contentMargin=dict(componentMarginType="wide", componentMargin=16)))
    header = dict(componentName="GlobalFilter", id="node_qc_ops_scope", hidden=False, title="", isLocked=False,
                  condition=True, conditionGroup="", props=dict(themeType="default", backgroundColor="rgb(255, 255, 255)",
                  settings=dict(showSearchBtn=False, affixed=False, unitId=relation["unitId"],
                  componentType="public_filter_relation", componentName="全局筛选器"),
                  componentOtherConfig=dict(componentPaddingType="wide", componentPadding={
                      "padding"+k: "8px" for k in ("Top","Bottom","Left","Right")})))
    grid["children"] = [header, node]
    grid["props"]["layout"] = [dict(w=20, h=h, x=0, y=y, i=".$"+child["id"], minH=5, moved=False, static=False)
                               for child, h, y in ((header,5,0),(node,28,5))]
    return result


def test_conditions():
    fields = [nf.proof_field(x) for x in ("717733", "694575", "694583")]
    for f, value in zip(fields, ("信息流", "抖音私信")):
        f["format"].update(isDisplayFilter=0, isSelectAll=0, filterValue=[value])
    return fields


def condition(f, value):
    return dict(paramId=f["fieldId"], fieldId=f["fieldId"], filterUnitId=f["filterUnitId"],
                filterValue=[value], condition="in", orgParamType=2, isSelectAll=0)


def test_results(page, units, relation, dy_id):
    from .dataset_rebind_draft import UNIT_VALUE_API
    leaf, = _iter_public_filter_leaves(relation)
    observed = {}
    for uid in units:
        payload = default_unit_value_payload(uid, 500)
        payload.update(isConfig=True, versionId="draft", publicFilterList=[dict(
            paramId="694574", fieldId="694574", filterUnitId=leaf["unitId"], filterValue=["20261106期"],
            condition="in", orgParamType=2, isSelectAll=0)])
        kinds = ["period", "group", "douyin"] if uid == dy_id else ["period"]
        for index, kind in enumerate(kinds):
            if index:
                field = units[uid]["unitFilterList"][0]["childrenList"][index-1]
                payload["filterList"].append(condition(field, field["format"]["filterValue"][0]))
            result = post_json(page, UNIT_VALUE_API, payload, timeout_ms=45000)["data"][uid]
            require(result["unitId"] == uid and result.get("errorCode") in (None,0) and not result.get("error")
                    and result.get("data") and not result.get("hasMore"), "Incomplete period check.")
            observed[uid + "/" + kind] = str(result["totalData"]["9931034303686656"])
    require(Decimal(observed[dy_id + "/douyin"]) == 498 and Decimal(observed[dy_id + "/group"]) == 529,
            "The two Douyin conditions were not independently effective.")
    return observed


def run_sandbox(page, folder, plan, receipt, record):
    from .dataset_rebind_draft import _checked_config
    schema, unit, profile = nf.proof_snapshot(page, folder)
    require(sha(schema) == nf.TEST_SCHEMA and sha(stable_unit(unit)) == nf.TEST_UNIT
            and profile == nf.TEST_PROFILE, "Sandbox baseline drift.")
    receipt["_baseline_unit"] = unit
    log = receipt["observations"]
    original = lambda: nf.guard_unit(page, SB, schema, unit)
    states = [schema]
    relation = None
    try:
        try:
            nf.guard_unit(page, SB, schema, {**unit, "unitName": "stale"})
        except UsageError as exc:
            require("parent drift" in str(exc) and not log, "No conclusive drift refusal.")
            receipt["zero_write_drift_rejected"] = True
        else:
            raise UsageError("Stale baseline accepted.")
        receipt["before"] = nf.proof_values(page, [])
        fields = test_conditions()
        specs = [nf.leaf_spec(f) for f in fields]
        require(specs == plan["conditions"], "Reviewed conditions changed.")
        for field, spec in zip(fields, specs):
            field["filterUnitId"] = nf.allocate(page, nf.TEST_ID, spec, schema, original, receipt, record)
        group = nf.group_spec(unit, [x["filterUnitId"] for x in fields])
        gid = nf.allocate(page, nf.TEST_ID, group, schema, original, receipt, record)
        tree = [dict(filterUnitId=gid, showName="组合筛选", relationType="and",
                     childrenList=[{**x, "parentFilterId": gid} for x in fields])]
        gone = sb_call(page, schema, sandbox_unit(unit, "公域", []), False, receipt, record)
        dy = sb_call(page, schema, sandbox_unit(unit, "抖音私信", tree), False, receipt, record)
        pivots = {v["unitId"]: v for v in (unit, gone, dy)}
        ids = list(pivots)
        relation = sb_call(page, schema, sandbox_shared(ids), True, receipt, record)
        rid = relation["unitId"]
        initial = sandbox_layout(schema, gone, dy, relation)
        reduced = without_slot(initial, SB_TAB, "渠道验证", ["渠道汇总", "公域", "抖音私信"],
                               "qc_public", SB_PUBLIC, gone["unitId"], ids)
        after = unlink(relation, ids, gone["unitId"], 1)
        states.extend([initial, reduced])
        write_json(dict(initial=initial, reduced=reduced, relation=relation, after=after), folder / "slot-projections.json")
        original()
        save(page, SB, schema, initial, log)
        record()
        a, ua, pa, _ = snapshot(page, SB, folder)
        require(a == initial and hashes(ua) == hashes({**pivots, rid: relation}), "Sandbox mount differs.")
        receipt["loaded"] = pa["profile_sha256"]
        receipt["lookups"] = [nf.lookup(page, nf.TEST_ID, f["filterUnitId"], s) for f, s in zip(fields, specs)]
        receipt["lookups"].append(nf.lookup(page, nf.TEST_ID, gid, group))
        receipt["with_slot"] = test_results(page, pivots, relation, dy["unitId"])
        record()
        change_relation(page, SB, relation, after, log)
        save(page, SB, initial, reduced, log)
        record()
        b, ub, pb, _ = snapshot(page, SB, folder)
        remaining = {uid: v for uid, v in pivots.items() if uid != gone["unitId"]}
        require(b == reduced and hashes(ub) == hashes({**remaining, rid: after}), "Sandbox removal differs.")
        receipt["removed"] = pb["profile_sha256"]
        receipt["without_slot"] = test_results(page, remaining, after, dy["unitId"])
        require(all(receipt["with_slot"][k] == v for k, v in receipt["without_slot"].items()),
                "Unaffected period or Douyin values changed.")
        save(page, SB, reduced, initial, log)
        change_relation(page, SB, after, relation, log)
        c, uc, pc, _ = snapshot(page, SB, folder)
        require(c == initial and hashes(uc) == hashes(ua) and pc["profile_sha256"] == pa["profile_sha256"],
                "The original tab and its shared targets did not return.")
        receipt.update(restored_test_profile=pc["profile_sha256"], tested=True)
        record()
    finally:
        receipt.pop("_baseline_unit", None)
        record()
        require(post_json(page, q.VERSION_LIST_API, {"id": nf.TEST_ID}).get("data") == [], "Sandbox published.")
        live = parse_dashboard_html(_checked_config(page, SB))
        require(live in states and registry(True) == plan["registry_sha256"], "Unknown sandbox state.")
        if live != schema:
            nf.guard_unit(page, SB, live, unit)
            save(page, SB, live, schema, log)
        last, restored, digest = nf.proof_snapshot(page, folder)
        require(last == schema and stable_unit(restored) == stable_unit(unit) and digest == nf.TEST_PROFILE
                and ("before" not in receipt or nf.proof_values(page, []) == receipt["before"]),
                "Sandbox baseline or values did not return.")
        receipt.update(recovery="restored", restored_profile=digest, ok=bool(receipt.get("tested")))
        record()


def sandbox_plan(page, folder, stamp):
    schema, unit, profile = nf.proof_snapshot(page, folder)
    require(profile == nf.TEST_PROFILE and sha(schema) == nf.TEST_SCHEMA and sha(stable_unit(unit)) == nf.TEST_UNIT,
            "Unexpected V2 sandbox.")
    return dict(artifact_type=TYPE, domain="qingcheng", operation=OP, selection=SB, sandbox=True, published=False,
                registry_sha256=stamp, source_profile=profile, schema_sha256=nf.TEST_SCHEMA, unit_sha256=nf.TEST_UNIT,
                conditions=[nf.leaf_spec(f) for f in test_conditions()], slots=["渠道汇总", "公域", "抖音私信"],
                temporary_pivots=2, public_filters=["qici"], verification_period="20261106期",
                planned_actions=["mount", "unlink_public", "restore_public", "restore_sandbox"], writes=0)


def cmd_ops_channel_tabs(args, raw):
    """Dedicated dispatch inside the rebind CLI. A proof never confers production authority."""
    mode = args.rebind_mode
    sandbox = mode == "verify" or bool(getattr(args, "sandbox", False))
    scope = SB if sandbox else SCOPE
    selection = raw if mode == "plan" else raw.get("selection")
    require(args.domain == "qingcheng" and selection == scope and mode in ("plan", "verify", "apply"),
            "Unexpected channel tab target or mode.")
    require(not args.output.exists(), "Use a new output path.")
    stamp = registry(sandbox)
    if mode != "plan":
        require(raw.get("artifact_type") == TYPE and raw.get("operation") == OP and raw.get("sandbox") is sandbox
                and raw.get("plan_sha256") == sha({k: v for k, v in raw.items() if k != "plan_sha256"})
                and raw.get("registry_sha256") == stamp, "Reviewed tab plan mismatch.")
        require((mode == "verify" and sandbox and args.confirm_sandbox_write)
                or (mode == "apply" and not sandbox and args.confirm_production_write
                    and not args.confirm_sandbox_write and args.plan_sha256 == raw["plan_sha256"]),
                "Wrong confirmation or plan hash.")
    if not sandbox:
        from .dataset_rebind_draft import _validate_domain_registration
        _validate_domain_registration(qc.DASHBOARD, "qingcheng")
    folder = q.safe_artifact_dir(args.artifacts_dir)
    args.username, args.password = q.query_credentials(args.env_file)
    did = scope["dashboard_id"]
    locking = dashboard_write_lock(RUNTIME_DIR, did, raw["plan_sha256"], stamp) if mode != "plan" else nullcontext()
    with locking, q.import_playwright()() as pw:
        browser, ctx = q.launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            q.open_edit_page(page, args, ctx, build_edit_url(did))
            q.verify_query_identity(page, q.OWNER)
            require(q.parse_edit_url(page.url)["dashboard_id"] == did, "Wrong editor.")
            if sandbox:
                plan = sandbox_plan(page, folder, stamp)
            else:
                plan = production_plan(page, folder, stamp)
            plan["adapter_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            plan["plan_sha256"] = sha(plan)
            if mode == "plan":
                result = plan
            else:
                require(raw == plan and stamp == registry(sandbox), "Draft or adapter drift before write.")
                root = RUNTIME_DIR / "ops-channel-attempts" / did / plan["plan_sha256"]
                root.mkdir(parents=True, exist_ok=True)
                receipt = dict(artifact_type="QingchengOpsTabReceipt", operation=OP, dashboard_id=did,
                               ok=False, published=False, registry_promoted=False, automatic_delete_attempted=False,
                               plan_sha256=plan["plan_sha256"], registry_sha256=stamp, observations=[], allocated=[],
                               sandbox=sandbox, recovery="not_started")
                journal = root / "attempt.json"
                q.mark(journal, receipt)
                def record():
                    q.record(receipt, journal)
                try:
                    if sandbox:
                        write_json(dict(plan=plan, state=list(nf.proof_snapshot(page, folder)[:2])), root / "before.json")
                        run_sandbox(page, root, plan, receipt, record)
                    else:
                        run_production(page, root, plan, receipt, record)
                except Exception as exc:
                    receipt["error"] = str(exc)[:220] if isinstance(exc, UsageError) and "://" not in str(exc) else type(exc).__name__
                    receipt["error_line"] = exc.__traceback__.tb_lineno
                    receipt["ok"] = False
                record()
                result = receipt
            write_json(result, args.output)
            require(json.loads(args.output.read_text(encoding="utf-8")) == result, "Tab artifact readback error.")
            print(json.dumps({k: result[k] for k in ("ok", "plan_sha256", "receipt_sha256", "recovery",
                                                      "error", "error_line", "published", "writes") if k in result}))
            return 0 if result.get("ok", True) else 1
        finally:
            browser.close()


def project_retirement(schema, units):
    """Only the two middle 公域 slots, after conversion lookup completion and before the process switch."""
    desired = deepcopy(schema)
    keep = deepcopy(units)
    pivots = {k for k, v in units.items() if v.get("unitType") == "u_pivot"}
    require(pivots == qc.PANELS[2064].ids | qc.PANELS[2460].ids, "Original 19 pivots required.")
    for node, title, key, child, mid in TARGETS:
        panel = qc.PANELS[mid]
        removed = panel.channel_tabs[1]
        model = 2064 if mid == 2064 else 3761
        subject = 223966 if mid == 2064 else 226113
        require(all(units[u].get("modelId") == model and units[u]["dashboardModel"] == {
            "applicationModelId": model, "subjectId": subject, "dashboardId": qc.DASHBOARD, "modelType": 2,
        } for u in panel.ids), "Panel subject changed since review.")
        require(units[removed]["unitName"] == ("分渠道-公域" if mid == 2064 else "公域")
                and units[removed]["unitFilterList"][0]["childrenList"][0]["format"]["filterValue"] == ["公域"],
                "Not the original public-channel pivot.")
        if mid == 2460:
            from .ops_rebind_stage import index_tree
            _, preset = index_tree(units[panel.channel_tabs[3]]["unitFilterList"], panel.channel_tabs[3])
            require(len(preset) == 3, "Finish the conversion channel bindings first.")
        desired = without_slot(desired, node, title, LABELS, key, child, removed,
                               (panel.summaries[0], *panel.channel_tabs))
        rid = panel.relation_id
        old = units[rid]
        qc.checked_controls(panel, old, _iter_public_filter_leaves(old), model, subject)
        keep[rid] = unlink(old, panel.ids, removed, 4)
        qc.checked_controls(panel.retained(), keep[rid], _iter_public_filter_leaves(keep[rid]), model, subject)
        keep.pop(removed)
        require(removed not in json.dumps(keep), "Another component references the public pivot.")
    return desired, keep


def production_plan(page, folder, stamp):
    schema, units, profile, public = snapshot(page, SCOPE, folder)
    desired, kept = project_retirement(schema, units)
    return dict(artifact_type=TYPE, domain="qingcheng", operation=OP, selection=SCOPE, sandbox=False,
                registry_sha256=stamp, source_profile=profile["profile_sha256"], schema_sha256=sha(schema),
                before_units=hashes(units), after_units=hashes(kept), expected_schema=sha(desired), public=public,
                removed=[qc.PANELS[mid].channel_tabs[1] for *_, mid in TARGETS],
                target_slots=[x for x in LABELS if x != "公域"], shared_links_before=76, shared_links_after=68,
                verification_period="20261106期", comparison="ordered_totals_strict_decimal_and_display_v1",
                published=False, writes=0)


def check_retained_values(page, units, period):
    from .dataset_rebind_draft import UNIT_VALUE_API
    outcomes = {}
    for panel in qc.PANELS.values():
        source, = [leaf for leaf in _iter_public_filter_leaves(units[panel.relation_id])
                   if leaf["unitId"] == panel.period_id]
        dimension = source["format"]["unitConfig"]["unitDimensionList"][0]
        for uid in sorted(panel.retained().ids):
            unit = units[uid]
            request = default_unit_value_payload(uid, 100)
            request.update(isConfig=True, versionId="draft", publicFilterList=[condition(dimension, period)])
            if uid in panel.channel_tabs:
                for f in unit["unitFilterList"][0]["childrenList"]:
                    if f["format"].get("filterValue"):
                        value, = f["format"]["filterValue"]
                        request["filterList"].append(condition(f, value))
            raw = post_json(page, UNIT_VALUE_API, request, timeout_ms=45000)["data"][uid]
            qc.check_values(unit, raw, request["publicFilterList"])
            require(raw.get("errorCode") in (None, 0) and not raw.get("hasMore"), "Bad retained pivot value.")
            metric, = [f["fieldId"] for f in unit["unitMeasureList"] if f["showName"] == "线索量"]
            count = Decimal(str(raw["totalData"][metric]))
            if uid == qc.PANELS[2460].channel_tabs[3]:
                require(count == 498, "Conversion Douyin predicate mismatch.")
            totals = raw["totalData"]
            measures = [f["fieldId"] for f in unit["unitMeasureList"]]
            require(set(measures) == set(totals) - {"rowUnique"} and len(set(measures)) == len(measures),
                    "Unknown or missing total fields.")
            outcomes[uid] = dict(columns=len(raw["title"]), count=str(count), period=period,
                                 num_local_conditions=len(request["filterList"]), totals_sha256=sha(totals),
                                 ordered_totals=[totals[k] for k in measures])
    require(len(outcomes) == 17, "Missing retained pivot result.")
    return outcomes


def compare_totals(units, before, after):
    """Same headers and exact counts. Only sub-display binary summation noise may differ."""
    require(before.keys() == after.keys(), "Retained pivot set differs.")
    compared, differences, maximum = 0, [], Decimal("0")
    for uid, original in before.items():
        current = after[uid]
        metadata = ("columns", "count", "period", "num_local_conditions")
        require(all(original[k] == current[k] for k in metadata), f"Result scope or lead count changed on {uid}.")
        fields = units[uid]["unitMeasureList"]
        for field, old, new in zip(fields, original["ordered_totals"], current["ordered_totals"], strict=True):
            compared += 1
            if old is None or new is None:
                require(old is new, "A metric changed its null state.")
                continue
            left, right = Decimal(str(old)), Decimal(str(new))
            require(left.is_finite() and right.is_finite(), "Non-finite metric result.")
            if left == right:
                continue
            fmt = field["format"]
            places = fmt.get("decimalPlaces")
            label = field["showName"]
            require(type(places) is int and 0 <= places <= 6 and fmt.get("numberType") in (1, 2)
                    and label not in {"线索量", "8min人数", "当期人头转化", "综合人头转化", "当期订单转化",
                                      "综合订单转化", "退费人数", "一对一报名人数"},
                    f"Exact metric changed on {uid} ({label}).")
            scale = Decimal(1).scaleb(-places - (2 if fmt["numberType"] == 2 else 0))
            gap = abs(left - right)
            require(gap <= min(Decimal("1e-8"), max(abs(left), abs(right)) * Decimal("1e-14"))
                    and left.quantize(scale, rounding=ROUND_HALF_UP) == right.quantize(scale, rounding=ROUND_HALF_UP),
                    f"Metric or displayed total changed on {uid} ({label}).")
            differences.append(dict(unit=uid, field=field["fieldId"], gap=str(gap)))
            maximum = max(maximum, gap)
    return dict(count=compared, same_display=True, float_differences=differences, max_gap=str(maximum))


def run_production(page, folder, plan, receipt, record):
    from .dataset_rebind_draft import _read_published_baseline, _checked_config
    schema, units, profile, public = snapshot(page, SCOPE, folder)
    after, kept = project_retirement(schema, units)
    require(sha(schema) == plan["schema_sha256"] and sha(after) == plan["expected_schema"]
            and hashes(units) == plan["before_units"] and hashes(kept) == plan["after_units"]
            and public == plan["public"] and profile["profile_sha256"] == plan["source_profile"], "Draft drifted.")
    write_json(dict(schema=schema, units=units, profile=profile, plan=plan, after=after, kept=kept),
               folder / "baseline.json")
    backup = json.loads((folder / "baseline.json").read_text(encoding="utf-8"))
    require(sha(backup["schema"]) == plan["schema_sha256"] and hashes(backup["units"]) == plan["before_units"],
            "Tab baseline backup could not be verified.")
    receipt.update(source_profile=plan["source_profile"], backup_sha256=sha(backup), backup=str(folder / "baseline.json"))
    log, touched = receipt["observations"], []

    def guard(expected, objects):
        require(registry(False) == plan["registry_sha256"] and _read_published_baseline(page, SCOPE) == public,
                "Release or capability changed.")
        guard_schema(page, SCOPE, expected)
        for key, ref in objects.items():
            require(stable_unit(fetch_edit_unit_detail(page, key, qc.DASHBOARD, "draft")) == stable_unit(ref),
                    f"Unexpected draft unit {key}.")
        guard_schema(page, SCOPE, expected)

    staged = deepcopy(units)
    attempted_save = False
    try:
        receipt["before_checks"] = check_retained_values(page, units, plan["verification_period"])
        for panel in qc.PANELS.values():
            rid = panel.relation_id
            guard(schema, staged)
            touched.append(rid)
            receipt["stage"] = rid
            record()
            change_relation(page, SCOPE, units[rid], kept[rid], log)
            staged[rid] = kept[rid]
        guard(schema, staged)
        receipt["stage"] = "remove_two_slots"
        record()
        attempted_save = True
        save(page, SCOPE, schema, after, log)
        saved, actual, post, published = snapshot(page, SCOPE, folder)
        require(saved == after and hashes(actual) == hashes(kept) and published == public
                and post["theme"] == profile["theme"] and len(post["public_filters"]) == 8
                and sum(len(f["target_component_ids"]) for f in post["public_filters"]) == 68,
                "Unexpected draft, filter sharing or active version.")
        checks = check_retained_values(page, actual, plan["verification_period"])
        receipt["checks"] = checks
        record()
        receipt["comparison"] = compare_totals(actual, receipt["before_checks"], checks)
        require(receipt["comparison"]["count"] == 350, "Unexpected retained measure count.")
        guard(after, kept)
        receipt.update(ok=True, stage="saved_draft_verified", recovery="not_needed", removed=plan["removed"],
                       checks=checks, published_baseline_verified=True, post_profile_sha256=post["profile_sha256"],
                       post_schema_sha256=sha(saved), public=public)
    except Exception:
        receipt.update(recovery="unverified")
        record()
        if attempted_save:
            current = parse_dashboard_html(_checked_config(page, SCOPE))
            if current == after:
                guard(after, kept)
                save(page, SCOPE, after, schema, log)
            else:
                require(current == schema, "Unknown schema; no recovery overwrite.")
        for rid in reversed(touched):
            current = fetch_edit_unit_detail(page, rid, qc.DASHBOARD, "draft")
            if stable_unit(current) != stable_unit(units[rid]):
                guard_schema(page, SCOPE, schema)
                change_relation(page, SCOPE, kept[rid], units[rid], log)
        if touched:
            guard(schema, units)
            save(page, SCOPE, schema, schema, log)
        back, old, before, active = snapshot(page, SCOPE, folder)
        require(back == schema and hashes(old) == hashes(units) and active == public
                and before["profile_sha256"] == plan["source_profile"], "Restoration could not be verified.")
        receipt.update(recovery="restored", restored_profile=before["profile_sha256"])
        raise
