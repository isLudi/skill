"""Build one unpublished, isolated 2B sandbox for the process-channel rehearsal."""
from __future__ import annotations

from copy import deepcopy
import json
import re
from types import SimpleNamespace

from ..dashboard_build_adapters import TaitanDashboardBuildV1Adapter
from ..dashboard_dataset_rebind import collect_formula_closure
from ..dashboard_write_adapters import (
    PUBLIC_FILTER_UPDATE_API, UPDATE_UNIT_API, _formula_item, _formula_projection, _recorded_post,
    _write_dashboard_schema, _write_filter_detail, _write_formula, _write_unit_detail,
)
from ..draft_guard import dashboard_write_lock, require_verified
from ..pivot_ratio_fields import require
from ..qingcheng_process_channel_tabs import (
    DRAFT_SUBJECT, FILTERS, FOLDER, MODEL, OPERATION, PROD, PUBLIC_SUBJECT, SANDBOX_NAME_PATTERN,
    board_ids, comparable, differences, relation_id, semantic, sha, validate_pivots,
)
from ..write_capabilities import load_capability_registry
from . import qingcheng_rates as rates
from .capture_dashboard_build_evidence import _automate_dashboard_component_creation
from .qingcheng_process_channel_tabs import (
    ATTEMPTS, BUILD, Live, OWNER, folder_snapshot, in_folder, protected, version_row,
)

P4C = ("create_dashboard", "create_pivot_component", "create_formula", "create_public_filter",
       "create_text_component", "assemble_new_dashboard")


def remap(value, mapping):
    """Replace whole IDs and embedded formula/field-instance references, including dictionary keys."""
    pattern = re.compile("|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)))
    def visit(item):
        if isinstance(item, str):
            return pattern.sub(lambda match: mapping[match.group()], item)
        if isinstance(item, list):
            return [visit(v) for v in item]
        if isinstance(item, dict):
            result = {}
            for key, val in item.items():
                name = visit(key)
                require(name not in result, "Ambiguous sandbox reference mapping.")
                if key == "subjectId" and DRAFT_SUBJECT in mapping:
                    require(str(val) == DRAFT_SUBJECT, "Unexpected source subject.")
                    result[name] = int(mapping[DRAFT_SUBJECT])
                else:
                    result[name] = visit(val)
            return result
        return item
    return visit(value)


def compare_clone(source, clone, mapping):
    """Compare every protected DTO after reversing the allocated identities."""
    expected, actual = semantic(source), semantic(clone)
    inverse = {v: k for k, v in mapping.items() if k != DRAFT_SUBJECT}
    require(len(inverse) == len(mapping) - 1, "Non-bijective sandbox identity mapping.")
    actual = remap(actual, inverse)
    expected.pop("profile", None)
    actual.pop("profile", None)
    for key in ("dashboardId", "dashboardName"):
        expected["metadata"][key] = actual["metadata"][key]
    # Newly created Taitan boards inherit the current platform jsPackages shell (and biTitle).
    if "jsPackages" in expected["metadata"] and "jsPackages" in actual["metadata"]:
        expected["metadata"]["jsPackages"] = actual["metadata"]["jsPackages"]
    # Decorative u_material units created via API default to clientType=1 on new boards.
    for uid, unit in actual["units"].items():
        if uid in expected["units"] and unit.get("unitType") == "u_material" and "clientType" in unit:
            expected["units"][uid]["clientType"] = unit["clientType"]
    return list(differences(expected, actual))


class Builder:
    def __init__(self, live, args, plan, receipt, journal):
        self.live = live
        self.page = live.page
        self.args = args
        self.plan = plan
        self.source = plan["baseline"]
        self.receipt = receipt
        self.journal = journal
        self.mapping = {}
        self.target = None
        self.sandbox_name = plan["scope"]["dashboard_name"]
        self.writes = receipt["writes"]

    def save(self):
        rates.record(self.receipt, self.journal)

    def pending(self, kind, name, payload):
        resource = dict(type=kind, name=name, id=None, status="outcome_unknown", payload_sha256=sha(payload))
        self.receipt["retained_resources"].append(resource)
        self.save()
        return resource

    def bind(self, resource, old, uid, prefix):
        require(isinstance(uid, str) and re.fullmatch(prefix + r"_\d+", uid)
                and uid not in self.mapping.values() and uid not in json.dumps(self.source),
                "Sandbox allocation did not yield a fresh ID.")
        self.mapping[old] = uid
        resource.update(id=uid, status="created")
        self.save()

    def config(self):
        version_row(self.page, self.target)
        config = rates.checked_config(self.page, self.target, "draft")
        require(config["ownerList"] == [OWNER] and self.target.dashboard_id != PROD.dashboard_id,
                "Sandbox identity drift.")
        return config

    def shell(self):
        shell = {"dashboard_name": self.sandbox_name, "target_folder": FOLDER}
        resource = self.pending("dashboard", self.sandbox_name, shell)
        adapter = TaitanDashboardBuildV1Adapter(page=self.page, args=self.args)
        uid = adapter.ensure_dashboard_shell(shell, {})["resource"]["dashboard_id"]
        self.bind(resource, PROD.dashboard_id, uid, "dashboard")
        self.receipt["dashboard_id"] = uid
        self.target = rates.Target(OPERATION, "sandbox", uid, self.sandbox_name, ())
        in_folder(folder_snapshot(self.page), self.target)
        require(not rates.extract_component_units(rates.parse_dashboard_html(self.config())),
                "The new sandbox must be empty.")

    def ui_component(self, operation, manifest, prefix):
        before = rates.extract_component_units(rates.parse_dashboard_html(self.config()))
        resource = self.pending(operation, manifest.get("component_name", manifest.get("filter_name")), manifest)
        args = SimpleNamespace(operation=operation, sandbox_dashboard_id=self.target.dashboard_id,
                               expected_dashboard_name=self.sandbox_name)
        _automate_dashboard_component_creation(self.page, args, manifest, self.live.folder)
        after = rates.extract_component_units(rates.parse_dashboard_html(self.config()))
        new = [c for c in after if c["unit_id"] not in {x["unit_id"] for x in before}]
        require(len(new) == 1 and re.fullmatch(prefix + r"_\d+", new[0]["unit_id"]),
                "Unexpected P4C component inventory.")
        return resource, new[0]

    def model(self):
        ref = board_ids(self.source)[0]
        unit = self.source["units"][ref]
        catalog = {row["key"]: row["title"] for row in self.source["catalog"]}
        def field(fid):
            return dict(field_id=fid, field_name=catalog[fid], physical_name=catalog[fid])
        manifest = dict(dataset=dict(dataset_name=unit["modelName"], application_model_id=int(MODEL), model_type=2,
                                     reuse_existing_dataset_for_sandbox=True),
                        component_name=unit["unitName"], dimensions=[field("695195"), field("695199")],
                        measures=[field("9937952622602241")], local_filters=[])
        resource, self.reference = self.ui_component("create_pivot_component", manifest, "unit")
        self.bind(resource, ref, self.reference["unit_id"], "unit")
        detail = self.detail(self.reference["unit_id"])
        model = detail["dashboardModel"]
        subject = str(model["subjectId"])
        require(subject.isdecimal() and subject not in (DRAFT_SUBJECT, PUBLIC_SUBJECT)
                and str(model["applicationModelId"]) == MODEL and model["modelType"] == 2
                and model["dashboardId"] == self.target.dashboard_id, "No isolated model 3764 subject.")
        self.receipt["subject"] = self.mapping[DRAFT_SUBJECT] = subject
        self.save()

    def detail(self, uid):
        return rates.fetch_edit_unit_detail(self.page, uid, self.target.dashboard_id, "draft")

    def fields(self):
        trees = rates.fetch_dataset_fields(self.page, self.target.dashboard_id, [int(self.mapping[DRAFT_SUBJECT])], [2], [])
        require(len(trees) == 1 and not trees[0].get("error")
                and str(trees[0]["subject_id"]) == self.mapping[DRAFT_SUBJECT], "Missing sandbox catalog.")
        rows = trees[0]["fields"]
        require(len(rows) == len({r["key"] for r in rows}), "Duplicate sandbox fields.")
        return {r["key"]: r for r in rows}

    def formulas(self):
        formulas = self.source["formulas"]
        ordered, physical = collect_formula_closure(set(formulas), formulas)
        catalog = self.fields()
        require(set(catalog) == {r["key"] for r in self.source["catalog"]} - formulas.keys()
                and physical <= catalog.keys(), "Sandbox physical catalog differs or contains existing formulas.")
        for row in self.source["catalog"]:
            if row["key"] in catalog:
                require(row == catalog[row["key"]], "Physical field drift.")
        for formula in ordered:
            old = formula["columnKey"]
            body = remap(_formula_projection(formula), self.mapping)
            body["columnKey"] = None
            resource = self.pending("formula", body["columnName"], body)
            self.config()
            _write_formula(self.page, body, self.writes)
            current = self.fields()
            new = current.keys() - catalog.keys()
            require(len(new) == 1 and catalog.keys() <= current.keys(), "Unexpected sandbox formula inventory.")
            uid = next(iter(new))
            self.bind(resource, old, uid, "customized")
            require(_formula_projection(_formula_item(self.page, uid)) == dict(body, columnKey=uid),
                    "Calculated field readback mismatch.")
            catalog = current

    def create_unit(self, old, source):
        config = self.config()
        body = remap(source, self.mapping)
        for key in ("id", "unitId", "htmlId", "versionId"):
            body.pop(key, None)
        body.update(dashboardId=self.target.dashboard_id, versionId="draft", clientType=1, htmlId=config["htmlId"])
        resource = self.pending(body["unitType"], body.get("unitName"), body)
        data = _recorded_post(self.page, UPDATE_UNIT_API, body, self.writes)["data"]
        uid = data["unitId"] if isinstance(data, dict) else data
        self.bind(resource, old, uid, "filter" if body["unitType"] == "filter" else "unit")
        observed = self.detail(uid)
        require(observed.get("unitId") == uid and observed["unitType"] == body["unitType"]
                and all(observed.get(key) == body[key] for key in ("unitDimensionList", "unitMeasureList",
                     "unitFilterList", "dashboardModel", "format") if key in body), "Sandbox unit readback differs.")

    def units(self):
        for old, unit in self.source["controls"].items():
            self.create_unit(old, unit)
        for old, unit in self.source["units"].items():
            if old == relation_id(self.source):
                continue
            if old in self.mapping:
                body = remap(unit, self.mapping)
                body.pop("id", None)
                self.config()
                self.pending("configure_reference", body["unitName"], body)
                _write_unit_detail(self.page, self.target.dashboard_id, body, self.writes)
                observed = self.detail(body["unitId"])
                require(all(observed[k] == body[k] for k in ("unitMeasureList", "unitDimensionList", "format")),
                        "Reference pivot configuration drift.")
                self.receipt["retained_resources"][-1].update(id=body["unitId"], status="configured")
                self.save()
            else:
                self.create_unit(old, unit)

    def filters(self):
        rid = relation_id(self.source)
        relation = self.source["units"][rid]
        remapped = remap(relation, self.mapping)
        create_unit_list = []
        source_leaves = []
        subject = int(self.mapping[DRAFT_SUBJECT])
        for src_wrapper, wrapper in zip(relation["unitList"], remapped["unitList"], strict=True):
            require(len(src_wrapper["unitList"]) == 1 and len(wrapper["unitList"]) == 1, "Incomplete filter shell.")
            src_leaf = src_wrapper["unitList"][0]
            leaf = wrapper["unitList"][0]
            src_param = src_leaf["relationUnit"]["filterUnitParamList"][0]
            param = deepcopy(leaf["relationUnit"]["filterUnitParamList"][0])
            dim = deepcopy(leaf["relationUnit"]["unitConfig"]["unitDimensionList"][0])
            dim.pop("filterUnitId", None)
            dim.pop("uniqueKeyWithTimeStamp", None)
            if isinstance(dim.get("format"), dict):
                dim["format"].pop("preFilterTaskId", None)
            require(str(param["modelId"]) == MODEL and int(param["subjectId"]) == subject
                    and str(param["fieldId"]) == str(dim["fieldId"]) == str(src_param["fieldId"])
                    and len(param["unitIdList"]) == 5 and len(leaf["format"]["dashboardUnitList"]) == 5,
                    "Unexpected remapped public filter definition.")
            leaf_payload = dict(
                unitName=leaf["unitName"],
                isEditName=True,
                format=dict(
                    isDisplayFilter=leaf["format"].get("isDisplayFilter", 1),
                    dashboardUnitList=list(leaf["format"]["dashboardUnitList"]),
                ),
                relationUnit=dict(
                    filterUnitParamList=[param],
                    unitConfig=dict(unitDimensionList=[dim]),
                ),
            )
            create_unit_list.append(dict(relationType=wrapper.get("relationType", "and"), unitList=[leaf_payload]))
            source_leaves.append((src_wrapper, src_leaf, str(src_param["fieldId"])))
        config = self.config()
        resource = self.pending("public_filter_relation", relation.get("unitName", "全局筛选器"), create_unit_list)
        payload = dict(
            unitName=relation.get("unitName", "全局筛选器"),
            unitType="public_filter_relation",
            relationType="public",
            unitList=create_unit_list,
            clientType=1,
            dashboardId=self.target.dashboard_id,
            versionId="draft",
            htmlId=config["htmlId"],
        )
        response = _recorded_post(self.page, PUBLIC_FILTER_UPDATE_API, payload, self.writes)
        data = response.get("data")
        new_rid = data["unitId"] if isinstance(data, dict) else data
        self.bind(resource, rid, new_rid, "public_filter_relation")
        allocated = self.detail(new_rid)
        require(allocated["unitId"] == new_rid and allocated["unitType"] == "public_filter_relation"
                and allocated["relationType"] == "public" and len(allocated["unitList"]) == 7,
                "Allocated public filter relation differs from the requested 7 leaves.")
        for (src_wrapper, src_leaf, src_key), new_wrapper in zip(source_leaves, allocated["unitList"], strict=True):
            require(len(new_wrapper["unitList"]) == 1, "Allocated filter wrapper shape differs.")
            new_leaf = new_wrapper["unitList"][0]
            new_key = str(new_leaf["relationUnit"]["filterUnitParamList"][0]["fieldId"])
            require(new_key == src_key and new_leaf["unitName"] == src_leaf["unitName"]
                    and new_wrapper["relationType"] == "and",
                    "Allocated public filter leaf identity or order differs.")
            self.bind({}, src_wrapper["unitId"], new_wrapper["unitId"], src_wrapper["unitId"].rsplit("_", 1)[0])
            self.bind({}, src_leaf["unitId"], new_leaf["unitId"], src_leaf["unitId"].rsplit("_", 1)[0])
        body = remap(relation, self.mapping)
        self.config()
        self.receipt["relation_payload_sha256"] = sha(body)
        self.save()
        _write_filter_detail(self.page, self.target.dashboard_id, body, self.writes)
        require(comparable(self.detail(body["unitId"])) == comparable(body), "Combined filter relation differs.")

    def assemble(self):
        config = self.config()
        schema = remap(self.source["schema"], self.mapping)
        self.receipt["layout_payload_sha256"] = sha(schema)
        self.save()
        _write_dashboard_schema(self.page, self.target.dashboard_id, self.sandbox_name, schema, self.writes,
                                sha(rates.parse_dashboard_html(config)))
        clone = Live(self.page, self.target, self.live.folder).draft()
        validate_pivots(clone)
        self.receipt["differences"] = compare_clone(self.source, clone, self.mapping)
        require(not self.receipt["differences"], "Sandbox is not isomorphic to production.")
        require(sha(comparable(protected(self.live.draft()))) == self.receipt["source_sha256"],
                "Production drift during build.")
        version_row(self.page, self.target)
        self.receipt.update(ok=True, status="sandbox_built", baseline_sha256=sha(comparable(protected(clone))),
                            mapping=self.mapping)


def bootstrap(live, args, plan):
    sandbox_name = plan["scope"]["dashboard_name"]
    require(args.headed and args.confirm_sandbox_write and args.domain == "qingcheng"
            and plan["scope"]["mode"] == "bootstrap"
            and isinstance(sandbox_name, str) and bool(SANDBOX_NAME_PATTERN.fullmatch(sandbox_name))
            and args.bootstrap_dashboard_name == sandbox_name
            and args.bootstrap_in_folder_id == FOLDER["folder_id"], "Explicit 2B bootstrap authorization required.")
    registry = load_capability_registry()
    require_verified(registry, P4C)
    require(registry["registry_sha256"] == plan["registry_sha256"], "Registry drift.")
    journal = ATTEMPTS / "bootstrap" / sha([FOLDER, sandbox_name]) / "build.json"
    journal.parent.mkdir(parents=True, exist_ok=True)
    receipt = dict(artifact_type=BUILD, operation=OPERATION, owner=OWNER, folder=FOLDER, model=MODEL,
                   dashboard_id=None, dashboard_name=sandbox_name, bootstrap_plan_sha256=plan["plan_sha256"],
                   source_sha256=sha(comparable(protected(plan["baseline"]))), ok=False, published=False,
                   registry_promoted=False, retained_resources=[], orphaned_resources=[], writes=[], status="building")
    rates.mark(journal, receipt)
    builder = Builder(live, args, plan, receipt, journal)
    try:
        snapshot = folder_snapshot(live.page)
        require(snapshot["snapshot_sha256"] == plan["folder_snapshot_sha256"]
                and not any(x["dashboard_name"] == sandbox_name for x in snapshot["dashboards"]),
                "Folder drift before creation.")
        builder.shell()
        with dashboard_write_lock(rates.RUNTIME_DIR, builder.target.dashboard_id, plan["plan_sha256"],
                                  plan["registry_sha256"]):
            builder.model()
            builder.formulas()
            builder.units()
            builder.filters()
            builder.assemble()
    except Exception as exc:
        receipt.update(status="build_blocked", error_type=type(exc).__name__, error=str(exc),
                       orphaned_resources=deepcopy(receipt["retained_resources"]), manual_review_required=True)
    builder.save()
    return receipt
