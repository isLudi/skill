"""Pure exploration presentation; never fetches data or mutates workflow state."""
import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import interaction as ui

TYPE_LABELS = {"DATA_SET_SQL": "大航海数据集", "ONTOLOGY": "本体"}


def type_counts(leaves):
    return {kind: sum(leaf.get("fileType") == kind for leaf in leaves)
            for kind in TYPE_LABELS}


def marker_sample(candidate):
    """Adapt raw sample rows to SyncExploreCard's ordered columns + 2D rows."""
    if candidate.get("sampleError"):
        return {"columns": [], "rows": []}
    rows = candidate.get("sample") or []
    columns = candidate.get("sampleColumns") or []
    # Older sample endpoints may omit columns. Use actual row key order, not sorted keys.
    if not columns and rows and isinstance(rows[0], dict):
        columns = [{"key": key, "name": key} for key in rows[0]]
    keys = [c.get("key") if isinstance(c, dict) else c for c in columns]
    names = [(c.get("name") or c.get("key") or "") if isinstance(c, dict) else c for c in columns]
    matrix = [[row.get(key) for key in keys] if isinstance(row, dict) else list(row)[:len(keys)]
              for row in rows[:5]]
    return {"columns": names, "rows": matrix}


def candidate_summary(candidates, total, counts):
    shown = type_counts(candidates)
    lines = [f"共有 {total} 个匹配项（大航海 {counts['DATA_SET_SQL']}、本体 {counts['ONTOLOGY']}），"
             f"展示 {len(candidates)} 个（大航海 {shown['DATA_SET_SQL']}、本体 {shown['ONTOLOGY']}）。"]
    if total > len(candidates):
        lines.append("结果已截断，可补充特征进一步缩窄。")
    for index, candidate in enumerate(candidates, 1):
        lines.append(f"{index}. {candidate.get('name')}（{candidate.get('enName') or '-'}）"
                     f"；类型：{TYPE_LABELS.get(candidate.get('fileType'))}"
                     f"；目录：{candidate.get('path') or '-'}；负责人：{candidate.get('owner') or '-'}")
    return "\n".join(lines)


def source_card(candidates, binding=None):
    if not candidates or len(candidates) > 4:
        return None
    options = []
    for index, candidate in enumerate(candidates, 1):
        name = str(candidate.get("name") or candidate.get("enName") or "未命名源")
        description = (f"{candidate.get('enName') or name}；"
                       f"{TYPE_LABELS.get(candidate.get('fileType'), '未知类型')}；"
                       f"负责人：{candidate.get('owner') or '未提供'}")
        options.append((f"{index}. {name[:24]}", description,
                        {"action": "select", "sourceId": candidate["id"], "index": index}))
    if len(options) == 1:
        options.append(("暂不选择", "保留结果，不继续同步配置", {"action": "decline"}))
    return ui.card('source', '请选择要同步的数据源，点选后继续权限和配置？',
                   options, binding or [c['id'] for c in candidates], '选择数据源')


def selection_pages(candidates):
    """Compatibility key: never paginate; broad results require clarification."""
    question = source_card(candidates)
    return [question] if question else []


def resolve_selection(page, answers, *, cancelled=False, timedOut=False, skipped=False):
    """Only an exact current-question label resolves; custom/partial answers do not."""
    if cancelled or timedOut or skipped or not isinstance(answers, dict):
        return {"action": "clarify"}
    question = page["payload"]["questions"][0]["question"]
    answer = answers.get(question)
    if not isinstance(answer, str) or answer not in page["choices"]:
        return {"action": "clarify"}
    return dict(page["choices"][answer])


def format_explore(candidates, total, counts):
    datasets = []
    for candidate in candidates:
        card = {key: candidate.get(key) for key in
                ("name", "enName", "fileType", "exactHit", "actualSource", "owner")}
        card["fields"] = [field["name"] for field in candidate.get("fields", [])]
        card["sample"] = marker_sample(candidate)
        if candidate.get("sampleDeferred"):
            card["sampleDeferred"] = candidate["sampleDeferred"]
        if candidate.get("fileType") == "DATA_SET_SQL":
            card["sourceTableId"] = candidate["id"]
        datasets.append(card)
    payload = {"datasets": datasets}
    return {"markerPayload": payload,
            "marker": "```teable-explore-result\n" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n```",
            "candidateSummary": candidate_summary(candidates, total, counts),
            "selectionPages": selection_pages(candidates)}
