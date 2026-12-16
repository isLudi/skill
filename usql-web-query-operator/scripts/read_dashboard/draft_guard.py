"""Shared preconditions for registered dashboard draft operations, not a write adapter."""
from __future__ import annotations

import re
from contextlib import contextmanager
from pathlib import Path

from _shared.errors import UsageError
from .write_capabilities import capability_by_operation, load_capability_registry


def require_verified(registry, operations):
    for operation in operations:
        cap = capability_by_operation(registry, operation)
        if (cap["maturity"] != "verified" or cap["write_policy"] != "allowlisted"
                or cap["readback_coverage"] != "full"):
            raise UsageError(f"Missing verified write capability with full readback: {operation}")


def draft_registry_hash(operation, handler, *, endpoints, prerequisites=(), creates_resources=False):
    """Check the exact handler and endpoint contract declared by the calling adapter."""
    registry = load_capability_registry()
    require_verified(registry, (operation, *prerequisites))
    cap = capability_by_operation(registry, operation)
    transaction = "creation_saga" if creates_resources else "compensating_restore"
    recovery = "creation_saga_no_auto_delete" if creates_resources else "compensating_restore"
    if (cap["phase"] != "draft" or cap["adapter"] != f"{handler.__module__}.{handler.__name__}"
            or cap["transaction_class"] != transaction or cap["recovery_policy"] != recovery
            or cap["write_endpoints"] != list(endpoints)):
        raise UsageError(f"Unexpected dashboard draft scope: {operation}")
    return registry["registry_sha256"]


@contextmanager
def dashboard_write_lock(runtime: Path, dashboard_id: str, plan_sha256: str, registry_sha256: str):
    """Serialize writers across adapters. Each phase still claims its own one-shot journal."""
    if not re.fullmatch(r"dashboard_[0-9]+", dashboard_id) or not re.fullmatch(r"[0-9a-f]{64}", plan_sha256):
        raise UsageError("Expected an exact dashboard ID and plan SHA-256.")
    lock = runtime / "draft-rebind-locks" / (dashboard_id + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        stream = lock.open("x", encoding="utf-8")
    except FileExistsError:
        raise UsageError(f"Dashboard write lock already held: {dashboard_id}") from None
    try:
        with stream:
            stream.write(plan_sha256)
            stream.flush()
            # Re-read every evidence hash after acquiring the shared lock.
            if load_capability_registry()["registry_sha256"] != registry_sha256:
                raise UsageError("Dashboard capabilities changed; review a fresh plan.")
            yield
    finally:
        lock.unlink()
