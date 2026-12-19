"""Only explicitly paired department/adapter combinations can execute."""


def adapter_for(definition):
    key = (definition["domain"], definition["adapter"])
    if key == ("market_consultant", "market-dashboard-text-v1"):
        from ..domains.market_consultant import douyin_after_refund
        douyin_after_refund.validate_definition(definition)
        return douyin_after_refund
    if key == ("market_consultant", "market-bstation-grade9-v1"):
        from ..domains.market_consultant import bstation_grade9_adapter
        bstation_grade9_adapter.validate_definition(definition)
        return bstation_grade9_adapter
    if key == ("market_consultant", "market-volume-v1"):
        from ..domains.market_consultant import volume_adapter
        volume_adapter.validate_definition(definition)
        return volume_adapter
    if key == ("market_consultant", "market-highschool-channel-v1"):
        from ..domains.market_consultant import high_school_channel_adapter
        high_school_channel_adapter.validate_definition(definition)
        return high_school_channel_adapter
    if key == ("market_consultant", "market-chenruichun-daily-v1"):
        from ..domains.market_consultant import chenruichun_daily_adapter
        chenruichun_daily_adapter.validate_definition(definition)
        return chenruichun_daily_adapter
    if key == ("market_consultant", "market-grade-bundle-v2"):
        from ..domains.market_consultant import grade_bundle_adapter
        grade_bundle_adapter.validate_definition(definition)
        return grade_bundle_adapter
    if key == ("market_consultant", "market-grade-manager-v1"):
        from ..domains.market_consultant import adapter
        adapter.validate_definition(definition)
        return adapter
    raise ValueError(f"No reviewed adapter for {key}; do not borrow another department's rules")
