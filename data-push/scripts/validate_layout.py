"""Offline structural validation; no authentication, API or scheduler calls."""
from __future__ import annotations
import ast
import builtins
import json
from pathlib import Path
import re
import sys

from lark_delivery.paths import SKILL_ROOT, WORKSPACE_ROOT
from lark_delivery.core import catalog
from lark_delivery.core.registry import adapter_for

BUILTIN_NAMES = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__", "__spec__", "__loader__"}


def _bound_names(tree):
    """Every name a module binds anywhere: imports, defs, assignments, args."""
    bound = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
        elif isinstance(node, ast.alias):
            bound.add((node.asname or node.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bound.update(node.names)
    return bound


def undefined_globals(tree):
    """Names read but never bound in the module.

    Python accepts a missing global at compile time and only raises at the call
    site. For this skill that means a scheduled broadcast retrying until :50,
    or a weekend-only branch that stays broken all week, instead of a failed
    offline check — so catch it here.
    """
    bound = _bound_names(tree)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id not in bound and node.id not in BUILTIN_NAMES:
                found.add(node.id)
    return sorted(found)


def validate_batches(root, schedules):
    import run_batch_market_koc_volume as koc
    import run_batch_market_channel_reports as reports
    import run_batch_qingcheng_process as process
    import run_batch_qingcheng_sec as sec
    import run_batch_qingcheng_transformation as transformation

    errors = []
    installer = (root / "scripts/install_converged_push_tasks.ps1").read_text(encoding="utf-8")
    batches = (koc.BATCH, reports.BATCH, process.BATCH, sec.BATCH, transformation.BATCH)
    if len({b.task for b in batches}) != 5 or "PT2M" in installer or "-RepetitionInterval" in installer:
        errors.append("Expected five distinct batch tasks without repetition")
    routed = {}
    for batch in batches:
        if installer.count("'" + batch.task + "'") != 1:
            errors.append(f"Missing or duplicate task in installer: {batch.task}")
        for at, children in batch.triggers.items():
            if len({name for name, _, _ in children}) != len(children):
                errors.append(f"Duplicate child: {batch.task} {at}")
            if batch.domain == "market_consultant":
                for name, delay, duration in children:
                    routed.setdefault("market_consultant/" + name, []).append((at, delay, duration))
    if len(routed) != 11 or set(routed) != set(schedules):
        errors.append("Market batches must cover the eleven enabled market channels exactly")
    for key, schedule in schedules.items():
        minute = schedule["send_minute"]
        expected = [(f"{hour:02d}:{minute:02d}", 0, schedule["deadline_minute"] - minute + 1)
                    for hour in sorted(set(schedule["hours"]) | set(schedule.get("weekend_hours", [])))]
        if schedule["prepare_minute"] != minute or sorted(routed.get(key, [])) != expected:
            errors.append(f"{key}: batch differs from the original send window")
        if installer.count("'" + schedule["windows_task_name"] + "'") != 1:
            errors.append(f"{key}: missing or duplicate rollback task")
    return errors


def validate(root=SKILL_ROOT):
    root = Path(root).resolve()
    errors = []
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    if not re.search(r"^name: data-push$", skill, re.M) or root.name != "data-push":
        errors.append("Skill directory/name mismatch")
    count = 0
    for path in (root / "scripts").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        relative = path.relative_to(root).as_posix()
        count += 1
        try:
            tree = ast.parse(text, filename=str(path))
        except SyntaxError as exc:
            errors.append(f"{relative}: {exc}")
            continue
        if len(text.splitlines()) > 650:
            errors.append(f"{relative}: oversized module; split along an interface boundary")
        missing = undefined_globals(tree)
        if missing:
            errors.append(f"{relative}: names read but never defined or imported: {', '.join(missing)}")
        if relative == "scripts/lark_delivery/legacy/market_group.py" and len(text.splitlines()) > 180:
            errors.append("Compatibility facade is growing into an implementation again")
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if "/common/" in relative and any(word in module.split(".") for word in ("domains", "legacy")):
                    errors.append(f"{relative}: common must not import business/legacy code")
                if "/domains/" in relative and "legacy" in module.split("."):
                    errors.append(f"{relative}: current domain must not depend on legacy")
                if "/core/" in relative and path.name != "registry.py" and "domains" in module.split("."):
                    errors.append(f"{relative}: only registry may select a department adapter")
    for path in root.rglob("*.md"):
        if "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        if "\ufffd" in text:
            errors.append(f"{path.relative_to(root)}: replacement character")
        for target in re.findall(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", text):
            target = target.strip("<>").split("#", 1)[0]
            if not target or re.match(r"[a-z]+://", target):
                continue
            if not (path.parent / target).resolve().exists():
                errors.append(f"{path.relative_to(root)}: missing link {target}")
    schedules = {}
    for key in catalog.registry(root / "config")["channels"]:
        try:
            definition = catalog.load_channel(key, root / "config")
            adapter_for(definition)
            entry = root / "scripts/channels" / (key + ".py")
            if not entry.exists() or f'bound_channel="{key}"' not in entry.read_text(encoding="utf-8"):
                errors.append(f"Missing/mismatched channel entrypoint: {key}")
            schedule = definition.get("schedule", {})
            if schedule.get("enabled"):
                if (definition.get("adapter"), schedule.get("kind")) != ("market-dashboard-text-v1", "weekly_random_windows"):
                    schedules[key] = schedule
        except (ValueError, KeyError) as exc:
            errors.append(f"{key}: {exc}")
    errors.extend(validate_batches(root, schedules))
    deployment_count = 0
    workflow_count = 0
    try:
        deployments = catalog.deployment_registry(root / "config")
        for key in deployments["deployments"]:
            deployment = catalog.load_deployment(key, root / "config", WORKSPACE_ROOT)
            deployment_count += 1
            workflow_count += len(deployment["workflows"])
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        errors.append(f"Miaoda deployment registry: {exc}")
    return {"ok": not errors, "python_files": count, "miaoda_deployments": deployment_count,
            "miaoda_workflows": workflow_count, "errors": errors, "remote_mutations": 0}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result = validate()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
