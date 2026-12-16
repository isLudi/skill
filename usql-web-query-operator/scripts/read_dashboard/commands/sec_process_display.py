"""SEC draft presentation only. Keep the original field and formula identities."""
from __future__ import annotations

import copy
import json
import re
from datetime import date
from decimal import Decimal

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity
from ..common import write_json
from ..dashboard_change import _core_api
from ..dashboard_write_adapters import (
    _write_dashboard_schema, _write_unit_detail, canonical_sha256 as sha, find_component_node,
)
from ..edit_profile import EDIT_API_ROOT, build_edit_url, fetch_edit_unit_detail, open_edit_page
from ..pivot_ratio_fields import projection
from ..pivot_rebind import rebuild_pivot_unit_fields
from ..profile import default_unit_value_payload, fetch_dashboard_config, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .append_pivot_draft import _draft, _need, _read_profile, _snapshot_units
from .receiving_key_draft import VERSION_LIST_API
from .sec_columns import BOARD, NAME, OWNER, STANDARD, CHANNEL, read

OP = "align_sec_process_display_draft"
PLAN = "SECProcessDisplayPlan"
PROCESS = ("unit_4211747822533111809", "unit_4211752536156672001", "unit_4211752595732566016")
DAILY = ("unit_4007416489719218176", "unit_4211875671593979905")
FULL = DAILY + ("unit_4029376967326695427", "unit_4206528510746128385", "unit_4156893687733006336")
ALL = PROCESS + FULL
NODES = ("node_c5059f2b4b724150", "node_06e489f656afbc3b", "node_84fe5d7bfb5b07c9",
         "node_ocms2tu9rm1", "node_6c5698b603824020", "node_ocmsoflms92", "node_ocmxj3s0x11", "node_0cdde77f54a706")
LABELS = "带班量 8min人数 8min率 12h首call率 24h首call率 48h首call率 首call率 24h接通率 48h接通率 接通率 外呼频次 户均通时 好友率".split()
SOURCE = "线索量 8min人数 8min 12h首call率 24h首call率 48h首call率 首call率 24h沟通率 48h沟通率 沟通率 外呼频次 外呼时长(min) 好友率".split()
NUMERATORS = ("v_lead", "is_long_call", "is_long_call", "first_call_in_12h", "first_call_in_24h",
              "first_call_in_48h", "first_call_cnt", "first_call_connected_in_24h",
              "first_call_connected_in_48h", "first_call_connected_cnt", "zong_call_ci", "call_duration",
              "is_friend_lead")


def registry_hash():
    return draft_registry_hash(
        OP, cmd_sec_process_display, endpoints=("config/update/unit", "config/save/dashboardHtml"),
        prerequisites=("align_qingcheng_sec_columns_draft", "sync_existing_pivot_fields_from_same_model_source"),
    )


def configure(unit):
    uid = unit["unitId"]
    _need(uid in ALL and unit["unitType"] == "u_pivot" and not unit["unitColumnDimensionList"]
          and not unit["unitAideMeasureList"], "Unexpected SEC pivot type.")
    process = uid in PROCESS
    model = 3791 if process else 3180
    m = unit["dashboardModel"]
    _need(m["dashboardId"] == BOARD and m["applicationModelId"] == unit["modelId"] == model
          and m["modelType"] == 2 and m["subjectId"], "Unexpected model or subject.")
    metrics = unit["unitMeasureList"]
    names = [f["showName"] for f in metrics]
    _need(len(set(names)) == len(names) and unit["format"]["fieldMeasureNameSortList"] == names,
          "Existing measure or header order is ambiguous.")
    if process:
        _need(len(names) == (22 if uid == PROCESS[-1] else 24) and set(SOURCE) <= set(names),
              "Incorrect process input columns.")
        by_name = {f["showName"]: f["fieldId"] for f in metrics}
        ids = [by_name[n] for n in SOURCE]
        result = rebuild_pivot_unit_fields(
            target_detail=unit, source_detail=unit,
            dimension_field_ids=[f["fieldId"] for f in unit["unitDimensionList"]],
            measure_mode="explicit", measure_field_ids=ids, target_measure_format_ids=ids,
            measure_show_names=dict(zip(ids, LABELS, strict=True)))
        _need(result["format"]["fieldMeasureNameSortList"] == LABELS, "Unexpected process header order.")
    else:
        _need(names == (CHANNEL if uid == FULL[-1] else STANDARD), "Full-chain headers changed.")
        result = copy.deepcopy(unit)
    result["format"]["isDownload"] = 1
    for field in result["unitMeasureList"]:
        fmt = field["format"]
        name = field["showName"]
        percent = fmt.get("numberType") == 2
        _need(fmt.get("dataType") == 1 and fmt.get("numberType") in (None, 1, 2)
              and percent == name.endswith("率"),
              "Unexpected number family for " + name)
        fmt.update(numberType=2 if percent else 1,
                   decimalPlaces=int(percent or name in ("外呼频次", "户均通时")))
    return result


def show_buttons(schema):
    updated = copy.deepcopy(schema)
    for uid, nid in zip(ALL, NODES, strict=True):
        node = find_component_node(updated, nid)
        settings = node["props"]["settings"]
        _need(node["componentName"] == "PivotTable" and settings["unitId"] == uid
              and settings["componentType"] == "u_pivot", "SEC node or unit identity drift.")
        settings["showDownloadBtn"] = True
    return updated


def check_formulas(profile, units):
    found = {}
    for pivot in profile["pivot_units"]:
        uid = pivot["unit_id"]
        fields = {f["field_id"]: f for f in pivot["fields"] if f["group"] == "measure"}
        retained = units[uid]["unitMeasureList"]
        items = [fields[f["fieldId"]] for f in retained]
        if uid in PROCESS:
            for i, f in enumerate(items):
                if i < 2:
                    _need(f["business_name"] == NUMERATORS[i] and f["formula"] == "sum(" + f["field_id"] + ")",
                          "Unexpected physical total.")
                else:
                    expression = "sum(${" + NUMERATORS[i] + "})/sum(${v_lead})"
                    actual = "".join(f["formula"].lower().split())
                    _need(actual in (expression, "ifnull(" + expression + ",0)"),
                          "Unexpected process definition for " + LABELS[i])
        found[uid] = sha([(f["field_id"], f["formula"], f["dependencies"]) for f in items])
    _need(set(found) == set(ALL), "Expected exactly the reviewed eight pivots.")
    return found


def public_state(page):
    active = [r for r in post_json(page, VERSION_LIST_API, {"id": BOARD})["data"]
              if r.get("versionStatus") == 1 and r.get("isGrayscale") == 0]
    _need(len(active) == 1 and active[0]["dashboardId"] == BOARD and active[0]["dashboardName"] == NAME,
          "Cannot confirm the active version.")
    version = active[0]["versionId"]
    schema = parse_dashboard_html(fetch_dashboard_config(page, BOARD))
    _need(schema == parse_dashboard_html(active[0]), "Published layout identity mismatch.")
    details = [projection(fetch_edit_unit_detail(page, uid, BOARD, version)) for uid in ALL]
    return dict(version=version, layout=sha(schema), units=sha(details),
                subjects=sorted({d["dashboardModel"]["subjectId"] for d in details}))


def result_summary(page, current, selected, day, period):
    uid = current["unitId"]
    filt = current["unitFilterList"][0]
    daily = uid in DAILY
    _need(filt["showName"] == ("assign_day" if daily else "qici"), "Missing date or period selection.")
    payload = default_unit_value_payload(uid, 1000)
    payload.update(isConfig=True, versionId="draft", filterList=[
        dict(paramId=filt["fieldId"], filterUnitId=filt["filterUnitId"], filterValue=[day, day] if daily else [period],
             orgParamType=2, isSelectAll=0)])
    v = post_json(page, EDIT_API_ROOT + "/value/unit", payload, timeout_ms=60000)["data"][uid]
    _need(v.get("unitId") == uid and v.get("data") and v.get("hasMore") is False and not v.get("error"),
          "Missing or incomplete daily/period readback for " + uid)
    cols = current["unitDimensionList"] + current["unitMeasureList"]
    _need([f["showName"] for f in cols] == [col["name"] for col in v["title"]], "Display order differs for " + uid)
    dims = [f["fieldId"] for f in current["unitDimensionList"]]
    ids = [f["fieldId"] for f in selected["unitMeasureList"]]
    def row(item, keys):
        _need(set(ids) <= set(item), "The result is missing a retained metric.")
        return [item.get(k) for k in keys] + [
            None if item[k] is None else str(Decimal(str(item[k])).quantize(Decimal("0.0000001"))) for k in ids]
    rows = sorted([row(r, dims) for r in v["data"]], key=sha)
    total = row(v["totalData"], []) if v.get("totalData") else None
    leads = sum(int(Decimal(str(r[ids[0]]))) for r in v["data"])
    _need(leads > 0 and (total is None or Decimal(total[0]) == leads), "Invalid filtered lead totals.")
    return dict(sample=day if daily else period, rows=len(rows), leads=leads, result=sha([rows, total]))


def current_schema(page):
    cfg = _draft(page, BOARD, NAME, require_edit=True)
    _need(OWNER in cfg["ownerList"], "SEC owner mismatch.")
    return parse_dashboard_html(cfg)


def fingerprints(units):
    return {uid: sha(projection(u)) for uid, u in units.items()}


def inspect(page, args, folder, registry):
    verify_query_identity(page, OWNER)
    original = current_schema(page)
    public = public_state(page)
    rich, profile = _read_profile(page, BOARD, args.domain, folder)
    units = _snapshot_units(page, original, BOARD)
    _need(set(uid for uid, u in units.items() if u["unitType"] == "u_pivot") == set(ALL), "Pivot set drift.")
    _need(all(units[k]["dashboardModel"]["subjectId"] not in public["subjects"] for k in ALL),
          "Draft subject is not isolated.")
    proposed = {uid: configure(units[uid]) for uid in ALL}
    after = show_buttons(original)
    checks = {k: result_summary(page, units[k], proposed[k], args.day, args.period) for k in ALL}
    _need(len({checks[k]["leads"] for k in PROCESS}) == 1, "Process totals differ across the three views.")
    _need(sha(current_schema(page)) == sha(original), "Concurrent layout edit.")
    plan = dict(artifact_type=PLAN, domain=args.domain, board=BOARD, name=NAME, version="draft", publish=False,
                registry=registry, template=sha(read(args.headers)), profile=profile["profile_sha256"],
                public=public, schema=sha(original), expected_schema=sha(after), original=fingerprints(units),
                expected=fingerprints({**units, **proposed}), formulas=check_formulas(rich, proposed), checks=checks,
                day=args.day, period=args.period,
                display={key: [[f["showName"], f["format"]["numberType"], f["format"]["decimalPlaces"]]
                               for f in u["unitMeasureList"]] for key, u in proposed.items()})
    return plan, units, original, proposed, after


def apply_display(page, args, live, folder, receipt, journal):
    plan, old, before, proposed, after = live
    touched, writes = [], receipt["writes"]
    schema_attempted = False

    def unit(uid):
        return fetch_edit_unit_detail(page, uid, BOARD, "draft")

    def guard(uid, expected):
        for _ in range(2):
            _need(sha(current_schema(page)) == plan["schema"], "Concurrent SEC layout edit.")
            _need(sha(projection(unit(uid))) == expected, "Concurrent metric or filter edit: " + uid)

    def verify(snapshot):
        now = _snapshot_units(page, snapshot, BOARD)
        _need(fingerprints(now) == plan["expected"], "Unexpected saved pivot or neighboring unit state.")
        checks = {k: result_summary(page, now[k], now[k], plan["day"], plan["period"]) for k in ALL}
        _need(checks == plan["checks"], "Filtered rows or totals changed.")
        return checks

    try:
        _need(fingerprints(_snapshot_units(page, before, BOARD)) == plan["original"]
              and public_state(page) == plan["public"], "SEC baseline changed.")
        for uid in ALL:
            guard(uid, plan["original"][uid])
            touched.append(uid)
            receipt.update(status="updating", attempted=list(touched))
            write_json(receipt, journal)
            _write_unit_detail(page, BOARD, proposed[uid], writes)
            actual = unit(uid)
            _need(sha(projection(actual)) == plan["expected"][uid], "Unit readback mismatch: " + uid)
        receipt["before_save"] = verify(before)
        _need(public_state(page) == plan["public"], "Published version changed before draft save.")
        schema_attempted = True
        receipt.update(status="saving", expected_schema=plan["expected_schema"])
        write_json(receipt, journal)
        _write_dashboard_schema(page, BOARD, NAME, after, writes, expected_schema_sha256=plan["schema"])
        _need(sha(current_schema(page)) == plan["expected_schema"], "Saved page differs from the plan.")
        rich, profile = _read_profile(page, BOARD, args.domain, folder)
        _need(check_formulas(rich, proposed) == plan["formulas"], "Retained formula or dependency changed.")
        receipt["after_save"] = verify(after)
        _need(public_state(page) == plan["public"] and sha(current_schema(page)) == plan["expected_schema"],
              "Unexpected publication or layout drift.")
        write_json(rich, journal.with_name("saved-profile.json"))
        receipt.update(ok=True, status="saved_draft_verified", profile=profile["profile_sha256"],
                       published_unchanged=True, downloads_enabled=len(ALL))
    except Exception as exc:
        receipt.update(error=str(exc), status="failed", recovery="manual_review_required")
        write_json(receipt, journal)
        try:
            _need(public_state(page) == plan["public"], "Publication changed during recovery.")
            current = sha(current_schema(page))
            if schema_attempted and current == plan["expected_schema"]:
                _need(fingerprints(_snapshot_units(page, after, BOARD)) == plan["expected"],
                      "Concurrent component change during recovery.")
                _write_dashboard_schema(page, BOARD, NAME, before, writes,
                                        expected_schema_sha256=plan["expected_schema"])
            _need(sha(current_schema(page)) == plan["schema"], "Unknown layout state during recovery.")
            for uid in reversed(touched):
                if sha(projection(unit(uid))) == plan["original"][uid]:
                    continue
                guard(uid, plan["expected"][uid])
                _write_unit_detail(page, BOARD, old[uid], writes)
                guard(uid, plan["original"][uid])
            _, restored = _read_profile(page, BOARD, args.domain, folder)
            _need(restored["profile_sha256"] == plan["profile"] and public_state(page) == plan["public"]
                  and fingerprints(_snapshot_units(page, before, BOARD)) == plan["original"]
                  and sha(current_schema(page)) == plan["schema"], "Incomplete recovery.")
            receipt.update(recovery="baseline_verified")
        except Exception as recovery:
            receipt["recovery_error"] = str(recovery)


def preflight(args, registry):
    _need(args.domain == "qingcheng" and args.dashboard_id == BOARD and args.expected_dashboard_name == NAME,
          "Only the SEC dashboard is in scope.")
    reg, diag = _core_api().validate_dashboard_domain_registration(BOARD, "qingcheng")
    _need(reg["status"] == "registered" and not diag, "Qingcheng registration required.")
    _need(read(args.headers) == dict(sheet_id="bkTd77", range="B2:N2", columns=LABELS),
          "Expected only the reviewed sheet columns through friend rate.")
    _need(date.fromisoformat(args.day).isoformat() == args.day and re.fullmatch(r"20\d{6}期", args.period),
          "Select one day and one period for value reconciliation.")
    if args.command == "plan-sec-process-display":
        return None
    plan = read(args.plan)
    _need(args.command == "apply-sec-process-display" and args.confirm_production_write
          and sha(plan) == args.plan_sha256 and plan["artifact_type"] == PLAN and plan["registry"] == registry
          and plan["version"] == "draft" and plan["publish"] is False and plan["domain"] == args.domain
          and plan["board"] == BOARD and plan["name"] == NAME and plan["template"] == sha(read(args.headers)),
          "Apply requires the exact reviewed SEC display plan.")
    return plan


def cmd_sec_process_display(args):
    registry = registry_hash()
    requested = preflight(args, registry)
    folder = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, ctx = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            open_edit_page(page, args, ctx, build_edit_url(BOARD))
            live = inspect(page, args, folder, registry)
            if requested is None:
                write_json(live[0], args.output)
                print(json.dumps(dict(ok=True, writes=0, plan_sha256=sha(live[0]))))
                return 0
            _need(requested == live[0], "SEC draft, data or published baseline drift. Re-plan before writing.")
            root = RUNTIME_DIR / "sec-display-attempts" / BOARD / args.plan_sha256
            root.mkdir(exist_ok=True, parents=True)
            journal = root / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, BOARD, args.plan_sha256, registry):
                receipt = dict(artifact_type="SECProcessDisplayReceipt", board=BOARD, ok=False, status="starting",
                               published=False, journal=str(journal), writes=[], plan_sha256=args.plan_sha256)
                with journal.open("x", encoding="utf-8") as f:
                    json.dump(receipt, f)
                write_json(dict(plan=requested, units=live[1], schema=live[2]), root / "backup.json")
                apply_display(page, args, live, folder, receipt, journal)
                write_json(receipt, journal)
                write_json(receipt, args.output)
        finally:
            browser.close()
    print(json.dumps({k: receipt.get(k) for k in ("ok", "status", "downloads_enabled", "error", "recovery", "recovery_error")},
                     ensure_ascii=False))
    return 0 if receipt["ok"] else 1
