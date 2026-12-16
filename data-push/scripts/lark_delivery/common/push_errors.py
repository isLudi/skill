"""Closed diagnostic vocabulary. Only specific contract failures stop retries."""
import re

_RULES = {
    "release_mismatch": re.compile(
        r"published execution file changed|version does not match|published [^\n]*source/version no longer matches"
        r"|publication differs from .*approved source/version|execution file changed after one-time binding"
        r"|approved release does not match previous file pin|approved release binding is corrupt"
        r"|publication (?:owner|scope) drift|upstream (?:scope|identity or schedule) drift", re.I),
    "missing_fields": re.compile(
        r"missing (?:required |mandatory |source |numeric source )?(?:fields?|columns?)\b"
        r"|(?:required|mandatory) (?:fields?|columns?)\b.{0,60}missing"
        r"|缺少(?:原始|必需|必要|必填)?字段|(?:必要|必需|必填)字段缺失", re.I),
    "identity_mismatch": re.compile(
        r"configured bot identity unavailable or changed|configured group or sender mismatch"
        r"|(?:chat|group|bot|sender|target)(?: id|_id| identity)? (?:mismatch|changed|differs)"
        r"|sender bot membership is not verified|unreviewed (?:volume identity|grade-bundle target)"
        r"|target is not registered|registered destination group|group destination differs"
        r"|群信息回读ID不匹配|必须提供有效的群唯一chat_id|群身份不匹配", re.I),
    "configuration_error": re.compile(
        r"(?:invalid|missing|unreviewed) config(?:uration)?\b|config(?:uration)? (?:changed|mismatch|error|differs|invalid)"
        r"|configured (?:grades|channels|target) differ|multiple volume message claims"
        r"|unknown upstream producer|invalid upstream (?:binding|contract|audit field count)|missing upstream identity"
        r"|upstream binding identity differs|upstream target table differs|配置(?:错误|不匹配|缺失)", re.I),
}
_SENSITIVE = re.compile(
    r"token\b|cookie|authorization|bearer\s|password|secret|(?:api|app)[_-]?key|--(?:params|data|content|text|markdown|filter-json)\b"
    r"|https?://\S+\?|(?:^|[?&])(?:code|sign|signature)=", re.I)


ERROR_CATEGORIES = frozenset(_RULES) | {"transport", "upstream_not_ready", "other"}


def permanent_error(reason):
    text = str(reason)
    return next((name for name, pattern in _RULES.items() if pattern.search(text)), None)


def result_error(result):
    outcomes = result.get("outcomes") or {}
    for item in (result, *(outcomes.values() if isinstance(outcomes, dict) else outcomes)):
        if not isinstance(item, dict):
            continue
        category = permanent_error(item.get("reason") or item.get("error") or "")
        if category:
            return category
    return None


def category_for(reason):
    permanent = permanent_error(reason)
    if permanent:
        return permanent
    text = str(reason).lower()
    if any(term in text for term in ("timeout", "timed out", "connection", "network", "transport", "tls")):
        return "transport"
    if "upstream" in text or "producer" in text:
        return "upstream_not_ready"
    return "other"


def sanitized(value):
    """Drop the whole sensitive field rather than guessing the end of a credential."""
    if isinstance(value, dict):
        return {key: ("<redacted>" if _SENSITIVE.search(str(key)) else sanitized(item))
                for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitized(item) for item in value]
    if isinstance(value, str) and _SENSITIVE.search(value):
        return "<redacted>"
    return value
