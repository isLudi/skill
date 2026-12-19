#!/usr/bin/env python3
"""
data-sync-agent 运行时状态机硬闸门

五态单向推进：explored → authorized → drafted → created（幂等终态）
状态文件落 $DATA_SYNC_STATE_DIR（默认 $HOME/.config/data-sync-agent/state/），权限 0600。
托管会话只使用平台逐轮提供的 TEABLE_CHAT_SCOPE；独立 CLI 保留显式配置。
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from typing import Optional


NODES = ('base', 'scene', 'source', 'permission', 'profile', 'filter', 'mapping', 'target', 'draft')
NODE_KEYS = {
    'base': ('base', 'baseCandidates'),
    'scene': ('scene', 'sceneVersion'),
    'source': ('source', 'sourceScope'),
    # previewDenial survives rechecks of the same source, and is cleared by any source/scene change.
    'permission': ('permission', 'filterResume', 'previewDenial'),
    # The accepted preview is bound to source, permission and field identity; see workflow.preview_identity.
    'profile': ('profile', 'plan', 'preview', 'previewWait'),
    'filter': ('filter', 'filterDraft'),
    'mapping': ('mapping', 'mappingWait'),
    'target': ('target',),
    'draft': ('draft', 'sql', 'confirmation'),
}


def version_stamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def scope_for(base_id, key):
    return {'baseId': base_id, 'isolationKey': key}


def invalidate_downstream(state, from_node):
    hints = {}
    for node in NODES[NODES.index(from_node) + 1:]:
        value = state.get(node)
        if value and node in ('source', 'profile', 'filter', 'mapping', 'target'):
            hints[node] = value
        for key in NODE_KEYS[node]:
            state.pop(key, None)
    if hints:
        state.setdefault('historyHints', {}).update(hints)
    for key in ('interaction', 'approval', 'confirmation', 'estimateChoice'):
        state.pop(key, None)
    reconcile_stage(state)
    return state


def reconcile_stage(state):
    if state.get('draft'):
        state['stage'] = 'created' if (state.get('latestCreated') or {}).get('digest') == state['draft'].get('digest') else 'drafted'
    elif permission_ready(state):
        state['stage'] = 'authorized'
    else:
        state['stage'] = 'explored' if state.get('source') else None


def permission_ready(state):
    perm = state.get('permission') or {}
    return perm.get('status') in ('granted', 'degraded') and not perm.get('recheckRequired')


def set_scene(state, scene):
    if state.get('scene') == scene and state.get('sceneVersion'):
        return []
    cleared = [node for node in NODES[1:] if state.get(node)]
    if state.get('scene'):
        state.pop('recentCandidates', None)
        state.pop('sourceQuery', None)
    invalidate_downstream(state, 'scene')
    state.update(scene=scene, sceneVersion=version_stamp())
    return cleared


def valid_digest(draft):
    payload = draft.get('snapshot', draft.get('payload'))
    return (isinstance(payload, dict) and bool(payload) and
            draft.get('digest') == compute_digest(payload) and draft.get('token') == compute_token(payload))


def append_history(state, record):
    history = state.setdefault('createdHistory', [])
    identity = ('scope', 'kind', 'digest', 'taskId')
    for old in history:
        if all(old.get(k) == record.get(k) for k in identity):
            return old
    history.append(record)
    state['latestCreated'] = record
    return record


def historical_receipt(state, scope, token, kinds):
    rows = [row for row in state.get('createdHistory', [])
            if row.get('scope') == scope and row.get('kind') in kinds and row.get('token') == token
            and valid_digest(row)]
    return rows[0] if len(rows) == 1 else None


def print_receipt(row):
    print(f"taskId：{row.get('taskId') or '未知'}\n表格链接：{row.get('tableUrl', '')}")
    print('（幂等返回，未重复建单）')


def migrate_state_v1(state, scope):
    old_draft = state.get('draft') or {}
    old_created = state.get('created')
    legacy = not state.get('sceneVersion') and state.get('stage') in STAGES
    if not legacy and not isinstance(old_created, dict):
        return state
    next_cmd = scoped_command('sync_plan.py', 'status', base_id=scope['baseId'],
                              isolation_key=scope['isolationKey'])
    if not _legacy_scope_matches(state, scope):
        harness_block('旧状态的空间/会话归属缺失或冲突，保留原记录，请在原作用域恢复。', next_cmd)
    if isinstance(old_created, dict) or state.get('stage') == 'created':
        if (not isinstance(old_created, dict) or not (old_created.get('taskId') or old_created.get('tableId'))
                or old_draft.get('kind') not in ('normal', 'sql') or not valid_digest(old_draft)):
            harness_block('旧建单记录缺少可验证的完整草稿证据，保留原记录。', next_cmd)
        append_history(state, dict(old_created, scope=scope, kind=old_draft['kind'],
                                   token=old_draft['token'], digest=old_draft['digest'],
                                   snapshot=old_draft['payload'], syncType=old_draft['payload'].get('syncType')))
        state.pop('created', None)
    elif old_draft.get('kind') == 'sql':
        state['legacySqlDraft'] = old_draft
    state.pop('draft', None)
    state.pop('plan', None)
    state.pop('interaction', None)
    state.update(scene=state.get('scene') or 'app', sceneVersion=state.get('sceneVersion') or version_stamp())
    if state.get('source'):
        state['sourceScope'] = scope
        if state.get('permission'):
            state['permission']['recheckRequired'] = True
    reconcile_stage(state)
    return state


@contextmanager
def workflow_lock(key):
    """Serialize local mutations (including concurrent confirmation and create)."""
    path = get_state_path(key)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path + '.lock', os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield

# ── 阶段枚举（单向顺序）────────────────────────────────────
STAGES = ["explored", "authorized", "drafted", "created"]
STATE_VERSION = 2
CHAT_STATE_VERSION = 3

# ── 默认状态目录 ───────────────────────────────────────────
_DEFAULT_STATE_DIR = os.path.join(
    os.path.expanduser("~"), ".config", "data-sync-agent", "state"
)


def _state_dir(state_dir: Optional[str] = None) -> str:
    return state_dir or os.environ.get("DATA_SYNC_STATE_DIR") or _DEFAULT_STATE_DIR


def get_state_path(isolation_key: str, state_dir: Optional[str] = None) -> str:
    """Keep trusted chat state disjoint from potentially misattributed old state."""
    if managed_chat_runtime():
        base, chat = platform_chat_scope()
        if isolation_key != chat:
            _scope_block()
        return os.path.join(_state_dir(state_dir), f"state-chat-v3-{base}-{chat}.json")
    return os.path.join(_state_dir(state_dir), f"state-v2-{isolation_key}.json")


def _legacy_state_path(isolation_key, state_dir):
    return os.path.join(_state_dir(state_dir), f"state-{isolation_key}.json")


# ── 隔离键选择 ─────────────────────────────────────────────

def _is_valid_chat_id(chat_id):
    return isinstance(chat_id, str) and re.fullmatch(r'cht[A-Za-z0-9_]+', chat_id) is not None


def _is_valid_base_id(base_id):
    return isinstance(base_id, str) and re.fullmatch(r'bse[A-Za-z0-9_]+', base_id) is not None


def managed_chat_runtime():
    return (os.environ.get('TEABLE_HOST_ENV') == 'sandbox'
            or 'TEABLE_CLI_DISABLED_COMMANDS' in os.environ
            or 'TEABLE_CHAT_SCOPE' in os.environ)


def _scope_block():
    harness_block('当前运行时未提供有效的会话归属，已停止同步配置；不会借用其他会话或旧草稿。',
                  '请在支持会话隔离的平台版本中开启新会话，或使用平台同步向导。')


def platform_chat_scope():
    """Resolve only the per-turn platform value; never search shared recipes."""
    try:
        scope = json.loads(os.environ.get('TEABLE_CHAT_SCOPE', ''))
    except ValueError:
        scope = None
    if (not isinstance(scope, dict) or scope.keys() != {'baseId', 'chatId'}
            or not _is_valid_base_id(scope['baseId']) or not _is_valid_chat_id(scope['chatId'])):
        _scope_block()
    configured_base = os.environ.get('TEABLE_BASE_ID', '').strip()
    if configured_base and configured_base != scope['baseId']:
        _scope_block()
    return scope['baseId'], scope['chatId']


def resolve_base_context():
    if managed_chat_runtime():
        return platform_chat_scope()[0], 'platform'
    return resolve_readonly_base_context()


def resolve_readonly_base_context():
    """所有入口共享的确定性三级解析；不修改父进程或当前进程环境。"""
    from pathlib import Path
    if 'TEABLE_CHAT_SCOPE' in os.environ:
        return platform_chat_scope()[0], 'platform'
    env_bid = (os.environ.get("TEABLE_BASE_ID") or "").strip()
    if _is_valid_base_id(env_bid):
        return env_bid, "env"
    paths = [parent / ".teable" / "cli" / "config.json"
             for parent in (Path.cwd(), *Path.cwd().parents)]
    paths.append(Path.home() / ".teable" / "cli" / "config.json")
    for path in paths:
        try:
            bid = (json.loads(path.read_text()).get("baseId") or "").strip()
            if re.fullmatch(r"bse[A-Za-z0-9_]+", bid):
                return bid, "cli-config"
        except (OSError, ValueError, AttributeError):
            continue
    for segment in reversed(Path.cwd().parts):
        if re.fullmatch(r"bse[A-Za-z0-9_]+", segment):
            return segment, "cwd"
    import shlex
    script = str(Path(__file__).resolve().with_name("sync_plan.py"))
    harness_block("运行环境异常，无法识别当前多维表空间。请恢复当前会话可信的 base 工作区"
                  "（含 .teable/cli/config.json）后执行 NEXT；占位路径必须替换，"
                  "无可信来源则停止，不猜 base、不扫描任意 recipe、不原样重跑 context。",
                  'cd "<可信base工作区绝对路径>" && python3 ' + shlex.quote(script) + " context")


def get_isolation_key(base_id: str = "") -> str:
    if managed_chat_runtime():
        base, chat = platform_chat_scope()
        if base_id and base_id != base:
            _scope_block()
        return chat
    chat_id = (os.environ.get('TEABLE_CHAT_ID') or '').strip()
    if _is_valid_chat_id(chat_id):
        return chat_id
    return base_id or resolve_base_context()[0]


def readonly_without_chat():
    """An old sandbox may browse, but cannot persist a choice or use old cards."""
    return managed_chat_runtime() and 'TEABLE_CHAT_SCOPE' not in os.environ


# ── 读写 ───────────────────────────────────────────────────

def load_state(state_dir: Optional[str] = None) -> dict:
    """Read the current state without rewriting it."""
    base_id = resolve_base_context()[0]
    return load_state_for_key(get_isolation_key(base_id), state_dir)


def save_state(state: dict, state_dir: Optional[str] = None) -> None:
    base_id = resolve_base_context()[0]
    save_state_for_key(get_isolation_key(base_id), state, state_dir)


# ── 阶段推进 ───────────────────────────────────────────────

def advance_stage(state: dict, to: str) -> dict:
    """
    单向推进阶段（同阶段写入视为幂等刷新）。
    违规（回退或跨阶段）→ 打印 [HARNESS_BLOCKED] + exit 2。
    """
    if to not in STAGES:
        print(f"[HARNESS_BLOCKED] 未知阶段：{to}", file=sys.stderr)
        print(f"NEXT: python3 scripts/bdg_meta.py meta-list", file=sys.stderr)
        sys.exit(2)

    current = state.get("stage")
    if current is None:
        # 初始状态只允许推进到 explored
        if to != STAGES[0]:
            print(f"[HARNESS_BLOCKED] 当前无有效状态，只能从 {STAGES[0]} 开始，不能直接推进到 {to}。", file=sys.stderr)
            print(f"NEXT: python3 scripts/bdg_meta.py meta-list", file=sys.stderr)
            sys.exit(2)
    else:
        ci = STAGES.index(current)
        ti = STAGES.index(to)
        if ti < ci:
            # 回退
            print(f"[HARNESS_BLOCKED] 阶段不可回退（当前 {current} → 目标 {to}）。", file=sys.stderr)
            _print_next_for_stage(current)
            sys.exit(2)
        if ti > ci + 1:
            # 跨阶段
            needed = STAGES[ci + 1]
            print(f"[HARNESS_BLOCKED] 阶段跨越不允许（当前 {current}，须先完成 {needed} 再推进到 {to}）。", file=sys.stderr)
            _print_next_for_stage(current)
            sys.exit(2)
        # ti == ci 是幂等刷新，ti == ci+1 是正常推进，均允许

    import datetime
    state["stage"] = to
    state["updatedAt"] = datetime.datetime.utcnow().isoformat() + "Z"
    return state


def _print_next_for_stage(current_stage: str) -> None:
    """根据当前阶段给出 NEXT 命令提示。"""
    next_map = {
        "explored": "NEXT: python3 scripts/bdg_meta.py permission-check",
        "authorized": "NEXT: python3 scripts/sync_plan.py draft --sync-type <realtime|scheduled|replace>",
        "drafted": "NEXT: python3 scripts/sync_task.py create --token <8位令牌>",
        "created": "NEXT: （已完成建单，如需新建请重新探查）",
    }
    print(next_map.get(current_stage, "NEXT: python3 scripts/bdg_meta.py meta-list"), file=sys.stderr)


# ── 令牌计算 ───────────────────────────────────────────────

def compute_token(payload: dict) -> str:
    """
    规范化 payload（键名升序、无多余空白）→ JSON → SHA-256 → 前 8 位小写十六进制。
    """
    normalized = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return digest[:8].lower()


def compute_digest(payload: dict) -> str:
    """返回完整 64 位 SHA-256 十六进制（存入 draft.digest 供碰撞排查）。"""
    normalized = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


# ── 阻断协议 ───────────────────────────────────────────────

def harness_block(reason: str, next_cmd: str) -> None:
    """
    统一阻断出口：打印 [HARNESS_BLOCKED] + 拦截原因 + NEXT 行 + exit 2。
    """
    print(f"[HARNESS_BLOCKED] {reason}", file=sys.stderr)
    print(f"NEXT: {next_cmd}", file=sys.stderr)
    sys.exit(2)


# ── 源表锁定 ───────────────────────────────────────────────

def scoped_command(script: str, *args: str, base_id: str, isolation_key: str) -> str:
    """Build a cwd-independent recovery command without credentials."""
    import shlex
    from pathlib import Path
    env = [] if managed_chat_runtime() else ["env", f"TEABLE_BASE_ID={base_id}"]
    if env and isolation_key != base_id:
        env.append(f"TEABLE_CHAT_ID={isolation_key}")
    return shlex.join(env + ["python3", str(Path(__file__).resolve().with_name(script)), *args])


def _legacy_scope_matches(state: dict, scope: dict) -> bool:
    """Only migrate ownership established by old persisted scope/payload evidence."""
    old = state.get('scope') or {}
    payload = (state.get('draft') or {}).get('payload') or {}
    owned = state.get('sourceScope') or {}
    bases = [v for v in (old.get('baseId'), payload.get('baseId'), owned.get('baseId')) if v]
    chats = [v for v in (old.get('chatId'), payload.get('chatId'), owned.get('isolationKey'))
             if v and v != scope['baseId']]
    base_id, key = scope["baseId"], scope["isolationKey"]
    if not bases or any(v != base_id for v in bases):
        return False
    if key == base_id:
        return not chats
    return bool(chats) and all(v == key for v in chats)


def invalidate_recent_candidates() -> None:
    """Market output replaces the visible list, never its existing source or task."""
    import io
    from contextlib import redirect_stderr
    try:
        with redirect_stderr(io.StringIO()):
            base_id = resolve_base_context()[0]
            key = get_isolation_key(base_id)
    except SystemExit:
        # Standalone legacy market browsing need not have a Teable workspace.
        return
    with workflow_lock(key):
        try:
            with redirect_stderr(io.StringIO()):
                state = load_state_for_key(key, base_id=base_id)
        except SystemExit:
            return
        changed = any(name in state for name in ('recentCandidates', 'sourceQuery'))
        for name in ('recentCandidates', 'sourceQuery'):
            state.pop(name, None)
        if (state.get('interaction') or {}).get('kind') in ('source', 'top3', 'refine', 'refine_input'):
            state.pop('interaction')
            changed = True
        if changed:
            save_state_for_key(key, state)


def mark_source(state: dict, source: dict, scope: Optional[dict] = None) -> dict:
    """Same source in the same scope is a no-op; an explicit switch resets downstream."""
    current = state.get("source") or {}
    if current and scope is not None and "sourceScope" not in state:
        if not _legacy_scope_matches(state, scope):
            harness_block("旧源表状态的空间/会话归属缺失或冲突，保留原记录，请恢复原会话后重试。",
                          scoped_command("sync_plan.py", "context", base_id=scope["baseId"],
                                         isolation_key=scope["isolationKey"]))
        state["sourceScope"] = dict(scope)
    same_scope = scope is None or state.get("sourceScope") == scope
    if source.get("id") and current.get("id") == source["id"] and same_scope:
        return state
    state["source"] = source
    if scope is not None:
        state["sourceScope"] = dict(scope)
    invalidate_downstream(state, 'source')
    import datetime
    state["updatedAt"] = datetime.datetime.utcnow().isoformat() + "Z"
    if "shown" not in state:
        state["shown"] = []
    # 把新源表 id 加入已展示集合
    src_id = source.get("id")
    if src_id and src_id not in state["shown"]:
        state["shown"].append(src_id)
    return state


# ── 便捷加载（带隔离键参数版，供测试注入） ─────────────────

CORRUPT_KEEP = 3


def _quarantine(path: str) -> Optional[str]:
    """把无法解析的状态文件原子改名归档，而不是让用户手工删除。"""
    dest = f"{path}.corrupt-{int(time.time())}"
    try:
        os.replace(path, dest)
    except OSError:
        try:
            os.unlink(path)
        except OSError:
            return None
    prune_corrupt(os.path.dirname(path))
    return dest


def prune_corrupt(directory: str, keep: int = CORRUPT_KEEP) -> None:
    """归档只保留最近 keep 份，避免反过来变成新的"清理任务"。"""
    try:
        items = sorted(
            (p for p in os.listdir(directory) if '.corrupt-' in p),
            key=lambda name: os.path.getmtime(os.path.join(directory, name)), reverse=True)
    except OSError:
        return
    for name in items[keep:]:
        try:
            os.unlink(os.path.join(directory, name))
        except OSError:
            pass


def _adopt_scope(data: dict, scope: dict) -> dict:
    """跨 Base/会话时保留建单历史、作废配置节点，而不是阻断。"""
    data['createdHistory'] = data.get('createdHistory', [])
    for node in NODES[1:]:
        for key in NODE_KEYS[node]:
            data.pop(key, None)
    for key in ('interaction', 'approval', 'confirmation', 'estimateChoice', 'stage'):
        data.pop(key, None)
    data['workflowScope'] = scope
    data['sourceScope'] = None
    return data


def load_state_for_key(isolation_key: str, state_dir: Optional[str] = None, *, base_id=None) -> dict:
    """Inspect raw state without a scope, or validate and migrate in a trusted scope."""
    managed = managed_chat_runtime()
    if managed:
        platform_base, _ = platform_chat_scope()
        if base_id is not None and base_id != platform_base:
            _scope_block()
        base_id = platform_base
    version = CHAT_STATE_VERSION if managed else STATE_VERSION
    empty = {'version': version, 'stage': None}
    candidates = [(get_state_path(isolation_key, state_dir), version)]
    if not managed:
        # Only the standalone CLI can recover a legacy state file.
        candidates.append((_legacy_state_path(isolation_key, state_dir), 1))
    for path, version in candidates:
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            # 坏写/截断：归档后从空状态重建，不再要求用户删除文件。
            _quarantine(path)
            return empty
        if (not isinstance(data, dict) or str(data.get('version')) != str(version) or
                data.get('stage') not in (*STAGES, None)):
            _quarantine(path)
            return empty
        break
    else:
        return empty
    if base_id is None:
        return data
    scope = scope_for(base_id, isolation_key)
    if any(data.get(k) and data[k] != scope for k in ('workflowScope', 'sourceScope')):
        if managed:
            # 托管会话里跨 Base/会话的状态一律接管，不阻断。
            return _adopt_scope(data, scope)
        next_cmd = scoped_command('sync_plan.py', 'status', base_id=scope['baseId'],
                                  isolation_key=scope['isolationKey'])
        harness_block('当前状态属于另一空间或会话；保留原记录。', next_cmd)
    return data if managed else migrate_state_v1(data, scope)


def save_state_for_key(isolation_key: str, state: dict, state_dir: Optional[str] = None) -> None:
    """Atomically replace one state snapshot (0600).

    An unreadable snapshot was already quarantined by load_state_for_key, so a
    rebuild writes over it instead of blocking the user with a manual cleanup.

    Avoid mkstemp + os.unlink inside ~/.config/data-sync-agent/: the desktop
    sandbox watches that whole tree and prompts on every temp-file deletion
    ("删除文件命中询问规则"). Write the temp file under ~/.cache/, which the
    sandbox allows for write/delete, then rename it into the state directory.
    Both live on the same user volume, so os.replace stays atomic.
    """
    state.pop('unreadableState', None)
    path = get_state_path(isolation_key, state_dir)
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    # Sandbox-safe temp location: ~/.cache/ is allow write/delete by preset.
    tmp_dir = os.path.join(os.path.expanduser("~"), ".cache", "data-sync-agent")
    os.makedirs(tmp_dir, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="state-", dir=tmp_dir)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            version = CHAT_STATE_VERSION if managed_chat_runtime() else STATE_VERSION
            json.dump(dict(state, version=version), f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
