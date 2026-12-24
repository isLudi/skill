"""Separate, hash-bound draft and release transactions for the four Qingcheng boards."""
from __future__ import annotations

import copy
import json
import re
from contextlib import nullcontext
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import query_credentials, verify_query_identity

from ..common import write_json
from ..constants import UNIT_VALUE_API
from ..dashboard_change import (
    _core_api, artifact_sha256, canonical_sha256 as sha, publish_config_sha256,
    read_json_artifact, require_complete_profile,
)
from ..dashboard_write_adapters import (
    _formula_item, _formula_projection, _write_dashboard_schema, _write_formula, _write_unit_detail,
)
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from ..edit_profile import (
    EDIT_API_ROOT, build_edit_url, fetch_dataset_fields, fetch_edit_dashboard_config,
    fetch_edit_unit_detail, open_edit_page, parse_edit_url, profile_edit_dashboard,
)
from ..filter_edit import build_publish_payload, publish_dashboard
from ..pivot_ratio_fields import projection, require
from ..pivot_rebind import _cell_value
from ..profile import default_unit_value_payload, extract_component_units, fetch_dashboard_config, parse_dashboard_html, post_json
from ..qingcheng_rate_contracts import (
    DOMAIN, OWNER, OPS, SEC, TITLE_TARGETS, ADVISOR_EXPRESSION, FORMULA_ID,
    Target, physical_dependencies, rate_field, reviewed_changes,
)
from ..write_capabilities import capability_by_operation, load_capability_registry
from .receiving_key_draft import VERSION_ID, VERSION_LIST_API, _sanitize_version_fields


PLAN = "QingchengRateChangePlan"
APPLY = "QingchengRateDraftReceipt"
PUBLISH = "QingchengRatePublishReceipt"
FORMULA_ENDPOINT = "model/customized/column/saveAndUpdate"
UNIT_ENDPOINT = "config/update/unit"
SCHEMA_ENDPOINT = "config/save/dashboardHtml"


@dataclass
class Snapshot:
    version: str
    config: dict
    schema: dict
    units: dict
    profile: dict
    subjects: dict[int, int]
    catalogs: dict[int, list[dict]]
    formulas: dict


def config_state(config: dict) -> dict:
    payload = build_publish_payload(config, "<precondition>", None)
    payload["dashboardHtmlJson"] = parse_dashboard_html(config)
    return payload


def checked_config(page, target: Target, version: str) -> dict:
    config = fetch_edit_dashboard_config(page, target.dashboard_id, version)
    require(config.get("dashboardId") == target.dashboard_id
            and config.get("dashboardName") == target.dashboard_name,
            "Dashboard config identity differs from the registered target.")
    if version == "draft":
        require(config.get("ownerList") == [OWNER] and config.get("haveEditPermission") is True,
                "The exact registered owner and draft editing permission are required.")
    require(parse_dashboard_html(config).get("componentsTree"), "Dashboard layout is incomplete.")
    return config


def read_units(page, target: Target, version: str, schema: dict) -> dict:
    units = {}
    for component in extract_component_units(schema):
        uid = component["unit_id"]
        unit = fetch_edit_unit_detail(page, uid, target.dashboard_id, version)
        require(unit.get("unitId") == uid or (uid.startswith("public_filter_relation_") and not unit.get("unitId")),
                f"Unexpected unit identity: {uid}")
        units[uid] = unit
    require(units, "No verified dashboard units.")
    return units


def read_formulas(page, catalogs: dict[int, list[dict]]) -> dict:
    definitions = {}
    for subject, fields in catalogs.items():
        for field in fields:
            key = str(field["key"])
            if not FORMULA_ID.fullmatch(key):
                continue
            definition = _formula_projection(_formula_item(page, key))
            require(key not in definitions and definition["columnKey"] == key
                    and definition["subjectId"] == subject and definition["columnName"] == field["title"]
                    and definition["dataType"] == field["data_type"]
                    and isinstance(definition["dependencyIndicators"], list),
                    f"Formula readback differs from the subject catalog: {key}")
            definitions[key] = definition
    return definitions


def capture(page, target: Target, version: str, folder: Path) -> Snapshot:
    """Read all units, model catalogs and formulas, including unselected custom fields."""
    config = checked_config(page, target, version)
    schema = parse_dashboard_html(config)
    units = read_units(page, target, version, schema)
    rich = profile_edit_dashboard(page, target.dashboard_id, None, build_edit_url(target.dashboard_id),
                                  version, folder, False, True, DOMAIN)
    profile = require_complete_profile(rich)
    require(rich.get("complete") is True and profile["domain"] == DOMAIN
            and profile["dashboard_id"] == target.dashboard_id and profile["dashboard_name"] == target.dashboard_name
            and profile["version_id"] == version, "Incomplete or unrelated dashboard profile.")
    subjects = {}
    for unit in units.values():
        model = unit.get("dashboardModel") or {}
        subject = model.get("subjectId")
        if subject is None:
            continue
        model_id = model.get("applicationModelId")
        require(type(subject) is int and type(model_id) is int and model["modelType"] == 2
                and model["dashboardId"] == target.dashboard_id
                and subjects.get(subject, model_id) == model_id, "Invalid or ambiguous board subject.")
        subjects[subject] = model_id
    require(subjects and len(set(subjects.values())) == len(subjects),
            "Each application model must bind one subject in the board version.")
    catalogs = {}
    for tree in rich["dataset_fields"]:
        subject, fields = tree["subject_id"], tree.get("fields") or []
        require(subject in subjects and subject not in catalogs and tree["model_type"] == 2
                and not tree.get("error") and fields and len(fields) == tree["field_count"]
                and len({str(f["key"]) for f in fields}) == len(fields), "Incomplete or ambiguous subject field tree.")
        catalogs[subject] = sorted(fields, key=lambda field: str(field["key"]))
    require(catalogs.keys() == subjects.keys(), "A board subject has no complete field tree.")
    formulas = read_formulas(page, catalogs)
    for item in profile["formulas"]:
        key = item["formula_id"]
        if FORMULA_ID.fullmatch(key):
            f = formulas.get(key)
            require(f and f["columnName"] == item["name"] and f["formula"] == item["expression"]
                    and sorted_dependencies(f["dependencyIndicators"]) == item["dependencies"],
                    f"Profile and direct formula readback disagree: {key}")
    require(config_state(checked_config(page, target, version)) == config_state(config),
            "Dashboard config changed while reading the full profile.")
    return Snapshot(version, config, schema, units, profile, subjects, catalogs, formulas)


def sorted_dependencies(dependencies: list[dict]) -> list[dict]:
    # The shared profile normalizer sorts dependencies; formula projections
    # retain their exact original order for the actual write and readback.
    return sorted(copy.deepcopy(dependencies), key=lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True))


def stable_unit(unit: dict) -> dict:
    """The established write projection, also covering volatile keys in nested and public filters."""
    result = projection(unit)

    def clean_nested(value):
        if isinstance(value, dict):
            value.pop("uniqueKeyWithTimeStamp", None)
            if "preFilterTaskId" in value and re.fullmatch(r"[\d,;]*", str(value.get("preFilterTaskId") or "")):
                value.pop("preFilterTaskId", None)
            for item in value.values():
                clean_nested(item)
        elif isinstance(value, list):
            for item in value:
                clean_nested(item)

    clean_nested(result)
    return result


def unit_hashes(units: dict) -> dict:
    return {uid: sha(stable_unit(unit)) for uid, unit in units.items()}


def semantic_sha256(snapshot: Snapshot) -> str:
    """Compare across versions by model and unique formula identity; keep all payloads."""
    subjects = {subject: str(model) for subject, model in snapshot.subjects.items()}
    aliases = {key: f"formula:{subjects[f['subjectId']]}:{f['columnName']}"
               for key, f in snapshot.formulas.items()}
    require(len(set(aliases.values())) == len(aliases), "Version-normalized calculation identities are ambiguous.")

    def normalize(value):
        return _sanitize_version_fields(value, aliases, subjects)

    catalogs = {}
    for subject, fields in snapshot.catalogs.items():
        normalized = [normalize(f) for f in fields]
        catalogs[subjects[subject]] = sorted(normalized, key=lambda field: str(field["key"]))
    payload = config_state(snapshot.config)
    return sha({
        "layout": normalize(snapshot.schema),
        "metadata": normalize({k: payload[k] for k in ("dashboardId", "dashboardName", "description",
                                                       "owner", "jsPackages", "customHtmlFormat")}),
        "units": {uid: normalize({k: v for k, v in stable_unit(unit).items() if k != "id"})
                  for uid, unit in snapshot.units.items()},
        "catalogs": catalogs,
        "formulas": {aliases[key]: normalize(f) for key, f in snapshot.formulas.items()},
    })


def fingerprints(snapshot: Snapshot) -> dict:
    return {
        "version": snapshot.version,
        "config_sha256": sha(config_state(snapshot.config)),
        "schema_sha256": sha(snapshot.schema),
        "profile_sha256": _core_api().profile_sha256(snapshot.profile),
        "unit_sha256": unit_hashes(snapshot.units),
        "catalog_sha256": sha(snapshot.catalogs),
        "formula_sha256": {key: sha(f) for key, f in snapshot.formulas.items()},
        "semantic_sha256": semantic_sha256(snapshot),
    }


def active_version(page, target: Target) -> dict:
    rows = post_json(page, VERSION_LIST_API, {"id": target.dashboard_id}).get("data")
    require(isinstance(rows, list), "Published version list is unavailable.")
    active = [r for r in rows if r.get("versionStatus") == 1 and r.get("isGrayscale") == 0]
    require(len(active) == 1 and active[0]["dashboardId"] == target.dashboard_id
            and active[0]["dashboardName"] == target.dashboard_name
            and VERSION_ID.fullmatch(str(active[0]["versionId"])), "Unverified active full-release identity.")
    online = fetch_dashboard_config(page, target.dashboard_id)
    schema = parse_dashboard_html(online)
    require(online.get("dashboardId") == target.dashboard_id and online.get("dashboardName") == target.dashboard_name
            and schema.get("componentsTree") and schema == parse_dashboard_html(active[0]),
            "Published version and consumer layout disagree.")
    return {"version": active[0]["versionId"], "schema_sha256": sha(schema)}


def capture_public(page, target: Target, folder: Path) -> Snapshot:
    active = active_version(page, target)
    snapshot = capture(page, target, active["version"], folder)
    require(sha(snapshot.schema) == active["schema_sha256"] and active_version(page, target) == active,
            "Active public version changed during readback.")
    return snapshot


def project(before: Snapshot, target: Target, formulas: dict, units: dict) -> Snapshot:
    """Construct the exact expected full state for a subset of attempted writes."""
    after = copy.deepcopy(before)
    for rate in target.rates:
        key = rate.formula_id
        if key in formulas:
            old = before.formulas[key]
            new = formulas[key]
            after.formulas[key] = copy.deepcopy(new)
            entry = next(f for f in after.profile["formulas"] if f["formula_id"] == key)
            entry.update(name=new["columnName"], expression=new["formula"],
                         dependencies=sorted_dependencies(new["dependencyIndicators"]))
            if new["columnName"] != old["columnName"]:
                catalog = next(f for f in after.catalogs[rate.subject_id] if f["key"] == key)
                path, title = catalog["path"].rsplit(" / ", 1)
                require(title == old["columnName"], "Custom column field-tree path differs.")
                catalog.update(title=new["columnName"], path=path + " / " + new["columnName"])
        for consumer in rate.consumers:
            uid = consumer.unit_id
            if uid in units:
                after.units[uid] = copy.deepcopy(units[uid])
            component = next(c for c in after.profile["components"] if c["component_id"] == consumer.component_id)
            metric = next(f for f in component["fields"]["metrics"] if f["field_id"] == key)
            if key in formulas:
                metric["business_name"] = formulas[key]["columnName"]
            if uid in units:
                metric["display_name"] = next(f["showName"] for f in units[uid]["unitMeasureList"] if f["fieldId"] == key)
    after.profile["profile_sha256"] = _core_api().profile_sha256(after.profile)
    return after


def target_manifest(target: Target) -> list[dict]:
    return [
        {"formula_id": rate.formula_id, "model_id": rate.model_id, "subject_id": rate.subject_id,
         "column_name_before": rate.column_name, "column_name_after": rate.new_column_name or rate.column_name,
         "expression_before": rate.expression, "expression_after": rate.new_expression or rate.expression,
         "display_before": rate.title, "display_after": rate.new_title or rate.title,
         "consumers": [{"unit_id": c.unit_id, "component_id": c.component_id, "name": c.name}
                       for c in rate.consumers]}
        for rate in target.rates
    ]


def build_plan(target: Target, before: Snapshot, public: Snapshot, registry: str, sample: dict) -> tuple[dict, Snapshot]:
    formulas, units = reviewed_changes(target, before.units, before.profile, before.catalogs, before.formulas)
    rates = {r.formula_id for r in target.rates}
    require(not rates.intersection(public.formulas)
            and not {r.subject_id for r in target.rates}.intersection(public.subjects),
            "The published version is not isolated from the selected draft formula and subject.")
    after = project(before, target, formulas, units)
    baseline, expected, published = (fingerprints(s) for s in (before, after, public))
    plan = dict(artifact_type=PLAN, operation=target.operation, target=target.key,
                dashboard_id=target.dashboard_id, dashboard_name=target.dashboard_name, owner=OWNER, domain=DOMAIN,
                version="draft", publish=False, registry_sha256=registry, rates=target_manifest(target),
                baseline=baseline, expected=expected, published=published, sample=sample,
                formulas_before={key: before.formulas[key] for key in formulas}, formulas_after=formulas,
                publish_eligible=baseline["semantic_sha256"] == published["semantic_sha256"])
    plan["plan_sha256"] = artifact_sha256(plan, "plan_sha256")
    return plan, after


def inspect(page, target: Target, folder: Path, registry: str, sample: dict):
    before = capture(page, target, "draft", folder)
    public = capture_public(page, target, folder)
    plan, after = build_plan(target, before, public, registry, sample)
    return plan, before, after


def native_payload(snapshot: Snapshot, consumer, unit: dict, sample: dict) -> dict:
    uid = consumer.unit_id
    payload = default_unit_value_payload(uid, 25)
    if snapshot.version == "draft":
        payload.update(isConfig=True, versionId="draft")
    subject = unit["dashboardModel"]["subjectId"]
    for control in snapshot.profile["public_filters"]:
        if consumer.component_id not in control["target_component_ids"]:
            continue
        field_name = control["field_name"]
        values = [sample[field_name]] if sample.get(field_name) else control["values"]
        if not values:
            continue
        bindings = [b for b in control["extensions"].get("model_bindings", [])
                    if b["subject_id"] == subject and uid in b["unit_ids"]]
        require(len(bindings) == 1, f"Public filter is not uniquely bound to {uid}.")
        key = bindings[0]["field_id"]
        field = next(f for f in snapshot.catalogs[subject] if f["key"] == key)
        payload["publicFilterList"].append(dict(paramId=key, fieldId=key, filterUnitId=control["filter_id"],
                                                filterValue=values, condition=control["operator"] or "in",
                                                orgParamType=field["org_param_type"], isSelectAll=0))
    for item in unit.get("unitFilterList") or []:
        # Compound, saved condition trees stay bound to the unit. Only native
        # interactive leaf selections are passed as overrides.
        if not item.get("fieldId") or not item.get("filterUnitId"):
            continue
        fmt = item.get("format") or {}
        field = next(f for f in snapshot.catalogs[subject] if f["key"] == item["fieldId"])
        override = sample.get(field["title"])
        values = [override] if override else fmt.get("filterValue")
        if values and (fmt.get("isSelectAll") != 1 or override):
            payload["filterList"].append(dict(paramId=item["fieldId"], fieldId=item["fieldId"],
                                              filterUnitId=item["filterUnitId"], filterValue=values,
                                              condition=fmt.get("condition") or "in",
                                              orgParamType=fmt["orgParamType"], isSelectAll=0))
    return payload


def value_checks(page, target: Target, snapshot: Snapshot, sample: dict) -> dict:
    """Check the native result binding and bounded rows for every affected pivot."""
    checks = {}
    for rate in target.rates:
        for consumer in rate.consumers:
            uid = consumer.unit_id
            unit = snapshot.units[uid]
            subject = unit["dashboardModel"]["subjectId"]
            matches = [f for f in snapshot.formulas.values() if f["subjectId"] == subject
                       and f["columnName"] == (rate.new_column_name or rate.column_name)]
            require(len(matches) == 1, f"Result formula identity differs: {uid}")
            key = matches[0]["columnKey"]
            if snapshot.version == "draft":
                require(key == rate.formula_id, f"Draft result formula identity differs: {uid}")
            title = rate.new_title or rate.title
            rate_field(unit, key, title)
            payload = native_payload(snapshot, consumer, unit, sample)
            api = EDIT_API_ROOT + "/value/unit" if snapshot.version == "draft" else UNIT_VALUE_API
            result = post_json(page, api, payload, timeout_ms=60_000)
            value = (result.get("data") or {}).get(uid) or {}
            require(value.get("unitId") == uid and not value.get("error") and value.get("errorCode") in (None, 0)
                    and isinstance(value.get("data"), list), f"Native pivot result is unavailable: {uid}")
            headers = [col for col in value.get("title") or [] if col.get("name") == title]
            require(len(headers) == 1 and str(headers[0].get("paramId") or headers[0].get("fieldId") or key) == key,
                    f"Native pivot result title or field identity differs: {uid}")
            rows = list(value["data"])
            if value.get("totalData"):
                rows.append(value["totalData"])
            require(rows and all(key in row for row in rows), f"Native pivot result omitted the rate: {uid}")
            nulls = 0
            for row in rows:
                cell = _cell_value(row[key])
                guarded_rate = (rate.new_expression or rate.expression) == ADVISOR_EXPRESSION
                if cell is None and guarded_rate:
                    nulls += 1
                    continue
                try:
                    number = Decimal(str(cell))
                except InvalidOperation:
                    require(False, f"Non-numeric native rate: {uid}")
                require(number.is_finite() and (not guarded_rate or 0 <= number <= 1),
                        f"Invalid native rate: {uid}")
            checks[uid] = {"field_id": key, "title": title, "sample_rows": len(value["data"]),
                           "total_checked": bool(value.get("totalData")), "nulls": nulls}
    return checks


def guard(page, target: Target, expected: Snapshot, published: dict) -> None:
    """Fresh config/units and exact rate definitions before each write."""
    config = checked_config(page, target, "draft")
    require(config_state(config) == config_state(expected.config)
            and unit_hashes(read_units(page, target, "draft", expected.schema)) == unit_hashes(expected.units),
            "Draft layout, unit configuration or identity drifted.")
    for rate in target.rates:
        require(_formula_projection(_formula_item(page, rate.formula_id)) == expected.formulas[rate.formula_id],
                f"Rate formula drifted: {rate.formula_id}")
    require(active_version(page, target) == {
        "version": published["version"], "schema_sha256": published["schema_sha256"]},
        "Published version changed during the draft transaction.")


def equal_unit(page, target: Target, unit: dict) -> None:
    uid = unit["unitId"]
    require(stable_unit(fetch_edit_unit_detail(page, uid, target.dashboard_id, "draft")) == stable_unit(unit),
            f"Pivot write/readback mismatch: {uid}")


def equal_formula(page, definition: dict) -> None:
    require(_formula_projection(_formula_item(page, definition["columnKey"])) == definition,
            f"Formula write/readback mismatch: {definition['columnKey']}")


def check_physical_bindings(page, target: Target, rate, definition: dict) -> None:
    trees = fetch_dataset_fields(page, target.dashboard_id, [rate.subject_id], [2], [])
    require(len(trees) == 1 and trees[0]["subject_id"] == rate.subject_id
            and trees[0]["model_type"] == 2 and not trees[0].get("error")
            and trees[0]["field_count"] == len(trees[0]["fields"])
            and physical_dependencies(trees[0]["fields"], definition["formula"], model_id=rate.model_id)
            == definition["dependencyIndicators"], "Physical formula binding changed immediately before the write.")


def seal(receipt: dict) -> dict:
    receipt["receipt_sha256"] = artifact_sha256(receipt, "receipt_sha256")
    return receipt


def record(receipt: dict, journal: Path) -> None:
    temporary = journal.with_suffix(".tmp")
    write_json(seal(receipt), temporary)
    temporary.replace(journal)
    require(read_json_artifact(journal, "phase journal") == receipt, "Phase journal readback differs.")


def mark(journal: Path, receipt: dict) -> None:
    """A phase is attempted at most once even if its request or receipt is interrupted."""
    try:
        with journal.open("x", encoding="utf-8") as stream:
            json.dump(seal(receipt), stream, ensure_ascii=False)
    except FileExistsError:
        raise UsageError("This exact phase was already attempted; inspect the existing journal.") from None
    require(read_json_artifact(journal, "phase journal") == receipt, "Phase journal readback differs.")


def restore(page, target: Target, plan: dict, before: Snapshot, after: Snapshot,
            folder: Path, receipt: dict, journal: Path) -> None:
    current = capture(page, target, "draft", folder)
    require(fingerprints(capture_public(page, target, folder)) == plan["published"],
            "Published state changed; recovery is blocked.")
    if fingerprints(current) == plan["baseline"]:
        receipt["recovery"] = "baseline_verified"
        return
    touched_formulas = {entry["id"] for entry in receipt["attempted"] if entry["kind"] == "formula"}
    touched_units = {entry["id"] for entry in receipt["attempted"] if entry["kind"] == "unit"}
    changed_formulas = {key: after.formulas[key] for key in touched_formulas
                        if current.formulas.get(key) == after.formulas[key]}
    changed_units = {uid: after.units[uid] for uid in touched_units
                     if stable_unit(current.units[uid]) == stable_unit(after.units[uid])}
    expected = project(before, target, changed_formulas, changed_units)
    require(fingerprints(current) == fingerprints(expected),
            "Third-party or partial state detected; automatic recovery is blocked.")
    writes = receipt["writes"]

    def attempt(kind, key):
        receipt.setdefault("recovery_attempted", []).append({"kind": kind, "id": key})
        record(receipt, journal)

    # Restore only exact attempted changes, in reverse order.
    for entry in reversed(receipt["attempted"]):
        key = entry["id"]
        if entry["kind"] == "unit" and stable_unit(expected.units[key]) != stable_unit(before.units[key]):
            guard(page, target, expected, plan["published"])
            equal_unit(page, target, expected.units[key])
            attempt("unit", key)
            _write_unit_detail(page, target.dashboard_id, before.units[key], writes)
            equal_unit(page, target, before.units[key])
            expected.units[key] = before.units[key]
        if entry["kind"] == "formula" and expected.formulas[key] != before.formulas[key]:
            guard(page, target, expected, plan["published"])
            rate = next(r for r in target.rates if r.formula_id == key)
            check_physical_bindings(page, target, rate, before.formulas[key])
            equal_formula(page, expected.formulas[key])
            attempt("formula", key)
            _write_formula(page, before.formulas[key], writes)
            equal_formula(page, before.formulas[key])
            expected.formulas[key] = before.formulas[key]
    # Refresh consumers of restored shared formulas using their original payloads.
    # A schema save is required again to persist the compensated draft.
    for rate in reversed(target.rates):
        if rate.formula_id in changed_formulas:
            for consumer in reversed(rate.consumers):
                guard(page, target, before, plan["published"])
                equal_unit(page, target, before.units[consumer.unit_id])
                attempt("refresh", consumer.unit_id)
                _write_unit_detail(page, target.dashboard_id, before.units[consumer.unit_id], writes)
                equal_unit(page, target, before.units[consumer.unit_id])
    guard(page, target, before, plan["published"])
    attempt("schema", target.dashboard_id)
    _write_dashboard_schema(page, target.dashboard_id, target.dashboard_name, before.schema, writes,
                            expected_schema_sha256=plan["baseline"]["schema_sha256"])
    require(fingerprints(capture(page, target, "draft", folder)) == plan["baseline"]
            and fingerprints(capture_public(page, target, folder)) == plan["published"], "Full baseline recovery failed.")
    receipt["recovery"] = "baseline_verified"


def apply_draft(page, target: Target, plan: dict, before: Snapshot, after: Snapshot,
                folder: Path, receipt: dict, journal: Path) -> None:
    expected = copy.deepcopy(before)
    writes = receipt["writes"]

    def attempt(kind, key):
        receipt["attempted"].append({"kind": kind, "id": key})
        receipt["status"] = "writing"
        record(receipt, journal)

    try:
        for rate in target.rates:
            key = rate.formula_id
            if before.formulas[key] == after.formulas[key]:
                continue
            guard(page, target, expected, plan["published"])
            check_physical_bindings(page, target, rate, after.formulas[key])
            equal_formula(page, expected.formulas[key])
            attempt("formula", key)
            _write_formula(page, after.formulas[key], writes)
            equal_formula(page, after.formulas[key])
            expected.formulas[key] = after.formulas[key]
        for rate in target.rates:
            for consumer in rate.consumers:
                uid = consumer.unit_id
                guard(page, target, expected, plan["published"])
                equal_unit(page, target, expected.units[uid])
                attempt("unit", uid)
                _write_unit_detail(page, target.dashboard_id, after.units[uid], writes)
                equal_unit(page, target, after.units[uid])
                expected.units[uid] = after.units[uid]
        guard(page, target, after, plan["published"])
        require(fingerprints(capture_public(page, target, folder)) == plan["published"],
                "Published configuration drifted before draft save.")
        attempt("schema", target.dashboard_id)
        _write_dashboard_schema(page, target.dashboard_id, target.dashboard_name, before.schema, writes,
                                expected_schema_sha256=plan["baseline"]["schema_sha256"])
        current = capture(page, target, "draft", folder)
        require(fingerprints(current) == plan["expected"], "Full saved draft differs from the reviewed projection.")
        checks = value_checks(page, target, current, plan["sample"])
        require(fingerprints(capture(page, target, "draft", folder)) == plan["expected"]
                and fingerprints(capture_public(page, target, folder)) == plan["published"],
                "Draft or published configuration drifted during final acceptance.")
        guard(page, target, after, plan["published"])
        receipt.update(ok=True, status="saved_draft_verified", result=plan["expected"],
                       value_checks=checks, published_unchanged=True)
    except Exception as exc:
        receipt.update(ok=False, status="failed", error=str(exc), recovery="manual_review_required")
        record(receipt, journal)
        if not receipt["attempted"]:
            receipt["recovery"] = "no_writes"
            return
        try:
            restore(page, target, plan, before, after, folder, receipt, journal)
        except Exception as recovery:
            receipt["recovery_error"] = str(recovery)


def registry_hash(target: Target, handler) -> str:
    changes_formula = any(rate.new_expression or rate.new_column_name for rate in target.rates)
    endpoints = (FORMULA_ENDPOINT, UNIT_ENDPOINT, SCHEMA_ENDPOINT) if changes_formula else (UNIT_ENDPOINT, SCHEMA_ENDPOINT)
    prerequisites = ("update_component_fields", "update_layout")
    if changes_formula:
        prerequisites += ("update_qingcheng_shared_advisor_rate", "update_formula")
    if target == SEC:
        prerequisites += ("align_qingcheng_sec_call_metrics",)
    return draft_registry_hash(target.operation, handler, endpoints=endpoints, prerequisites=prerequisites)


def validate_sample(sample: dict) -> None:
    require(set(sample) <= {"qici", "month"} and all(
        isinstance(value, str) and re.fullmatch(r"20\d{6}期" if name == "qici" else r"20\d{4}", value)
        for name, value in sample.items()), "Invalid period or month sample.")


def validate_plan_projection(plan: dict, target: Target) -> None:
    """Reject even a rehashed artifact that expands the fixed edit contract."""
    old, new = plan["formulas_before"], plan["formulas_after"]
    baseline, expected = plan["baseline"], plan["expected"]
    keys = {rate.formula_id for rate in target.rates}
    require(set(old) == set(new) == keys, "Unexpected formula target set in the Plan.")
    require(baseline["version"] == expected["version"] == "draft"
            and baseline["schema_sha256"] == expected["schema_sha256"]
            and baseline["config_sha256"] == expected["config_sha256"]
            and baseline["unit_sha256"].keys() == expected["unit_sha256"].keys()
            and baseline["formula_sha256"].keys() == expected["formula_sha256"].keys(),
            "The proposed board, layout or identity set differs.")
    consumers = {c.unit_id for rate in target.rates for c in rate.consumers}
    require(consumers <= baseline["unit_sha256"].keys()
            and all(expected["unit_sha256"][uid] == digest for uid, digest in baseline["unit_sha256"].items()
                    if uid not in consumers)
            and all(expected["formula_sha256"][key] == digest for key, digest in baseline["formula_sha256"].items()
                    if key not in keys), "Unrelated unit or formula change in the Plan.")
    for rate in target.rates:
        key = rate.formula_id
        before, after = old[key], new[key]
        require(before["columnKey"] == key and before["subjectId"] == rate.subject_id
                and before["columnName"] == rate.column_name and before["formula"] == rate.expression
                and before["dataType"] == 1 and sha(before) == baseline["formula_sha256"][key]
                and sha(after) == expected["formula_sha256"][key],
                "Plan formula identity or baseline projection differs.")
        allowed = copy.deepcopy(before)
        if rate.new_expression:
            allowed["formula"] = rate.new_expression
            deps = after["dependencyIndicators"]
            names = list(dict.fromkeys(re.findall(r"\$\{(\w+)\}", rate.new_expression)))
            require(len(deps) == len(names) and len({d["paramId"] for d in deps}) == len(names)
                    and all(set(d) == {"paramId", "orgParamType", "needBoundaryValue"}
                            and isinstance(d["paramId"], str) and d["paramId"].isdigit()
                            and d["orgParamType"] == (2 if name in ("advisor_positive_revenue_key", "advisor_identity_key") else 1)
                            and d["needBoundaryValue"] is False for name, d in zip(names, deps)),
                    "Proposed physical dependency shape or order differs.")
            allowed["dependencyIndicators"] = deps
        if rate.new_column_name:
            allowed["columnName"] = rate.new_column_name
        require(allowed == after, "Formula change exceeds its reviewed definition.")
        for consumer in rate.consumers:
            uid = consumer.unit_id
            require((baseline["unit_sha256"][uid] != expected["unit_sha256"][uid]) == bool(rate.new_title),
                    "Unexpected unit projection in the Plan.")
    require(plan["publish_eligible"] is (baseline["semantic_sha256"] == plan["published"]["semantic_sha256"]),
            "Publication eligibility differs from the bound baseline.")


def preflight(args, target: Target, registry: str):
    require(args.domain == DOMAIN and args.dashboard_id == target.dashboard_id
            and args.expected_dashboard_name == target.dashboard_name, "Only the exact Qingcheng target is supported.")
    registered, issues = _core_api().validate_dashboard_domain_registration(target.dashboard_id, DOMAIN)
    require(registered["status"] == "registered" and not issues, "Dashboard domain registration is missing.")
    if args.mode == "plan":
        validate_sample({key: value for key, value in (("qici", args.period), ("month", args.month)) if value})
        return None, None
    require(args.output.resolve() != args.plan.resolve(), "Use an independent output artifact path.")
    plan = read_json_artifact(args.plan, PLAN)
    require(plan.get("plan_sha256") == args.plan_sha256 == artifact_sha256(plan, "plan_sha256")
            and plan.get("artifact_type") == PLAN and plan.get("operation") == target.operation
            and plan.get("target") == target.key and plan.get("dashboard_id") == target.dashboard_id
            and plan.get("dashboard_name") == target.dashboard_name and plan.get("domain") == DOMAIN
            and plan.get("owner") == OWNER and plan.get("version") == "draft" and plan.get("publish") is False
            and plan.get("registry_sha256") == registry and plan.get("rates") == target_manifest(target),
            "The exact reviewed target, registry and Plan SHA-256 are required.")
    validate_sample(plan["sample"])
    validate_plan_projection(plan, target)
    if args.mode == "apply":
        require(args.confirm_production_write, "Explicit draft Apply confirmation is required.")
        return plan, None
    require(args.mode in ("publish", "verify") and args.release_registry_sha256 == registry,
            "The current release registry needs separate review.")
    require(args.output.resolve() != args.apply_receipt.resolve(), "Use an independent release receipt path.")
    applied = read_json_artifact(args.apply_receipt, APPLY)
    require(applied.get("receipt_sha256") == args.receipt_sha256 == artifact_sha256(applied, "receipt_sha256")
            and applied.get("artifact_type") == APPLY and applied.get("plan_sha256") == args.plan_sha256
            and applied.get("registry_sha256") == registry and applied.get("ok") is True
            and applied.get("status") == "saved_draft_verified" and applied.get("published") is False
            and applied.get("published_unchanged") is True and applied.get("result") == plan["expected"],
            "Publication requires a successful, exact draft receipt.")
    if args.mode == "publish":
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        require(args.confirm_publish and cap["write_policy"] == "separate_confirmation"
                and cap["phase"] == "publish" and cap["adapter"] == "read_dashboard.filter_edit.publish_dashboard",
                "Publication must be separately confirmed.")
    return plan, applied


def verify_online(page, target: Target, plan: dict, applied: dict, folder: Path, receipt: dict) -> None:
    require(receipt["artifact_type"] == PUBLISH and receipt["plan_sha256"] == plan["plan_sha256"]
            and receipt["apply_sha256"] == applied["receipt_sha256"] and receipt["registry_sha256"] == plan["registry_sha256"]
            and receipt.get("result", {}).get("publish_status") == "success",
            "An acknowledged publication of this exact draft is required.")
    public = capture_public(page, target, folder)
    require(public.version != plan["published"]["version"]
            and semantic_sha256(public) == plan["expected"]["semantic_sha256"],
            "The active online version does not match the approved draft projection.")
    checks = value_checks(page, target, public, plan["sample"])
    state = fingerprints(public)
    require(active_version(page, target) == {"version": public.version, "schema_sha256": state["schema_sha256"]},
            "Active published version changed during verification.")
    receipt.pop("error", None)
    receipt.update(ok=True, status="published_verified", fully_verified=True, published=True,
                   version=public.version, online=state, value_checks=checks)


def execute(page, args, target: Target, registry: str, folder: Path, root: Path, plan, applied) -> dict:
    if args.mode == "plan":
        sample = {key: value for key, value in (("qici", args.period), ("month", args.month)) if value}
        validate_sample(sample)
        fresh, *_ = inspect(page, target, folder, registry, sample)
        write_json(fresh, args.output)
        return dict(ok=True, writes=0, plan_sha256=fresh["plan_sha256"], publish_eligible=fresh["publish_eligible"])
    require(args.output.resolve() not in {(root / name).resolve() for name in
                                          ("apply.json", "apply.tmp", "publication.json", "publication.tmp", "baseline.json")},
            "Output path must not overwrite a phase journal or baseline backup.")
    if args.mode == "apply":
        fresh, before, after = inspect(page, target, folder, registry, plan["sample"])
        require(fresh == plan, "Draft or published baseline drifted. No write.")
        journal = root / "apply.json"
        receipt = dict(artifact_type=APPLY, plan_sha256=plan["plan_sha256"], registry_sha256=registry,
                       ok=False, published=False, status="starting", writes=[], attempted=[])
        mark(journal, receipt)
        backup = dict(plan=plan, schema=before.schema, units=before.units, formulas=before.formulas,
                      profile=before.profile, catalogs=before.catalogs)
        backup_path = root / "baseline.json"
        with backup_path.open("x", encoding="utf-8") as stream:
            json.dump(backup, stream, ensure_ascii=False, indent=2)
        receipt["baseline_sha256"] = sha(backup)
        require(sha(read_json_artifact(backup_path, "draft baseline")) == receipt["baseline_sha256"],
                "Immutable draft baseline readback differs.")
        record(receipt, journal)
        apply_draft(page, target, plan, before, after, folder, receipt, journal)
        record(receipt, journal)
    else:
        journal = root / "publication.json"
        require(read_json_artifact(root / "apply.json", APPLY) == applied,
                "Original draft attempt receipt is missing or differs.")
        if args.mode == "publish":
            require(plan["publish_eligible"] is True, "The original draft includes unrelated differences from publication.")
            draft = capture(page, target, "draft", folder)
            require(fingerprints(draft) == plan["expected"] == applied["result"]
                    and fingerprints(capture_public(page, target, folder)) == plan["published"],
                    "Draft or published configuration drifted before release.")
            value_checks(page, target, draft, plan["sample"])
            require(fingerprints(capture(page, target, "draft", folder)) == plan["expected"]
                    and fingerprints(capture_public(page, target, folder)) == plan["published"],
                    "Full draft or published configuration drifted during release validation.")
            guard(page, target, draft, plan["published"])
            editor = parse_edit_url(page.url)
            html_id = editor["html_id"]
            require(editor["dashboard_id"] == target.dashboard_id and re.fullmatch(r"html_\d+", html_id or ""),
                    "Publication requires the exact loaded dashboard editor identity.")
            cfg = checked_config(page, target, "draft")
            payload_hash = publish_config_sha256(cfg, html_id)
            fresh = checked_config(page, target, "draft")
            require(config_state(fresh) == config_state(draft.config)
                    and publish_config_sha256(fresh, html_id) == payload_hash
                    and parse_edit_url(page.url) == editor
                    and load_capability_registry()["registry_sha256"] == registry,
                    "Publication payload, editor identity or registry drifted.")
            receipt = dict(artifact_type=PUBLISH, plan_sha256=plan["plan_sha256"], apply_sha256=applied["receipt_sha256"],
                           registry_sha256=registry, payload_sha256=payload_hash, ok=False,
                           status="publish_requested_unverified", fully_verified=False, published=False)
            mark(journal, receipt)
            write_json(receipt, args.output)
            try:
                receipt["result"] = publish_dashboard(page, fresh, args.version_description, html_id)
                record(receipt, journal)
            except Exception as exc:
                receipt["error"] = str(exc)
                record(receipt, journal)
                write_json(receipt, args.output)
                return receipt
        else:
            receipt = read_json_artifact(journal, PUBLISH)
            require(receipt.get("receipt_sha256") == artifact_sha256(receipt, "receipt_sha256"),
                    "Publication journal SHA-256 differs.")
        try:
            verify_online(page, target, plan, applied, folder, receipt)
        except Exception as exc:
            for key in ("version", "online", "value_checks"):
                receipt.pop(key, None)
            receipt.update(ok=False, status="publish_requested_unverified", fully_verified=False,
                           published=False, error=str(exc))
        if args.mode == "publish":
            record(receipt, journal)
    write_json(seal(receipt), args.output)
    return receipt


def run(args, target: Target, handler) -> int:
    registry = registry_hash(target, handler)
    plan, applied = preflight(args, target, registry)
    folder = safe_artifact_dir(args.artifacts_dir)
    args.username, args.password = query_credentials(args.env_file, args.username, args.password)
    writing = args.mode in ("apply", "publish")
    plan_hash = plan["plan_sha256"] if plan else None
    root = RUNTIME_DIR / "qingcheng-rate-attempts" / target.dashboard_id / (plan_hash or "plan")
    lock = dashboard_write_lock(RUNTIME_DIR, target.dashboard_id, plan_hash, registry) if writing else nullcontext()
    with lock, import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            open_edit_page(page, args, context, build_edit_url(target.dashboard_id))
            verify_query_identity(page, OWNER)
            require(parse_edit_url(page.url)["dashboard_id"] == target.dashboard_id,
                    "The loaded editor does not match the registered dashboard.")
            if writing:
                root.mkdir(parents=True, exist_ok=True)
            receipt = execute(page, args, target, registry, folder, root, plan, applied)
        finally:
            browser.close()
    summary = {k: v for k, v in receipt.items() if k not in ("result", "online", "value_checks", "attempted", "writes")}
    summary["writes"] = len(receipt["writes"]) if isinstance(receipt.get("writes"), list) else receipt.get("writes", 0)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if receipt["ok"] else 1


def cmd_qingcheng_ops_advisor_rate(args) -> int:
    return run(args, OPS, cmd_qingcheng_ops_advisor_rate)


def cmd_qingcheng_sec_3791_call_rate(args) -> int:
    return run(args, SEC, cmd_qingcheng_sec_3791_call_rate)


def cmd_qingcheng_order_rate_titles(args) -> int:
    require(args.target in TITLE_TARGETS, "Select the conversion or team_completion target.")
    return run(args, TITLE_TARGETS[args.target], cmd_qingcheng_order_rate_titles)
