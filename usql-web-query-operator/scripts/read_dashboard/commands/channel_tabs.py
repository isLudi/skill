"""Scoped addition of two native tabs in the market operations dashboard."""
from __future__ import annotations

import json
import re
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity

from ..common import write_json
from ..dashboard_change import _core_api
from ..dashboard_write_adapters import (
    UPDATE_UNIT_API, _recorded_post, _write_dashboard_schema, _write_filter_detail,
    canonical_sha256 as sha, find_component_node,
)
from ..draft_dimension_rebind import stable_unit
from ..edit_profile import (
    EDIT_API_ROOT, _collect_public_filter_units, build_edit_url, build_public_filter_snapshot,
    fetch_edit_unit_detail, open_edit_page,
)
from ..native_pivot_tabs import verify_pivot_tabs
from ..pivot_rebind import FIELD_LIST_GROUPS
from ..profile import default_unit_value_payload, fetch_dashboard_config, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash, require_verified
from ..write_capabilities import load_capability_registry
from .append_pivot_draft import _check_pivot, _draft, _fresh_field, _need, _read_profile, _snapshot_units

DOMAIN = "market_consultant"
OP = "append_market_channel_tabs_draft"
TARGET = "dashboard_3759973841100165121"
NAME = "运营侧数据看板"
SANDBOX = "运营侧分渠道联动验证沙箱"
SANDBOX_ID = "dashboard_4211854860462567425"
SANDBOX_BASE = "1da86b3c5a2feee9834445b40e2b0e5c268418c99b5823cbb61ab368010206da"
TAB = "node_ocmm5x8gaj95"
RELATION = "public_filter_relation_3791452476511903745"
LABELS = ["渠道汇总", "B站亚飞", "抖音私信", "KOC整体", "KOC自孵化", "KOC常规", "APP", "朱博士"]
CHANNELS = [("安徽本地化", "西安直播安徽"), ("江苏本地化", "西安直播江苏-抖音")]
FIELDS = {"319190": "period_name", "319191": "channel_map", "319195": "jingli", "319192": "grade_1"}
FILTERS = {"319190": "public_filter_3791452476511903747", "319191": "public_filter_3791455441184706562",
           "319195": "public_filter_3791455441184706564", "319192": "public_filter_3791456040351399937"}
WRITE_PATHS = ["config/update/unit", "config/update/public/relation/unit", "config/save/dashboardHtml"]
STAGED_PLAN = "9d22a195dcd824b8bdc326adc1f1e7c682b0dc585d700898641071aa8ecd4474"
STAGED_RECEIPT = "9349ffa9d8b8661b6e9398a267294c21d1e97451caf797502325ad8b4cdb4eb4"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def one(items, label):
    items = list(items)
    _need(len(items) == 1, f"Expected one {label}, found {len(items)}.")
    return items[0]


def registry_hash(sandbox):
    prerequisites = ("create_pivot_component", "assemble_tab_slots", "append_same_model_pivot_to_draft",
                     "rebind_period_and_date_dimensions_draft", "update_tab_label")
    if sandbox:
        registry = load_capability_registry()
        require_verified(registry, prerequisites)
        return registry["registry_sha256"]
    return draft_registry_hash(
        OP, cmd_channel_tabs, endpoints=WRITE_PATHS, prerequisites=prerequisites, creates_resources=True,
    )


def preflight(args):
    sandbox = args.sandbox_receipt is not None
    _need(args.domain == DOMAIN and re.fullmatch(r"\d{8}期", args.check_period), "Invalid domain or check period.")
    _need(args.expected_dashboard_name == (SANDBOX if sandbox else NAME), "Unexpected dashboard name.")
    registration, errors = _core_api().validate_dashboard_domain_registration(TARGET, DOMAIN)
    _need(registration.get("status") == "registered" and not errors, "Market registration failed.")
    if sandbox:
        r = read(args.sandbox_receipt)
        # A separate, fully profiled sandbox. Its native filter lives in the first slot.
        # The creation receipt documents allocation only, never a successful build.
        _need(r["dashboard_id"] == args.dashboard_id == SANDBOX_ID and r["domain"] == DOMAIN
              and r["build_id"] == "market_channel_evidence_20261215"
              and _core_api().artifact_sha256(r, "dashboard_build_receipt_sha256") == r["dashboard_build_receipt_sha256"]
              and r["dashboard_build_receipt_sha256"] == "760de9a91210b9051bfeb25c62ab9caadd288313ebc8a7a88601eb5fd63e8709"
              and r["publish_boundary"]["published"] is False, "Require the exact isolated allocation receipt.")
    else:
        _need(args.dashboard_id == TARGET, "Only the registered market operations dashboard is supported.")
    registry = registry_hash(sandbox)
    if args.command == "plan-channel-tabs":
        return registry, None
    plan = read(args.plan)
    _need(args.command == "apply-channel-tabs" and sha(plan) == args.plan_sha256
          and plan["artifact_type"] == "MarketChannelTabsPlan" and plan["registry_sha256"] == registry
          and plan["domain"] == DOMAIN and plan["sandbox"] is sandbox and plan["version"] == "draft"
          and plan["publish"] is False and plan["dashboard_id"] == args.dashboard_id
          and plan["dashboard_name"] == args.expected_dashboard_name and plan["period"] == args.check_period,
          "Exact draft plan and target required.")
    _need((sandbox and args.confirm_sandbox_write and args.headed and not args.confirm_production_write)
          or (not sandbox and args.confirm_production_write and not args.confirm_sandbox_write),
          "A separate matching confirmation is required.")
    return registry, plan


def link(relation, before, added, subject, mapping):
    """Extend only the two paired target lists in both native representations."""
    result = deepcopy(relation)
    leaves = _collect_public_filter_units(result)
    _need(len(leaves) == len(mapping) and {f["unitId"] for f in leaves} == set(mapping.values()),
          "Shared filter identities differ.")
    _need(len(added) == 2 and len(set(before + added)) == len(before) + 2, "Unexpected target collision.")
    for leaf in leaves:
        for key in ("format", "relationUnit"):
            binding = leaf[key]
            param = one(binding["filterUnitParamList"], "filter binding")
            field = one(binding["unitConfig"]["unitDimensionList"], "filter dimension")
            _need(param["modelId"] == 2293 and param["subjectId"] == subject
                  and field["fieldId"] == param["fieldId"] and field["format"]["condition"] == "in"
                  and mapping.get(field["fieldId"]) == field["filterUnitId"] == leaf["unitId"],
                  "Filter subject or field mismatch.")
            for obj, prop in ((binding, "dashboardUnitList"), (param, "unitIdList")):
                targets = obj[prop]
                _need(isinstance(targets, list) and sorted(targets) == sorted(before), "Filter targets drifted.")
                obj[prop] = targets + added
    return result


def make_slot(source, label, uid, local, seed):
    slot = deepcopy(source)
    child = one(slot["children"]["value"], "slot child")
    grid = one(slot["layouts"], "slot layout")
    _need(child["componentName"] == "PivotTable" and slot["children"]["type"] == "JSSlot"
          and grid["i"] == ".$" + child["id"] and grid["x"] == grid["y"] == 0
          and grid["w"] > 0 and grid["h"] > 0, "Unknown native slot shape.")
    key = sha([seed, label, "slot"])[:12]
    slot.update(key=key, label=label)
    slot["children"].update(id="node_" + key, name="slot_" + key)
    child["id"] = "node_" + sha([seed, label, "pivot"])[:14]
    grid["i"] = ".$" + child["id"]
    child["props"]["settings"].update(unitId=uid, componentName=label, isShowComponentName=False,
                                       filterConfigList=[deepcopy(local)], refreshKey=sha([uid, seed])[:18])
    return slot


def projection(schema, tab_id, created, seed):
    result = deepcopy(schema)
    slots = find_component_node(result, tab_id)["props"]["list"]
    _need(len(created) == 2, "Only a pair of new tabs is supported.")
    for (uid, local), (label, value) in zip(created, CHANNELS, strict=True):
        _need(local["fieldId"] == "319191" and local["format"]["filterValue"] == [value],
              "Incorrect fixed channel.")
        slot = make_slot(slots[1], label, uid, local, seed)
        text = json.dumps(result)
        _need(all(k not in text for k in (slot["key"], slot["children"]["value"][0]["id"], uid))
              and all(s["label"] != label for s in slots), "Slot or component collision.")
        slots.append(slot)
    return result


def fixed_filter(example, value):
    _need(value in dict(CHANNELS).values() and example["fieldId"] == "319191" and example["fieldType"] == 2,
          "Unexpected channel field.")
    field = _fresh_field(example, "319191")
    field.pop("filterUnitId", None)
    fmt = field["format"]
    _need(fmt["isDisplayFilter"] == 0 and fmt["isSelectAll"] == 0 and fmt["condition"] == "in"
          and not fmt["dynamicsFilter"] and fmt["filterType"] == ["detailFilter"]
          and fmt["filterValue"] == ["B站信息流-亚飞"] and not fmt.get("defaultFilterValue"),
          "Unexpected reference channel predicate.")
    fmt["filterValue"] = [value]
    return field


def pivot_payload(src, label, field):
    _need(src["modelId"] == 2293 and src["unitType"] == "u_pivot"
          and field["format"]["filterValue"] == [dict(CHANNELS)[label]], "Unexpected pivot binding.")
    new = dict(unitType="u_pivot", unitName=label, modelId=2293, format=deepcopy(src["format"]),
               description=src.get("description") or "", unitFilterList=[field])
    for group in FIELD_LIST_GROUPS:
        if group != "unitFilterList":
            new[group] = [_fresh_field(f, f["fieldId"]) for f in src[group]]
    return new


def control(page, uid, filters, local=None):
    payload = default_unit_value_payload(uid, 100)
    if local is not None:
        _need(local["fieldId"] == "319191" and local.get("filterUnitId")
              and len(local["format"]["filterValue"]) == 1, "Invalid fixed predicate.")
        payload["filterList"] = [dict(paramId=local["fieldId"], filterUnitId=local["filterUnitId"],
                                      filterValue=local["format"]["filterValue"], orgParamType=2, isSelectAll=0)]
    payload.update(isConfig=True, versionId="draft", publicFilterList=[
        dict(paramId=k, fieldId=k, filterUnitId=fid, filterValue=[value],
             condition="in", orgParamType=2, isSelectAll=0) for k, fid, value in filters])
    response = post_json(page, EDIT_API_ROOT + "/value/unit", payload, timeout_ms=60000)
    table = response["data"][uid]
    _need(table["unitId"] == uid and not table.get("error") and table.get("hasMore") is False,
          "Incomplete or mismatched pivot result.")
    return table


def totals(table, first, value, names):
    ids = {t["name"]: str(t["paramId"]) for t in table["title"]}
    rows = table["data"]
    _need(len(ids) == len(table["title"]) and rows and {r[first] for r in rows} == {value},
          "Unexpected pivot grain or filter value.")
    result = {}
    for name in names:
        key = ids[name]
        count = sum(Decimal(str(r[key])) for r in rows)
        if table.get("totalData"):
            _need(count == Decimal(str(table["totalData"][key])), f"Incorrect total for {name}.")
        _need(count.is_finite() and count == int(count), "Invalid count.")
        result[name] = int(count)
    return result


def checks(page, plan, uids=None):
    p = plan["period"]
    filt = plan["filter_ids"]
    period = ("319190", filt["319190"], p)
    results = []
    for index, (title, channel) in enumerate(CHANNELS):
        if uids:
            uid = uids[index]
            local = one(fetch_edit_unit_detail(page, uid, plan["dashboard_id"], "draft")["unitFilterList"],
                        "persisted channel predicate")
            _need(local["format"]["filterValue"] == [channel], "Channel predicate changed.")
        if plan["sandbox"]:
            if uids:
                table = control(page, uid, [period], local)
                _need(table["data"] and {r["319190"] for r in table["data"]} == {p},
                      "Sandbox period result mismatch.")
                negative = control(page, uid, [("319190", filt["319190"], "__no_period__")], local)
                _need(negative.get("data") == [], "Nonmatching period returned rows.")
                results.append(dict(title=title, period=p, rows=len(table["data"]), values=sha(table["data"])))
            continue
        match = ("319191", filt["319191"], channel)
        names = ("退前线索", "退后线索")
        summary = control(page, plan["members"][0], [period, match])
        expected = totals(summary, "319191", channel, names)
        _need(all(v > 0 for v in expected.values()), "Missing channel control.")
        item = dict(title=title, channel=channel, period=p, counts=expected)
        if uids:
            table = control(page, uid, [period], local)
            _need(totals(table, "319190", p, names) == expected, "Local channel total mismatch.")
            matched = control(page, uid, [period, match], local)
            _need(totals(matched, "319190", p, names) == expected, "Public channel total mismatch.")
            for key, negative in (("319191", CHANNELS[1-index][1]), ("319195", "__no_owner__"),
                                  ("319192", "__no_grade__")):
                empty = control(page, uid, [period, (key, filt[key], negative)], local)
                _need(empty.get("data") == [], "Nonmatching public filter returned rows: " + key)
            item.update(rows=len(table["data"]), values=sha(table["data"]), all_four_checked=True)
        results.append(item)
    return results


def staged_period(table, period, expected):
    # Public filters only reach units that are already members of their relation.
    # Before attachment validate the actual period row of the locally filtered unit.
    ids = {item["name"]: str(item["paramId"]) for item in table["title"]}
    row = one((r for r in table["data"] if r["319190"] == period), "staged period row")
    _need(len(ids) == len(table["title"]) == 22 and set(expected) == {"退前线索", "退后线索"}
          and all(Decimal(str(row[ids[k]])) == v for k, v in expected.items()),
          "The staged channel counts differ from the selected summary period.")


def recover_allocations(page, plan, schema, source, reference):
    """Only reuse the exact successful allocations made before any relation or layout save."""
    root = RUNTIME_DIR / "market-channel-attempts" / TARGET / STAGED_PLAN
    old = read(root / "backup.json")["plan"]
    receipt = read(root / "attempt.json")
    _need(sha(old) == STAGED_PLAN == receipt["plan_sha256"] and
          sha({k: v for k, v in receipt.items() if k != "receipt_sha256"}) == STAGED_RECEIPT == receipt["receipt_sha256"]
          and receipt["recovery"] == "baseline_verified" and receipt["status"] == "failed"
          and receipt["restored_profile_sha256"] == plan["profile_sha256"]
          and len(receipt["writes"]) == 4 and all(w["url_path"].endswith("/config/update/unit")
          and w["response_status"] == 200 for w in receipt["writes"]), "Cannot prove the original allocation.")
    _need(old.keys() == plan.keys() and all(plan[k] == old[k] for k in plan
          if k not in ("code_sha256", "registry_sha256", "controls")),
          "Allocation target, layout or units drifted.")
    resources = receipt["resources"]
    _need([r["kind"] for r in resources] == ["filter", "unit"] * 2
          and all(r["status"] == "created" and r["id"] not in json.dumps(schema) for r in resources),
          "Only unmounted confirmed units may be attached.")
    pairs = []
    for i, (label, channel) in enumerate(CHANNELS):
        uid, fid = resources[2*i+1]["id"], resources[2*i]["id"]
        detail = fetch_edit_unit_detail(page, uid, TARGET, "draft")
        local = fixed_filter(reference, channel)
        local["filterUnitId"] = fid
        payload = pivot_payload(source, label, local)
        _check_pivot(detail, payload, uid, plan["model"], channel)
        _need(stable_unit({k: detail[k] for k in payload}) == stable_unit(payload)
              and receipt["added_units"][i] == uid, "Staged field or format drift.")
        staged_period(control(page, uid, [], detail["unitFilterList"][0]), plan["period"],
                      plan["controls"][i]["counts"])
        pairs.append(dict(unit=uid, filter=fid, unit_sha256=sha(stable_unit(detail))))
    return dict(plan_sha256=STAGED_PLAN, receipt_sha256=STAGED_RECEIPT, pairs=pairs)


def published(page, args):
    if args.sandbox_receipt:
        return None
    current = fetch_dashboard_config(page, TARGET)
    _need(current["dashboardId"] == TARGET and current["dashboardName"] == NAME, "Wrong published dashboard.")
    return sha(parse_dashboard_html(current))


def original_units(units, relation):
    return sha({k: stable_unit(v) for k, v in units.items() if k != relation})


def inspect_live(page, args, artifacts, registry):
    did, name = args.dashboard_id, args.expected_dashboard_name
    sandbox = bool(args.sandbox_receipt)
    rich, profile = _read_profile(page, did, DOMAIN, artifacts)
    conf = _draft(page, did, name, require_edit=True)
    schema = parse_dashboard_html(conf)
    _need(len(conf["ownerList"]) == 1 and profile["dashboard_id"] == did
          and profile["dashboard_name"] == name, "Owner or target mismatch.")
    owner = conf["ownerList"][0]
    verify_query_identity(page, owner)
    tab = one((c for c in profile["components"] if c["component_type"] == "SingleTabs"
               and c["title"] == "分渠道转化数据"), "channel container")
    slots = tab["config"]["slots"]
    labels = ["基准一", "基准二"] if sandbox else LABELS
    _need([s["label"] for s in slots] == labels and (sandbox or tab["component_id"] == TAB)
          and not tab["config"]["hide_tab"], "The original tab structure has changed.")
    nodes = {c["component_id"]: c for c in profile["components"]}
    members = [one((nodes[k]["unit_id"] for k in s["component_ids"]
                    if nodes[k]["component_type"] == "u_pivot"), "slot pivot") for s in slots]
    _need([len(s["component_ids"]) for s in slots] == ([2, 1] if sandbox else [1]*8),
          "Unexpected additional slot member.")
    units = _snapshot_units(page, schema, did)
    source = units[members[1]]
    model = source["dashboardModel"]
    subject = model["subjectId"]
    _need(model == dict(applicationModelId=2293, modelType=2, dashboardId=did, subjectId=subject)
          and all(units[k]["dashboardModel"] == model and units[k]["unitType"] == "u_pivot" for k in members),
          "All reference pivots must share model and subject.")
    if sandbox:
        _need(subject == 222649 and SANDBOX_BASE == profile["profile_sha256"],
              "Sandbox subject is not isolated or baseline changed.")
        rid = one({f["relation_id"] for f in profile["public_filters"]}, "sandbox relation")
        targets = sorted(units.keys() - {rid})
        _need(len(targets) == 3 and set(members) < set(targets), "Unexpected sandbox members.")
        source_config = _draft(page, TARGET, NAME)
        _need(owner in source_config["ownerList"], "Owner mismatch.")
        example = fetch_edit_unit_detail(page, "unit_3864395442075807750", TARGET, "draft")
    else:
        _need(subject == 221250 and members[:2] == ["unit_4024959479235940353", "unit_3864395442075807750"]
              and len(source["unitMeasureList"]) == 17 and len(source["unitDimensionList"]) == 5,
              "Production template has drifted.")
        rid, targets, example = RELATION, list(members), source
    channel = one(example["unitFilterList"], "channel predicate")
    fields = one((ds["fields"] for ds in rich["dataset_fields"] if ds["subject_id"] == subject), "field tree")
    _need(all(len([f for f in fields if f["key"] == k and f["title"] == val and f["org_param_type"] == 2]) == 1
              for k, val in FIELDS.items()), "Unexpected physical field identity.")
    relation = units[rid]
    leaves = build_public_filter_snapshot({rid: relation})
    mapping = {f["field_id"]: f["filter_id"] for f in leaves}
    _need((sandbox and list(mapping) == ["319190"]) or (not sandbox and mapping == FILTERS),
          "Unexpected filter group.")
    _need(all(sorted(f["target_unit_ids"]) == sorted(targets) and f["operator"] == "in"
              and f["field_name"] == FIELDS[f["field_id"]] for f in leaves), "Bad filter membership.")
    binding = dict(artifact_type="MarketChannelTabsPlan", schema_version="1.0.0", domain=DOMAIN,
                   sandbox=sandbox, version="draft", publish=False, dashboard_id=did, dashboard_name=name,
                   registry_sha256=registry, code_sha256=sha(Path(__file__).read_text(encoding="utf-8")),
                   owner=owner, model=model, tab_id=tab["component_id"], labels=labels, members=members,
                   relation_id=rid, filter_ids=mapping, targets=targets, period=args.check_period,
                   profile_sha256=profile["profile_sha256"], schema_sha256=sha(schema),
                   original_units_sha256=original_units(units, rid), relation_sha256=sha(stable_unit(relation)),
                   published_sha256=published(page, args), reference_sha256=sha(stable_unit(channel)),
                   additions=[dict(label=k, channel=v) for k, v in CHANNELS],
                   sandbox_receipt_sha256=sha(read(args.sandbox_receipt)) if sandbox else None)
    placeholders = ["unit_pending0", "unit_pending1"]
    projected = link(relation, targets, placeholders, subject, mapping)
    preview = [(uid, fixed_filter(channel, value)) for uid, (_, value) in zip(placeholders, CHANNELS, strict=True)]
    sample = projection(schema, binding["tab_id"], preview, binding["schema_sha256"])
    binding["preview_sha256"] = sha([stable_unit(sample), stable_unit(projected)])
    binding["controls"] = checks(page, binding)
    if not sandbox:
        binding["allocation"] = recover_allocations(page, binding, schema, source, channel)
    return binding, schema, units, channel


def validate_profile(profile, plan, added):
    # The sandbox's first tab also contains its original public filter.
    verify_pivot_tabs(profile, container_id=plan["tab_id"], title="分渠道转化数据",
                      labels=plan["labels"] + list(dict(CHANNELS)), unit_ids=plan["members"] + added,
                      slot_sizes=[2, 1, 1, 1] if plan["sandbox"] else None)
    filters = [f for f in profile["public_filters"] if f["relation_id"] == plan["relation_id"]]
    _need({f["field_id"]: f["filter_id"] for f in filters} == plan["filter_ids"]
          and all(sorted(f["config"]["target_unit_ids"]) == sorted(plan["targets"] + added) for f in filters),
          "Filter membership readback failed.")


def apply_live(page, args, live, artifacts, receipt, journal):
    plan, base, units, example = live
    did, name, rid = plan["dashboard_id"], plan["dashboard_name"], plan["relation_id"]
    source = units[plan["members"][1]]
    before = units[rid]
    model = plan["model"]
    added, pivots, created = [], [], []
    after_schema, after_relation = None, None
    writes = receipt["writes"]

    def config():
        cfg = _draft(page, did, name, require_edit=True)
        _need(cfg["ownerList"] == [plan["owner"]], "Owner drifted.")
        return cfg

    def relation():
        return fetch_edit_unit_detail(page, rid, did, "draft")

    def assert_state(schema, rel):
        cfg = config()
        _need(sha(parse_dashboard_html(cfg)) == sha(schema), "Unexpected draft schema.")
        _need(stable_unit(relation()) == stable_unit(rel), "Unexpected shared filter state.")
        return cfg

    def preserved():
        originals = _snapshot_units(page, base, did)
        _need(original_units(originals, rid) == plan["original_units_sha256"]
              and published(page, args) == plan["published_sha256"], "Unrelated edits or published drift.")

    def allocate(payload, prefix):
        _need(did == SANDBOX_ID and plan["sandbox"], "The market draft must reuse its staged pair.")
        _need(payload["unitType"] == ("filter" if prefix == "filter" else "u_pivot")
              and not {"unitId", "id", "dashboardId", "htmlId"}.intersection(payload),
              "Only new units may be created.")
        assert_state(base, before)
        cfg = assert_state(base, before)
        resource = dict(kind=prefix, status="outcome_unknown")
        receipt["resources"].append(resource)
        write_json(receipt, journal)
        response = _recorded_post(page, UPDATE_UNIT_API, dict(**payload, clientType=1, htmlId=cfg["htmlId"]), writes)
        uid = response.get("data")
        _need(isinstance(uid, str) and re.fullmatch(prefix + r"_\d+", uid)
              and uid not in json.dumps(units) and uid not in json.dumps(base)
              and all(uid != x.get("id") for x in receipt["resources"]), "Resource identity is not new.")
        resource.update(status="created", id=uid)
        write_json(receipt, journal)
        return uid

    def save_filters(schema, current, expected):
        assert_state(schema, current)
        assert_state(schema, current)
        _write_filter_detail(page, did, expected, writes)
        assert_state(schema, expected)

    def save_schema(old, new, rel):
        assert_state(old, rel)
        _write_dashboard_schema(page, did, name, new, writes, expected_schema_sha256=sha(old))
        assert_state(new, rel)

    def verify_pivots():
        for uid, payload, (_, value) in zip(added, pivots, CHANNELS, strict=True):
            detail = fetch_edit_unit_detail(page, uid, did, "draft")
            _check_pivot(detail, payload, uid, model, value)
            _need(detail["unitFilterList"][0]["format"]["isDisplayFilter"] == 0, "Channel must remain fixed.")

    def recover():
        preserved()
        current = parse_dashboard_html(config())
        current_rel = relation()
        _need(current in (base, after_schema) and stable_unit(current_rel) in
              [stable_unit(v) for v in (before, after_relation) if v is not None],
              "Concurrent edit, cannot restore.")
        if current == after_schema:
            assert_state(after_schema, current_rel)
            _write_dashboard_schema(page, did, name, base, writes, expected_schema_sha256=sha(after_schema))
            # The platform can prune detached units from all target lists on save.
            current_rel = relation()
            _need(stable_unit(current_rel) in (stable_unit(before), stable_unit(after_relation)),
                  "Unexpected relation after restoring the original layout.")
            assert_state(base, current_rel)
        if stable_unit(current_rel) != stable_unit(before):
            save_filters(base, after_relation, before)
        assert_state(base, before)
        _, restored = _read_profile(page, did, DOMAIN, artifacts)
        _need(restored["profile_sha256"] == plan["profile_sha256"], "Baseline hash was not restored.")
        preserved()
        receipt.update(recovery="baseline_verified", restored_profile_sha256=restored["profile_sha256"])

    write_json(dict(plan=plan, units=units, schema=base), journal.with_name("backup.json"))
    preserved()
    _need(registry_hash(plan["sandbox"]) == plan["registry_sha256"], "Capabilities changed.")
    verify_query_identity(page, plan["owner"])
    try:
        for i, (title, value) in enumerate(CHANNELS):
            field = fixed_filter(example, value)
            if plan["sandbox"]:
                field["filterUnitId"] = allocate(dict(unitType="filter", unitName="channel_map",
                                                      unitDimensionList=[field]), "filter")
                payload = pivot_payload(source, title, field)
                uid = allocate(payload, "unit")
            else:
                saved = plan["allocation"]["pairs"][i]
                uid = saved["unit"]
                field["filterUnitId"] = saved["filter"]
                payload = pivot_payload(source, title, field)
                detail = fetch_edit_unit_detail(page, uid, did, "draft")
                _need(sha(stable_unit(detail)) == saved["unit_sha256"], "Staged pivot drift before attach.")
                field = detail["unitFilterList"][0]
                receipt.setdefault("reused_resources", []).append(saved)
            added.append(uid)
            pivots.append(payload)
            created.append((uid, field))
            _check_pivot(fetch_edit_unit_detail(page, uid, did, "draft"), payload, uid, model, value)
        after_relation = link(before, plan["targets"], added, model["subjectId"], plan["filter_ids"])
        after_schema = projection(base, plan["tab_id"], created, plan["schema_sha256"])
        receipt.update(expected_sha256=sha(after_schema), expected_relation_sha256=sha(stable_unit(after_relation)),
                       added_units=added, status="staged")
        write_json(receipt, journal)
        preserved()
        verify_pivots()
        if not plan["sandbox"]:
            _need(checks(page, plan) == plan["controls"], "Summary controls changed before linking.")
        save_filters(base, before, after_relation)
        receipt.update(status="filters_verified")
        write_json(receipt, journal)
        save_schema(base, after_schema, after_relation)
        rich, post = _read_profile(page, did, DOMAIN, artifacts)
        validate_profile(post, plan, added)
        verify_pivots()
        observed = checks(page, plan, added)
        if not plan["sandbox"]:
            _need([i["counts"] for i in observed] == [i["counts"] for i in plan["controls"]],
                  "Filtered values changed after save.")
        preserved()
        assert_state(after_schema, after_relation)
        write_json(rich, journal.with_name("verified-profile.json"))
        receipt.update(post_profile_sha256=post["profile_sha256"], controls=observed,
                       preserved_units=len(units)-1, targets_per_filter=len(plan["targets"])+2,
                       filter_count=len(plan["filter_ids"]), labels=plan["additions"],
                       published_sha256=plan["published_sha256"], published_unchanged=not plan["sandbox"])
    except Exception as exc:
        receipt.update(error=str(exc), status="failed", recovery="manual_review_required")
        write_json(receipt, journal)
        try:
            recover()
        except Exception as recovery_error:
            receipt.update(recovery_error=str(recovery_error))
        return
    if plan["sandbox"]:
        receipt.update(status="restoring", recovery="manual_review_required")
        write_json(receipt, journal)
        recover()
        receipt.update(ok=True, status="sandbox_verified_restored")
    else:
        receipt.update(ok=True, status="saved_draft_verified")


def cmd_channel_tabs(args):
    registry, planned = preflight(args)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            open_edit_page(page, args, context, build_edit_url(args.dashboard_id))
            live = inspect_live(page, args, artifacts, registry)
            if planned is None:
                write_json(live[0], args.output)
                print(json.dumps(dict(ok=True, plan_sha256=sha(live[0]), write_calls=0)))
                return 0
            drift = sorted(k for k in planned.keys() | live[0].keys() if planned.get(k) != live[0].get(k))
            _need(not drift and planned == live[0], "Plan drift: " + ", ".join(drift))
            folder = RUNTIME_DIR / "market-channel-attempts" / args.dashboard_id / args.plan_sha256
            folder.mkdir(parents=True, exist_ok=True)
            journal = folder / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, args.dashboard_id, args.plan_sha256, registry):
                receipt = dict(artifact_type="MarketChannelTabsReceipt", ok=False, published=False,
                               plan_sha256=args.plan_sha256, dashboard_id=args.dashboard_id, domain=args.domain,
                               pre_profile_sha256=planned["profile_sha256"], registry_sha256=registry,
                               automatic_delete_attempted=False, writes=[], resources=[], status="started")
                with journal.open("x", encoding="utf-8") as f:
                    json.dump(receipt, f)
                try:
                    apply_live(page, args, live, artifacts, receipt, journal)
                except Exception as exc:
                    receipt.update(ok=False, error=str(exc), status="stopped")
                receipt["orphaned_resources"] = ([] if receipt["status"] == "saved_draft_verified"
                                                  else deepcopy(receipt["resources"]))
                receipt["manual_cleanup_required"] = bool(receipt["orphaned_resources"])
                receipt["receipt_sha256"] = sha(receipt)
                write_json(receipt, journal)
                write_json(receipt, args.output)
        finally:
            browser.close()
    print(json.dumps({k: receipt.get(k) for k in ("ok", "status", "recovery", "error", "receipt_sha256")}))
    return 0 if receipt["ok"] else 1
