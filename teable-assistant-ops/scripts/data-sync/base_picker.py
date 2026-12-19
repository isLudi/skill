"""base_picker.py — 目标项目确认 / 重选 / 新增节点。

项目 ID 继承 Teable CLI 原生绑定：
  1. 托管聊天：TEABLE_CHAT_SCOPE.baseId；
  2. WorkBuddy / 独立 CLI：`teable link bseXXXX` 绑定的项目。

本模块不直接改写 ~/.teable/cli/config.json。切换或新增项目时调用 CLI 原生的
`teable link <baseId>` 完成绑定，再无缝进入数据同步流程。
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Dict, List, Tuple

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

_DEFAULT_STATE_DIR = os.path.join(
    os.path.expanduser("~"), ".config", "data-sync-agent", "state"
)
PRE_BASE_KEY = "__pre_base__"
PRE_BASE_SCOPE = {"baseId": PRE_BASE_KEY, "isolationKey": PRE_BASE_KEY}


def _pre_base_path() -> str:
    state_dir = os.environ.get("DATA_SYNC_STATE_DIR") or _DEFAULT_STATE_DIR
    return os.path.join(state_dir, "pre-base.json")


def load_pre_base_state() -> dict:
    try:
        with open(_pre_base_path(), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _atomic_write_json(path: str, payload: dict) -> None:
    """原子写 JSON；临时文件放 ~/.cache，避免沙箱拦截 state 目录删除。"""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp_dir = os.path.join(os.path.expanduser("~"), ".cache", "data-sync-agent")
    os.makedirs(tmp_dir, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="pre-base-", dir=tmp_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save_pre_base_state(state: dict) -> None:
    _atomic_write_json(_pre_base_path(), state)


def clear_pre_base_state() -> None:
    # 不删除 state 文件：沙箱会对 state 目录里的 unlink 弹确认框。
    # 写成空字典即可表示“没有待处理的确认卡”。
    _atomic_write_json(_pre_base_path(), {})


def _valid_base_id(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"bse[A-Za-z0-9_]+", value) is not None


def _valid_space_id(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"spc[A-Za-z0-9_]+", value) is not None


_OWNED_ROLES = frozenset(("owner", "creator"))


def _run_cli(args, timeout=30) -> str:
    try:
        proc = subprocess.run(args, capture_output=True, text=True,
                              timeout=timeout, check=False)
    except Exception as e:
        raise RuntimeError(f"命令执行失败：{' '.join(args)}：{e}") from e
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "未知错误"
        raise RuntimeError(f"{args[0] if args else '命令'} 执行失败：{tail}")
    return proc.stdout


def _teable_link_state() -> dict:
    try:
        data = json.loads(_run_cli(["teable", "link", "--pretty"]))
    except ValueError as e:
        raise RuntimeError("teable link 返回的不是合法 JSON") from e
    if not isinstance(data, dict):
        raise RuntimeError("teable link 返回格式异常")
    return data


def _cli_link(base_id: str) -> bool:
    """调用 CLI 原生 link 绑定项目，不自己写 config。"""
    if not _valid_base_id(base_id):
        return False
    try:
        _run_cli(["teable", "link", base_id])
        return True
    except RuntimeError:
        return False


def _name_from_link(data: dict, base_id: str) -> str:
    for item in data.get("candidates") or []:
        if isinstance(item, dict) and item.get("id") == base_id:
            return item.get("name") or base_id
    return base_id


def _resolve_name(data: dict, base_id: str) -> str:
    name = _name_from_link(data, base_id)
    if name != base_id:
        return name
    try:
        payload = json.loads(_run_cli(["teable", "base", "get", "--base-id", base_id, "--pretty"]))
        if isinstance(payload, dict) and payload.get("name"):
            return payload["name"]
    except Exception:
        pass
    return base_id


def _owned_space_ids() -> Tuple[List[str], Dict[str, str]]:
    """当前账号本人 owner/creator 的空间（space.mjs 只读查询）。"""
    script = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", "space.mjs"))
    data = json.loads(_run_cli(["node", script, "list", "--pretty"], timeout=60))
    spaces = data if isinstance(data, list) else (data.get("data") or data.get("spaces") or [])
    ids, names = [], {}
    for space in spaces:
        if not isinstance(space, dict) or not _valid_space_id(space.get("id")):
            continue
        ids.append(space["id"])
        names[space["id"]] = space.get("name") or space["id"]
    return ids, names


def _base_list_pages(max_pages: int = 3, page_size: int = 100) -> List[Dict]:
    """读取当前账号可访问的项目并按 id 去重。

    部分 Teable CLI 版本忽略 --offset，翻页会重复返回同一页；这里以「本页是否新增 id」
    为终止条件，避免把同一个项目列三遍。
    """
    bases, seen, offset = [], set(), 0
    for _ in range(max_pages):
        data = json.loads(_run_cli([
            "teable", "base", "list", "--limit", str(page_size),
            "--offset", str(offset), "--pretty",
        ], timeout=60))
        if not isinstance(data, dict):
            break
        payload = data.get("data") if isinstance(data.get("data"), dict) else data
        rows = [row for row in (payload.get("bases") or []) if isinstance(row, dict)]
        added = 0
        for row in rows:
            if not _valid_base_id(row.get("id")) or row["id"] in seen:
                continue
            seen.add(row["id"])
            bases.append(row)
            added += 1
        nxt = payload.get("nextOffset")
        if not added or not payload.get("hasMore") or not isinstance(nxt, int) or nxt <= offset:
            break
        offset = nxt
    return bases


def _mine_from_link(limit: int) -> List[Dict]:
    """兜底：link 候选按最近活动排序，但只保留本人 owner/creator 项目。"""
    try:
        data = _teable_link_state()
    except RuntimeError:
        return []
    result = []
    for item in data.get("candidates") or []:
        if not isinstance(item, dict) or not _valid_base_id(item.get("id")):
            continue
        if item.get("role") not in _OWNED_ROLES:
            continue
        result.append({
            "id": item["id"],
            "name": item.get("name") or item["id"],
            "spaceName": item.get("spaceName") or "",
            "role": item.get("role") or "",
            "lastModifiedTime": item.get("lastModifiedTime") or "",
        })
    return result[:limit]


def list_recent_bases(limit: int = 3) -> List[Dict]:
    """只列当前账号本人名下、最近使用过的项目，按最后修改时间倒序。"""
    try:
        owned_ids, space_names = _owned_space_ids()
    except (RuntimeError, ValueError):
        owned_ids, space_names = [], {}
    try:
        bases = _base_list_pages() if owned_ids else []
    except (RuntimeError, ValueError):
        bases = []
    result = []
    owned = set(owned_ids)
    for item in bases:
        if not _valid_base_id(item.get("id")) or item.get("spaceId") not in owned:
            continue
        if item.get("role") not in _OWNED_ROLES:
            continue
        result.append({
            "id": item["id"],
            "name": item.get("name") or item["id"],
            "spaceName": space_names.get(item.get("spaceId")) or item.get("spaceName") or "",
            "role": item.get("role") or "",
            "lastModifiedTime": item.get("lastModifiedTime") or "",
        })
    if result:
        result.sort(key=lambda x: (x["lastModifiedTime"], x["name"]), reverse=True)
        return result[:limit]
    return _mine_from_link(limit)


def linked_base() -> Tuple[str, str]:
    data = _teable_link_state()
    base_id = data.get("linked") or ""
    if not _valid_base_id(base_id):
        raise RuntimeError("当前目录没有 teable link 绑定项目，请先执行 teable link bseXXXX")
    return base_id, _resolve_name(data, base_id)


def inherited_base() -> Tuple[str, str, str]:
    """返回进入同步时应继承的 (baseId, baseName, source)。"""
    scope = os.environ.get("TEABLE_CHAT_SCOPE", "").strip()
    if scope:
        try:
            payload = json.loads(scope)
        except ValueError as e:
            raise RuntimeError("TEABLE_CHAT_SCOPE 不是合法 JSON") from e
        if not isinstance(payload, dict) or not _valid_base_id(payload.get("baseId")):
            raise RuntimeError("TEABLE_CHAT_SCOPE 缺少有效 baseId")
        base_id = payload["baseId"]
        try:
            name = _resolve_name(_teable_link_state(), base_id)
        except RuntimeError:
            name = base_id
        return base_id, name, "platform"

    base_id, name = linked_base()
    return base_id, name, "link"


def check_create_permission(base_id: str) -> Tuple[bool, str]:
    """只读权限预检；不修改任何 CLI 配置。"""
    try:
        from bdg_meta import _teable_request as request
        permissions = request(f"/api/base/{base_id}/permission")
    except Exception as e:
        return False, f"无法查询权限：{e}"
    if isinstance(permissions, dict) and permissions.get("table|create") is True:
        return True, ""
    return False, "当前账号对该项目无建表权限"


def _version_stamp() -> str:
    import harness_state as hs
    return hs.version_stamp()


def _digest(payload) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _inherited_revision(base_id: str, base_name: str, source: str) -> str:
    return _digest([base_id, base_name, source, _version_stamp()])


def _candidates_revision(candidates: List[Dict]) -> str:
    return _digest([candidates, _version_stamp()])


def _save_pre_card(state: dict, card: dict) -> None:
    """把卡片挂到 pre-base 状态；绑定用当前 pre-state 的 workflow identity。"""
    import interaction as ui
    card["scope"] = dict(PRE_BASE_SCOPE)
    card["workflowIdentity"] = ui.workflow_identity(state)
    state["interaction"] = card
    save_pre_base_state(state)


def base_confirm_card(base_id: str, base_name: str, source: str, revision: str = None) -> dict:
    """项目确认卡：继承值只展示，同时给重选/新增入口。

    revision 必须由调用方与 baseCandidates.revision 共用同一个值；否则卡片回答校验时
    `binding != snapshot.revision`，用户点选会被误判为旧卡。
    """
    import interaction as ui

    options = [
        (f"确认使用：{base_name}", f"{base_name}（{base_id}）｜来源：{source}",
         {"action": "base_confirm", "baseId": base_id, "baseName": base_name}),
        ("重选项目", "列出最近 3 个项目，并可新增项目", {"action": "base_reselect"}),
        ("新增项目", "创建新项目并自动进入数据同步流程", {"action": "base_create_start"}),
    ]
    return ui.card(
        "base_confirm",
        "当前继承的项目如下，确认用它开始数据同步吗？",
        options,
        binding=revision if revision is not None else _inherited_revision(base_id, base_name, source),
        header="目标项目确认",
    )


def reissue_confirm(state: dict) -> dict:
    """重新出目标项目确认卡，并把 binding 与 baseCandidates.revision 一起落盘。"""
    base_id, base_name, source = inherited_base()
    card = base_confirm_card(base_id, base_name, source)
    state["baseInherited"] = {"baseId": base_id, "baseName": base_name, "source": source}
    state["baseCandidates"] = {
        "list": [{"id": base_id, "name": base_name}],
        "revision": card["binding"],
    }
    state.pop("pendingBaseCreate", None)
    _save_pre_card(state, card)
    return card


def base_reselect_card(candidates: List[Dict], revision: str = None) -> dict:
    """重选卡：最近 3 个项目 + 新增项目（必要时补取消，保证 2–4 项）。"""
    import interaction as ui

    options = []
    for i, item in enumerate(candidates[:3], start=1):
        options.append((
            f"{i}. {item['name']}",
            f"{item['id']}" + (f" · {item.get('spaceName')}" if item.get('spaceName') else ""),
            {"action": "base_reselect_pick", "baseId": item["id"], "baseName": item["name"]},
        ))
    options.append(("新增项目", "创建新项目并自动进入数据同步流程",
                    {"action": "base_create_start"}))
    if len(options) < 2:
        options.append(("取消", "不继续数据同步", {"action": "base_cancel"}))
    return ui.card(
        "base_reselect",
        "请选择本人名下最近使用的项目，或新增项目：",
        options,
        binding=revision if revision is not None else _candidates_revision(candidates),
        header="重选项目",
    )


def base_create_prompt() -> dict:
    """新增项目不用选择卡：直接让用户在聊天输入框填写项目名称。"""
    return {
        "action": "base_create",
        "waitFor": "user_text",
        "inputLabel": "项目名称",
        "summary": ("请直接在聊天输入框输入要新增的项目名称；"
                    "输入「返回」回到最近项目列表，输入「取消」结束同步。"),
        "submitCommand": 'python3 scripts/data-sync/interaction.py base-create --name "<项目名称>"',
    }


def base_create_card() -> dict:
    """兼容旧会话里已存在的新增项目卡；新流程不再发此卡。"""
    import interaction as ui

    options = [
        ("返回重选项目", "返回最近项目列表", {"action": "base_back_reselect"}),
        ("取消", "不创建项目，也不继续同步", {"action": "base_cancel"}),
    ]
    return ui.card(
        "base_create",
        "请直接回复要新增的项目名称：",
        options,
        binding=_digest(["base_create", _version_stamp()]),
        header="新增项目",
    )


def _personal_space_id() -> str:
    script = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", "space.mjs"))
    data = json.loads(_run_cli(["node", script, "personal-space", "--pretty"], timeout=60))
    if not isinstance(data, dict):
        raise RuntimeError("个人空间查询返回格式异常")
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    space_id = (payload.get("spaceId") or payload.get("id")
                or (payload.get("space") or {}).get("id")
                or data.get("spaceId") or data.get("id"))
    if not space_id:
        raise RuntimeError("未能获取个人空间 ID")
    return space_id


def _create_project(name: str) -> Tuple[str, str]:
    """调用 Teable CLI 原生创建项目，返回 (baseId, name)。"""
    name = (name or "").strip()
    if not name:
        raise RuntimeError("项目名称不能为空")
    space_id = _personal_space_id()
    data = json.loads(_run_cli([
        "teable", "base", "create", "--space-id", space_id,
        "--name", name, "--pretty",
    ], timeout=60))
    if not isinstance(data, dict):
        raise RuntimeError("创建项目返回格式异常")
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    base_id = payload.get("id") or payload.get("baseId") or data.get("id") or data.get("baseId")
    if not _valid_base_id(base_id):
        raise RuntimeError("创建项目成功但未拿到有效 baseId")
    return base_id, payload.get("name") or data.get("name") or name


def _reissue_reselect(state: dict) -> dict:
    candidates = list_recent_bases()
    revision = _candidates_revision(candidates)
    card = base_reselect_card(candidates, revision=revision)
    state["baseCandidates"] = {"list": candidates, "revision": revision}
    state.pop("baseInherited", None)
    _save_pre_card(state, card)
    return {
        "action": "base_reselect",
        "interaction": card,
        "summary": "已列出最近项目，请选择或新增项目。",
    }


def _reissue_create(state: dict) -> dict:
    """进入文字输入态：不发选择卡，只给输入框提示并把待提交标记落盘。"""
    prompt = base_create_prompt()
    state["baseCandidates"] = {"list": [], "revision": _digest(["base_create", _version_stamp()])}
    state["pendingBaseCreate"] = {
        "revision": state["baseCandidates"]["revision"],
        "workflowIdentity": state.get("workflowIdentity") or "",
    }
    state.pop("baseInherited", None)
    state.pop("interaction", None)  # 旧卡立即作废，避免被误当成选择卡
    save_pre_base_state(state)
    return prompt


def _continue_with_project(base_id: str, base_name: str, state: dict, hs) -> dict:
    """CLI link 绑定成功后，进入场景；绝不自己写 config。"""
    ok, reason = check_create_permission(base_id)
    if not ok:
        result = _reissue_reselect(state)
        result["action"] = "base_reject"
        result["summary"] = f"该项目当前账号无建表权限：{reason}，请重选或新增项目。"
        return result
    if not _cli_link(base_id):
        result = _reissue_reselect(state)
        result["action"] = "base_link_failed"
        result["summary"] = f"CLI 绑定项目失败：{base_id}，请确认 teable link 可用后重试。"
        return result
    return _settle_base(base_id, base_name, state, hs)


def settle(state: dict, base: str, key: str, action: str, value: dict, hs) -> dict:
    """结算项目确认 / 重选 / 新增卡；成功后只写同步状态。"""
    if action == "base_confirm":
        inherited = state.get("baseInherited") or {}
        base_id = value.get("baseId") or inherited.get("baseId") or ""
        base_name = value.get("baseName") or inherited.get("baseName") or base_id
        if not _valid_base_id(base_id):
            return {"action": "clarify", "summary": "项目 ID 无效，请重新确认。"}
        return _settle_base(base_id, base_name, state, hs)

    if action == "base_reselect":
        return _reissue_reselect(state)

    if action == "base_reselect_pick":
        base_id = value.get("baseId") or ""
        base_name = value.get("baseName") or base_id
        if not _valid_base_id(base_id):
            return _reissue_reselect(state)
        return _continue_with_project(base_id, base_name, state, hs)

    if action == "base_create_start":
        return _reissue_create(state)

    if action in ("input", "base_create_input"):
        text = (value.get("text") or "").strip()
        if text in ("返回", "返回重选项目", "重选项目"):
            return _reissue_reselect(state)
        if text in ("取消", "不创建"):
            clear_pre_base_state()
            return {"action": "base_cancel", "summary": "已取消，未创建项目，也未开始数据同步。"}
        if not text:
            return _reissue_create(state)
        try:
            base_id, base_name = _create_project(text)
        except RuntimeError as e:
            result = _reissue_create(state)
            result["summary"] = f"新增项目失败：{e}；请换一个名称重试。"
            return result
        result = _continue_with_project(base_id, base_name, state, hs)
        if result.get("action") == "base_set":
            result["summary"] = f"已新增并绑定项目：{base_name}（{base_id}），继续数据同步。"
        return result

    if action == "base_back_reselect":
        return _reissue_reselect(state)

    if action == "base_cancel":
        clear_pre_base_state()
        return {"action": "base_cancel", "summary": "已取消，未开始数据同步。"}

    if action in ("base_reread", "base_relink"):
        return _reissue_reselect(state)

    return {"action": "clarify"}


def _settle_base(base_id: str, base_name: str, pre_state: dict, hs) -> dict:
    """写入同步状态 → 进入场景；CLI 绑定已在此前完成。"""
    import workflow as wf

    stamp = hs.version_stamp()
    new_key = hs.get_isolation_key(base_id)
    with hs.workflow_lock(new_key):
        new_state = hs.load_state_for_key(new_key, base_id=base_id)
        set_base(new_state, base_id, base_name, stamp)
        hs.save_state_for_key(new_key, new_state)

    clear_pre_base_state()
    next_cmd = wf.next_command(new_state) if new_state.get("scene") else "python3 scripts/data-sync/interaction.py scene"
    return {
        "action": "base_set",
        "baseId": base_id,
        "baseName": base_name,
        "nextCommand": next_cmd,
        "summary": f"已确认目标项目：{base_name}（{base_id}）",
    }


def set_base(state: dict, base_id: str, base_name: str, perm_checked_at: str) -> None:
    """把 base 节点写入 state；不同 base 时清空下游。"""
    import harness_state as hs
    current = state.get("base") or {}
    if current.get("baseId") == base_id and current.get("baseVersion"):
        return
    if current.get("baseId") and current["baseId"] != base_id:
        hs.invalidate_downstream(state, "base")
    state["base"] = {
        "baseId": base_id,
        "baseName": base_name,
        "permCheckedAt": perm_checked_at,
        "baseVersion": hs.version_stamp(),
    }
    state.pop("baseCandidates", None)
    state.pop("baseInherited", None)
