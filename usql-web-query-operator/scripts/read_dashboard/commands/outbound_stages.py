"""Append only the three reviewed CRM stage rates to all three outbound pivots."""
from __future__ import annotations

import json
from decimal import Decimal

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity
from ..common import write_json
from ..dashboard_change import _core_api, canonical_sha256 as sha
from ..dashboard_write_adapters import _formula_item, _write_dashboard_schema, _write_unit_detail
from ..edit_profile import EDIT_API_ROOT, build_edit_url, fetch_edit_unit_detail
from ..pivot_controls import exact_count, require_replacement
from ..pivot_ratio_fields import formula_definition, formula_matches, projection, replace_ratio_fields, require, validate_selection
from ..profile import default_unit_value_payload, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .pivot_ratio_draft import (
    LiveDraft, _checked_fields, _config, _formula_lookup, _profile, _published_hashes, _read,
    _resolve_formulas, _write_backup,
)

OP = "append_market_outbound_stages_draft"
PLAN = "MarketOutboundStagesPlan"
DOMAIN = "market_consultant"
BOARD = "dashboard_3730722176629411841"
NAME = "外呼过程数据看板"
SUBJECT = 219498
SQL = "6838114a985566ddca515b293bc20e8a7b30165df91ce112dd070df4a2a1f7c6"
DUAL = "customized_1048662032733208576"
LESSON = "customized_1048662034654199808"
DEN = "8103974494234625"
PERIOD = "273592"
FILTER = "public_filter_3798754154607599618"
TARGETS = {
    "unit_3730781607175761920": ("node_ocmki2t94b1", "总体数据", 27),
    "unit_3798743671868997638": ("node_ocmmd4hmjs1", "主管维度", 26),
    "unit_3798745287165575173": ("node_ocmmd4hmjs2", "个人维度", 18),
}
NEW = [("到课率", "9983731537045504", "is_stage_daoke"),
       ("铺课率", "9983731537045505", "is_stage_puke"),
       ("关单率", "9983731537045506", "is_stage_guandan")]
FIRST = next(iter(TARGETS))


def selection(uid):
    component, name, _ = TARGETS[uid]
    return dict(domain=DOMAIN, dashboard_id=BOARD, dashboard_name=NAME, owner="lvshuai01",
                model_id=2054, subject_id=SUBJECT, component_id=component, unit_id=uid, unit_name=name,
                denominator=dict(field_id=DEN, field_name="valid_lead_count"),
                ratios=[dict(name=n, numerator=dict(field_id=k, field_name=f)) for n,k,f in NEW],
                remove_ids=[], move_to_end_ids=[], anchor_id=DUAL, header_color=None, decimals=1)


def definitions():
    s = selection(FIRST)
    ratios = [dict(name="双沟率", numerator=dict(field_id="8103974494234641", field_name="is_shuanggou")), *s["ratios"]]
    items = [formula_definition(r, s["denominator"], SUBJECT) for r in ratios]
    for item, ratio in zip(items, ratios, strict=True):
        # Match the existing dual-communication expression, including its zero-denominator behavior.
        item["formula"] = "sum(${" + ratio["numerator"]["field_name"] + "})/sum(${valid_lead_count})"
    return items


def project(unit, uid, added):
    s = selection(uid)
    keys = [f["fieldId"] for f in unit["unitMeasureList"]]
    require(unit["unitId"] == uid and unit["unitName"] == s["unit_name"] and unit["unitType"] == "u_pivot"
            and unit["modelId"] == 2054 and unit["dashboardModel"] == dict(
                applicationModelId=2054, dashboardId=BOARD, modelType=2, subjectId=SUBJECT)
            and len(keys) == TARGETS[uid][2] and keys[-3:-1] == [DUAL, LESSON] and DEN in keys,
            "Target, existing dual ratio or first-lesson anchor drifted.")
    template = unit["unitMeasureList"][-3]
    require(template["format"]["decimalPlaces"] == 1 and template["showName"] in ("双沟", "双沟率"),
            "Dual ratio style changed.")
    target = replace_ratio_fields(unit, s, added, template, preserve_template_style=True)
    require([f for f in target["unitMeasureList"] if f["fieldId"] not in added] == unit["unitMeasureList"],
            "Existing column drift.")
    return target


def controls(receipt, response):
    require_replacement(receipt, dataset_id="menu_set_3730730014856388608", model=2054,
                        sql_hash=SQL, column_count=39)
    result = response["data"]["result"]
    require(response["status"] == "success" and result["taskId"] and result["hasMore"] is False,
            "Incomplete stage controls.")
    cols = [x["name"] for x in result["meta"]]
    require(len(set(cols)) == len(cols), "Duplicate control columns.")
    rows = [dict(zip(cols,r,strict=True)) for r in result["data"]]
    checks = []
    for period in ("20261204期", "20261211期", "20261218期"):
        chosen = [r for r in rows if r["qici"] == period]
        require(len(chosen) == 1, "Require one complete snapshot per period.")
        row = chosen[0]
        a,b,c,d,e,f = (exact_count(row["n"+code]) for code in ("470","700","850","950","955","1050"))
        counts = [exact_count(row[k]) for k in ["is_shuanggou", *[v[2] for v in NEW]]]
        den = exact_count(row["valid_lead_count"])
        require(min(a,b,c,d,e,f) >= 0 and den > 0 and counts == [a+f,b+c+f,c+d+f,d+f],
                "Independent stage totals disagree.")
        checks.append(dict(period=period, denominator=den, counts=counts, source_slice=row["datt"]))
    return checks


def control_value(field_id, value):
    # Distributed sums of call_duration vary by a few binary floating point bits.
    # These four duration measures are shown at 0 to 2 decimals. All counts stay exact.
    duration_ids = {"8103974494234632", "customized_1048662033785978881",
                    "customized_1048662033681121280", "customized_1048662033467211777"}
    if field_id in duration_ids and value is not None:
        amount = Decimal(str(value))
        require(amount.is_finite(), "Invalid duration aggregate.")
        return str(amount.quantize(Decimal("0.00000001")))
    return value


def values(page, units, checks, added=()):
    """Verify whole-scope totals, including for pivots paginated at the row level."""
    observations, original = [], []
    for uid, unit in units.items():
        fields = unit["unitDimensionList"] + unit["unitMeasureList"]
        for check in checks:
            period, den = check["period"], check["denominator"]
            payload = default_unit_value_payload(uid, 200)
            payload.update(isConfig=True, versionId="draft", publicFilterList=[dict(
                paramId=PERIOD, fieldId=PERIOD, filterUnitId=FILTER, filterValue=[period],
                condition="in", orgParamType=2, isSelectAll=0)])
            table = post_json(page, EDIT_API_ROOT+"/value/unit", payload, timeout_ms=60000)["data"][uid]
            require(table["unitId"] == uid and not table.get("error") and table["data"] and table["totalData"]
                    and [(str(t["paramId"]),t["name"]) for t in table["title"]]
                    == [(f["fieldId"],f["showName"]) for f in fields], "Pivot order or header readback mismatch.")
            totals = table["totalData"]
            require(Decimal(str(totals[DEN])) == den, "Valid lead total changed for " + period)
            actual = [Decimal(str(totals[k])) for k in [DUAL, *added]]
            require(all(v.is_finite() and abs(v*den-n) < Decimal("0.00001")
                        for v,n in zip(actual, check["counts"][:len(actual)], strict=True)),
                    "Stage numerator mismatch for " + period)
            original.append([uid, period, {f["fieldId"]: control_value(f["fieldId"], totals[f["fieldId"]])
                                          for f in unit["unitMeasureList"] if f["fieldId"] not in added}])
            observations.append(dict(unit=uid, period=period, denominator=den, rates=list(map(str,actual)),
                                     paginated=table.get("hasMore") is True))
    return sha(original), observations


def current(page):
    return {uid:fetch_edit_unit_detail(page, uid, BOARD, "draft") for uid in TARGETS}


def unit_hashes(units):
    return {uid: sha(projection(u)) for uid,u in units.items()}


def published(page):
    return {uid:_published_hashes(page, selection(uid)) for uid in TARGETS}


def layout(page):
    return parse_dashboard_html(_config(page, selection(FIRST)))


def inspect(page, artifacts, receipt, data, registry):
    checks = controls(receipt, data)
    s = selection(FIRST)
    raw, profile = _profile(page, s, artifacts)
    schema, units = layout(page), current(page)
    for uid, (cid, title, _) in TARGETS.items():
        require(any(c["component_id"] == cid and c["unit_id"] == uid and c["title"] == title
                    and c["component_type"] == "u_pivot" for c in profile["components"]), "Component identity drift.")
    require(any(f["field_id"] == PERIOD and f["filter_id"] == FILTER and f["operator"] == "in"
                and set(f["config"]["target_unit_ids"]) == set(TARGETS) for f in profile["public_filters"]),
            "Shared period binding drifted.")
    tree, = [t["fields"] for t in raw["dataset_fields"] if t.get("subject_id") == SUBJECT and t["model_type"] == 2]
    dual, *defs = definitions()
    require(formula_matches(_formula_item(page, DUAL),dual,DUAL), "Dual formula dependencies drifted.")
    hashes = unit_hashes(units)
    projected = {uid:project(u,uid,["customized_1001","customized_1002","customized_1003"])
                 ["format"]["fieldMeasureNameSortList"] for uid,u in units.items()}
    plan = dict(artifact_type=PLAN, operation=OP, schema_version="1.0.0", selection=s, domain=DOMAIN,
                version="draft", publish=False, registry_sha256=registry, dataset_receipt_sha256=sha(receipt),
                control_sha256=sha(data), checks=checks, projected_names=projected, formula_definitions=defs,
                existing_formulas={d["columnName"]:_formula_lookup(page,tree,d) for d in defs},
                fields_sha256=sha(_checked_fields(tree,s)), profile_sha256=profile["profile_sha256"],
                schema_sha256=sha(schema), unit_sha256=hashes[FIRST], units_sha256=hashes,
                published=published(page), old_totals_sha256=values(page,units,checks)[0])
    plan["plan_sha256"] = sha(plan)
    return LiveDraft(schema, profile, units[FIRST],units[FIRST]["unitMeasureList"][-3],plan), units


def guard(page, schema_hash, units):
    for _ in range(2):
        require(sha(layout(page)) == schema_hash and unit_hashes(current(page)) == unit_hashes(units),
                "Concurrent unit or draft edit.")


def restore(page, live, units, targets, touched, artifacts, receipt):
    plan = live.plan
    seen = current(page)
    for uid in TARGETS:
        allowed = [projection(units[uid])]
        if uid in touched:
            allowed.append(projection(targets[uid]))
        require(projection(seen[uid]) in allowed, "Unexpected component state. Stop recovery.")
    for uid in reversed(touched):
        if projection(seen[uid]) != projection(units[uid]):
            guard(page,plan["schema_sha256"],seen)
            _write_unit_detail(page, BOARD, units[uid], receipt["writes"])
            seen[uid] = units[uid]
            require(unit_hashes(current(page)) == unit_hashes(seen), "Undo readback failed.")
    guard(page,plan["schema_sha256"],units)
    if touched:
        _write_dashboard_schema(page,BOARD,NAME,live.schema,receipt["writes"],plan["schema_sha256"])
    _, restored = _profile(page, plan["selection"], artifacts)
    require(restored["profile_sha256"] == plan["profile_sha256"] and published(page) == plan["published"],
            "Baseline restoration could not be proven.")
    receipt.update(recovery="baseline_verified", restored_profile_sha256=restored["profile_sha256"])


def save(page, live, units, artifacts, receipt, journal):
    plan, targets, touched = live.plan, {}, []
    guard(page,plan["schema_sha256"],units)
    require(published(page) == plan["published"], "Published baseline changed.")
    try:
        ids = _resolve_formulas(page,live,receipt)
        write_json(receipt,journal)
        targets = {uid:project(unit,uid,ids) for uid,unit in units.items()}
        expected = dict(units)
        for uid in TARGETS:
            guard(page,plan["schema_sha256"],expected)
            touched.append(uid)
            receipt["attempted_units"] = touched.copy()
            write_json(receipt,journal)
            _write_unit_detail(page,BOARD,targets[uid],receipt["writes"])
            expected[uid] = targets[uid]
            require(unit_hashes(current(page)) == unit_hashes(expected), "Per-unit readback failed.")
        guard(page,plan["schema_sha256"],targets)
        _write_dashboard_schema(page,BOARD,NAME,live.schema,receipt["writes"],plan["schema_sha256"])
        _, post = _profile(page,plan["selection"],artifacts)
        guard(page,plan["schema_sha256"],targets)
        for key in ("layout","theme","datasets","component_filters","public_filters"):
            require(post[key] == live.profile[key], "Out-of-scope profile change: " + key)
        for key in ("components","data_units"):
            require([x for x in post[key] if x.get("unit_id") not in TARGETS] ==
                    [x for x in live.profile[key] if x.get("unit_id") not in TARGETS], "Other components drifted.")
        require([x for x in post["formulas"] if x["formula_id"] not in ids] == live.profile["formulas"],
                "An existing formula changed.")
        for fid, definition in zip(ids,plan["formula_definitions"],strict=True):
            refs = [x for x in post["formulas"] if x["formula_id"] == fid]
            require(len(refs) == 1 and set(refs[0]["component_ids"]) == {x[0] for x in TARGETS.values()}
                    and formula_matches(_formula_item(page,fid),definition,fid), "Incorrect shared formula.")
        totals, observations = values(page,targets,plan["checks"],ids)
        require(totals == plan["old_totals_sha256"] and published(page) == plan["published"],
                "Old measures or published state changed.")
        guard(page,plan["schema_sha256"],targets)
        receipt.update(ok=True,status="saved_draft_verified",value_checks=observations,
                       post_profile_sha256=post["profile_sha256"], published_unchanged=True,
                       measures={uid:len(u["unitMeasureList"]) for uid,u in targets.items()})
    except Exception as exc:
        receipt.update(error=str(exc),status="failed",recovery="manual_review_required",
                       retained_formulas=[r for r in receipt["formulas"] if r["created"]])
        write_json(receipt,journal)
        try:
            restore(page,live,units,targets,touched,artifacts,receipt)
        except Exception as exc2:
            receipt["recovery_error"] = str(exc2)


def registry_hash():
    return draft_registry_hash(
        OP, cmd_outbound_stages, endpoints=("model/customized/column/saveAndUpdate", "config/update/unit", "config/save/dashboardHtml"),
    )


def preflight(args, plan, registry):
    require(args.domain == DOMAIN and args.mode == "apply" and args.confirm_production_write
            and plan["artifact_type"] == PLAN and plan["operation"] == OP and plan["domain"] == DOMAIN
            and plan["version"] == "draft" and plan["publish"] is False and plan["selection"] == selection(FIRST)
            and set(plan["units_sha256"]) == set(TARGETS) and plan["registry_sha256"] == registry
            and plan["plan_sha256"] == args.plan_sha256 == sha({k:v for k,v in plan.items() if k!="plan_sha256"}),
            "Exact production draft confirmation and matching plan required.")


def cmd_outbound_stages(args):
    require(args.domain == DOMAIN and not args.output.exists(), "Invalid domain or output exists.")
    for uid in TARGETS:
        validate_selection(selection(uid), False, inherit_template_style=True)
    status,errors = _core_api().validate_dashboard_domain_registration(BOARD,DOMAIN)
    require(status["status"] == "registered" and not errors, "Market registration required.")
    registry = registry_hash()
    dataset, data = _read(args.dataset_receipt), _read(args.controls)
    controls(dataset,data)
    if args.mode == "apply":
        approved = _read(args.plan)
        preflight(args,approved,registry)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    with import_playwright()() as pw:
        browser,ctx = launch_context(pw,args.state_path,False,args.browser_channel,None)
        try:
            page = ctx.new_page()
            verify_query_identity(page,selection(FIRST)["owner"])
            page.goto(build_edit_url(BOARD), wait_until="domcontentloaded", timeout=45000)
            live,units = inspect(page,artifacts,dataset,data,registry)
            if args.mode == "plan":
                write_json(live.plan,args.output)
                print(json.dumps(dict(ok=True,plan_sha256=live.plan["plan_sha256"],write_calls=0)))
                return 0
            require(live.plan == approved, "Plan drift: " + ", ".join(
                k for k in live.plan.keys() | approved.keys() if live.plan.get(k) != approved.get(k)))
            with dashboard_write_lock(RUNTIME_DIR, BOARD, args.plan_sha256, registry):
                verify_query_identity(page,selection(FIRST)["owner"])
                require(registry_hash() == registry, "Capability drift.")
                attempt = RUNTIME_DIR/"outbound-stage-attempts"/BOARD/args.plan_sha256
                attempt.mkdir(parents=True,exist_ok=False)
                journal = attempt/"receipt.json"
                backup = _write_backup(artifacts,BOARD,args.plan_sha256,dict(schema=live.schema,units=units,plan=approved))
                receipt = dict(artifact_type="OutboundStagesReceipt",status="started",ok=False,dashboard_id=BOARD,
                               operation=OP,plan_sha256=args.plan_sha256,published=False,writes=[],formulas=[],
                               pre_profile_sha256=approved["profile_sha256"],backup=str(backup))
                write_json(receipt,journal)
                try:
                    save(page,live,units,artifacts,receipt,journal)
                except Exception as exc:
                    receipt.update(status="stopped",error=str(exc))
                receipt["receipt_sha256"] = sha(receipt)
                write_json(receipt,journal)
                write_json(receipt,args.output)
        finally:
            browser.close()
    print(json.dumps({k:receipt.get(k) for k in ("status","ok","error","recovery","receipt_sha256")}))
    return 0 if receipt["ok"] else 1
