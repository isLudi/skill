"""Offline contracts, transaction faults and release verification for Track B."""
from __future__ import annotations

import copy
import json
import re
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.cli import build_parser
from read_dashboard.commands import qingcheng_rates as c
from read_dashboard.qingcheng_rate_contracts import (
    ADVISOR_EXPRESSION, CONVERSION, OPS, SEC, TEAM, physical_dependencies, reviewed_changes,
)


REGISTRY = "1" * 64
TARGETS = (OPS, SEC, CONVERSION, TEAM)


def field(key, title, org=1, change=None):
    change = org if change is None else change
    return dict(key=key, title=title, path=f"指标 / {title}", org_param_type=org,
                change_param_type=change, data_type=1 if org == 4 else org,
                is_choice=True, is_aggregation=change == 1, definition=[],
                definition_text="", filter_type=["aggregationFilter"] if org == 4 else ["detailFilter"])


def measure(key, title, org=4):
    return dict(fieldId=key, showName=title, fieldType=1, uniqueKeyWithTimeStamp="volatile",
                format=dict(orgParamType=org, dataType=1, changeParamType=org, numberType=2, decimalPlaces=1))


def draft(target):
    units, formulas, catalogs, subjects, components, profile_formulas = {}, {}, {}, {}, [], []
    schema_nodes = []
    for rate in target.rates:
        subject, model = rate.subject_id, rate.model_id
        subjects[subject] = model
        expressions = rate.expression + (rate.new_expression or "")
        names = list(dict.fromkeys(re.findall(r"\$\{(\w+)\}", expressions)))
        rows = []
        for index, name in enumerate(names):
            org = 2 if name in ("advisor_identity_key", "advisor_positive_revenue_key") else 1
            change = 2 if model == 2677 and name == "podan_4" else org
            rows.append(field(str(model * 10000 + index), name, org, change))
        rows.append(field(str(model * 10000 + 90), "podan_count"))
        rows.append(field(rate.formula_id, rate.column_name, 4))
        rows[-1]["path"] = "指标 / 自定义指标 / " + rate.column_name
        # An unselected formula must still be included in the full readback.
        other = f"customized_{model}999"
        rows.append(field(other, "其他指标", 4))
        rows[-1]["path"] = "指标 / 自定义指标 / 其他指标"
        catalogs[subject] = sorted(rows, key=lambda f: f["key"])
        definition = dict(subjectId=subject, columnKey=rate.formula_id, columnName=rate.column_name,
                          formula=rate.expression, dataType=1, columnDesc="retained",
                          dependencyIndicators=physical_dependencies(rows, rate.expression, model_id=model),
                          globalFilterSpecialConfig=[{"config": "retained"}])
        formulas[rate.formula_id] = definition
        formulas[other] = dict(definition, columnKey=other, columnName="其他指标",
                               formula="sum(${podan_count})",
                               dependencyIndicators=physical_dependencies(rows, "sum(${podan_count})", model_id=model))
        profile_formulas.append(dict(formula_id=rate.formula_id, name=rate.column_name,
                                     expression=rate.expression, shared=True,
                                     dependencies=c.sorted_dependencies(definition["dependencyIndicators"]),
                                     component_ids=[x.component_id for x in rate.consumers],
                                     config={"group": "measure", "role": "custom_measure"}))
        for consumer in rate.consumers:
            uid, node = consumer.unit_id, consumer.component_id
            physical_key = str(model * 10000 + 90)
            units[uid] = dict(id=100, unitId=uid, unitName=consumer.name, unitType="u_pivot", modelId=model,
                              dashboardModel=dict(dashboardId=target.dashboard_id, applicationModelId=model,
                                                  subjectId=subject, modelType=2),
                              unitDimensionList=[], unitColumnDimensionList=[], unitAideMeasureList=[],
                              unitMeasureList=[measure(physical_key, "破蛋人数", 1), measure(rate.formula_id, rate.title)],
                              unitFilterList=[], format=dict(fieldMeasureNameSortList=[rate.title, "破蛋人数"],
                                                             isDownload=1, isOpen=0, style={"kept": True}))
            components.append(dict(component_id=node, unit_id=uid, component_type="u_pivot", title=consumer.name,
                                   fields={"dimensions": [], "metrics": [
                                       {"field_id": physical_key, "business_name": "podan_count",
                                        "display_name": "破蛋人数", "role": "measure"},
                                       {"field_id": rate.formula_id, "business_name": rate.column_name,
                                        "display_name": rate.title, "role": "custom_measure"},
                                   ]}))
            schema_nodes.append(dict(id=node, componentName="PivotTable",
                                     settings={"unitId": uid, "componentType": "u_pivot"}))
    # A neighboring non-data unit must be preserved too.
    units["unit_999"] = dict(unitId="unit_999", unitType="u_text", unitName="保留", format={"text": "retained"})
    schema_nodes.append(dict(id="node_other", componentName="Text", settings={"unitId": "unit_999"}))
    schema = {"componentsTree": schema_nodes}
    config = dict(dashboardId=target.dashboard_id, dashboardName=target.dashboard_name, ownerList=[c.OWNER],
                  haveEditPermission=True, htmlId="html_1", dashboardHtmlJson=json.dumps(schema, ensure_ascii=False),
                  description="unchanged", jsPackages=[], customHtmlFormat={})
    profile = dict(domain=c.DOMAIN, dashboard_id=target.dashboard_id, dashboard_name=target.dashboard_name,
                   version_id="draft", components=components, formulas=profile_formulas, public_filters=[],
                   component_filters=[], data_units=[], layout=[], datasets=[], theme={}, completeness={"status": "complete"})
    profile["profile_sha256"] = c._core_api().profile_sha256(profile)
    return c.Snapshot("draft", config, schema, units, profile, subjects, catalogs, formulas)


def published(snapshot, version="version_1"):
    """Simulate the platform's independent version-local subject and formula IDs."""
    result = copy.deepcopy(snapshot)
    subjects = {subject: subject + 700000 for subject in result.subjects}
    aliases = {key: f"customized_{900000000 + i}" for i, key in enumerate(result.formulas)}

    def remap(value):
        if isinstance(value, dict):
            return {(aliases.get(k, k)): subjects.get(v, v) if k in ("subjectId", "subject_id") else remap(v)
                    for k, v in value.items()}
        if isinstance(value, list):
            return [remap(item) for item in value]
        if isinstance(value, str):
            return aliases.get(value, value)
        return value

    result.version = version
    result.config["htmlId"] = "html_2"
    result.units = remap(result.units)
    for unit in result.units.values():
        if "id" in unit:
            unit["id"] = 200
    result.formulas = remap(result.formulas)
    result.subjects = {subjects[key]: model for key, model in result.subjects.items()}
    result.catalogs = {subjects[key]: sorted(remap(rows), key=lambda f: f["key"]) for key, rows in result.catalogs.items()}
    result.profile = remap(result.profile)
    result.profile["version_id"] = version
    return result


def planned(target):
    before = draft(target)
    public = published(before)
    plan, after = c.build_plan(target, before, public, REGISTRY, {})
    return plan, before, after, public


@pytest.mark.parametrize("target,count,formula_count", [(OPS, 9, 1), (SEC, 3, 1), (CONVERSION, 9, 1), (TEAM, 6, 2)])
def test_plan_projects_exact_full_consumer_set(target, count, formula_count):
    plan, before, after, public = planned(target)
    assert plan["plan_sha256"] == c.artifact_sha256(plan, "plan_sha256")
    assert plan["publish_eligible"] is True
    assert plan["published"] == c.fingerprints(public)
    assert plan["expected"] == c.fingerprints(after)
    assert before.units["unit_999"] == after.units["unit_999"]
    assert len(plan["formulas_after"]) == formula_count
    assert sum(len(rate["consumers"]) for rate in plan["rates"]) == count
    c.validate_plan_projection(plan, target)
    assert after.schema == before.schema
    for rate in target.rates:
        original, replacement = before.formulas[rate.formula_id], after.formulas[rate.formula_id]
        assert replacement["columnDesc"] == original["columnDesc"]
        assert replacement["globalFilterSpecialConfig"] == original["globalFilterSpecialConfig"]
        assert replacement["formula"] == (rate.new_expression or rate.expression)
        if rate.new_expression is None:
            assert replacement == original
        else:
            assert replacement["dependencyIndicators"] == physical_dependencies(
                before.catalogs[rate.subject_id], rate.new_expression, model_id=rate.model_id)
        for consumer in rate.consumers:
            old = before.units[consumer.unit_id]
            new = after.units[consumer.unit_id]
            assert new["unitMeasureList"][0] == old["unitMeasureList"][0]  # 破蛋人数
            assert new["unitMeasureList"][1]["format"] == old["unitMeasureList"][1]["format"]
            assert new["unitMeasureList"][1]["showName"] == (rate.new_title or rate.title)
            assert new["format"]["fieldMeasureNameSortList"] == [rate.new_title or rate.title, "破蛋人数"]
            assert new["format"]["style"] == old["format"]["style"]
        if target == OPS:
            assert replacement["columnName"] == "出单率"
        if target == SEC:
            assert replacement["columnName"] == "沟通率"
            assert replacement["formula"] == "ifnull(sum(${call_status})/sum(${v_lead}),0)"


def test_reviewed_fixed_platform_identities():
    assert OPS.dashboard_id == "dashboard_4019042032853901313"
    assert OPS.rates[0].subject_id == 221356
    assert OPS.rates[0].formula_id == "customized_1051261872728870913"
    assert SEC.dashboard_id == "dashboard_4007415299481022465"
    assert SEC.rates[0].subject_id == 223791
    assert SEC.rates[0].formula_id == "customized_1054043170159878145"
    assert {x.unit_id for x in SEC.rates[0].consumers} == {
        "unit_4211747822533111809", "unit_4211752536156672001", "unit_4211752595732566016"}
    assert CONVERSION.dashboard_id == "dashboard_3885764906392891392"
    assert CONVERSION.rates[0].subject_id == 220105
    assert CONVERSION.rates[0].formula_id == "customized_1049690031219212288"
    assert TEAM.dashboard_id == "dashboard_3872626876332130305"
    assert [(r.model_id, r.subject_id, r.formula_id) for r in TEAM.rates] == [
        (2680, 204423, "customized_1028247710998163456"), (2677, 204422, "customized_1028247707055517696")]


def test_dynamic_helpers_resolve_exact_live_ids_and_order():
    before = draft(OPS)
    rows = before.catalogs[OPS.rates[0].subject_id]
    physical_ids = {"advisor_negative_income_rows": "9853622645581824",
                    "advisor_positive_revenue_key": "664154", "advisor_identity_key": "664153"}
    for f in rows:
        if f["title"] in physical_ids:
            f["key"] = physical_ids[f["title"]]
    plan, _ = c.build_plan(OPS, before, published(before), REGISTRY, {})
    deps = plan["formulas_after"][OPS.rates[0].formula_id]["dependencyIndicators"]
    assert deps == [
        {"paramId": "9853622645581824", "orgParamType": 1, "needBoundaryValue": False},
        {"paramId": "664154", "orgParamType": 2, "needBoundaryValue": False},
        {"paramId": "664153", "orgParamType": 2, "needBoundaryValue": False},
    ]
    # A different exact physical helper ID is accepted only from the fresh tree.
    next(f for f in rows if f["title"] == "advisor_identity_key")["key"] = "123456"
    changed, _ = c.build_plan(OPS, before, published(before), REGISTRY, {})
    assert changed["formulas_after"][OPS.rates[0].formula_id]["dependencyIndicators"][-1]["paramId"] == "123456"
    assert plan["plan_sha256"] != changed["plan_sha256"]


@pytest.mark.parametrize("fault", ["missing", "duplicate_name", "duplicate_id", "wrong_type", "customized_id"])
def test_missing_ambiguous_or_nonphysical_helper_is_rejected(fault):
    before = draft(OPS)
    rows = before.catalogs[OPS.rates[0].subject_id]
    helper = next(f for f in rows if f["title"] == "advisor_identity_key")
    if fault == "missing":
        rows.remove(helper)
    elif fault == "duplicate_name":
        rows.append(dict(helper, key="123456"))
    elif fault == "duplicate_id":
        rows.append(dict(helper, title="different"))
    elif fault == "wrong_type":
        helper["data_type"] = 1
    else:
        helper["key"] = "customized_123456"
    with pytest.raises(UsageError):
        reviewed_changes(OPS, before.units, before.profile, before.catalogs, before.formulas)


@pytest.mark.parametrize("fault", ["extra_ref", "missing_ref", "node", "unit", "model", "subject", "title", "format", "order", "dependency"])
def test_plan_blocks_reference_identity_or_projection_drift(fault):
    before = draft(OPS)
    rate, consumer = OPS.rates[0], OPS.rates[0].consumers[0]
    unit = before.units[consumer.unit_id]
    if fault == "extra_ref":
        before.units["unit_999"]["format"]["other"] = rate.formula_id
    elif fault == "missing_ref":
        unit["unitMeasureList"].pop()
    elif fault == "node":
        before.profile["components"][0]["component_id"] = "node_bad"
    elif fault == "unit":
        unit["unitId"] = "unit_123"
    elif fault == "model":
        unit["dashboardModel"]["applicationModelId"] = 999
    elif fault == "subject":
        unit["dashboardModel"]["subjectId"] += 1
    elif fault == "title":
        unit["unitMeasureList"][1]["showName"] = "别的标题"
    elif fault == "format":
        unit["unitMeasureList"][1]["format"]["numberType"] = 1
    elif fault == "order":
        unit["format"]["fieldMeasureNameSortList"].append(rate.title)
    else:
        before.formulas[rate.formula_id]["dependencyIndicators"].reverse()
    with pytest.raises(UsageError):
        reviewed_changes(OPS, before.units, before.profile, before.catalogs, before.formulas)


def test_published_subject_and_formula_isolation_required():
    before = draft(OPS)
    with pytest.raises(UsageError, match="isolated"):
        c.build_plan(OPS, before, copy.deepcopy(before), REGISTRY, {})


@pytest.mark.parametrize("field_name,value", [
    ("dashboardId", SEC.dashboard_id), ("dashboardName", SEC.dashboard_name),
    ("ownerList", ["someone_else"]), ("haveEditPermission", False),
])
def test_config_rejects_wrong_board_owner_or_permission(monkeypatch, field_name, value):
    config = dict(draft(OPS).config, **{field_name: value})
    monkeypatch.setattr(c, "fetch_edit_dashboard_config", lambda *args: config)
    with pytest.raises(UsageError):
        c.checked_config(None, OPS, "draft")


def test_capture_reads_and_binds_every_catalog_formula(monkeypatch, tmp_path):
    before = draft(OPS)
    rich = dict(complete=True, dataset_fields=[
        {"subject_id": subject, "model_type": 2, "fields": rows, "field_count": len(rows)}
        for subject, rows in before.catalogs.items()])
    monkeypatch.setattr(c, "checked_config", lambda *args: copy.deepcopy(before.config))
    monkeypatch.setattr(c, "read_units", lambda *args: copy.deepcopy(before.units))
    monkeypatch.setattr(c, "profile_edit_dashboard", lambda *args: copy.deepcopy(rich))
    monkeypatch.setattr(c, "require_complete_profile", lambda *args: copy.deepcopy(before.profile))
    reads = []

    def formula(page, key):
        reads.append(key)
        return copy.deepcopy(before.formulas[key])

    monkeypatch.setattr(c, "_formula_item", formula)
    snapshot = c.capture(None, OPS, "draft", tmp_path)
    assert c.fingerprints(snapshot) == c.fingerprints(before)
    assert set(reads) == set(before.formulas)  # Includes the unselected calculation.
    rich["dataset_fields"][0]["fields"].append(copy.deepcopy(rich["dataset_fields"][0]["fields"][0]))
    rich["dataset_fields"][0]["field_count"] += 1
    with pytest.raises(UsageError, match="subject field tree"):
        c.capture(None, OPS, "draft", tmp_path)


def test_unrelated_draft_difference_prevents_release():
    before = draft(OPS)
    public = published(before)
    public.units["unit_999"]["format"]["text"] = "older"
    plan, _ = c.build_plan(OPS, before, public, REGISTRY, {})
    assert plan["publish_eligible"] is False


class Platform:
    """A simulated platform. Every writer is patched to this in-memory state."""

    def __init__(self, monkeypatch, target, before, public):
        self.target, self.current, self.public = target, copy.deepcopy(before), copy.deepcopy(public)
        self.calls = []
        self.fail_on = None
        self.third_state = False
        self.ack_only = False
        self.fail_values = False
        self.physical_drift = False
        monkeypatch.setattr(c, "capture", lambda *args: copy.deepcopy(self.current))
        monkeypatch.setattr(c, "capture_public", lambda *args: copy.deepcopy(self.public))
        monkeypatch.setattr(c, "checked_config", lambda *args: copy.deepcopy(self.current.config))
        monkeypatch.setattr(c, "read_units", lambda *args: copy.deepcopy(self.current.units))
        monkeypatch.setattr(c, "_formula_item", lambda page, key: copy.deepcopy(self.current.formulas[key]))
        monkeypatch.setattr(c, "fetch_edit_unit_detail", lambda page, uid, *args: copy.deepcopy(self.current.units[uid]))
        monkeypatch.setattr(c, "fetch_dataset_fields", self.fields)
        monkeypatch.setattr(c, "active_version", lambda *args: {
            "version": self.public.version, "schema_sha256": c.sha(self.public.schema)})
        monkeypatch.setattr(c, "_write_formula", self.write_formula)
        monkeypatch.setattr(c, "_write_unit_detail", self.write_unit)
        monkeypatch.setattr(c, "_write_dashboard_schema", self.save)
        monkeypatch.setattr(c, "publish_dashboard", self.publish)
        monkeypatch.setattr(c, "value_checks", self.values)
        monkeypatch.setattr(c, "load_capability_registry", lambda: {"registry_sha256": REGISTRY})

    def fields(self, page, board, subjects, models, selected):
        assert board == self.target.dashboard_id and models == [2]
        rows = copy.deepcopy(self.current.catalogs[subjects[0]])
        if self.physical_drift:
            for f in rows:
                if f["title"] == "advisor_identity_key":
                    f["key"] = "123456"
        return [dict(subject_id=subjects[0], model_type=2, fields=rows, field_count=len(rows))]

    def observe(self, kind, key, writes):
        self.calls.append((kind, key))
        writes.append({"kind": kind, "key": key})
        if self.fail_on == (kind, key):
            self.fail_on = None
            if self.third_state:
                self.current.units["unit_999"]["format"]["text"] = "external edit"
            raise RuntimeError("injected uncertain response")

    def write_formula(self, page, definition, writes):
        key = definition["columnKey"]
        self.current = c.project(self.current, self.target, {key: definition}, {})
        self.observe("formula", key, writes)

    def write_unit(self, page, board, unit, writes):
        assert board == self.target.dashboard_id
        uid = unit["unitId"]
        self.current = c.project(self.current, self.target, {}, {uid: unit})
        self.observe("unit", uid, writes)

    def save(self, page, board, name, schema, writes, expected_schema_sha256):
        assert board == self.target.dashboard_id and name == self.target.dashboard_name
        assert c.sha(self.current.schema) == expected_schema_sha256 == c.sha(schema)
        self.observe("schema", board, writes)

    def publish(self, page, config, description, html_id):
        assert config["dashboardId"] == self.target.dashboard_id and html_id == "html_123"
        self.calls.append(("publish", self.target.dashboard_id))
        if not self.ack_only:
            self.public = published(self.current, "version_2")
        return {"publish_status": "success"}

    def values(self, page, target, snapshot, sample):
        if self.fail_values:
            raise UsageError("injected native value failure")
        return {x.unit_id: {"sample_rows": 1} for r in target.rates for x in r.consumers}


def draft_apply(tmp_path, target, plan, before, after):
    journal = tmp_path / "apply.json"
    receipt = dict(artifact_type=c.APPLY, plan_sha256=plan["plan_sha256"], registry_sha256=REGISTRY,
                   ok=False, published=False, status="starting", writes=[], attempted=[])
    c.mark(journal, receipt)
    c.apply_draft(None, target, plan, before, after, tmp_path, receipt, journal)
    c.record(receipt, journal)
    return receipt


@pytest.mark.parametrize("target", TARGETS)
def test_apply_exact_projection_full_readback_and_no_publication(monkeypatch, tmp_path, target):
    plan, before, after, public = planned(target)
    platform = Platform(monkeypatch, target, before, public)
    receipt = draft_apply(tmp_path, target, plan, before, after)
    assert receipt["ok"] and receipt["status"] == "saved_draft_verified"
    assert receipt["published_unchanged"] and not receipt["published"]
    assert c.fingerprints(platform.current) == plan["expected"]
    assert c.fingerprints(platform.public) == plan["published"]
    assert platform.calls[-1] == ("schema", target.dashboard_id)
    formula_calls = [x for x in platform.calls if x[0] == "formula"]
    assert len(formula_calls) == int(target in (OPS, SEC))
    assert ("publish", target.dashboard_id) not in platform.calls


@pytest.mark.parametrize("fault", ["unit", "physical", "public"])
def test_immediate_drift_prevents_first_write(monkeypatch, tmp_path, fault):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    if fault == "unit":
        platform.current.units["unit_999"]["format"]["text"] = "concurrent"
    elif fault == "physical":
        platform.physical_drift = True
    else:
        platform.public.version = "version_9"
    receipt = draft_apply(tmp_path, OPS, plan, before, after)
    assert not receipt["ok"] and receipt["recovery"] == "no_writes"
    assert not platform.calls


@pytest.mark.parametrize("target", [OPS, SEC, TEAM])
def test_uncertain_unit_write_recovers_in_reverse_order(monkeypatch, tmp_path, target):
    plan, before, after, public = planned(target)
    platform = Platform(monkeypatch, target, before, public)
    first, second = target.rates[0].consumers[:2]
    platform.fail_on = ("unit", second.unit_id)
    receipt = draft_apply(tmp_path, target, plan, before, after)
    assert receipt["ok"] is False and receipt["recovery"] == "baseline_verified", receipt
    assert c.fingerprints(platform.current) == plan["baseline"]
    assert c.fingerprints(platform.public) == plan["published"]
    assert platform.calls[-1] == ("schema", target.dashboard_id)
    if target == SEC:
        assert platform.calls[3] == ("formula", target.rates[0].formula_id)
    else:
        offset = 3 if target == OPS else 2
        assert platform.calls[offset:offset + 2] == [("unit", second.unit_id), ("unit", first.unit_id)]
    assert all(kind != "publish" for kind, _ in platform.calls)


def test_value_failure_restores_the_full_saved_draft(monkeypatch, tmp_path):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    platform.fail_values = True
    receipt = draft_apply(tmp_path, OPS, plan, before, after)
    assert not receipt["ok"] and receipt["recovery"] == "baseline_verified", receipt
    assert c.fingerprints(platform.current) == plan["baseline"]


def test_third_state_blocks_recovery_without_overwriting_foreign_edit(monkeypatch, tmp_path):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    platform.fail_on = ("unit", OPS.rates[0].consumers[0].unit_id)
    platform.third_state = True
    receipt = draft_apply(tmp_path, OPS, plan, before, after)
    assert not receipt["ok"] and receipt["recovery"] == "manual_review_required"
    assert "recovery_error" in receipt
    assert len(platform.calls) == 2
    assert platform.current.units["unit_999"]["format"]["text"] == "external edit"


def args_for(tmp_path, target, mode):
    return SimpleNamespace(mode=mode, domain=c.DOMAIN, dashboard_id=target.dashboard_id,
                           expected_dashboard_name=target.dashboard_name, plan=tmp_path / "plan.json",
                           output=tmp_path / "out.json", apply_receipt=tmp_path / "apply.json",
                           confirm_production_write=True, confirm_publish=True,
                           release_registry_sha256=REGISTRY, version_description="Reviewed rate")


def test_apply_fresh_plan_drift_stops_before_journal_or_write(monkeypatch, tmp_path):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    platform.current.units["unit_999"]["format"]["text"] = "live drift"
    with pytest.raises(UsageError, match="baseline drifted"):
        c.execute(None, args_for(tmp_path, OPS, "apply"), OPS, REGISTRY, tmp_path, tmp_path, plan, None)
    assert not platform.calls and not (tmp_path / "apply.json").exists()


def test_exact_apply_attempt_creates_verified_backup_and_cannot_repeat(monkeypatch, tmp_path):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    args = args_for(tmp_path, OPS, "apply")
    receipt = c.execute(None, args, OPS, REGISTRY, tmp_path, tmp_path, plan, None)
    assert receipt["ok"]
    assert c.sha(c.read_json_artifact(tmp_path / "baseline.json", "backup")) == receipt["baseline_sha256"]
    assert c.read_json_artifact(tmp_path / "apply.json", "receipt") == receipt
    # A fully restored baseline still retains its original one-shot attempt.
    platform.current = copy.deepcopy(before)
    calls = list(platform.calls)
    with pytest.raises(UsageError, match="already attempted"):
        c.execute(None, args, OPS, REGISTRY, tmp_path, tmp_path, plan, None)
    assert platform.calls == calls


def test_preflight_rejects_wrong_hash_target_or_unconfirmed_draft(monkeypatch, tmp_path):
    plan, *_ = planned(OPS)
    args = args_for(tmp_path, OPS, "apply")
    monkeypatch.setattr(c._core_api(), "validate_dashboard_domain_registration",
                        lambda *a: ({"status": "registered"}, []))
    c.write_json(plan, args.plan)
    args.plan_sha256 = plan["plan_sha256"]
    assert c.preflight(args, OPS, REGISTRY)[0] == plan
    for field_name, value in [("plan_sha256", "2" * 64), ("domain", "market_consultant"),
                              ("dashboard_id", SEC.dashboard_id), ("confirm_production_write", False)]:
        altered = copy.copy(args)
        setattr(altered, field_name, value)
        with pytest.raises(UsageError):
            c.preflight(altered, OPS, REGISTRY)
    tampered = copy.deepcopy(plan)
    tampered["expected"]["schema_sha256"] = "f" * 64
    c.write_json(tampered, args.plan)
    with pytest.raises(UsageError, match="Plan SHA-256"):
        c.preflight(args, OPS, REGISTRY)
    tampered["plan_sha256"] = c.artifact_sha256(tampered, "plan_sha256")
    c.write_json(tampered, args.plan)
    args.plan_sha256 = tampered["plan_sha256"]
    with pytest.raises(UsageError, match="layout"):
        c.preflight(args, OPS, REGISTRY)


@pytest.mark.parametrize("target", TARGETS)
def test_publish_new_version_and_independent_verify(monkeypatch, tmp_path, target):
    plan, before, after, public = planned(target)
    platform = Platform(monkeypatch, target, before, public)
    applied = draft_apply(tmp_path, target, plan, before, after)
    assert applied["ok"]
    page = SimpleNamespace(url=f"https://udata.baijia.com/taitan/?dashboardId={target.dashboard_id}&htmlId=html_123")
    args = args_for(tmp_path, target, "publish")
    release = c.execute(page, args, target, REGISTRY, tmp_path, tmp_path, plan, applied)
    assert release["status"] == "published_verified" and release["fully_verified"], release
    assert release["version"] == "version_2"
    assert platform.calls.count(("publish", target.dashboard_id)) == 1
    args.mode = "verify"
    verified = c.execute(page, args, target, REGISTRY, tmp_path, tmp_path, plan, applied)
    assert verified["fully_verified"]
    assert platform.calls.count(("publish", target.dashboard_id)) == 1


def test_acknowledgment_alone_never_claims_release_and_cannot_retry_write(monkeypatch, tmp_path):
    plan, before, after, public = planned(SEC)
    platform = Platform(monkeypatch, SEC, before, public)
    applied = draft_apply(tmp_path, SEC, plan, before, after)
    platform.ack_only = True
    page = SimpleNamespace(url=f"https://udata.baijia.com/taitan/?dashboardId={SEC.dashboard_id}&htmlId=html_123")
    args = args_for(tmp_path, SEC, "publish")
    release = c.execute(page, args, SEC, REGISTRY, tmp_path, tmp_path, plan, applied)
    assert not release["fully_verified"] and release["status"] == "publish_requested_unverified"
    with pytest.raises(UsageError, match="already attempted"):
        c.execute(page, args, SEC, REGISTRY, tmp_path, tmp_path, plan, applied)
    assert platform.calls.count(("publish", SEC.dashboard_id)) == 1
    platform.public = published(platform.current, "version_2")
    args.mode = "verify"
    assert c.execute(page, args, SEC, REGISTRY, tmp_path, tmp_path, plan, applied)["fully_verified"]
    assert platform.calls.count(("publish", SEC.dashboard_id)) == 1


@pytest.mark.parametrize("fault", ["profile", "formula", "public", "journal", "editor"])
def test_release_aborts_for_draft_public_or_attempt_drift(monkeypatch, tmp_path, fault):
    plan, before, after, public = planned(OPS)
    platform = Platform(monkeypatch, OPS, before, public)
    applied = draft_apply(tmp_path, OPS, plan, before, after)
    page = SimpleNamespace(url=f"https://udata.baijia.com/taitan/?dashboardId={OPS.dashboard_id}&htmlId=html_123")
    args = args_for(tmp_path, OPS, "publish")
    if fault == "profile":
        platform.current.profile["theme"]["background"] = "changed"
    elif fault == "formula":
        platform.current.formulas[OPS.rates[0].formula_id]["formula"] = "external"
    elif fault == "public":
        platform.public.version = "version_9"
    elif fault == "journal":
        c.write_json(dict(applied, ok=False), tmp_path / "apply.json")
    else:
        page.url = f"https://udata.baijia.com/taitan/?dashboardId={SEC.dashboard_id}&htmlId=html_123"
    with pytest.raises(UsageError):
        c.execute(page, args, OPS, REGISTRY, tmp_path, tmp_path, plan, applied)
    assert ("publish", OPS.dashboard_id) not in platform.calls


def test_publish_preflight_requires_independent_confirmation_and_exact_receipt(monkeypatch, tmp_path):
    plan, before, after, public = planned(SEC)
    platform = Platform(monkeypatch, SEC, before, public)
    applied = draft_apply(tmp_path, SEC, plan, before, after)
    c.write_json(plan, tmp_path / "plan.json")
    monkeypatch.setattr(c._core_api(), "validate_dashboard_domain_registration",
                        lambda *a: ({"status": "registered"}, []))
    monkeypatch.setattr(c, "capability_by_operation", lambda *_: {
        "phase": "publish", "write_policy": "separate_confirmation",
        "adapter": "read_dashboard.filter_edit.publish_dashboard"})
    args = args_for(tmp_path, SEC, "publish")
    args.plan_sha256, args.receipt_sha256 = plan["plan_sha256"], applied["receipt_sha256"]
    assert c.preflight(args, SEC, REGISTRY) == (plan, applied)
    for field_name, value in [("confirm_publish", False), ("receipt_sha256", "a" * 64),
                              ("release_registry_sha256", "b" * 64)]:
        altered = copy.copy(args)
        setattr(altered, field_name, value)
        with pytest.raises(UsageError):
            c.preflight(altered, SEC, REGISTRY)
    c.write_json(dict(applied, ok=False), args.apply_receipt)
    with pytest.raises(UsageError):
        c.preflight(args, SEC, REGISTRY)
    assert not any(kind == "publish" for kind, _ in platform.calls)


def test_native_result_binding_and_negative_income_null(monkeypatch):
    plan, before, after, _ = planned(OPS)
    key = OPS.rates[0].formula_id

    def response(page, api, payload, timeout_ms):
        assert api == c.EDIT_API_ROOT + "/value/unit" and payload["versionId"] == "draft"
        uid = payload["id"]
        return {"data": {uid: dict(unitId=uid, title=[{"name": "出单率", "paramId": key}],
                                    data=[{key: None}, {key: "0.75"}], totalData={key: "0.55"})}}

    monkeypatch.setattr(c, "post_json", response)
    checks = c.value_checks(None, OPS, after, {})
    assert len(checks) == 9 and all(x["nulls"] == 1 and x["sample_rows"] == 2 for x in checks.values())

    def wrong(page, api, payload, timeout_ms):
        result = response(page, api, payload, timeout_ms)
        result["data"][payload["id"]]["title"][0]["paramId"] = "customized_999"
        return result

    monkeypatch.setattr(c, "post_json", wrong)
    with pytest.raises(UsageError, match="title or field identity"):
        c.value_checks(None, OPS, after, {})


def test_title_only_rejects_a_stale_formula_id():
    before = draft(CONVERSION)
    requested = CONVERSION.rates[0].formula_id
    observed = "customized_1043617514272440320"
    before.formulas[observed] = dict(before.formulas.pop(requested), columnKey=observed, subjectId=216472)
    for unit in before.units.values():
        for item in unit.get("unitMeasureList", []):
            if item["fieldId"] == requested:
                item["fieldId"] = observed
                unit["dashboardModel"]["subjectId"] = 216472
    with pytest.raises(UsageError, match="Reviewed formula"):
        reviewed_changes(CONVERSION, before.units, before.profile, before.catalogs, before.formulas)


@pytest.mark.parametrize("mode", ["apply", "publish"])
def test_registered_phase_uses_shared_board_lock_before_browser(monkeypatch, tmp_path, mode):
    plan, *_ = planned(OPS)
    args = args_for(tmp_path, OPS, mode)
    args.env_file, args.artifacts_dir = None, tmp_path
    args.username, args.password = None, None
    monkeypatch.setattr(c, "registry_hash", lambda *a: REGISTRY)
    monkeypatch.setattr(c, "preflight", lambda *a: (plan, None))
    monkeypatch.setattr(c, "safe_artifact_dir", lambda *a: tmp_path)
    monkeypatch.setattr(c, "query_credentials", lambda *a: (None, None))

    @contextmanager
    def held(runtime, board, digest, registry):
        assert board == OPS.dashboard_id and digest == plan["plan_sha256"] and registry == REGISTRY
        raise UsageError("Dashboard write lock already held")
        yield

    monkeypatch.setattr(c, "dashboard_write_lock", held)
    monkeypatch.setattr(c, "import_playwright", lambda: pytest.fail("browser launched while locked"))
    with pytest.raises(UsageError, match="lock already held"):
        c.run(args, OPS, c.cmd_qingcheng_ops_advisor_rate)


@pytest.mark.parametrize("suffix,handler,target", [
    ("qingcheng-ops-advisor-rate", c.cmd_qingcheng_ops_advisor_rate, OPS),
    ("qingcheng-sec-3791-call-rate", c.cmd_qingcheng_sec_3791_call_rate, SEC),
    ("qingcheng-order-rate-titles", c.cmd_qingcheng_order_rate_titles, CONVERSION),
    ("qingcheng-order-rate-titles", c.cmd_qingcheng_order_rate_titles, TEAM),
])
def test_cli_phase_flags_and_single_target_selection(suffix, handler, target):
    parser = build_parser()
    common = ["--dashboard-id", target.dashboard_id, "--expected-dashboard-name", target.dashboard_name,
              "--domain", c.DOMAIN, "--output", "receipt.json"]
    if target in (CONVERSION, TEAM):
        common.extend(["--target", target.key])
    assert parser.parse_args(["plan-" + suffix, *common]).func == handler
    draft_args = ["--plan", "plan.json", "--plan-sha256", "a" * 64]
    with pytest.raises(SystemExit):
        parser.parse_args(["apply-" + suffix, *common, *draft_args])
    assert parser.parse_args(["apply-" + suffix, *common, *draft_args, "--confirm-production-write"]).mode == "apply"
    release_args = ["--apply-receipt", "draft.json", "--receipt-sha256", "b" * 64,
                    "--release-registry-sha256", REGISTRY]
    with pytest.raises(SystemExit):
        parser.parse_args(["publish-" + suffix, *common, *draft_args, *release_args, "--version-description", "reviewed"])
    assert parser.parse_args(["publish-" + suffix, *common, *draft_args, *release_args,
                              "--confirm-publish", "--version-description", "reviewed"]).mode == "publish"
    assert parser.parse_args(["verify-" + suffix, *common, *draft_args, *release_args]).mode == "verify"


@pytest.mark.parametrize("target,handler", [
    (OPS, c.cmd_qingcheng_ops_advisor_rate), (SEC, c.cmd_qingcheng_sec_3791_call_rate),
    (CONVERSION, c.cmd_qingcheng_order_rate_titles), (TEAM, c.cmd_qingcheng_order_rate_titles),
])
def test_exact_registry_handler_endpoints_and_full_readback(target, handler):
    registry = c.load_capability_registry()
    assert c.registry_hash(target, handler) == registry["registry_sha256"]
    cap = c.capability_by_operation(registry, target.operation)
    assert cap["adapter"] == f"{handler.__module__}.{handler.__name__}"
    assert cap["readback_coverage"] == "full"
    if target in (CONVERSION, TEAM):
        assert c.FORMULA_ENDPOINT not in cap["write_endpoints"]


def test_stable_unit_ignores_volatile_public_filter_task_id_but_keeps_real_changes():
    unit_a = {
        "relationId": "public_filter_relation_1",
        "filterList": [{"filterId": "f1", "values": ["20261225期"], "preFilterTaskId": "1001,1002"}],
    }
    unit_b = {
        "relationId": "public_filter_relation_1",
        "filterList": [{"filterId": "f1", "values": ["20261225期"], "preFilterTaskId": "9999;8888"}],
    }
    unit_c = {
        "relationId": "public_filter_relation_1",
        "filterList": [{"filterId": "f1", "values": ["20261218期"], "preFilterTaskId": "9999;8888"}],
    }
    assert c.stable_unit(unit_a) == c.stable_unit(unit_b)
    assert c.stable_unit(unit_a) != c.stable_unit(unit_c)
