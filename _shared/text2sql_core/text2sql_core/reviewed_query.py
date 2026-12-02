"""Reproduce declared business output from a compiled spec or an exact registered report."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

from .ast_validator import validate_sql_ast
from .compiler import compile_query_plan
from .contracts import ContractRegistry
from .models import DOMAIN_SKILLS, QuerySpec
from .output_requirement import output_requirement
from .planner import build_query_plan


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_source(skill, entry):
    path = (skill / entry["path"]).resolve()
    if not path.is_relative_to(skill.resolve()) or sha(path.read_bytes()) != entry["sha256"]:
        raise ValueError("Registered report source identity or digest changed.")
    return path.read_text(encoding="utf-8")


def registered_query(root, domain, report_id, params):
    skill = root / DOMAIN_SKILLS[domain]
    recipes = json.loads((skill / "references/fixed_query_recipes.json").read_text(encoding="utf-8"))
    recipe = recipes["reports"].get(report_id)
    if recipes["domain"] != domain or not recipe or recipe["status"] != "confirmed":
        raise ValueError("Unregistered department report.")
    registry = ContractRegistry.load(skill, domain)
    if not registry.ok:
        raise ValueError("Department contracts are stale.")
    for key in recipe["contracts"]:
        binding = registry.by_id(key)
        if not binding or binding["status"] != "confirmed":
            raise ValueError("Unconfirmed report contract.")
    if recipe.get("kind") == "compiled_period":
        if set(params) != {"snapshot", "hour", "period"}:
            raise ValueError("A concrete snapshot, hour and physical period_name are required.")
        period = params["period"]
        match = re.fullmatch(r"(20\d{2})年-(\d{4})期-[^\r\n\x00]{1,140}", period)
        if not match or not re.fullmatch(r"20\d{6}", params["snapshot"]):
            raise ValueError("Use the full observed period_name for this report; a qici code is a different field.")
        datetime.strptime(params["snapshot"], "%Y%m%d")
        datetime.strptime("".join(match.groups()), "%Y%m%d")
        if not re.fullmatch(r"(?:[01]\d|2[0-3])", params["hour"]):
            raise ValueError("Invalid snapshot hour.")
        metric, dimension, scope_id = recipe["contracts"]
        met = registry.by_id(metric)
        dim = registry.by_id(dimension)
        table = met["candidate_tables"][0]
        spec = QuerySpec(domain=domain, intent="metric_query",
            metrics=[{"id":metric,"name":met["name"],"source_path":met["source_path"]}],
            dimensions=[dimension], scopes=[scope_id],
            filters=[{"field":dim["field"],"operator":"=","value":params["period"]}],
            time_range={"field":"dt","start":params["snapshot"],"end":params["snapshot"]},
            business_scope=[{"field":"hour","operator":"=","value":params["hour"]}],
            calculation_grain=[dim["field"]], output_grain=[dim["field"]],
            candidate_tables=[{"name":table,"source_path":"knowledge/tables/"+table+".md"}],
            evidence=[{"source_path":met["source_path"],"kind":"metric","supports":[metric]}],
            output_requirement=recipe["output"])
        planned = build_query_plan(spec, skill_root=skill, core_root=root/"_shared/text2sql_core")
        compiled = compile_query_plan(planned, registry)
        return compiled.sql, compiled.plan.to_dict()
    source = checked_source(skill, recipe["source"])
    scope, evidence = [], [recipe["source"]]
    for key in recipe["contracts"]:
        c = registry.by_id(key)
        scope.append({"id": key, "source_path": c["source_path"], "source_sha256": c["source_sha256"]})
    sql = source
    if "wrapper" in recipe:
        model = recipe["model"]
        bindings = json.loads((skill / "semantic/current_model_bindings.json").read_text(encoding="utf-8"))["models"]
        matches = [m for m in bindings if m["model_id"] == model and m["canonical_sql"] == recipe["source"]["path"]
                   and m["sql_sha256"] == recipe["source"]["sha256"] and m["dataset_id"] == recipe["dataset_id"]]
        if len(matches) != 1 or set(params) != {"period"} or not re.fullmatch(r"20\d{6}期", params["period"]):
            raise ValueError("Registered model, period or SQL identity mismatch.")
        datetime.strptime(params["period"][:8], "%Y%m%d")
        wrapper = checked_source(skill, recipe["wrapper"])
        if wrapper.count("{{SOURCE_SQL}}") != 1 or wrapper.count("{{PERIOD}}") != 1:
            raise ValueError("Invalid registered wrapper.")
        sql = wrapper.replace("{{PERIOD}}", params["period"]).replace("{{SOURCE_SQL}}", source.rstrip().rstrip(";"))
        evidence.append(recipe["wrapper"])
    elif params and "snapshot_literals" in recipe:
        if set(params) != {"snapshot", "hour"} or not re.fullmatch(r"20\d{6}", params["snapshot"]) or not re.fullmatch(r"(?:[01]\d|2[0-3])", params["hour"]):
            raise ValueError("Invalid fixed-snapshot parameters.")
        datetime.strptime(params["snapshot"], "%Y%m%d")
        for field, param in (("dt", "snapshot"), ("hour", "hour")):
            before = f"{field} = '{recipe['snapshot_literals'][field]}'"
            if sql.count(before) != 1:
                raise ValueError("Reviewed snapshot predicate changed.")
            sql = sql.replace(before, f"{field} = '{params[param]}'")
    elif params:
        raise ValueError("Unexpected fixed report parameters.")
    ast = validate_sql_ast(sql, skill_root=skill, core_root=root/"_shared/text2sql_core", expected_domain=domain,
                           allow_historical_table_names=bool(recipe.get("embedded_historical_tables")))
    historical = {d.table for d in ast.diagnostics if d.code == "HISTORICAL_TEMP_TABLE_NAME"}
    if not ast.ok or historical != set(recipe.get("embedded_historical_tables", [])):
        raise ValueError("Registered report failed its domain SQL review.")
    out = output_requirement(recipe["output"])
    proof = {"kind": "registered", "report_id": report_id, "parameters": params}
    h = sha(sql.encode())
    filters = [dict(f) for f in recipe["filters"]]
    if "snapshot" in params:
        for f in filters:
            if f["field"] in {"dt", "hour"}:
                f["value"] = params["snapshot" if f["field"] == "dt" else "hour"]
    if "period" in params:
        filters.append({"field":"qici","operator":"=","value":params["period"]})
    plan = {"schema_version": "2.0.0", "plan_id": "plan_"+sha((domain+report_id+h).encode())[:20], "domain": domain,
            "intent": recipe["intent"], "status": "executable", "base_table": recipe.get("base_table"),
            "metrics": [], "dimensions": [], "filters": filters,
            "scopes": scope, "joins": [], "calculation_grain": recipe["grain"], "output_grain": recipe["grain"],
            "evidence": evidence, "lineage": [{"physical_sources": sorted(ast.tables), "reviewed_source": recipe["source"]["sha256"]}],
            "unresolved_slots": [], "diagnostics": [], "sql_sha256": h,
            "execution_policy": {"execution_mode": "production", "allow_download": out["purpose"] == "file",
                                 "max_direct_download_rows": out["max_rows"], "requires_preview": True,
                                 "output_requirement": out, "binding": proof}}
    return sql, plan


def verify_bound_output(root, payload, sql):
    policy = payload["execution_policy"]
    proof = policy.get("binding") or {}
    domain = payload["domain"]
    if proof.get("kind") == "registered":
        expected_sql, plan = registered_query(root, domain, proof["report_id"], proof["parameters"])
    elif proof.get("kind") == "compiled_spec":
        spec = QuerySpec.from_dict(proof["spec"])
        if spec.domain != domain:
            raise ValueError("Output plan/spec domain mismatch.")
        skill = root / DOMAIN_SKILLS[domain]
        planned = build_query_plan(spec, skill_root=skill, core_root=root/"_shared/text2sql_core")
        compiled = compile_query_plan(planned, ContractRegistry.load(skill, domain))
        expected_sql, plan = compiled.sql, compiled.plan.to_dict()
        ast = validate_sql_ast(sql, skill_root=skill, core_root=root/"_shared/text2sql_core",
                               expected_domain=domain, query_spec=spec)
        if not ast.ok:
            raise ValueError("Compiled SQL conflicts with department sources.")
    else:
        raise ValueError("A declared output needs a reproducible department spec or registered report.")
    if expected_sql != sql or plan != payload:
        raise ValueError("SQL or plan differs from its reviewed department binding.")
