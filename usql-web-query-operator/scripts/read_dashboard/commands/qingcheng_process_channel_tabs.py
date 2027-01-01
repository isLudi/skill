"""Governed channel-tab planning, one-shot draft transactions and release verification."""
from __future__ import annotations

from contextlib import nullcontext
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import time

from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from .. import qingcheng_process_channel_tabs as contract
from ..dashboard_build_evidence import menu_folder_snapshot
from ..dashboard_change import artifact_sha256, read_json_artifact
from ..dashboard_write_adapters import (
    PUBLIC_FILTER_UPDATE_API, SAVE_DASHBOARD_HTML_API, UPDATE_UNIT_API, _extract_key_values,
    _formula_item, _formula_projection, _recorded_post,
)
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from ..filter_edit import EDIT_DASHBOARD_PUBLISH_WARN_API, EDIT_DASHBOARD_SAVE_AND_PUBLISH_API, build_publish_payload
from ..menu import fetch_dashboard_menu
from ..pivot_ratio_fields import require
from ..qingcheng_process_channel_tabs import (
    DRAFT_SUBJECT, RELATION, ENDPOINTS, FILTERS, FOLDER, LEADS, OPERATION, PROD, PUBLIC_SUBJECT, VERSION,
    board_ids, check_inventory, check_samples, comparable, design, differences, leaves, link, profile_hashes,
    project_layout, protected, read_values, relation_id, semantic, sha, unit_ids, validate_pivots, verify_layout,
    verify_values, witness,
)
from ..write_capabilities import capability_by_operation, load_capability_registry
from . import qingcheng_rates as rates
from .qingcheng_ops_course_pivot import filter_option_values, public_filter_payload

OWNER = rates.OWNER

PLAN = "QingchengProcessChannelTabsPlan"
APPLY = "QingchengProcessChannelTabsApplyReceipt"
PUBLISH = "QingchengProcessChannelTabsPublishReceipt"
VERIFY = "QingchengProcessChannelTabsVerifyReceipt"
SANDBOX = "QingchengProcessChannelTabsSandboxReceipt"
BUILD = "QingchengProcessChannelTabsBuildReceipt"
ROOT = RUNTIME_DIR / "qingcheng-process-channel-tabs"
ATTEMPTS = ROOT / "attempts"
ADAPTER = "read_dashboard.commands.qingcheng_process_channel_tabs.cmd_qingcheng_process_channel_tabs"
ERRORS = (UsageError, KeyError, ValueError, TypeError, IndexError, StopIteration)


def sources():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (
        Path(contract.__file__), Path(__file__), Path(__file__).with_name("qingcheng_process_channel_tabs_bootstrap.py")
    )}


def save_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False, indent=2)
    except FileExistsError:
        raise UsageError("Existing artifact or attempt. Inspect the original receipt before proceeding.") from None
    require(read_json_artifact(path, "saved artifact") == data, "Artifact readback differs.")


def checked_artifact(path, kind, field, digest):
    item = read_json_artifact(path, kind)
    require(item.get("artifact_type") == kind and item.get("operation") == OPERATION
            and item.get(field) == digest == artifact_sha256(item, field), "Incorrect artifact identity or SHA-256.")
    return item


def scope(args):
    sandbox = args.mode == "sandbox" or getattr(args, "sandbox", False)
    board = getattr(args, "dashboard_id", None)
    existing = getattr(args, "sandbox_dashboard_id", None)
    name = getattr(args, "expected_dashboard_name", None)
    folder = getattr(args, "bootstrap_in_folder_id", None)
    bootstrap = getattr(args, "bootstrap_dashboard_name", None)
    build = getattr(args, "build_receipt", None)
    require(args.domain == "qingcheng", "Only Qingcheng is supported.")
    if not sandbox:
        require((board, name) == (PROD.dashboard_id, PROD.dashboard_name)
                and not any((existing, folder, bootstrap, build)), "Exact process dashboard ID and name required.")
        return dict(mode="production", dashboard_id=board, dashboard_name=name)
    require(not board, "Production ID is forbidden in sandbox mode.")
    if folder:
        require(folder == FOLDER["folder_id"] and isinstance(bootstrap, str)
                and bool(contract.SANDBOX_NAME_PATTERN.fullmatch(bootstrap))
                and not any((existing, name, build)), "Expected the approved unique 2B bootstrap name and folder.")
        return dict(mode="bootstrap", dashboard_id=None, dashboard_name=bootstrap)
    require(not bootstrap and isinstance(existing, str) and re.fullmatch(r"dashboard_\d+", existing)
            and existing != PROD.dashboard_id and isinstance(name, str)
            and bool(contract.SANDBOX_NAME_PATTERN.fullmatch(name)) and build,
            "Existing sandbox needs exact ID, approved name and construction receipt.")
    return dict(mode="sandbox", dashboard_id=existing, dashboard_name=name)


def registry_for(mode):
    registry = load_capability_registry()
    cap = capability_by_operation(registry, OPERATION)
    require(cap["adapter"] == ADAPTER and cap["write_endpoints"] == list(ENDPOINTS)
            and cap["readback_endpoints"] == list(contract.READBACK)
            and cap["transaction_class"] == "creation_saga" and cap["phase"] == "draft"
            and cap["recovery_policy"] == "creation_saga_no_auto_delete", "Dedicated capability scope mismatch.")
    if mode in ("apply", "publish"):
        require(draft_registry_hash(OPERATION, cmd_qingcheng_process_channel_tabs,
                                    endpoints=ENDPOINTS, creates_resources=True) == registry["registry_sha256"],
                "Registry changed during preflight.")
    return registry["registry_sha256"]


def attempt_path(board, digest, phase):
    return ATTEMPTS / board / digest / (phase + ".json")


def check_build(path, target):
    raw = read_json_artifact(path, BUILD)
    build = checked_artifact(path, BUILD, "receipt_sha256", raw.get("receipt_sha256"))
    require(build.get("ok") is True and build.get("published") is False
            and build["dashboard_id"] == target["dashboard_id"] and build["dashboard_name"] == target["dashboard_name"]
            and build["folder"] == FOLDER and build["owner"] == OWNER and build["model"] == contract.MODEL
            and build["subject"] not in (DRAFT_SUBJECT, PUBLIC_SUBJECT)
            and build["baseline_sha256"] and build["source_sha256"], "The sandbox construction receipt is unrelated.")
    original = ATTEMPTS / "bootstrap" / sha([FOLDER, target["dashboard_name"]]) / "build.json"
    require(read_json_artifact(original, "original build journal") == build, "Unrecognized build receipt.")
    return build


def preflight(args):
    target = scope(args)
    registry = registry_for(args.mode)
    require(not args.output.exists() and args.output.resolve().is_relative_to(ROOT.resolve())
            and not args.output.resolve().is_relative_to(ATTEMPTS.resolve()),
            "Use a fresh output path under the dedicated runtime, outside the attempt journals.")
    require(not args.artifacts_dir.resolve().is_relative_to(ATTEMPTS.resolve()), "Artifacts must be outside journals.")
    if args.mode == "sandbox":
        require(args.confirm_sandbox_write and args.headed, "Sandbox requires headed mode and explicit confirmation.")
        if target["mode"] == "bootstrap":
            require(not (ATTEMPTS / "bootstrap" / sha([FOLDER, target["dashboard_name"]]) / "build.json").exists(),
                    "This sandbox name has an existing construction attempt.")
    if args.mode == "apply":
        require(args.confirm_production_write, "Production draft requires explicit authorization.")
    build = check_build(args.build_receipt, target) if target["mode"] == "sandbox" else None
    plan = applied = publication = None
    if args.mode != "plan":
        plan = checked_artifact(args.plan, PLAN, "plan_sha256", args.plan_sha256)
        strict_plan = args.mode in ("sandbox", "apply")
        require(plan.get("scope") == target
                and (not strict_plan or (plan.get("registry_sha256") == registry and plan.get("sources") == sources()))
                and plan.get("status") == "ready"
                and not plan["blocked_reasons"] and not plan["differences"]
                and plan.get("build_receipt_sha256") == (build["receipt_sha256"] if build else None),
                "Expected the exact reviewed, unblocked plan for this scope and registry.")
        if args.mode in ("apply", "publish", "verify"):
            require(plan.get("capability") == dict(maturity="verified", write_policy="allowlisted",
                    readback_coverage="full") and plan["domain"] == "qingcheng" and plan["owner"] == OWNER
                    and plan["model"] == contract.MODEL and plan["folder"] == FOLDER
                    and plan["published"]["version"] == VERSION, "Production plan identity mismatch.")
    if args.mode in ("publish", "verify"):
        require(args.release_registry_sha256 == registry, "Release registry drift.")
        applied = checked_artifact(args.apply_receipt, APPLY, "receipt_sha256", args.receipt_sha256)
        require(applied["plan_sha256"] == args.plan_sha256
                and applied["registry_sha256"] in (registry, plan["registry_sha256"])
                and applied["status"] == "saved_draft_verified" and applied["ok"] is True
                and applied["published_unchanged"] is True and applied["published"] is False
                and len(applied["checks"]) == 8 and len(applied["steps"]) == 6
                and read_json_artifact(attempt_path(PROD.dashboard_id, args.plan_sha256, "apply"), APPLY) == applied,
                "A successful, original draft receipt is required.")
        unit_ids(applied["unit_ids"])
        post = applied["post_state"]
        expected = expected_state(plan, {uid: post["units"][uid] for uid in applied["unit_ids"]})
        require(not compare_state(post, expected) and applied["post_evidence"] == evidence(post)
                and all(step["status"] == "confirmed" and step["phase"] == "forward" for step in applied["steps"]),
                "Draft receipt and exact projection differ.")
        if args.mode == "publish":
            cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
            require(args.confirm_publish and args.version_description.strip() == args.version_description
                    and args.version_description and cap["phase"] == "publish"
                    and cap["write_policy"] == "separate_confirmation"
                    and cap["adapter"] == "read_dashboard.filter_edit.publish_dashboard"
                    and cap["write_endpoints"] == ["version/dashboard/publishWarn", "version/dashboard/saveAndPublish"],
                    "Separate publication confirmation and description are required.")
        else:
            publication = checked_artifact(args.publish_receipt, PUBLISH, "publish_receipt_sha256",
                                           args.publish_receipt_sha256)
            publication_registry = publication["registry_sha256"]
            require(publication["plan_sha256"] == args.plan_sha256
                    and publication_registry in (registry, plan["registry_sha256"])
                    and publication["apply_receipt_sha256"] == args.receipt_sha256
                    and publication["accepted"] is True and publication["submitted"] is True,
                    "Expected an accepted, exact publication attempt.")
            primary_journal = attempt_path(PROD.dashboard_id, args.plan_sha256, "publish")
            alt_journal = attempt_path(PROD.dashboard_id, args.plan_sha256, f"publish-{publication_registry[:12]}")
            matched = (
                (primary_journal.exists() and read_json_artifact(primary_journal, PUBLISH) == publication)
                or (alt_journal.exists() and read_json_artifact(alt_journal, PUBLISH) == publication)
            )
            require(matched, "Expected an accepted, exact publication attempt.")
    return target, registry, build, plan, applied, publication


def folder_snapshot(page):
    snapshot = menu_folder_snapshot(fetch_dashboard_menu(page), **FOLDER)
    rows = snapshot["dashboards"]
    require(len({row["dashboard_id"] for row in rows}) == len(rows), "Ambiguous folder inventory.")
    return snapshot


def in_folder(snapshot, target):
    matches = [row for row in snapshot["dashboards"] if row["dashboard_name"] == target.dashboard_name]
    require(len(matches) == 1 and matches[0]["dashboard_id"] == target.dashboard_id, "Folder identity drift.")


def version_row(page, target):
    rows = rates.post_json(page, rates.VERSION_LIST_API, {"id": target.dashboard_id})["data"]
    require(isinstance(rows, list), "Version inventory unavailable.")
    active = [v for v in rows if v["versionStatus"] == 1]
    if target != PROD:
        require(not rows, "Sandbox must be unpublished.")
        return None
    require(len(active) == 1 and active[0]["isGrayscale"] == 0
            and active[0]["dashboardId"] == target.dashboard_id and active[0]["dashboardName"] == target.dashboard_name
            and re.fullmatch(r"version_\d+", active[0]["versionId"]), "Exactly one active full release required.")
    return active[0]


def capture(page, target, folder, *, public=False):
    """Augment the rates reader with raw formula DTOs, the five controls and both profile hashes."""
    row = version_row(page, target) if public else None
    snap = rates.capture_public(page, target, folder) if public else rates.capture(page, target, "draft", folder)
    require(len(snap.subjects) == 1, "Ambiguous board subject.")
    subject, model = next(iter(snap.subjects.items()))
    require(str(model) == contract.MODEL and snap.config["ownerList"] == [OWNER], "Owner or model drift.")
    if target == PROD:
        if not public or snap.version == VERSION:
            require(str(subject) == (PUBLIC_SUBJECT if public else DRAFT_SUBJECT), "Wrong production subject.")
    else:
        require(str(subject) not in (DRAFT_SUBJECT, PUBLIC_SUBJECT), "Sandbox subject is shared.")
    controls = {}
    for unit in snap.units.values():
        for field in unit.get("unitFilterList") or []:
            key = field["filterUnitId"]
            require(key not in controls and re.fullmatch(r"filter_\d+", key), "Duplicate local filter.")
            controls[key] = rates.fetch_edit_unit_detail(page, key, target.dashboard_id, snap.version)
    formulas = {key: _formula_item(page, key) for key in snap.formulas}
    require({key: _formula_projection(item) for key, item in formulas.items()} == snap.formulas,
            "Formula readback drifted.")
    rich = rates.profile_edit_dashboard(page, target.dashboard_id, None, rates.build_edit_url(target.dashboard_id),
                                        snap.version, folder, False, True, "qingcheng")
    hashes = profile_hashes(rich)
    require(hashes["profile_sha256"] == rates._core_api().profile_sha256(snap.profile),
            "Normalized profile drift.")
    metadata = rates.config_state(snap.config)
    metadata.pop("dashboardHtmlJson")
    metadata.update({key: snap.config.get(key) for key in ("packageVersion", "dashboardLevel")})
    state = dict(dashboard_id=target.dashboard_id, dashboard_name=target.dashboard_name, subject=str(subject),
                 version=snap.version, schema=snap.schema, metadata=metadata, units=snap.units, controls=controls,
                 catalog=snap.catalogs[subject], formulas=formulas, profile=snap.profile, hashes=hashes,
                 html_id=snap.config["htmlId"], fingerprints=rates.fingerprints(snap))
    check_inventory(state)
    confirmed = rates.checked_config(page, target, snap.version)
    require(comparable(rates.read_units(page, target, snap.version, snap.schema)) == comparable(snap.units)
            and rates.config_state(confirmed) == rates.config_state(snap.config)
            and re.fullmatch(r"html_\d+", str(confirmed.get("htmlId") or ""))
            and all(comparable(rates.fetch_edit_unit_detail(page, key, target.dashboard_id, snap.version)) == comparable(item)
                    for key, item in controls.items()),
            "Units or configuration drifted during capture.")
    if public:
        require(row == version_row(page, target) and row["versionId"] == snap.version
                and rates.parse_dashboard_html(row) == snap.schema, "Active release drifted during capture.")
        state["release"] = row
    return state


def evidence(state):
    return dict(raw_sha256=sha(protected(state)), semantic_sha256=sha(semantic(state)),
                protected_sha256=sha(comparable(protected(state))), profile_sha256=state["hashes"]["profile_sha256"],
                snapshot_sha256=state["hashes"]["snapshot_sha256"], version=state["version"],
                subject=state["subject"], schema_sha256=sha(state["schema"]),
                release_sha256=sha(state["release"]) if "release" in state else None)


def stable_evidence(item):
    return {k: v for k, v in item.items() if k not in ("raw_sha256", "snapshot_sha256")} if item is not None else None


class Live:
    def __init__(self, page, target, folder):
        self.page = page
        self.target = target
        self.folder = folder

    def draft(self):
        in_folder(folder_snapshot(self.page), self.target)
        return capture(self.page, self.target, self.folder)

    def public(self):
        if self.target != PROD:
            version_row(self.page, self.target)
            return None
        return capture(self.page, self.target, self.folder, public=True)

    def request(self, uid, filters, draft, number):
        body = rates.default_unit_value_payload(uid, 200)
        body["page"]["pageNo"] = number
        body.update(publicFilterList=deepcopy(filters), isConfig=draft)
        if draft:
            body["versionId"] = "draft"
        endpoint = rates.EDIT_API_ROOT + "/value/unit" if draft else rates.UNIT_VALUE_API
        return rates.post_json(self.page, endpoint, body)["data"][uid]

    def options(self, key, draft):
        if draft:
            return filter_option_values(self.page, {"unitId": key})
        endpoint = rates.UNIT_VALUE_API.rsplit("/", 1)[0] + "/filter"
        data = rates.post_json(self.page, endpoint, dict(id=key, displayDataList=[], filterList=[], isConfig=False))
        children = data["data"][key]["children"]
        require(isinstance(children, list) and all(isinstance(item, dict) for item in children),
                "The native public-filter option list is unavailable.")
        values = list(dict.fromkeys(
            item["value"] for item in children if isinstance(item.get("value"), str) and item["value"].strip()
        ))
        require(values, "The required public filter has no observed nonempty candidate value.")
        return values

    def samples(self, state):
        ids = board_ids(state)
        units = state["units"]
        ref = units[ids[0]]
        entries = leaves(units[relation_id(state)], state["subject"], [ids[-1], *ids[:4]])
        qici_leaf = entries[0]
        clear_qici = dict(public_filter_payload(dict(
            field_id="695192", field_name="qici", filter_id=qici_leaf["unitId"], value=""
        )), filterValue=[])
        baseline = read_values(self.request, ref, [clear_qici], draft=True)
        result = []
        for leaf, (_, fid, name, _) in zip(entries, FILTERS, strict=True):
            key = leaf["unitId"]
            candidates = self.options(key, True)
            if fid == "695192" and "20270101期" in candidates:
                candidates = ["20270101期", *[v for v in candidates if v != "20270101期"]]
            for value in candidates:
                item = dict(field_id=fid, field_name=name, filter_id=key, value=value)
                filters = [public_filter_payload(item)] if fid == "695192" else [clear_qici, public_filter_payload(item)]
                test = read_values(self.request, ref, filters, draft=True, allow_empty=True)
                if test and 0 < test["totals"][LEADS] < baseline["totals"][LEADS]:
                    if fid in test["dimension_ids"]:
                        witness(test, fid, value)
                    result.append(item)
                    break
            else:
                raise UsageError(f"No strict subset for {name}.")
        return result

    def values(self, state, plan, ids):
        return verify_values(self.request, self.options, state, plan["samples"], ids, public_filter_payload)

    def detail(self, uid):
        return rates.fetch_edit_unit_detail(self.page, uid, self.target.dashboard_id, "draft")

    def send(self, endpoint, body, before, observations):
        if endpoint == ENDPOINTS[0]:
            return _recorded_post(self.page, UPDATE_UNIT_API, body, observations)
        if endpoint == ENDPOINTS[1]:
            return _recorded_post(self.page, SAVE_DASHBOARD_HTML_API, body, observations)
        require(endpoint == ENDPOINTS[2], "Unexpected draft endpoint.")
        return _recorded_post(self.page, PUBLIC_FILTER_UPDATE_API, body, observations)

    def request_body(self, endpoint, payload, before):
        if endpoint == ENDPOINTS[0]:
            return payload
        config = None
        for _ in range(2):
            config = rates.checked_config(self.page, self.target, "draft")
            require(re.fullmatch(r"html_\d+", str(config.get("htmlId") or ""))
                    and rates.parse_dashboard_html(config) == before["schema"],
                    "Write precondition changed.")
        if endpoint == ENDPOINTS[1]:
            return dict(dashboardId=self.target.dashboard_id, dashboardName=self.target.dashboard_name,
                        description=config.get("description") or "", htmlId=config["htmlId"],
                        dashboardHtmlJson=json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                        jsPackages=config.get("jsPackages"), clientInfo=config.get("clientInfo"),
                        customHtmlFormat=config.get("customHtmlFormat") or {},
                        saveUnitList=_extract_key_values(payload, {"unitId"}),
                        allUnitList=_extract_key_values(payload, {"unitId", "filterUnitId"}))
        return dict(payload, dashboardId=self.target.dashboard_id, versionId="draft", htmlId=config["htmlId"])


def plan_for(live, target, registry, build=None, pinned=None, source=None):
    """Retain the raw and canonical evidence and every unexplained path, even for a blocked plan."""
    cap = capability_by_operation(load_capability_registry(), OPERATION)
    plan = dict(artifact_type=PLAN, schema_version="1.0.0", operation=OPERATION, scope=target, domain="qingcheng",
                owner=OWNER, folder=FOLDER, model=contract.MODEL, registry_sha256=registry, sources=sources(),
                capability={k: cap[k] for k in ("maturity", "write_policy", "readback_coverage")},
                blocked_reasons=[], differences=[], build_receipt_sha256=build["receipt_sha256"] if build else None,
                write_calls=0, publish=False)
    if build and build.get("bootstrap_plan_sha256"):
        plan["bootstrap_plan_sha256"] = build["bootstrap_plan_sha256"]
    before = None
    try:
        folder = folder_snapshot(live.page)
        plan["folder_snapshot_sha256"] = folder["snapshot_sha256"]
        bootstrap = target["mode"] == "bootstrap"
        if bootstrap:
            require(not any(x["dashboard_name"] == target["dashboard_name"] for x in folder["dashboards"]),
                    "Sandbox name already occupied.")
        before = live.draft()
        plan["baseline"] = before
        plan["raw_sha256"] = sha(protected(before))
        public = live.public()
        plan["published"] = public
        if public:
            plan["published_raw_sha256"] = sha(protected(public))
            plan["differences"] = list(differences(semantic(before), semantic(public)))
            if plan["differences"]:
                plan["blocked_reasons"].append("Draft and active release differ.")
            plan["published_evidence"] = evidence(public)
            require(public["version"] == VERSION, "Active version differs from the approved baseline.")
            validate_pivots(public)
            require(sha(before["schema"]) == sha(public["schema"]) == contract.SCHEMA_SHA
                    and before["hashes"]["profile_sha256"] == contract.PROFILE_SHA
                    and sha(comparable(before["units"][RELATION])) == contract.COMPARABLE_RELATION_SHA,
                    "Approved schema, profile or filter relation drifted.")
        else:
            require(build and source and before["subject"] == build["subject"]
                    and sha(comparable(protected(before))) == build["baseline_sha256"]
                    and sha(comparable(protected(source))) == build["source_sha256"],
                    "Sandbox provenance or baseline drifted.")
            plan["source_sha256"] = build["source_sha256"]
        plan["baseline_evidence"] = evidence(before)
        plan["design"] = design(before, sha([target, plan["baseline_evidence"]["protected_sha256"]]))
        plan["samples"] = deepcopy(pinned) if pinned is not None else live.samples(before)
        check_samples(plan["samples"], before)
        if pinned is not None:
            for sample in pinned:
                require(sample["value"] in live.options(sample["filter_id"], True), "Pinned sample unavailable.")
        require(stable_evidence(evidence(live.draft())) == stable_evidence(plan["baseline_evidence"]),
                "Draft drift during planning.")
        if public:
            require(stable_evidence(evidence(live.public())) == stable_evidence(plan["published_evidence"]),
                    "Release drift during planning.")
        else:
            require(live.public() is None, "Sandbox was published.")
        require(folder_snapshot(live.page) == folder, "Folder inventory changed during planning.")
    except Exception as exc:
        plan["blocked_reasons"].append(str(exc) if isinstance(exc, ERRORS) else type(exc).__name__)
        if plan.get("published") and "published_evidence" not in plan:
            plan["differences"] = list(differences(protected(before), protected(plan["published"])))
    plan["status"] = "blocked" if plan["blocked_reasons"] else "ready"
    plan["plan_sha256"] = artifact_sha256(plan, "plan_sha256")
    return plan


def check_public(live, plan):
    current = live.public()
    require((stable_evidence(evidence(current)) if current else None) == stable_evidence(plan.get("published_evidence")),
            "Active version drift.")


def compare_state(actual, expected):
    return list(differences(comparable(protected(expected)), comparable(protected(actual))))


def drift_probes(live, before, plan):
    checks = []
    for name in ("layout", "filter_target", "formula"):
        stale = deepcopy(before)
        if name == "layout":
            stale["schema"]["componentsTree"][0]["id"] += "_stale"
        elif name == "filter_target":
            leaf = stale["units"][relation_id(stale)]["unitList"][0]["unitList"][0]
            leaf["format"]["dashboardUnitList"].pop()
        else:
            next(iter(stale["formulas"].values()))["formula"] += " + 1"
        current = live.draft()
        check_public(live, plan)
        require(not compare_state(current, before), "Actual baseline drifted during probes.")
        delta = compare_state(current, stale)
        require(delta, "Stale baseline was accepted.")
        checks.append(dict(probe=name, rejected=True, write_calls=0, paths=[d["path"] for d in delta]))
    return checks


def check_pivot(detail, expected, uid):
    require(detail.get("unitId") == uid and detail.get("unitType") == "u_pivot",
            "Unexpected newly allocated unit.")
    require(all(detail.get(k) == v for k, v in expected.items()), "Readback does not match the planned pivot.")
    require(not detail.get("unitFilterList") and not detail.get("unitAideMeasureList")
            and not detail.get("unitColumnDimensionList"), "Unplanned pivot fields.")


def expected_state(plan, allocated):
    before = plan["baseline"]
    result = deepcopy(before)
    ids = list(allocated)
    unit_ids(ids)
    for uid, expected in zip(ids, plan["design"]["pivots"], strict=True):
        check_pivot(allocated[uid], expected, uid)
        result["units"][uid] = allocated[uid]
    original = board_ids(before)
    result["schema"], container = project_layout(before["schema"], original, ids, plan["design"]["seed"])
    require(container == plan["design"]["container_id"], "Container projection drift.")
    if "saveUnitList" in result["metadata"]:
        result["metadata"]["saveUnitList"] = _extract_key_values(result["schema"], {"unitId"})
    if "allUnitList" in result["metadata"]:
        result["metadata"]["allUnitList"] = _extract_key_values(result["schema"], {"unitId", "filterUnitId"})
    rid = relation_id(before)
    result["units"][rid] = link(before["units"][rid], before["subject"], [original[-1], *original[:4]], ids)
    return result


def base_receipt(kind, plan):
    return dict(artifact_type=kind, operation=OPERATION, plan_sha256=plan["plan_sha256"],
                registry_sha256=plan["registry_sha256"], dashboard_id=plan["scope"]["dashboard_id"],
                ok=False, status="starting", writes=[], steps=[], retained_resources=[], orphaned_resources=[],
                registry_promoted=False, published=False, fully_verified=False)


def _stable_plan(item):
    drop = {"raw_sha256", "published_raw_sha256", "plan_sha256"}
    out = {k: deepcopy(v) for k, v in item.items() if k not in drop}
    for key in ("baseline", "published"):
        if isinstance(out.get(key), dict):
            out[key].pop("html_id", None)
            if isinstance(out[key].get("hashes"), dict):
                out[key]["hashes"].pop("snapshot_sha256", None)
            if isinstance(out[key].get("profile"), dict):
                out[key]["profile"].pop("html_id", None)
    for key in ("baseline_evidence", "published_evidence"):
        if isinstance(out.get(key), dict):
            out[key].pop("raw_sha256", None)
            out[key].pop("snapshot_sha256", None)
    return comparable(out)


def check_fresh(live, plan, registry, build=None, source=None):
    for _ in range(2):
        fresh = plan_for(live, plan["scope"], registry, build, plan["samples"], source)
        require(_stable_plan(fresh) == _stable_plan(plan) and fresh["status"] == "ready",
                "Full plan drifted during double read. Zero writes.")


class Transaction:
    def __init__(self, live, plan, journal):
        self.live = live
        self.plan = plan
        self.journal = journal
        self.before = plan["baseline"]
        self.current = self.before
        self.allocated = {}
        self.receipt = base_receipt(APPLY, plan)
        self.receipt.update(recovery="not_started", unit_ids=[], published_unchanged=False)
        self.blocked = False
        self.finished = []

    def persist(self):
        rates.record(self.receipt, self.journal)

    def guard(self):
        actual = self.live.draft()
        check_public(self.live, self.plan)
        delta = compare_state(actual, self.current)
        if delta:
            self.receipt["differences"] = delta
        require(not delta, "Draft drift before write.")
        require(actual["hashes"]["profile_sha256"] == self.current["hashes"]["profile_sha256"],
                "Profile drift before write.")
        for uid, unit in self.allocated.items():
            require(self.live.detail(uid) == unit, "Allocated resource drift.")
        return actual

    def do_write(self, endpoint, payload, desired, *, phase, resource=None):
        """Classify every write, including lost responses, against both complete states."""
        actual = self.guard()
        if resource is not None:
            payload = dict(payload, dashboardId=actual["dashboard_id"], versionId="draft", clientType=1,
                           htmlId=actual["html_id"])
            self.receipt["retained_resources"].append(resource)
        body = self.live.request_body(endpoint, payload, actual)
        step = dict(phase=phase, endpoint=endpoint, before_sha256=sha(protected(actual)),
                    expected_sha256=sha(protected(desired)) if desired else sha(payload),
                    payload_sha256=sha(body), status="pending")
        self.receipt["steps"].append(step)
        self.persist()
        self.blocked = True
        error = None
        try:
            reply = self.live.send(endpoint, body, actual, self.receipt["writes"])
            if resource is not None:
                uid = reply["data"]
                if isinstance(uid, dict):
                    uid = uid["unitId"]
                require(isinstance(uid, str) and re.fullmatch(r"unit_\d+", uid)
                        and uid not in self.allocated and uid not in json.dumps(self.before),
                        "Missing or duplicated allocated identity.")
                resource.update(id=uid, status="allocated")
                self.persist()
        except Exception as exc:
            error = type(exc).__name__
            step["error_type"] = error
        observed = self.live.draft()
        check_public(self.live, self.plan)
        for uid, existing in self.allocated.items():
            require(self.live.detail(uid) == existing, "An allocated unit drifted during write.")
        if self.receipt["writes"] and "payload_sha256" in self.receipt["writes"][-1] and not error:
            require(self.receipt["writes"][-1]["payload_sha256"] == step["payload_sha256"],
                    "Observed request body differs from the sealed intent.")
        step["observed_sha256"] = sha(protected(observed))
        if resource is not None:
            delta = compare_state(observed, self.current)
            if delta:
                self.receipt["differences"] = delta
                step["status"] = "third_state"
                raise UsageError("Creation changed existing protected state.")
            require(resource["id"] is not None, "Uncertain allocation. Manual inventory required.")
            item = self.live.detail(resource["id"])
            expected = self.plan["design"]["pivots"][len(self.allocated)]
            check_pivot(item, expected, resource["id"])
            self.allocated[resource["id"]] = item
            self.receipt["unit_ids"].append(resource["id"])
            resource["status"] = "read_back"
        else:
            delta = compare_state(observed, desired)
            if delta and not compare_state(observed, self.current):
                step["status"] = "no_effect"
                self.blocked = False
                self.persist()
                raise UsageError("Write had no effect.")
            if delta:
                self.receipt["differences"] = delta
                step["status"] = "third_state"
                raise UsageError("Unexpected third state.")
            self.current = observed
            if phase == "forward":
                self.finished.append(endpoint)
        step["status"] = "confirmed"
        self.blocked = False
        self.persist()
        require(error is None, "Request failed after verified effect. Recover without repeating it.")

    def forward(self):
        for pivot in self.plan["design"]["pivots"]:
            resource = dict(type="u_pivot", name=pivot["unitName"], id=None, status="outcome_unknown")
            self.do_write(ENDPOINTS[0], pivot, None, phase="forward", resource=resource)
        desired = expected_state(self.plan, self.allocated)
        mounted = deepcopy(desired)
        rid = relation_id(self.before)
        mounted["units"][rid] = self.before["units"][rid]
        self.do_write(ENDPOINTS[1], mounted["schema"], mounted, phase="forward")
        self.do_write(ENDPOINTS[2], desired["units"][rid], desired, phase="forward")
        current = self.guard()
        ids = self.receipt["unit_ids"]
        validate_pivots(current, ids)
        verify_layout(current, self.plan["design"]["container_id"], ids)
        self.receipt["checks"] = self.live.values(current, self.plan, ids)
        after = self.guard()
        require(stable_evidence(evidence(current)) == stable_evidence(evidence(after)),
                "Configuration drifted during native value checks.")
        self.receipt.update(post_state=after, post_evidence=evidence(after), published_unchanged=True)

    def recover(self):
        self.receipt["recovery"] = "running"
        self.persist()
        for endpoint in reversed(self.finished):
            desired = deepcopy(self.current)
            if endpoint == ENDPOINTS[2]:
                rid = relation_id(self.before)
                payload = self.before["units"][rid]
                desired["units"][rid] = payload
            else:
                payload = self.before["schema"]
                desired["schema"] = payload
                desired["units"] = self.before["units"]
                if "saveUnitList" in self.before["metadata"]:
                    desired["metadata"]["saveUnitList"] = deepcopy(self.before["metadata"]["saveUnitList"])
                if "allUnitList" in self.before["metadata"]:
                    desired["metadata"]["allUnitList"] = deepcopy(self.before["metadata"]["allUnitList"])
            self.do_write(endpoint, payload, desired, phase="restore")
        restored = self.guard()
        require(not compare_state(restored, self.before), "Protected baseline not restored.")
        before, after = evidence(self.before), evidence(restored)
        for key in ("protected_sha256", "profile_sha256", "semantic_sha256"):
            require(before[key] == after[key], f"Restored {key} differs.")
        for resource in reversed(self.receipt["retained_resources"]):
            uid = resource["id"]
            require(uid and uid not in restored["units"] and self.live.detail(uid) == self.allocated[uid],
                    "Detached unit inventory differs.")
            resource["status"] = "detached_retained"
            self.receipt["orphaned_resources"].append(deepcopy(resource))
        self.receipt.update(recovery="restored", restored_evidence=after, published_unchanged=True)

    def run(self, *, sandbox):
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        rates.mark(self.journal, self.receipt)
        backup = self.journal.with_suffix(".baseline.json")
        save_new(backup, self.plan)
        self.receipt["backup_sha256"] = sha(read_json_artifact(backup, PLAN))
        self.persist()
        try:
            if sandbox:
                self.receipt["drift_probes"] = drift_probes(self.live, self.before, self.plan)
            self.forward()
            if not sandbox:
                self.receipt.update(ok=True, status="saved_draft_verified", recovery="not_needed")
        except Exception as exc:
            self.receipt.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        if not self.receipt["ok"]:
            if self.blocked:
                self.receipt["recovery"] = "blocked_uncertain_state"
            else:
                try:
                    self.recover()
                    if sandbox and "error" not in self.receipt:
                        self.receipt.update(ok=True, status="sandbox_restored")
                except Exception as exc:
                    self.receipt.update(recovery="blocked", recovery_error=str(exc))
            if self.receipt["recovery"] != "restored":
                self.receipt["orphaned_resources"] = deepcopy(self.receipt["retained_resources"])
                self.receipt["manual_review_required"] = True
                self.receipt["published_unchanged"] = False
        self.receipt["write_calls"] = len(self.receipt["steps"])
        self.persist()
        return self.receipt


def verify_online(live, plan, applied, receipt):
    online = live.public()
    release = online["release"]
    require(release["versionId"] != plan["published"]["version"]
            and release["versionId"] == online["version"]
            and release.get("versionDescription") == receipt["version_description"]
            and (not receipt.get("response_version") or receipt["response_version"] == release["versionId"]),
            "Active release does not match the accepted publication.")
    ids = applied["unit_ids"]
    validate_pivots(online, ids)
    verify_layout(online, plan["design"]["container_id"], ids)
    changes = list(differences(semantic(applied["post_state"]), semantic(online)))
    if changes:
        receipt["differences"] = changes
        raise UsageError("Published configuration differs from the approved draft.")
    checks = live.values(online, plan, ids)
    require(stable_evidence(evidence(live.public())) == stable_evidence(evidence(online)),
            "Active version changed during verification.")
    receipt.update(ok=True, fully_verified=True, published=True, status="published_verified",
                   published_version=online["version"], published_evidence=evidence(online), checks=checks)


def publish_journal_for(plan_sha256, registry):
    primary = attempt_path(PROD.dashboard_id, plan_sha256, "publish")
    if not primary.exists():
        return primary, None
    raw = read_json_artifact(primary, PUBLISH)
    prior = checked_artifact(primary, PUBLISH, "receipt_sha256", raw.get("receipt_sha256"))
    require(prior.get("status") == "blocked" and prior.get("submitted") is False
            and prior.get("accepted") is False and not prior.get("writes"),
            "Existing publish attempt was already submitted or uncertain.")
    return attempt_path(PROD.dashboard_id, plan_sha256, f"publish-{registry[:12]}"), prior["receipt_sha256"]


def publish(live, plan, applied, description, journal, *, release_registry=None, prior_blocked_sha256=None):
    expected_registry = release_registry or plan["registry_sha256"]
    receipt = base_receipt(PUBLISH, plan)
    receipt.update(registry_sha256=expected_registry, plan_registry_sha256=plan["registry_sha256"],
                   apply_receipt_sha256=applied["receipt_sha256"], version_description=description,
                   accepted=False, submitted=False, original_version=plan["published"]["version"])
    if prior_blocked_sha256:
        receipt["prior_blocked_publish_receipt_sha256"] = prior_blocked_sha256
    journal.parent.mkdir(parents=True, exist_ok=True)
    rates.mark(journal, receipt)
    try:
        for _ in range(2):
            draft = live.draft()
            check_public(live, plan)
            require(not compare_state(draft, applied["post_state"])
                    and stable_evidence(evidence(draft)) == stable_evidence(applied["post_evidence"]),
                    "Draft changed before publication.")
        validate_pivots(draft, applied["unit_ids"])
        verify_layout(draft, plan["design"]["container_id"], applied["unit_ids"])
        live.values(draft, plan, applied["unit_ids"])
        editor = rates.parse_edit_url(live.page.url)
        html = editor["html_id"]
        require(editor["dashboard_id"] == PROD.dashboard_id and re.fullmatch(r"html_\d+", html or ""),
                "Missing loaded editor identity.")
        cfg = rates.checked_config(live.page, PROD, "draft")
        body = build_publish_payload(cfg, description, html)
        require(rates.parse_dashboard_html(cfg) == draft["schema"]
                and re.fullmatch(r"html_\d+", str(cfg.get("htmlId") or "")),
                "Publish payload drift.")
        warning = rates.post_json(live.page, EDIT_DASHBOARD_PUBLISH_WARN_API, {"id": PROD.dashboard_id})
        warn_data = warning.get("data")
        clean_warn = (
            warn_data in (None, "", [], {}, False)
            or (
                isinstance(warn_data, dict)
                and set(warn_data.keys()) <= {"online", "grayscale"}
                and warn_data.get("grayscale") in (0, None, False)
                and warn_data.get("online") in (0, 1)
            )
        )
        require("data" in warning and clean_warn and warning.get("errorCode") in (None, 0),
                "Unreviewed publish warning.")
        require(not compare_state(live.draft(), draft) and rates.parse_edit_url(live.page.url) == editor
                and registry_for("publish") == expected_registry, "Draft, editor or registry drifted.")
        check_public(live, plan)
        require(build_publish_payload(rates.checked_config(live.page, PROD, "draft"), description, html) == body,
                "Final publication payload changed.")
        receipt.update(submitted=True, status="publish_requested_unverified", payload_sha256=sha(body),
                       warning_sha256=sha(warning))
        rates.record(receipt, journal)
        response = _recorded_post(live.page, EDIT_DASHBOARD_SAVE_AND_PUBLISH_API, body, receipt["writes"])
        require(response.get("status") == "success" and response.get("errorCode") in (None, 0),
                "Publish acceptance not confirmed.")
        receipt.update(accepted=True, response_sha256=sha(response), response_status=response["status"])
        if isinstance(response.get("data"), dict):
            receipt["response_version"] = response["data"].get("versionId")
        rates.record(receipt, journal)
        deadline = time.monotonic() + 60
        while version_row(live.page, PROD)["versionId"] == receipt["original_version"]:
            require(time.monotonic() < deadline, "New full release not observed.")
            live.page.wait_for_timeout(1000)
        verify_online(live, plan, applied, receipt)
    except Exception as exc:
        receipt.update(error_type=type(exc).__name__, error=str(exc))
        if not receipt["submitted"]:
            receipt["status"] = "blocked"
    receipt["publish_receipt_sha256"] = artifact_sha256(receipt, "publish_receipt_sha256")
    rates.record(receipt, journal)
    return receipt


def verify_release(live, plan, applied, publication):
    result = base_receipt(VERIFY, plan)
    result.update(publish_receipt_sha256=publication["publish_receipt_sha256"],
                  apply_receipt_sha256=applied["receipt_sha256"], version_description=publication["version_description"],
                  response_version=publication.get("response_version"), status="publish_requested_unverified",
                  write_calls=0)
    try:
        verify_online(live, plan, applied, result)
    except Exception as exc:
        result.update(error_type=type(exc).__name__, error=str(exc))
    return rates.seal(result)


def sandbox_evidence(plan, build, receipt):
    """Stage 5 review material excludes raw configs, row values and selected options."""
    return dict(operation=OPERATION, registry_promoted=False, registry_sha256=plan["registry_sha256"],
                plan_sha256=plan["plan_sha256"], build_receipt_sha256=build["receipt_sha256"],
                receipt_sha256=receipt["receipt_sha256"], sources=plan["sources"],
                status=receipt["status"], recovery=receipt["recovery"], steps=receipt["steps"],
                writes=receipt["writes"], checks=receipt.get("checks", []),
                drift_probes=receipt.get("drift_probes", []), baseline=plan["baseline_evidence"],
                restored=receipt.get("restored_evidence"), final=receipt.get("post_evidence"),
                retained_resources=receipt["retained_resources"], orphaned_resources=receipt["orphaned_resources"])


def sandbox_run(live, args, target, registry, plan, build, source):
    from .qingcheng_process_channel_tabs_bootstrap import bootstrap
    if target["mode"] == "bootstrap":
        check_fresh(live, plan, registry)
        build = bootstrap(live, args, plan)
        if not build["ok"]:
            result = base_receipt(SANDBOX, plan)
            result.update(status="build_blocked", build_receipt=build, retained_resources=build["retained_resources"],
                          orphaned_resources=build["orphaned_resources"], write_calls=0)
            return rates.seal(result)
        target = dict(mode="sandbox", dashboard_name=build["dashboard_name"], dashboard_id=build["dashboard_id"])
        live = Live(live.page, rates.Target(OPERATION, "sandbox", target["dashboard_id"], target["dashboard_name"], ()),
                    live.folder)
    with dashboard_write_lock(RUNTIME_DIR, target["dashboard_id"], plan["plan_sha256"], registry):
        if plan["scope"]["mode"] == "bootstrap":
            actual = plan_for(live, target, registry, build, source=source)
            save_new(live.folder / "sandbox-plan.json", actual)
            if actual["status"] != "ready":
                result = base_receipt(SANDBOX, plan)
                result.update(status="sandbox_plan_blocked", build_receipt=build, actual_plan_sha256=actual["plan_sha256"],
                              blocked_reasons=actual["blocked_reasons"], retained_resources=build["retained_resources"],
                              orphaned_resources=build["orphaned_resources"], write_calls=0)
                return rates.seal(result)
        else:
            actual = plan
        check_fresh(live, actual, registry, build, source)
        journal = attempt_path(target["dashboard_id"], actual["plan_sha256"], "sandbox")
        receipt = Transaction(live, actual, journal).run(sandbox=True)
        review = sandbox_evidence(actual, build, receipt)
        save_new(live.folder / "sandbox-evidence.json", review)
        result = base_receipt(SANDBOX, plan)
        result.update(ok=receipt["ok"], status=receipt["status"], dashboard_id=target["dashboard_id"],
                      build_receipt=build, actual_plan_sha256=actual["plan_sha256"], transaction=receipt,
                      build_receipt_path=str(ATTEMPTS / "bootstrap" / sha([FOLDER, target["dashboard_name"]]) / "build.json"),
                      actual_plan_path=str(live.folder / "sandbox-plan.json") if actual is not plan else str(args.plan),
                      evidence_path=str(live.folder / "sandbox-evidence.json"), evidence_sha256=sha(review),
                      retained_resources=build["retained_resources"] + receipt["retained_resources"],
                      orphaned_resources=build["orphaned_resources"] + receipt["orphaned_resources"],
                      write_calls=len(receipt["steps"]), registry_promoted=False)
        return rates.seal(result)


def execute(page, args, target, registry, build, plan, applied, publication, folder):
    live = Live(page, PROD, folder)
    source = None
    if target["mode"] != "production":
        source = live.draft()
        require(source["subject"] == DRAFT_SUBJECT, "Production subject drift.")
    if target["mode"] == "sandbox":
        live = Live(page, rates.Target(OPERATION, "sandbox", target["dashboard_id"], target["dashboard_name"], ()), folder)
    if args.mode == "plan":
        return plan_for(live, target, registry, build, source=source)
    if args.mode == "sandbox":
        return sandbox_run(live, args, target, registry, plan, build, source)
    if args.mode == "verify":
        return verify_release(live, plan, applied, publication)
    if args.mode == "apply":
        journal = attempt_path(PROD.dashboard_id, args.plan_sha256, args.mode)
        check_fresh(live, plan, registry)
        return Transaction(live, plan, journal).run(sandbox=False)
    journal, prior_blocked = publish_journal_for(args.plan_sha256, registry)
    return publish(live, plan, applied, args.version_description, journal,
                   release_registry=registry, prior_blocked_sha256=prior_blocked)


def cmd_qingcheng_process_channel_tabs(args):
    try:
        target, registry, build, plan, applied, publication = preflight(args)
        resolved, errors = rates._core_api().validate_dashboard_domain_registration(PROD.dashboard_id, "qingcheng")
        require(resolved["status"] == "registered" and not errors, "Missing Qingcheng dashboard registration.")
        require(args.state_path.is_file(), "An isolated owner session is required.")
        args.username, args.password = rates.query_credentials(args.env_file)
        require(args.username == OWNER, "Owner identity differs.")
        args.wait_ms = 1500
        folder = rates.safe_artifact_dir(args.artifacts_dir)
        lock = (dashboard_write_lock(RUNTIME_DIR, PROD.dashboard_id, args.plan_sha256, registry)
                if args.mode in ("apply", "publish") else nullcontext())
        with lock, rates.import_playwright()() as playwright:
            browser, context = rates.launch_context(playwright, args.state_path, args.headed,
                                                   args.browser_channel, args.executable_path)
            try:
                page = context.new_page()
                rates.open_edit_page(page, args, context, rates.build_edit_url(PROD.dashboard_id))
                rates.verify_query_identity(page, OWNER)
                require(rates.parse_edit_url(page.url)["dashboard_id"] == PROD.dashboard_id, "Wrong editor.")
                result = execute(page, args, target, registry, build, plan, applied, publication, folder)
                save_new(args.output, result)
            finally:
                browser.close()
        print(json.dumps({k: result[k] for k in ("status", "ok", "plan_sha256", "receipt_sha256",
                         "publish_receipt_sha256", "fully_verified", "registry_promoted", "write_calls") if k in result},
                         ensure_ascii=True))
        return 0 if result.get("ok", result["status"] == "ready") else 1
    except (KeyError, IndexError, TypeError, ValueError, OSError, StopIteration) as exc:
        raise UsageError(f"Invalid or incomplete channel-tabs evidence: {type(exc).__name__}") from exc
