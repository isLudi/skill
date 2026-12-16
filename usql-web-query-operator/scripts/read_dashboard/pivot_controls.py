"""Verify the independent control inputs for draft pivot rate changes."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from _shared.errors import UsageError


def require_replacement(receipt, *, dataset_id, model, sql_hash, column_count):
    workflow = receipt.get("workflow") or {}
    dataset = receipt.get("dataset") or {}
    if not (
        receipt.get("operation") == "apply_data_center_dataset_sql_replacement"
        and receipt.get("ok") is True and receipt.get("fully_verified") is True
        and receipt.get("status") == "success" and dataset.get("id") == dataset_id
        and str(dataset.get("fileValue")) == str(model)
        and receipt.get("replacement_sql_sha256") == workflow.get("post_save_sql_sha256") == sql_hash
        and workflow.get("remote_sql_saved") is True and workflow.get("refresh_triggered") is True
        and (workflow.get("latest_run") or {}).get("status") == "SUCCESS"
        and (workflow.get("preview") or {}).get("metaCount") == column_count
    ):
        raise UsageError(f"A verified SQL replacement and successful refresh of model {model} are required.")


def exact_count(value):
    """Do not let coercion truncate a control total or treat a JSON flag as a count."""
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise UsageError("Invalid control count.") from None
    if not number.is_finite() or not 0 <= number <= 2**63 - 1 or number != number.to_integral_value():
        raise UsageError("Expected an exact nonnegative integer control count.")
    return int(number)
