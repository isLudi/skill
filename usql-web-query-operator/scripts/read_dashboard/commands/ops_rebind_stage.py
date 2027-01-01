"""Bind the fixed Qingcheng ops panel's native filters inside the rebind transaction."""
from __future__ import annotations

from copy import deepcopy
import json
import re

from _shared.config import RUNTIME_DIR
from .. import qingcheng_ops_rebind as qc
from ..dashboard_change import canonical_sha256 as sha
from ..dashboard_dataset_rebind import (
    FILTER_RUNTIME_KEYS, OPERATION, PLAN_TYPE, RECEIPT_TYPE, _iter_public_filter_leaves, require,
    stable_unit, untouched_profile_projection,
)
from ..edit_profile import build_edit_url, fetch_edit_unit_detail, profile_edit_dashboard
from ..profile import _walk_dicts, parse_dashboard_html, post_json
from ..write_capabilities import SKILL_ROOT
from . import ops_native_filters as native

EVIDENCE = "references/dashboard_qingcheng_ops_native_filters_evidence_20261227.json"
PROOF_RECEIPT = "d6daf75370ef9f0282abd3ad003483c3d2f798a8ccfa5bafb7b7af859e7cd562"


def verified_proof():
    from .dataset_rebind_draft import require_allowlisted_capability
    cap = require_allowlisted_capability()
    require(any(x["source_path"] == EVIDENCE for x in cap["evidence"]), "Native control evidence missing.")
    proof = json.loads((SKILL_ROOT / EVIDENCE).read_text(encoding="utf-8"))
    checked = proof["second_check"]
    require(proof["operation"] == OPERATION and proof["sandbox_dashboard_id"] == native.TEST_ID
            and not proof["registry_promoted"] and not proof["published"]
            and checked["ok"] and checked["drift_blocked"] and checked["recovery"] == "restored"
            and checked["receipt"] == PROOF_RECEIPT
            and checked["profile_before"] == checked["profile_restored"] == native.TEST_PROFILE,
            "Sandbox evidence does not cover these native controls.")
    return sha(proof)


def fixed_ids(panel):
    return [uid for uid in panel.channel_tabs if uid in panel.ids] + ([qc.COURSE] if qc.COURSE in panel.ids else [])


def douyin_fields(fields, level_two_id):
    """Retain the group and its interactive team selector. Split only the original Douyin preset."""
    require(level_two_id in {"694575", "695196"} and len(fields) == 2 and fields[0]["showName"] == "channel_map_1"
            and fields[0]["format"]["filterValue"] == ["抖音私信"] and fields[0]["format"]["isDisplayFilter"] == 0
            and fields[1]["showName"] == "xiaozu", "Not the original Douyin group.")
    first, team = deepcopy(fields)
    second = deepcopy(first)
    second.update(fieldId=level_two_id, showName="channel_map_2", filterUnitId="new_douyin_channel")
    second.pop("uniqueKeyWithTimeStamp", None)
    for f, label, value in ((first, "渠道大类", "信息流"), (second, "渠道", "抖音私信")):
        f["format"].update(displayFilterName=label, filterValue=[value])
        for item in (f, f["format"]):
            for cache in FILTER_RUNTIME_KEYS:
                item.pop(cache, None)
            if "options" in item:
                require(item["options"] == [dict(label="抖音私信", value="抖音私信")], "Douyin option drift.")
                item["options"] = [dict(label=value, value=value)]
    return [first, second, team]


def nodes(tree):
    return [obj for obj in _walk_dicts(tree) if obj.get("filterUnitId")]


def index_tree(tree, uid):
    require(isinstance(tree, list) and len(tree) == 1, f"Missing native control tree: {uid}")
    group = tree[0]
    if uid == qc.COURSE:
        require("childrenList" not in group and group.get("fieldId") == "694575"
                and group["format"]["displayFilterName"] == "渠道"
                and group["format"]["isSelectAll"] == 1 and not group["format"].get("filterValue"),
                "Course dropdown is not the reviewed all-channels selection.")
        return None, [group]
    leaves = group.get("childrenList", [])
    if len(leaves) == 3:
        require(uid in {p.channel_tabs[3] for p in qc.PANELS.values()} and group.get("relationType") == "and"
                and [x.get("showName") for x in leaves] == ["channel_map_1", "channel_map_2", "xiaozu"]
                and [x["format"]["isDisplayFilter"] for x in leaves] == [0, 0, 1]
                and [x["format"]["filterValue"] for x in leaves] == [["信息流"], ["抖音私信"], []]
                and all(x["parentFilterId"] == group["filterUnitId"] for x in leaves),
                "Not the fixed Douyin leaf selection.")
        return group, leaves
    require(group.get("relationType") == "and" and len(leaves) == 2
            and all(x["parentFilterId"] == group["filterUnitId"] for x in leaves)
            and [x.get("showName") for x in leaves] == ["channel_map_1", "xiaozu"]
            and [x["format"]["isDisplayFilter"] for x in leaves] == [0, 1]
            and not leaves[1]["format"].get("filterValue"), "Unreviewed channel AND group.")
    return group, leaves


def inspect_sources(page, selection, schema, units, projected_units, projected_schema):
    panel = qc.validate_scope(selection, sandbox=False)
    mid, sid = selection["source_model_id"], selection["source_subject_id"]
    fields = {"channel_map_1": panel.source_channels[0], "channel_map_2": panel.source_channels[1],
              "xiaozu": "275420" if mid == 2064 else "388420"}
    review = dict(proof_sha256=verified_proof(), registry_sha256=native.registry_hash(), parents={})
    source_refs = [x["filterUnitId"] for u in units.values() for x in nodes(u.get("unitFilterList") or [])]
    layout_refs = [x["filterUnitId"] for x in nodes(schema)]
    for uid in fixed_ids(panel.retained()):
        unit = projected_units[uid]
        fields_tree = unit["unitFilterList"]
        layout = native.settings(projected_schema, uid)["filterConfigList"]
        group, leaves = index_tree(fields_tree, uid)
        _, layout_leaves = index_tree(layout, uid)
        expected = [x["filterUnitId"] for x in nodes(fields_tree)]
        require(expected == [x["filterUnitId"] for x in nodes(layout)]
                and all(source_refs.count(key) == layout_refs.count(key) == 1 for key in expected),
                "Local control is shared or its parent and schema disagree.")
        require([(x["fieldId"], x["format"]["displayFilterName"], x["format"].get("filterValue")) for x in leaves]
                == [(x["fieldId"], x["format"]["displayFilterName"], x["format"].get("filterValue")) for x in layout_leaves],
                "Projected local filter field, label or selection differs in the layout.")
        objects = {}
        for key in expected:
            raw = fetch_edit_unit_detail(page, key, qc.DASHBOARD, "draft")
            require(raw["unitId"] == key and raw["dashboardModel"]["dashboardId"] == qc.DASHBOARD,
                    "Native control belongs to another dashboard.")
            objects[key] = raw
        if group:
            base = objects[group["filterUnitId"]]
            require(base["unitType"] == "filter_relation" and base["format"]["relationType"] == "and"
                    and base["format"]["childrenUnitIdList"] == [x["filterUnitId"] for x in leaves]
                    and base["modelId"] == base["dashboardModel"]["applicationModelId"] == mid
                    and base["dashboardModel"]["subjectId"] == sid, "Old combination has drifted.")
            category = qc.CATEGORIES[panel.channel_tabs.index(uid)]
            require(leaves[0]["format"]["filterValue"] == [category], "Unexpected fixed channel.")
        for leaf in leaves:
            raw = objects[leaf["filterUnitId"]]
            dims = raw.get("unitDimensionList") or []
            require(raw["unitType"] == "filter" and len(dims) == 1
                    and dims[0]["fieldId"] == fields[leaf["showName"]]
                    and dims[0]["fieldType"] == 2 and dims[0]["format"]["orgParamType"] == 2
                    and all(dims[0]["format"].get(key) == leaf["format"].get(key)
                            for key in ("filterValue", "condition", "isDisplayFilter", "isSelectAll",
                                        "multipleFilter", "dynamicsFilter", "defaultFilterValue")),
                    "Unreviewed lookup source, condition, selection or visibility.")
        if uid == panel.channel_tabs[3]:
            leaves = douyin_fields(leaves, panel.target_channels[1])
            proposed = douyin_fields(layout_leaves, panel.target_channels[1])
            require([x["fieldId"] for x in proposed] == [x["fieldId"] for x in leaves],
                    "Expected the same nested Douyin dimensions on the layout and pivot.")
        review["parents"][uid] = {
            "before": {k: sha(stable_unit(v)) for k, v in objects.items()},
            "group": group["filterUnitId"] if group else None,
            "leaves": [{"old": f["filterUnitId"], "spec": native.leaf_spec(f)} for f in leaves],
        }
    return review


def mount_ids(unit, schema, replacements):
    """Replace the native references only, in both trees, retaining all options and parent links."""
    for tree in (unit["unitFilterList"], native.settings(schema, unit["unitId"])["filterConfigList"]):
        refs = nodes(tree)
        require(sorted(n["filterUnitId"] for n in refs) == sorted(replacements)
                and len(set(replacements.values())) == len(refs), "Non-bijective native filter tree.")
        for n in refs:
            n["filterUnitId"] = replacements[n["filterUnitId"]]
            if n.get("parentFilterId"):
                n["parentFilterId"] = replacements[n["parentFilterId"]]
            for key in FILTER_RUNTIME_KEYS:
                (n.get("format") or {}).pop(key, None)
        index_tree(tree, unit["unitId"])


def mount(page, live, projected_units, projected_schema, outcome, folder):
    from .dataset_rebind_draft import _read_published_baseline
    review = live.plan["native_controls"]
    require(review["proof_sha256"] == verified_proof() and review["registry_sha256"] == native.registry_hash(),
            "Native control evidence or registry drift.")
    journal = {"allocated": [], "observations": outcome["observations"], "plan_sha256": live.plan["plan_sha256"]}
    outcome["native_allocations"] = journal["allocated"]
    changes = outcome["native_replacements"] = {}
    log = folder / "native-filter-allocation.json"

    def record():
        native.write_journal(log, journal)

    def create(spec):
        try:
            return native.allocate(page, qc.DASHBOARD, spec, live.schema, guard, journal, record)
        finally:
            for entry in journal["allocated"]:
                if entry not in outcome["retained_resources"]:
                    outcome["retained_resources"].append(entry)

    record()
    for uid, row in review["parents"].items():
        pivot = projected_units[uid][0]

        def guard():
            return native.guard_unit(page, live.selection, live.schema, live.units[uid])

        require(_read_published_baseline(page, live.selection) == live.plan["published_baseline"],
                "Published version changed before filter binding.")
        for key, stamp in row["before"].items():
            for _ in range(2):
                require(sha(stable_unit(fetch_edit_unit_detail(page, key, qc.DASHBOARD, "draft"))) == stamp,
                        f"Lookup object drifted before replacement: {key}")
        panel = qc.PANELS[live.selection["source_model_id"]]
        if uid == panel.channel_tabs[3]:
            for tree in (pivot["unitFilterList"], native.settings(projected_schema, uid)["filterConfigList"]):
                holder = tree[0]
                holder["childrenList"] = douyin_fields(holder["childrenList"], panel.target_channels[1])
        group, leaves = index_tree(pivot["unitFilterList"], uid)
        require([{"old": f["filterUnitId"], "spec": native.leaf_spec(f)} for f in leaves] == row["leaves"],
                "Native dimension differs from the reviewed allocation.")
        table = changes[uid] = {}
        for old in row["leaves"]:
            table[old["old"]] = create(old["spec"])
        if group:
            require(group["filterUnitId"] == row["group"], "Combination drifted.")
            table[row["group"]] = create(native.group_spec(pivot, list(table.values())))
        mount_ids(pivot, projected_schema, table)
        projected_units[uid] = (pivot, sha(stable_unit(pivot)))
        journal["replacements"] = changes
        record()
    require(len({a["id"] for a in journal["allocated"]}) == len(journal["allocated"]),
            "Allocated control IDs collide.")


def verify_mounted(page, live, projected_units, outcome):
    from .dataset_rebind_draft import _checked_config
    review = live.plan["native_controls"]
    checks = []
    for uid, row in review["parents"].items():
        table = outcome["native_replacements"][uid]
        for leaf in row["leaves"]:
            checks.append(native.lookup(page, qc.DASHBOARD, table[leaf["old"]], leaf["spec"]))
        if row["group"]:
            group = native.group_spec(projected_units[uid][0], [table[leaf["old"]] for leaf in row["leaves"]])
            checks.append(native.lookup(page, qc.DASHBOARD, table[row["group"]], group))
    require(len(checks) == len(outcome["native_allocations"]), "Native readback coverage is incomplete.")
    outcome["native_readback"] = checks
    projected = {key for table in outcome["native_replacements"].values() for key in table}
    actual = parse_dashboard_html(_checked_config(page, live.selection))
    require(not any(x.get("filterUnitId") in projected or x.get("parentFilterId") in projected for x in _walk_dicts(actual)),
            "Old filter is still mounted.")


def predecessor(selection):
    """Only an exact, successful switch of this same panel can have a native completion."""
    from .dataset_rebind_draft import _read_json, _artifact_hash
    link = selection["complete_native_controls"]
    require(isinstance(link, dict) and set(link) == {"plan", "receipt", "plan_sha256", "receipt_sha256"},
            "Missing control predecessor.")
    objects = {}
    for kind in ("plan", "receipt"):
        path = (RUNTIME_DIR / link[kind]).resolve()
        require(path.is_relative_to(RUNTIME_DIR.resolve()) and path.suffix == ".json"
                and re.fullmatch(r"[a-zA-Z0-9_\-.]+\.(plan|receipt)\.json", path.name)
                and path.name.endswith(f".{kind}.json"), "Expected a bounded rebind artifact.")
        obj = _read_json(path)
        stamp = kind + "_sha256"
        require(obj.get(stamp) == link[stamp] == _artifact_hash(obj, stamp)
                and obj.get("operation") == OPERATION and obj.get("sandbox") is False, "Invalid predecessor hash.")
        objects[kind] = obj
    plan, receipt = objects["plan"], objects["receipt"]
    require(plan.get("artifact_type") == PLAN_TYPE and receipt.get("artifact_type") == RECEIPT_TYPE
            and receipt.get("dashboard_id") == qc.DASHBOARD and receipt["domain"] == "qingcheng"
            and plan["selection"] == {k: v for k, v in selection.items()
                                      if k not in ("complete_native_controls", "channel_tab_policy")}
            and selection["source_model_id"] == 2460 and receipt["target_model_id"] == 3761
            and receipt["plan_sha256"] == plan["plan_sha256"] and receipt["ok"] and not receipt["published"]
            and receipt["published_baseline_verified"] and receipt["saved_draft_verified"]
            and not receipt.get("native_allocations") and not receipt["recovery"] and not receipt["orphaned_resources"]
            and not plan.get("native_controls") and len(receipt["value_checks"]) == 38,
            "Not a successful prior conversion switch with unfinished native controls.")
    return plan, receipt


def completion_context(page, selection, config, schema, units, artifacts):
    """Read the post-switch state instead of rerunning a prior rebind or allocating more formulas."""
    from . import dataset_rebind_draft as rb
    panel = qc.validate_scope(selection, sandbox=False)
    previous, receipt = predecessor(selection)
    did = selection["dashboard_id"]
    subject = receipt["target_subject_id"]
    require(sha(schema) == receipt["post_schema_sha256"] and previous["published_baseline"] ==
            rb._read_published_baseline(page, selection), "Post-switch baseline drifted.")
    for row in receipt["rebound_units"] + receipt["rebound_relations"]:
        uid = row.get("unit_id") or row["relation_id"]
        require(sha(stable_unit(units[uid])) == row["after_sha256"], "Saved panel or control changed.")
    require({v["unit_id"] for v in receipt["rebound_units"]} == panel.ids
            and all(units[uid]["dashboardModel"]["subjectId"] == subject and
                    units[uid]["modelId"] == panel.target_model and units[uid]["modelName"] == panel.target_name
                    for uid in panel.ids), "Post-switch subject or panel differs.")
    rel = units[panel.relation_id]
    qc.checked_controls(panel, rel, _iter_public_filter_leaves(rel), panel.target_model, subject)
    leaf = rb.resolve_model_list_leaf(post_json(page, rb.MODEL_LIST_API, {}), target_dataset_name=panel.target_name,
                                      target_model_list_key=panel.target_key)
    catalog = rb.parse_subject_detail_catalog(post_json(page, rb.MODEL_SUBJECT_DETAIL_API, {
        "modelType": 2, "dashboardId": did, "key": leaf["key"],
    }))
    require(leaf["parent_id"] == qc.FOLDER and sha(catalog) == previous["target"]["catalog_sha256"],
            "Live conversion dataset catalog drifted.")
    params, formulas = rb._read_subject_catalog_and_formulas(page, did, subject)
    for old in previous["physical_field_map"].values():
        field = params[old["new_field_id"]]
        require(all(field[k] == old[k] for k in ("org_param_type", "data_type"))
                and field["title"] == old["name"], "Target physical field changed.")
    full = profile_edit_dashboard(page=page, dashboard_id=did, html_id=None, edit_url=build_edit_url(did),
                                  version_id="draft", artifacts_dir=artifacts, debug_artifacts=False,
                                  include_dataset_fields=True, domain="qingcheng")
    profile = rb.require_complete_profile(full, "Current converted draft")
    require(not full["errors"] and not full["binding_validation"]["errors"]
            and profile["profile_sha256"] == receipt["post_profile_sha256"], "Control completion profile drift.")
    parents = fixed_ids(panel.retained())
    review = inspect_sources(page, selection, schema, units, units, schema)
    require(parse_dashboard_html(rb._checked_config(page, selection)) == schema, "Control completion schema drift.")
    plan = dict(
        artifact_type=PLAN_TYPE, schema_version="1.0.0", operation=OPERATION, sandbox=False,
        selection=selection, stage="complete_native_controls", native_controls=review,
        source=dict(model_id=panel.target_model, subject_id=subject, unit_ids=parents),
        target={**previous["target"], "existing_subject_id": subject}, affected_relation_ids=[],
        formula_migration_plan=[], preserved_formulas_sha256=sha(formulas), physical_field_map=previous["physical_field_map"],
        operations_panel=dict(capability_sha256=sha(rb.require_allowlisted_capability()),
                              course_dropdown="渠道", public_filter_links=40),
        base_profile_sha256=profile["profile_sha256"], schema_sha256=sha(schema),
        untouched_profile_sha256=sha(untouched_profile_projection(
            profile, target_unit_ids=set(parents), affected_relation_ids=set())),
        before_units_sha256={key: sha(stable_unit(units[key])) for key in parents}, before_relations_sha256={},
        preserved_units_sha256={k: sha(stable_unit(v)) for k, v in units.items() if k not in parents},
        published_baseline=previous["published_baseline"],
    )
    plan["plan_sha256"] = sha(plan)
    return rb.LiveRebindContext(
        selection=selection, sandbox=False, config=config, schema=schema, units=units,
        source_subject_id=subject, existing_target_subject_id=subject, existing_target_model_id=panel.target_model,
        target_leaf=leaf, target_detail_by_name=catalog, source_catalog_by_key=params, source_formulas_by_key=formulas,
        existing_target_catalog_by_key=params, existing_target_formulas_by_key=formulas,
        target_unit_ids=parents, already_target_unit_ids=sorted(panel.ids - set(parents)), affected_relation_ids=[],
        formula_closure=[], physical_field_map=previous["physical_field_map"], profile=profile, plan=plan,
    )
