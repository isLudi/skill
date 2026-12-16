"""Match two existing SEC process measures to their full-chain counterparts."""
from __future__ import annotations

from contextlib import nullcontext
import json
import re
from decimal import Decimal

from _shared.config import RUNTIME_DIR
from _shared.fs_utils import safe_artifact_dir
from ..common import write_json
from ..dashboard_change import _core_api, publish_config_sha256, require_complete_profile
from ..dashboard_write_adapters import (
    _formula_item, _formula_projection, _write_dashboard_schema, _write_formula, _write_unit_detail,
    canonical_sha256 as sha,
)
from ..edit_profile import extract_loaded_html_id, profile_edit_dashboard
from ..filter_edit import fetch_edit_config, publish_dashboard
from ..pivot_ratio_fields import projection
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from ..write_capabilities import capability_by_operation, load_capability_registry
from . import sec_process_display as display
from .append_pivot_draft import _need, _read_profile, _snapshot_units
from .conversion_ratio_draft import _expected_profile
from .sec_columns import BOARD, NAME, OWNER, read

OP = "align_qingcheng_sec_call_metrics"
PROCESS, FULL = display.PROCESS, display.FULL
SUBJECT = 222818
KEYS = ("customized_1053023625373618177", "customized_1053023625579139072")
TITLES = ("沟通率", "线索外呼时长")
IDS = dict(v_lead="9982915321882625", first_call_connected_cnt="9982915321882634",
           call_duration="9982915321882640", call_status="9982915321882643")
OLD = ("sum(${first_call_connected_cnt})/sum(${v_lead})", "sum(${call_duration})/sum(${v_lead})")
NEW = ("ifnull(sum(${call_status})/sum(${v_lead}),0)", "ifnull(sum(${call_duration})/sum(${call_status}),0)")
POSITIONS = (9, 11)
PLAN = "SECCallMetricPlan"
APPLY = "SECCallMetricDraftReceipt"
PUBLISH = "SECCallMetricPublishReceipt"


def definitions(expressions):
    return [dict(subjectId=SUBJECT, columnKey=key, columnName=title, columnDesc="", dataType=1,
                 formula=expression, globalFilterSpecialConfig=[],
                 dependencyIndicators=[dict(paramId=IDS[n], orgParamType=1, needBoundaryValue=False)
                                       for n in re.findall(r"\$\{(\w+)\}", expression)])
            for key, title, expression in zip(KEYS, TITLES, expressions, strict=True)]


def require_registry():
    return draft_registry_hash(
        OP, cmd_sec_calls, endpoints=("model/customized/column/saveAndUpdate", "config/update/unit", "config/save/dashboardHtml"),
        prerequisites=("align_sec_process_display_draft", "update_qingcheng_shared_advisor_rate",
                       "align_qingcheng_sec_columns_draft"),
    )


def formula_state(page):
    return [_formula_projection(_formula_item(page, key)) for key in KEYS]


def validate_fields(rich, expressions, draft):
    _need(rich["complete"] and rich["dashboard_id"] == BOARD and rich["dashboard_name"] == NAME
          and rich["domain"] == "qingcheng", "Incomplete or unrelated SEC profile.")
    selected = {p["unit_id"]: p for p in rich["pivot_units"]}
    _need(set(selected) == set(display.ALL), "Unexpected SEC consumer set.")
    for uid, u in selected.items():
        f = [v for v in u["fields"] if v["group"] == "measure"]
        headers = [v["show_name"] for v in f]
        _need(u["model_id"] == (3791 if uid in PROCESS else 3180) and u["component"]["show_download_btn"]
              and headers == (display.LABELS if uid in PROCESS else display.CHANNEL if uid == FULL[-1] else display.STANDARD),
              "Unexpected model, download status or headers.")
        for i, pos in enumerate(POSITIONS):
            v = f[headers.index(display.LABELS[pos])]
            _need(v["formula"] == (expressions[i] if uid in PROCESS else NEW[i])
                  and (v["number_type"], v["decimal_places"]) == (2 - i, 1), "Wrong expression or format.")
            if uid in PROCESS:
                if draft:
                    _need(v["field_id"] == KEYS[i], "Unreviewed SEC binding.")
                _need(v["dependencies"] == definitions(expressions)[i]["dependencyIndicators"],
                      "Unexpected expression dependency order.")
                [shared] = [item for item in rich["formulas"] if item["formula_id"] == v["field_id"]]
                _need(shared["shared"] and sorted(shared["component_ids"]) == sorted(display.NODES[:3])
                      and shared["name"] == TITLES[i], "Shared calculation used outside the three process tabs.")
    if draft:
        [tree] = [t for t in rich["dataset_fields"] if t["subject_id"] == SUBJECT and t["model_type"] == 2]
        for n, k in IDS.items():
            [f] = [v for v in tree["fields"] if v["key"] == k or v["title"] == n]
            _need(f["key"] == k and f["title"] == n and f["org_param_type"] == f["data_type"] ==
                  f["change_param_type"] == 1 and f["is_aggregation"], "Physical column identity drift.")


def semantic_state(units, rich):
    # Publication regenerates subject and custom field IDs. Compare by exact ordered definition.
    formulas = {f["formula_id"]: f for f in rich["formulas"]}
    result = {}
    for uid, raw in units.items():
        u = projection(raw)
        u.pop("id", None)
        if u.get("dashboardModel"):
            u["dashboardModel"].pop("subjectId", None)
        for field in u.get("unitMeasureList") or []:
            key = field["fieldId"]
            if key.startswith("customized_"):
                f = formulas[key]
                field["fieldId"] = [f["name"], f["formula"], f["dependencies"], sorted(f["component_ids"])]
        result[uid] = sha(u)
    return result


def online(page, folder, expressions):
    state = display.public_state(page)
    version = state["version"]
    schema = display.parse_dashboard_html(display.fetch_dashboard_config(page, BOARD))
    rich = profile_edit_dashboard(page, BOARD, None, display.build_edit_url(BOARD),
                                  version, folder, False, True, "qingcheng")
    validate_fields(rich, expressions, False)
    units = {uid: display.fetch_edit_unit_detail(page, uid, BOARD, version)
             for uid in _snapshot_units(page, schema, BOARD)}
    _need(display.public_state(page) == state and sha(schema) == state["layout"], "Online version changed.")
    # The raw snapshot includes the editor session's html_id. Use the operator's
    # stable profile digest, retaining the exact published version and payloads.
    profile = require_complete_profile(rich)
    return dict(snapshot=state, semantic=semantic_state(units, rich), profile=profile["profile_sha256"]), units


def value_rows(unit, value):
    uid = unit["unitId"]
    dims = unit["unitDimensionList"]
    metrics = unit["unitMeasureList"]
    _need(value.get("unitId") == uid and value.get("data") and value.get("totalData")
          and value.get("hasMore") is False and not value.get("error")
          and [v["name"] for v in value["title"]] == [v["showName"] for v in dims + metrics],
          "Incomplete SEC rows, ordering or grand total.")
    result = {}
    for row in value["data"] + [value["totalData"]]:
        key = "total" if row is value["totalData"] else sha([row.get(d["fieldId"]) for d in dims])
        _need(key not in result, "Duplicate pivot grain.")
        nums = [Decimal(str(row[f["fieldId"]])) for f in metrics]
        _need(all(v.is_finite() for v in nums) and nums[0] > 0, "Missing value or empty group.")
        result[key] = [str(v.quantize(Decimal("0.0000000001"))) for v in nums]
    _need(sum(Decimal(r[0]) for k, r in result.items() if k != "total") == Decimal(result["total"][0]),
          "Incorrect lead total.")
    return result


def values(page, units, periods, published=False):
    output = {}
    for period in periods:
        output[period] = {}
        for uid in PROCESS:
            u = units[uid]
            filt = u["unitFilterList"][0]
            _need(filt["showName"] == "qici" and u["format"]["isDownload"] == 1, "Missing period or download.")
            p = display.default_unit_value_payload(uid, 1000)
            p.update(isConfig=not published, filterList=[
                dict(paramId=filt["fieldId"], filterUnitId=filt["filterUnitId"], filterValue=[period],
                     orgParamType=2, isSelectAll=0)])
            if not published:
                p["versionId"] = "draft"
            v = display.post_json(page, display.EDIT_API_ROOT + "/value/unit", p, timeout_ms=60000)
            output[period][uid] = value_rows(u, v["data"][uid])
        _need(len({sha(rows["total"]) for rows in output[period].values()}) == 1, "Process totals disagree.")
    return output


def reconcile(before, actual):
    _need(before.keys() == actual.keys(), "Period drift.")
    summary = {}
    for period, views in actual.items():
        _need(set(views) == set(PROCESS), "Missing process tabs.")
        summary[period] = {}
        for uid, rows in views.items():
            baseline = before[period][uid]
            _need(rows.keys() == baseline.keys(), "Row grain changed.")
            connected = {}
            for k, row in rows.items():
                prev = baseline[k]
                _need(all(x == y for i, (x, y) in enumerate(zip(prev, row, strict=True)) if i not in POSITIONS),
                      "One of the other eleven metrics changed.")
                leads, rate, frequency, avg = map(Decimal, (row[0], row[9], row[10], row[11]))
                count = round(rate * leads)
                _need(abs(rate * leads - count) < Decimal("0.00001") and 0 <= count <= round(frequency * leads)
                      and avg >= 0 and (count or avg == 0), "Connected calls must be integral and within outbound volume.")
                # Original average = minutes/leads. The new weighted average must recover those minutes.
                _need(abs(avg * count - Decimal(prev[11]) * leads) < Decimal("0.00001"),
                      "Cumulative minutes did not reconcile.")
                connected[k] = count
            n = connected.pop("total")
            _need(sum(connected.values()) == n and n > 0, "Connected calls do not add to the grand total.")
            summary[period][uid] = dict(rows=len(connected), leads=int(Decimal(rows["total"][0])),
                                        connected=n, rate=rows["total"][9], minutes_per_call=rows["total"][11])
    return summary


def inspect(page, folder, periods, registry):
    schema = display.current_schema(page)
    units = _snapshot_units(page, schema, BOARD)
    rich, profile = _read_profile(page, BOARD, "qingcheng", folder)
    validate_fields(rich, OLD, True)
    public, _ = online(page, folder, OLD)
    _need(sha(schema) == public["snapshot"]["layout"] and public["semantic"] == semantic_state(units, rich),
          "Unrelated draft differences would be published.")
    _need(all(units[u]["dashboardModel"]["subjectId"] not in public["snapshot"]["subjects"] for u in display.ALL)
          and all(units[u]["dashboardModel"]["subjectId"] == SUBJECT for u in PROCESS),
          "Process subject is not isolated.")
    prior = formula_state(page)
    _need(prior == definitions(OLD), "Unexpected original formula metadata.")
    sampled = values(page, units, periods)
    plan = dict(artifact_type=PLAN, board=BOARD, domain="qingcheng", name=NAME, registry=registry,
                version="draft", publish=False, periods=periods, baseline=prior, after=definitions(NEW),
                schema=sha(schema), units=display.fingerprints(units), profile=profile["profile_sha256"],
                public=public, samples=sampled)
    return plan, schema, units, profile


def guard(page, plan, expected):
    schema = display.current_schema(page)
    _need(sha(schema) == plan["schema"] and display.fingerprints(_snapshot_units(page, schema, BOARD)) == plan["units"]
          and display.public_state(page) == plan["public"]["snapshot"] and formula_state(page) == expected,
          "SEC layout, unit, version or formula drift.")


def persist(page, plan, schema, units, expected, writes):
    guard(page, plan, expected)
    for uid in PROCESS:
        current = display.fetch_edit_unit_detail(page, uid, BOARD, "draft")
        _need(sha(projection(current)) == plan["units"][uid], "Concurrent unit edit.")
        _write_unit_detail(page, BOARD, units[uid], writes)
        _need(sha(projection(display.fetch_edit_unit_detail(page, uid, BOARD, "draft"))) == plan["units"][uid],
              "Process pivot changed on refresh.")
    guard(page, plan, expected)
    _write_dashboard_schema(page, BOARD, NAME, schema, writes, expected_schema_sha256=plan["schema"])


def current_result(page, plan, folder, units):
    guard(page, plan, plan["after"])
    rich, current = _read_profile(page, BOARD, "qingcheng", folder)
    validate_fields(rich, NEW, True)
    public, _ = online(page, folder, OLD)
    _need(public == plan["public"], "Publication drift before approval.")
    sample = values(page, units, plan["periods"])
    checks = reconcile(plan["samples"], sample)
    return current, dict(profile=current["profile_sha256"], semantic=semantic_state(units, rich),
                         checks=checks, sample_hash=sha(sample))


def restore(page, plan, touched, writes):
    current = formula_state(page)
    for i, f in enumerate(current):
        _need(f == plan["baseline"][i] or (i in touched and f == plan["after"][i]),
              "Unexpected formula state. Recovery blocked.")
    for i in reversed(touched):
        if current[i] == plan["baseline"][i]:
            continue
        guard(page, plan, current)
        _need(formula_state(page) == current, "Concurrent edit during recovery.")
        _write_formula(page, plan["baseline"][i], writes)
        current[i] = plan["baseline"][i]
        _need(formula_state(page) == current, "Formula recovery failed.")


def apply(page, live, folder, receipt, journal):
    plan, schema, units, profile = live
    expected = list(plan["baseline"])
    touched = []
    try:
        for i, formula in enumerate(plan["after"]):
            guard(page, plan, expected)
            _need(formula_state(page) == expected, "Formula changed before write.")
            touched.append(i)
            receipt.update(attempted=touched, status="writing")
            write_json(receipt, journal)
            _write_formula(page, formula, receipt["writes"])
            expected[i] = formula
            _need(formula_state(page) == expected, "Ordered dependency readback failed.")
        persist(page, plan, schema, units, expected, receipt["writes"])
        post, result = current_result(page, plan, folder, units)
        _expected_profile(profile, post, plan)
        receipt.update(ok=True, status="saved_draft_verified", result=result, published_unchanged=True)
    except Exception as exc:
        receipt.update(status="failed", error=str(exc), recovery="manual_review_required")
        write_json(receipt, journal)
        if not touched:
            receipt["recovery"] = "no_writes"
            return
        try:
            restore(page, plan, touched, receipt["writes"])
            persist(page, plan, schema, units, plan["baseline"], receipt["writes"])
            baseline, *_ = inspect(page, folder, plan["periods"], plan["registry"])
            _need(baseline == plan, "Full SEC baseline recovery failed.")
            receipt["recovery"] = "baseline_verified"
        except Exception as err:
            receipt["recovery_error"] = str(err)


def verify_online(page, plan, applied, folder, receipt):
    _need(receipt["artifact_type"] == PUBLISH and receipt["plan_sha256"] == sha(plan)
          and receipt["apply_sha256"] == sha(applied) and receipt["result"]["publish_status"] == "success",
          "Confirmation for this exact publication is required.")
    state, published = online(page, folder, NEW)
    snap = state["snapshot"]
    _need(snap["version"] != plan["public"]["snapshot"]["version"] and snap["layout"] == plan["schema"]
          and state["semantic"] == applied["result"]["semantic"], "New online version does not match the draft.")
    sample = values(page, published, plan["periods"], published=True)
    checks = reconcile(plan["samples"], sample)
    _need(checks == applied["result"]["checks"] and sha(sample) == applied["result"]["sample_hash"]
          and display.public_state(page) == snap, "Published values differ from the approved draft.")
    receipt.update(ok=True, status="published_verified", version=snap["version"],
                   fully_verified=True, online=state, checks=checks)


def check_release_registry(args, plan, registry):
    """Verify the original draft evidence and the separately reviewed release adapter."""
    _need(args.mode in ("publish", "verify") and args.release_registry_sha256 == registry,
          "The current release registry must be reviewed separately.")
    if plan["registry"] == registry:
        return
    # The first SEC draft was saved before publication adopted the loaded-page htmlId.
    # Authenticate that registry and require identical capabilities and evidence
    # except for this adapter's code. Never use this branch to apply a draft.
    _need(args.draft_registry and plan["registry"] ==
          "db77f20f305bd6df31c95af5677e3ea7dd6700f63568ac77f48e3f96911ebf52",
          "Unknown draft registry. Review the adapter change before release.")
    archived, current = read(args.draft_registry), load_capability_registry()
    for doc, digest in [(archived, plan["registry"]), (current, registry)]:
        _need(doc.pop("registry_sha256") == digest == sha(doc), "Invalid registry snapshot.")
        [source] = [e for e in capability_by_operation(doc, OP)["evidence"]
                    if e["source_path"] == "scripts/read_dashboard/commands/sec_calls.py"]
        source.pop("source_sha256")
    _need(archived == current, "Additional capability or evidence changes detected.")


def preflight(args, registry):
    _need(args.domain == "qingcheng" and args.dashboard_id == BOARD and args.expected_dashboard_name == NAME,
          "Only the registered SEC board is supported.")
    record, issues = _core_api().validate_dashboard_domain_registration(BOARD, args.domain)
    _need(record["status"] == "registered" and not issues, "Missing SEC domain registration.")
    if args.mode == "plan":
        _need(len(set(args.period)) == len(args.period) == 2 and all(re.fullmatch(r"20\d{6}期", p) for p in args.period),
              "Select two distinct SEC periods.")
        return None, None
    plan = read(args.plan)
    _need(sha(plan) == args.plan_sha256 and plan["artifact_type"] == PLAN
          and plan["board"] == BOARD and plan["domain"] == "qingcheng" and plan["name"] == NAME
          and plan["version"] == "draft" and plan["publish"] is False
          and plan["after"] == definitions(NEW) and plan["baseline"] == definitions(OLD),
          "Only the reviewed SEC call plan is supported.")
    if args.mode == "apply":
        _need(args.confirm_production_write and plan["registry"] == registry, "Explicit draft confirmation and registry required.")
        return plan, None
    check_release_registry(args, plan, registry)
    applied = read(args.apply_receipt)
    _need(sha(applied) == args.receipt_sha256 and applied["artifact_type"] == APPLY
          and applied["plan_sha256"] == args.plan_sha256 and applied["status"] == "saved_draft_verified"
          and applied["ok"] is True and applied["published_unchanged"] is True and applied["published"] is False,
          "Publication requires a verified SEC draft receipt.")
    if args.mode == "publish":
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        _need(args.confirm_publish and cap["write_policy"] == "separate_confirmation", "Confirm publication separately.")
    else:
        _need(args.mode == "verify", "Unexpected SEC mode.")
    return plan, applied


def mark(path, receipt):
    with path.open("x", encoding="utf-8") as f:
        json.dump(receipt, f)


def execute(page, args, folder, root, registry, plan, applied):
    if args.mode in ("plan", "apply"):
        live = inspect(page, folder, args.period if plan is None else plan["periods"], registry)
        if plan is None:
            write_json(live[0], args.output)
            return dict(ok=True, writes=0, plan_sha256=sha(live[0]))
        _need(live[0] == plan, "SEC draft or published version drifted. No write.")
        receipt = dict(artifact_type=APPLY, plan_sha256=sha(plan), published=False, ok=False, status="starting", writes=[])
        journal = root / "apply.json"
        mark(journal, receipt)
        write_json(dict(plan=plan, schema=live[1], units=live[2], profile=live[3]), root / "baseline.json")
        apply(page, live, folder, receipt, journal)
    else:
        journal = root / "publication.json"
        _need(read(root / "apply.json") == applied, "Original draft receipt missing or changed.")
        if args.mode == "publish":
            html_id = extract_loaded_html_id(page.url)
            _need(html_id, "An editor session for this dashboard is required.")
            cfg = fetch_edit_config(page, BOARD)
            units = _snapshot_units(page, display.current_schema(page), BOARD)
            _, result = current_result(page, plan, folder, units)
            _need(result == applied["result"], "Draft profile or sample changed before publication.")
            guard(page, plan, plan["after"])
            fresh = fetch_edit_config(page, BOARD)
            payload_hash = publish_config_sha256(cfg, html_id)
            _need(fresh["dashboardId"] == BOARD and fresh["dashboardName"] == NAME
                  and extract_loaded_html_id(page.url) == html_id and publish_config_sha256(fresh, html_id) == payload_hash
                  and sha(display.parse_dashboard_html(fresh)) == plan["schema"] and require_registry() == registry,
                  "Unexpected dashboard publication payload.")
            receipt = dict(artifact_type=PUBLISH, plan_sha256=sha(plan), apply_sha256=sha(applied),
                           draft_registry=plan["registry"], release_registry=registry, payload_hash=payload_hash,
                           ok=False, status="publish_requested_unverified", fully_verified=False)
            mark(journal, receipt)
            write_json(receipt, args.output)
            receipt["result"] = publish_dashboard(page, fresh, "SEC潜客过程数据三表的接通率、户均通时与全链路统一", html_id)
            write_json(receipt, journal)
            write_json(receipt, args.output)
        else:
            receipt = read(journal)
        verify_online(page, plan, applied, folder, receipt)
    if args.mode != "verify":
        write_json(receipt, journal)
    write_json(receipt, args.output)
    return {k: v for k, v in receipt.items() if k not in ("writes", "result", "online", "checks")} | {"receipt_sha256": sha(receipt)}


def cmd_sec_calls(args):
    registry = require_registry()
    plan, applied = preflight(args, registry)
    folder = safe_artifact_dir(args.artifacts_dir)
    display.load_env_file(args.env_file)
    with display.import_playwright()() as pw:
        browser, ctx = display.launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            display.open_edit_page(page, args, ctx, display.build_edit_url(BOARD))
            display.verify_query_identity(page, OWNER)
            root = RUNTIME_DIR / "sec-call-attempts" / BOARD / sha(plan or {})
            writing = args.mode in ("apply", "publish")
            if writing:
                root.mkdir(parents=True, exist_ok=True)
            guard = dashboard_write_lock(RUNTIME_DIR, BOARD, sha(plan), registry) if writing else nullcontext()
            with guard:
                summary = execute(page, args, folder, root, registry, plan, applied)
        finally:
            browser.close()
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1
