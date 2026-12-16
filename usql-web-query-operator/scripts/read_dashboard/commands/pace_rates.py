"""Two physical-numerator ratios for a single registered market allocation-day pivot."""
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
from ..pivot_ratio_fields import (
    expected_rate, formula_matches, projection, replace_ratio_fields, require, validate_selection,
)
from ..profile import default_unit_value_payload, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .pivot_ratio_draft import (
    _config, _expect_before, _live, _profile, _project_profile, _published_hashes, _read,
    _resolve_formulas, _restore, _unit_read, _validate_checks, _write_backup,
)

OP = "append_market_pace_rates_draft"
PLAN = "MarketPaceRatesPlan"
DOMAIN = "market_consultant"
BOARD = "dashboard_3759973841100165121"
PIVOT = "unit_3803445342673076224"
LINE = "unit_3803529738811367424"
RELATION = "public_filter_relation_3803541065796739073"
DAY = "654907"
DEN = "8387973858551809"
H24 = "customized_1052970561360302081"
DEEP = "customized_1052970562304020480"
SQL_DIGEST = "825518220293fa935f0c30a7d08cf191dac9dea6cbb1d105c7ca56f3f6ed1981"
HOUR_FIELD = "9983585629333504"
DUAL_FIELD = "9983585629333505"
PERIOD = ["654906", "public_filter_3803541065796739075", "20261211期"]
CHANNEL = ["335729", "public_filter_3803541065796739077", "KOC-孟亚飞数学"]
RATIO_NAMES = ["6小时外呼", "双沟率"]


def selection():
    fields = [(HOUR_FIELD, "first_call_6h"), (DUAL_FIELD, "shuanggou_lead")]
    return dict(domain=DOMAIN, dashboard_id=BOARD, dashboard_name="运营侧数据看板", owner="lvshuai01",
                model_id=2345, subject_id=222686, component_id="node_ocmmhrhq6y2", unit_id=PIVOT,
                unit_name="进量_转化分析", denominator=dict(field_id=DEN, field_name="can_renew_ds_count_a"),
                ratios=[dict(name=n, numerator=dict(field_id=k, field_name=f))
                        for n, (k, f) in zip(RATIO_NAMES, fields, strict=True)],
                remove_ids=[], move_to_end_ids=[], anchor_id=DEN, header_color=None, decimals=1)


def verify_dataset(r):
    require_replacement(r, dataset_id="menu_set_3803433852106686465", model=2345,
                        sql_hash=SQL_DIGEST, column_count=52)
    require(r["dataset"]["name"] == "进量测试(市场渠道)", "The registered dataset name changed.")


def controls(result):
    raw = result["data"]["result"]
    require(result["status"] == "success" and raw.get("hasMore") is False and raw["taskId"]
            and [m["name"] for m in raw["meta"]] == [
                "slice_key", "day_key", "lead_cnt", "denom", "six_cnt", "double_cnt", "calls_24",
                "calls_48", "deep_cnt", "groups_n"], "Incomplete or incompatible independent controls.")
    rows = raw["data"]
    require({r[0] for r in rows} == {CHANNEL[2], "OTHER"}
            and len(rows) == len({(r[0], r[1]) for r in rows}), "Control grain changed.")
    checks = []
    for name, filters in (("channel", [PERIOD, CHANNEL]), ("period", [PERIOD])):
        subset = [r for r in rows if name == "period" or r[0] == CHANNEL[2]]
        days = sorted({r[1] for r in subset})
        require(days and all(isinstance(v, str) and v.startswith("2026-12-") for v in days),
                "Unexpected allocation-day controls.")
        for day in [*days, None]:
            part = [r for r in subset if not day or r[1] == day]
            den, six, dual, n24, n48 = [sum(exact_count(r[i]) for r in part) for i in range(3, 8)]
            require(0 <= six <= n24 <= n48 <= den, "Call controls are inconsistent.")
            checks.append(dict(label=name+"_"+(day or "total"), filters=filters, row=[day] if day else [],
                               denominator=den, numerators=[six, dual]))
    _validate_checks(checks, 2)
    return checks


def compose(unit, ids):
    s = selection()
    old = unit["unitMeasureList"]
    keys = [f["fieldId"] for f in old]
    require(len(ids) == len(set(ids)) == 2 and not set(ids).intersection(keys)
            and len(keys) == 13 and keys[1:3] == [DEN, H24] and keys[8] == DEEP
            and [f["fieldId"] for f in unit["unitDimensionList"]] == [DAY],
            "Allocation-day pivot or insertion anchors changed.")
    target = unit
    for anchor, template, title, ratio, field_id in zip(
            (DEN, DEEP), (old[2], old[8]), ("24h外呼", "深沟"), s["ratios"], ids, strict=True):
        require(template["showName"] == title and template["format"]["decimalPlaces"] == 1,
                "Reference column changed.")
        target = replace_ratio_fields(target, dict(s, anchor_id=anchor, ratios=[ratio]), [field_id],
                                      template, preserve_template_style=True)
    require([f for f in target["unitMeasureList"] if f["fieldId"] not in ids] == old,
            "Existing metrics changed.")
    return target


def values(page, unit, checks, ids=()):
    """One complete response per scope. Reconcile daily rows and weighted totals."""
    names = unit["unitDimensionList"] + unit["unitMeasureList"]
    expected_ids = [x["fieldId"] for x in names]
    actuals, original = [], {}
    for scope, filters in (("channel", [PERIOD, CHANNEL]), ("period", [PERIOD])):
        subset = [c for c in checks if c["filters"] == filters]
        payload = default_unit_value_payload(PIVOT, 100)
        payload.update(isConfig=True, versionId="draft", publicFilterList=[
            dict(paramId=k, fieldId=k, filterUnitId=fid, filterValue=[v], condition="in", orgParamType=2,
                 isSelectAll=0) for k, fid, v in filters])
        t = post_json(page, EDIT_API_ROOT + "/value/unit", payload, timeout_ms=60000)["data"][PIVOT]
        require(t["unitId"] == PIVOT and not t.get("error") and t["hasMore"] is False and t["totalData"]
                and [str(x["paramId"]) for x in t["title"]] == expected_ids
                and [x["name"] for x in t["title"]] == [x["showName"] for x in names],
                "Rendered pivot headers or completeness changed.")
        by_day = {r[DAY]: r for r in t["data"]}
        require(len(by_day) == len(t["data"]) == len(subset)-1 and
                set(by_day) == {c["row"][0] for c in subset if c["row"]}, "Day coverage mismatch.")
        by_day[None] = t["totalData"]
        for check in subset:
            row = by_day[check["row"][0] if check["row"] else None]
            den = check["denominator"]
            require(Decimal(str(row[DEN])) == den, "Refreshed denominator changed: " + check["label"])
            original[check["label"]] = {k: row[k] for k in expected_ids[1:] if k not in ids}
            if ids:
                rates = [Decimal(str(row[k])) for k in ids]
                require(all(value.is_finite() and abs(value-expected_rate(n, den)) <= Decimal("1e-8")
                            and abs(value*den-n) <= Decimal("1e-5")
                            for value, n in zip(rates, check["numerators"], strict=True)),
                        "Incorrect ratio for " + check["label"])
                actuals.append(dict(**check, observed_ratios=[str(x) for x in rates]))
    return sha(original), actuals


def line_sha(page):
    line = fetch_edit_unit_detail(page, LINE, BOARD, "draft")
    require(line["unitId"] == LINE and line["unitType"] == "u_line" and line["modelId"] == 2345,
            "Unexpected companion chart.")
    return sha(projection(line))


def bind(page, args, artifacts, dataset, result, registry):
    s = selection()
    checks = controls(result)
    live = _live(page, s, artifacts, False, checks, template_field_id=H24, preserve_template_style=True)
    members = [f for f in live.profile["public_filters"] if f["relation_id"] == RELATION]
    require(len(members) == 4 and {f["field_id"] for f in members} == {"654906", "335729", "335730", "335733"}
            and all(set(f["config"]["target_unit_ids"]) == {PIVOT, LINE} for f in members),
            "Filter coverage changed.")
    for key, numerator in ((H24, "first_call_24h"), (DEEP, "shengou_lead")):
        item = _formula_item(page, key)
        expected = "ifnull(sum(${" + numerator + "})/sum(${can_renew_ds_count_a}),0)"
        require(item["subjectId"] == s["subject_id"] and "".join(item["formula"].split()) == expected
                and DEN in {str(x["paramId"]) for x in item["dependencyIndicators"]},
                "Existing ratio denominator changed.")
    sample = compose(live.unit, ["customized_1000", "customized_1001"])
    plan = live.plan
    plan.pop("plan_sha256")
    plan.update(artifact_type=PLAN, operation=OP, version="draft", publish=False, registry_sha256=registry,
                source_receipt_sha256=sha(dataset), source_run=dataset["workflow"]["latest_run"]["id"],
                control_sha256=sha(result), line_sha256=line_sha(page),
                prior_values_sha256=values(page, live.unit, checks)[0],
                projected_names=sample["format"]["fieldMeasureNameSortList"])
    plan["plan_sha256"] = sha(plan)
    return live


def apply_pair(page, live, artifacts, receipt):
    plan = live.plan
    s, target = plan["selection"], None
    require(line_sha(page) == plan["line_sha256"] and _published_hashes(page, s) == plan["published"],
            "Chart or published state changed before writing.")
    try:
        ids = _resolve_formulas(page, live, receipt)
        target = compose(live.unit, ids)
        _expect_before(page, live)
        _write_unit_detail(page, BOARD, target, receipt["writes"])
        require(projection(_unit_read(page, s)) == projection(target), "Unit did not match both insertions.")
        _write_dashboard_schema(page, BOARD, s["dashboard_name"], live.schema, receipt["writes"], plan["schema_sha256"])
        require(projection(_unit_read(page, s)) == projection(target)
                and sha(parse_dashboard_html(_config(page, s))) == plan["schema_sha256"],
                "Draft schema or unit drifted.")
        _, after = _profile(page, s, artifacts)
        require(_project_profile(after, s, set(ids)) == _project_profile(live.profile, s, set())
                and line_sha(page) == plan["line_sha256"] and _published_hashes(page, s) == plan["published"],
                "Unexpected changes beyond the selected columns.")
        require(all(formula_matches(_formula_item(page, k), definition, k)
                    for k, definition in zip(ids, plan["formula_definitions"], strict=True)),
                "Formula definition or dependencies differ after save.")
        old_values, observed = values(page, target, plan["checks"], ids)
        require(old_values == plan["prior_values_sha256"] and len(observed) == len(plan["checks"]),
                "Old measures drifted or missing value checks.")
        receipt.update(ok=True, status="saved_draft_verified", value_checks=observed,
                       post_profile_sha256=after["profile_sha256"], preserved_line=True, published_unchanged=True,
                       preserved_measures=13, measure_count=len(target["unitMeasureList"]))
    except Exception as error:
        receipt.update(error=str(error), recovery="unverified", status="failed",
                       retained_formulas=[x for x in receipt["formulas"] if x["created"]])
        if target is not None:
            try:
                _restore(page, live, target, artifacts, receipt)
                receipt["recovery"] = "baseline_verified"
            except Exception as restore_error:
                receipt["recovery_error"] = str(restore_error)
        else:
            _, current = _profile(page, s, artifacts)
            if current["profile_sha256"] == plan["profile_sha256"]:
                receipt.update(recovery="baseline_verified", restored_profile_sha256=plan["profile_sha256"])


def check_registry():
    return draft_registry_hash(
        OP, cmd_pace_rates, endpoints=("model/customized/column/saveAndUpdate", "config/update/unit", "config/save/dashboardHtml"),
    )


def validate_apply(args, plan, registry):
    require(args.mode == "apply" and args.confirm_production_write
            and plan["artifact_type"] == PLAN and plan["operation"] == OP
            and plan["selection"] == selection() and plan["registry_sha256"] == registry
            and plan["publish"] is False and plan["version"] == "draft" and plan["sandbox"] is False
            and plan["plan_sha256"] == args.plan_sha256 == sha({k:v for k,v in plan.items() if k != "plan_sha256"}),
            "Exact approved draft plan, scope and hash required.")


def cmd_pace_rates(args):
    require(args.domain == DOMAIN and not args.output.exists(), "Check domain or existing output.")
    validate_selection(selection(), False, inherit_template_style=True)
    registration, errors = _core_api().validate_dashboard_domain_registration(BOARD, DOMAIN)
    require(registration.get("status") == "registered" and not errors, "Market registration required.")
    registry = check_registry()
    dataset, result = _read(args.dataset_receipt), _read(args.controls)
    verify_dataset(dataset)
    controls(result)
    if args.mode == "apply":
        planned = _read(args.plan)
        validate_apply(args, planned, registry)
    artifacts = safe_artifact_dir(args.artifacts_dir)
    with import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, False, args.browser_channel, None)
        try:
            page = context.new_page()
            verify_query_identity(page, selection()["owner"])
            page.goto(build_edit_url(BOARD), wait_until="domcontentloaded", timeout=45000)
            live = bind(page, args, artifacts, dataset, result, registry)
            if args.mode == "plan":
                write_json(live.plan, args.output)
                print(json.dumps(dict(ok=True, plan_sha256=live.plan["plan_sha256"], write_calls=0)))
                return 0
            require(planned == live.plan, "Live drift in " + ", ".join(
                k for k in planned.keys() | live.plan.keys() if planned.get(k) != live.plan.get(k)))
            with dashboard_write_lock(RUNTIME_DIR, BOARD, args.plan_sha256, registry):
                attempt = RUNTIME_DIR/"pace-rates-attempts"/BOARD/args.plan_sha256
                attempt.mkdir(exist_ok=False, parents=True)
                journal = attempt/"receipt.json"
                verify_query_identity(page, selection()["owner"])
                require(check_registry() == registry, "Registry drift.")
                backup = _write_backup(artifacts, BOARD, args.plan_sha256,
                                       dict(schema=live.schema, unit=live.unit, plan=planned))
                receipt = dict(artifact_type="MarketPaceRatesReceipt", ok=False, operation=OP, dashboard_id=BOARD,
                               unit_id=PIVOT, published=False, plan_sha256=args.plan_sha256, backup=str(backup),
                               pre_profile_sha256=planned["profile_sha256"], writes=[], formulas=[], status="started")
                write_json(receipt, journal)
                try:
                    apply_pair(page, live, artifacts, receipt)
                except Exception as exc:
                    receipt.update(status="stopped", error=str(exc))
                receipt["receipt_sha256"] = sha(receipt)
                write_json(receipt, journal)
                write_json(receipt, args.output)
                print(json.dumps({k:receipt.get(k) for k in ("ok", "status", "error", "recovery", "receipt_sha256")}))
                return 0 if receipt["ok"] else 1
        finally:
            browser.close()
